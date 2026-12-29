"""Phase 06 tests: Guarded execution, persistent transaction journal, snapshots, and rollback."""

from __future__ import annotations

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
    PermissionGrantStatus,
    PermissionOperation,
    RiskLevel,
    TransactionJournalStatus,
    WorkflowRunStatus,
    WorkflowSource,
)
from backend.domain.exceptions import CrossProfileMismatchError
from backend.domain.hashing import compute_action_fingerprint
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    HITLApprovalRepository,
    PermissionGrantRepository,
    TransactionJournalRepository,
    UserProfileRepository,
    WorkflowRunRepository,
)
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.security.contracts import ProposedAction
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.domain_service import WorkflowDomainService
from backend.services.rollback_service import RollbackService, compute_file_sha256
from backend.workflow.guarded_tools import GuardedToolDispatcher


def _setup_env(tmp_path: Path):
    ws = tmp_path / "Workspace"
    ws.mkdir()
    subs = tmp_path / "Submissions"
    subs.mkdir()
    undo_root = tmp_path / ".rings_undo"
    (tmp_path / "data").mkdir()
    db_url = f"sqlite:///{(tmp_path / 'data' / 'p6.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    settings = Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sb",
        UNDO_ROOT=undo_root,
    )
    engine, session_factory = init_database(settings)
    return ws, subs, undo_root, settings, engine, session_factory


def _grant_all(session, profile_id: str, ver_id: str, plan_id: str) -> None:
    repo = PermissionGrantRepository(session)
    for ref in ("workspace", "submissions"):
        for op in (
            PermissionOperation.READ,
            PermissionOperation.CREATE,
            PermissionOperation.COPY,
            PermissionOperation.RENAME,
            PermissionOperation.MOVE,
            PermissionOperation.ARCHIVE,
            PermissionOperation.DELETE,
        ):
            repo.create_grant_record(
                profile_id=profile_id,
                workflow_version_id=ver_id,
                execution_plan_id=plan_id,
                resource_reference=ref,
                operation=op,
                scope=f"{ref}/**",
                status=PermissionGrantStatus.GRANTED,
            )


def test_full_reverse_order_rollback_with_checksum_verification(tmp_path: Path) -> None:
    ws, subs, undo_root, settings, engine, session_factory = _setup_env(tmp_path)
    orig_file = ws / "original.txt"
    orig_file.write_text("important synthetic content", encoding="utf-8")
    orig_checksum = compute_file_sha256(orig_file)

    del_file = ws / "to_delete.txt"
    del_file.write_text("delete me safely", encoding="utf-8")
    del_checksum = compute_file_sha256(del_file)

    try:
        with session_factory() as session:
            profile = UserProfileRepository(session).create(display_name="Rollback User")
            other_profile = UserProfileRepository(session).create(display_name="Other User")
            EnvironmentBindingRepository(session).create(
                profile_id=profile.id,
                binding_key="workspace",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference=str(ws),
                display_label="Workspace",
            )
            EnvironmentBindingRepository(session).create(
                profile_id=profile.id,
                binding_key="submissions",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference=str(subs),
                display_label="Submissions",
            )
            manifest = {
                "schema_version": "1.0.0",
                "requests": [
                    {"resource_reference": ref, "operation": op.value, "scope": f"{ref}/**"}
                    for ref in ("workspace", "submissions")
                    for op in (
                        PermissionOperation.READ,
                        PermissionOperation.CREATE,
                        PermissionOperation.COPY,
                        PermissionOperation.RENAME,
                        PermissionOperation.MOVE,
                        PermissionOperation.ARCHIVE,
                        PermissionOperation.DELETE,
                    )
                ],
            }
            svc = WorkflowDomainService(session)
            _, ver = svc.create_workflow_with_initial_version(
                owner_profile_id=profile.id,
                name="Rollback Flow",
                description="",
                category="dev",
                source=WorkflowSource.USER_CREATED,
                schema_version="1.0.0",
                goal_template="Mutate and rollback",
                workflow_definition={"steps": []},
                permission_manifest=manifest,
            )

            dir_new = ws / "stage"
            file_created = dir_new / "created.txt"
            file_copied = dir_new / "copied.txt"
            file_renamed = ws / "original_renamed.txt"
            file_moved = subs / "original_renamed.txt"
            zip_out = subs / "stage.zip"

            steps = [
                ExecutionPlanStepSchema(step_key="s_mkdir", sequence_number=1, action="create_single_folder", parameters={"path": str(dir_new)}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_create", sequence_number=2, action="create_file", parameters={"path": str(file_created), "content": "created"}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_copy", sequence_number=3, action="copy_file", parameters={"src_path": str(orig_file), "dest_path": str(file_copied)}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_zip", sequence_number=4, action="zip_folder", parameters={"folder_path": str(dir_new), "output_zip_path": str(zip_out)}, resource_references=["workspace", "submissions"]),
                ExecutionPlanStepSchema(step_key="s_ren", sequence_number=5, action="rename_file", parameters={"src_path": str(orig_file), "new_name": "original_renamed.txt"}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_mov", sequence_number=6, action="move_file", parameters={"src_path": str(file_renamed), "dest_path": str(file_moved)}, resource_references=["workspace", "submissions"], risk_level=RiskLevel.HIGH, approval_required=True),
                ExecutionPlanStepSchema(step_key="s_del", sequence_number=7, action="delete_file", parameters={"path": str(del_file)}, resource_references=["workspace"], risk_level=RiskLevel.CRITICAL, approval_required=True),
            ]
            plan = svc.create_validated_execution_plan(
                profile_id=profile.id,
                payload=ExecutionPlanCreate(workflow_version_id=ver.id, environment_fingerprint="env6", steps=steps),
            )
            ExecutionPlanRepository(session).transition_status(plan.id, ExecutionPlanStatus.APPROVED)
            _grant_all(session, profile.id, ver.id, plan.id)

            run = WorkflowRunRepository(session).create_pending_run(
                workflow_version_id=ver.id,
                execution_plan_id=plan.id,
                profile_id=profile.id,
                idempotency_key="p6-run-1",
            )
            WorkflowRunRepository(session).transition_status(run.id, WorkflowRunStatus.RUNNING)

            # Approve move_file and delete_file
            approvals_repo = HITLApprovalRepository(session)
            aprs = []
            for act, params, refs in (
                ("move_file", {"src_path": str(file_renamed), "dest_path": str(file_moved)}, ["workspace", "submissions"]),
                ("delete_file", {"path": str(del_file)}, ["workspace"]),
            ):
                fp = compute_action_fingerprint(action=act, parameters=params, resource_references=refs)
                apr = approvals_repo.create_pending_approval(
                    workflow_run_id=run.id,
                    profile_id=profile.id,
                    approval_type=ApprovalType.DESTRUCTIVE_ACTION,
                    action_fingerprint=fp,
                    plan_hash=plan.plan_hash,
                    request_summary=f"Approve {act}",
                )
                approvals_repo.record_decision(approval_id=apr.id, profile_id=profile.id, decision=HITLApprovalStatus.APPROVED)
                aprs.append(apr)
            session.commit()

            ctx = SecurityContext(
                application_mode="LOCAL",
                authenticated_local_profile_id=profile.id,
                workflow_version_id=ver.id,
                execution_plan_id=plan.id,
                plan_hash=plan.plan_hash,
                workflow_run_id=run.id,
                allowed_resource_bindings={
                    "workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws)),
                    "submissions": TrustedResourceBinding(binding_key="submissions", local_root_path=str(subs)),
                },
            )
            dispatcher = GuardedToolDispatcher(
                session=session,
                allow_destructive_execution=True,
                undo_root=undo_root,
            )

            for step in steps:
                res = dispatcher.execute(
                    context=ctx,
                    proposed=ProposedAction(
                        action_identifier=step.action,
                        step_key=step.step_key,
                        parameters=step.parameters,
                        resource_references=step.resource_references,
                    ),
                    approvals=aprs,
                )
                assert res.status == "succeeded", f"Step {step.step_key} failed: {res}"

            # Add an interrupted PREPARED journal entry to verify safe cleanup
            TransactionJournalRepository(session).create_entry(
                workflow_run_id=run.id,
                operation_type="create_file",
                operation_fingerprint="0" * 64,
                precondition_metadata={"dest_path": str(ws / "interrupted.txt")},
                status=TransactionJournalStatus.PREPARED,
            )
            (ws / "interrupted.txt").write_bytes(b"")

            WorkflowRunRepository(session).transition_status(run.id, WorkflowRunStatus.COMPLETED)
            session.commit()

            # Verify mutations happened
            assert not orig_file.exists()
            assert file_moved.exists()
            assert not del_file.exists()
            assert zip_out.exists()

            # Cross-profile rollback denied
            cross_ctx = ctx.model_copy(update={"authenticated_local_profile_id": other_profile.id})
            with pytest.raises(CrossProfileMismatchError):
                RollbackService(session).rollback_run(context=cross_ctx, undo_root=undo_root)

            # CLOUD mode rollback denied
            cloud_ctx = ctx.model_copy(update={"application_mode": "CLOUD"})
            assert RollbackService(session).rollback_run(context=cloud_ctx, undo_root=undo_root).status == "denied"

            # Execute reverse-order rollback
            rb_res = RollbackService(session).rollback_run(context=ctx, undo_root=undo_root)
            session.commit()
            assert rb_res.status == "rolled_back"
            assert rb_res.conflict_count == 0
            assert rb_res.reverted_count == 8

            # Verify exact pre-run state & checksums restored
            assert orig_file.exists() and compute_file_sha256(orig_file) == orig_checksum
            assert del_file.exists() and compute_file_sha256(del_file) == del_checksum
            assert not dir_new.exists()
            assert not zip_out.exists()
            assert not file_moved.exists()
            assert not (ws / "interrupted.txt").exists()

            # Repeated rollback is idempotent
            rb_again = RollbackService(session).rollback_run(context=ctx, undo_root=undo_root)
            assert rb_again.status == "already_rolled_back"
    finally:
        dispose_database(engine)


def test_rollback_conflict_when_file_subsequently_modified(tmp_path: Path) -> None:
    ws, subs, undo_root, settings, engine, session_factory = _setup_env(tmp_path)
    try:
        with session_factory() as session:
            profile = UserProfileRepository(session).create(display_name="Conflict User")
            EnvironmentBindingRepository(session).create(
                profile_id=profile.id,
                binding_key="workspace",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference=str(ws),
                display_label="Workspace",
            )
            svc = WorkflowDomainService(session)
            _, ver = svc.create_workflow_with_initial_version(
                owner_profile_id=profile.id,
                name="Conflict Flow",
                description="",
                category="dev",
                source=WorkflowSource.USER_CREATED,
                schema_version="1.0.0",
                goal_template="Create file",
                workflow_definition={"steps": []},
                permission_manifest={
                    "schema_version": "1.0.0",
                    "requests": [{"resource_reference": "workspace", "operation": "CREATE", "scope": "workspace/**"}],
                },
            )
            target = ws / "user_edited.txt"
            plan = svc.create_validated_execution_plan(
                profile_id=profile.id,
                payload=ExecutionPlanCreate(
                    workflow_version_id=ver.id,
                    environment_fingerprint="env-c",
                    steps=[ExecutionPlanStepSchema(step_key="s1", sequence_number=1, action="create_file", parameters={"path": str(target), "content": "v1"}, resource_references=["workspace"])],
                ),
            )
            ExecutionPlanRepository(session).transition_status(plan.id, ExecutionPlanStatus.APPROVED)
            _grant_all(session, profile.id, ver.id, plan.id)
            run = WorkflowRunRepository(session).create_pending_run(
                workflow_version_id=ver.id, execution_plan_id=plan.id, profile_id=profile.id, idempotency_key="c-run"
            )
            WorkflowRunRepository(session).transition_status(run.id, WorkflowRunStatus.RUNNING)
            session.commit()

            ctx = SecurityContext(
                application_mode="LOCAL",
                authenticated_local_profile_id=profile.id,
                workflow_version_id=ver.id,
                execution_plan_id=plan.id,
                plan_hash=plan.plan_hash,
                workflow_run_id=run.id,
                allowed_resource_bindings={"workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws))},
            )
            res = GuardedToolDispatcher(session=session, undo_root=undo_root).execute(
                context=ctx,
                proposed=ProposedAction(action_identifier="create_file", step_key="s1", parameters={"path": str(target), "content": "v1"}, resource_references=["workspace"]),
            )
            assert res.status == "succeeded"
            WorkflowRunRepository(session).transition_status(run.id, WorkflowRunStatus.COMPLETED)
            session.commit()

            # Simulate user modifying the file after workflow run
            target.write_text("user manual edits", encoding="utf-8")

            rb = RollbackService(session).rollback_run(context=ctx, undo_root=undo_root)
            assert rb.status == "rollback_failed"
            assert rb.conflict_count == 1
            assert rb.items[0].outcome == "conflict"
            assert target.read_text(encoding="utf-8") == "user manual edits"
    finally:
        dispose_database(engine)
