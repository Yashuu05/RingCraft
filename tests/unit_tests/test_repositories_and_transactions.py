"""Unit tests for repositories, atomic transactions, cross-profile checks, and HITL invariants."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import (
    ApprovalType,
    BindingResourceType,
    ExecutionPlanStatus,
    HITLApprovalStatus,
    PermissionOperation,
    RiskLevel,
    WorkflowSource,
)
from backend.domain.exceptions import (
    ApprovalConflictError,
    CrossProfileMismatchError,
    DuplicateEntityError,
    EntityNotFoundError,
    ImmutableEntityError,
)
from backend.domain.hashing import compute_action_fingerprint
from backend.domain.identifiers import utc_now
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    HITLApprovalRepository,
    PermissionGrantRepository,
    UserProfileRepository,
    WorkflowRunRepository,
    WorkflowVersionRepository,
)
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.services.domain_service import WorkflowDomainService


def _setup_migrated_db(tmp_path: Path):
    db_url = f"sqlite:///{(tmp_path / 'repo_test.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    settings = Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sandboxes",
    )
    return init_database(settings)


def test_atomic_workflow_creation_and_rollback_on_error(tmp_path: Path) -> None:
    engine, session_factory = _setup_migrated_db(tmp_path)
    try:
        with session_factory() as session:
            svc = WorkflowDomainService(session)
            with pytest.raises(EntityNotFoundError):
                svc.create_workflow_with_initial_version(
                    owner_profile_id="non-existent-profile",
                    name="Should Rollback",
                    description="",
                    category="general",
                    source=WorkflowSource.USER_CREATED,
                    schema_version="1.0.0",
                    goal_template="Goal",
                    workflow_definition={"steps": []},
                )
            session.rollback()

        with session_factory() as session:
            profiles = UserProfileRepository(session)
            p1 = profiles.create(display_name="Student A", preferred_language="en")
            svc = WorkflowDomainService(session)
            wf, ver = svc.create_workflow_with_initial_version(
                owner_profile_id=p1.id,
                name="DevSubmit",
                description="Weekly submission",
                category="academic",
                source=WorkflowSource.USER_CREATED,
                schema_version="1.0.0",
                goal_template="Submit Week4",
                workflow_definition={"steps": ["scan", "zip"]},
            )
            session.commit()
            assert ver.version_number == 1
            assert len(ver.content_hash) == 64

            # Duplicate version number rejected
            v_repo = WorkflowVersionRepository(session)
            with pytest.raises(DuplicateEntityError):
                v_repo.create_version(
                    workflow_id=wf.id,
                    created_by_profile_id=p1.id,
                    version_number=1,
                    schema_version="1.0.0",
                    goal_template="Duplicate",
                    workflow_definition={},
                )
    finally:
        dispose_database(engine)


def test_cross_profile_isolation_and_hitl_terminal_protection(tmp_path: Path) -> None:
    engine, session_factory = _setup_migrated_db(tmp_path)
    try:
        with session_factory() as session:
            profiles = UserProfileRepository(session)
            p1 = profiles.create(display_name="User A")
            p2 = profiles.create(display_name="User B")

            bindings = EnvironmentBindingRepository(session)
            bindings.create(
                profile_id=p1.id,
                binding_key="workspace",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference="C:/synthetic/a",
                display_label="Workspace A",
            )
            session.commit()
            with pytest.raises(DuplicateEntityError):
                bindings.create(
                    profile_id=p1.id,
                    binding_key="workspace",
                    resource_type=BindingResourceType.DIRECTORY,
                    local_reference="C:/synthetic/other",
                    display_label="Dup",
                )
            session.rollback()
            p1 = profiles.require_by_id(p1.id)
            p2 = profiles.require_by_id(p2.id)

            # No automatic grants exist
            grants = PermissionGrantRepository(session)
            svc = WorkflowDomainService(session)
            wf, ver = svc.create_workflow_with_initial_version(
                owner_profile_id=p1.id,
                name="Flow",
                description="",
                category="dev",
                source=WorkflowSource.USER_CREATED,
                schema_version="1.0.0",
                goal_template="Archive",
                workflow_definition={"steps": []},
            )
            assert grants.list_by_profile_and_version(p1.id, ver.id) == []

            plan = svc.create_validated_execution_plan(
                profile_id=p1.id,
                payload=ExecutionPlanCreate(
                    workflow_version_id=ver.id,
                    environment_fingerprint="env-a",
                    steps=[
                        ExecutionPlanStepSchema(
                            step_key="s1",
                            sequence_number=1,
                            action="delete_file",
                            parameters={"path": "old.md"},
                            approval_required=True,
                            risk_level=RiskLevel.HIGH,
                        )
                    ],
                ),
            )
            ExecutionPlanRepository(session).transition_status(plan.id, ExecutionPlanStatus.APPROVED)
            with pytest.raises(ImmutableEntityError):
                ExecutionPlanRepository(session).transition_status(plan.id, ExecutionPlanStatus.DRAFT)

            runs = WorkflowRunRepository(session)
            # Cross-profile mismatch rejected
            with pytest.raises(CrossProfileMismatchError):
                runs.create_pending_run(
                    workflow_version_id=ver.id,
                    execution_plan_id=plan.id,
                    profile_id=p2.id,
                    idempotency_key="idem-cross",
                )

            run = runs.create_pending_run(
                workflow_version_id=ver.id,
                execution_plan_id=plan.id,
                profile_id=p1.id,
                idempotency_key="idem-1",
            )

            approvals = HITLApprovalRepository(session)
            fp = compute_action_fingerprint(
                action="delete_file", parameters={"path": "old.md"}, resource_references=[]
            )
            apr = approvals.create_pending_approval(
                workflow_run_id=run.id,
                profile_id=p1.id,
                approval_type=ApprovalType.DESTRUCTIVE_ACTION,
                action_fingerprint=fp,
                plan_hash=plan.plan_hash,
                request_summary="Delete old.md",
            )

            # Approve + idempotent repeat + conflicting rejection blocked
            svc.record_approval_decision_with_audit(
                approval_id=apr.id,
                profile_id=p1.id,
                decision=HITLApprovalStatus.APPROVED,
                decision_reason="Looks good",
            )
            svc.record_approval_decision_with_audit(
                approval_id=apr.id,
                profile_id=p1.id,
                decision=HITLApprovalStatus.APPROVED,
                decision_reason="Idempotent repeat",
            )
            with pytest.raises(ApprovalConflictError):
                svc.record_approval_decision_with_audit(
                    approval_id=apr.id,
                    profile_id=p1.id,
                    decision=HITLApprovalStatus.REJECTED,
                )

            # Expired approval rejected
            apr_exp = approvals.create_pending_approval(
                workflow_run_id=run.id,
                profile_id=p1.id,
                approval_type=ApprovalType.DESTRUCTIVE_ACTION,
                action_fingerprint=fp,
                plan_hash=plan.plan_hash,
                request_summary="Expired gate",
                expires_at=utc_now() - timedelta(minutes=5),
            )
            with pytest.raises(ApprovalConflictError):
                approvals.record_decision(
                    approval_id=apr_exp.id,
                    profile_id=p1.id,
                    decision=HITLApprovalStatus.APPROVED,
                )

            # Cross-profile grant rejected
            with pytest.raises(CrossProfileMismatchError):
                grants.create_grant_record(
                    profile_id=p2.id,
                    workflow_version_id=ver.id,
                    execution_plan_id=plan.id,
                    resource_reference="workspace",
                    operation=PermissionOperation.READ,
                    scope="workspace/*",
                )
            session.commit()
    finally:
        dispose_database(engine)
