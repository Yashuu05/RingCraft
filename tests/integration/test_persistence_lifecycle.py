"""Phase 03 Task AA: Offline 26-step End-to-End Persistence Integration Scenario."""

from __future__ import annotations

from pathlib import Path
from alembic import command
from alembic.config import Config

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import (
    ApprovalType,
    ArtifactType,
    AuditEventType,
    BindingResourceType,
    ExecutionPlanStatus,
    HITLApprovalStatus,
    PermissionGrantStatus,
    PermissionOperation,
    RiskLevel,
    RollbackSnapshotStatus,
    SnapshotType,
    StepExecutionStatus,
    TransactionJournalStatus,
    VerificationStatus,
    WorkflowRunStatus,
    WorkflowSource,
)
from backend.domain.hashing import compute_action_fingerprint, sha256_canonical
from backend.repositories import (
    AuditLogRepository,
    EnvironmentBindingRepository,
    ExecutionArtifactRepository,
    ExecutionPlanRepository,
    HITLApprovalRepository,
    PermissionGrantRepository,
    RollbackSnapshotRepository,
    TransactionJournalRepository,
    UserProfileRepository,
    WorkflowRunRepository,
    WorkflowVersionRepository,
    StepExecutionRepository,
)
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.schemas.profile import UserPreferences
from backend.services.domain_service import WorkflowDomainService


def test_end_to_end_persistence_lifecycle_without_execution(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'lifecycle.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sandboxes",
    )
    engine, session_factory = init_database(settings)

    try:
        with session_factory() as session:
            # 1-2. Local user profile + preferences
            profiles = UserProfileRepository(session)
            prefs = UserPreferences(preferred_app_identifiers=["synthetic_inbox"]).model_dump()
            profile = profiles.create(
                display_name="Demo Student",
                preferred_language="hi",
                timezone="Asia/Kolkata",
                preferences_json=prefs,
            )

            # 3. Symbolic environment binding
            bindings = EnvironmentBindingRepository(session)
            bindings.create(
                profile_id=profile.id,
                binding_key="assignment_workspace",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference="synthetic://sandbox/Week4_Project",
                display_label="Week 4 Project",
            )

            # 4-6. Reusable workflow + immutable v1 + requested permission manifest
            svc = WorkflowDomainService(session)
            manifest = {
                "schema_version": "1.0.0",
                "requests": [
                    {
                        "resource_reference": "assignment_workspace",
                        "operation": "ARCHIVE",
                        "scope": "assignment_workspace/**",
                        "required": True,
                        "risk_level": "LOW",
                        "approval_required": False,
                        "justification": "Create submission archive",
                    }
                ],
            }
            wf, ver1 = svc.create_workflow_with_initial_version(
                owner_profile_id=profile.id,
                name="DevSubmit & Digest Flow",
                description="Collect and archive weekly assignment",
                category="academic",
                source=WorkflowSource.USER_CREATED,
                schema_version="1.0.0",
                goal_template="Archive Week4_Project into Submissions",
                workflow_definition={"nodes": ["scanner", "planner", "executor", "report"]},
                permission_manifest=manifest,
                supported_languages=["en", "hi"],
            )

            # 7-10. Concrete execution plan + ordered steps + DAG validation + hash
            plan_payload = ExecutionPlanCreate(
                workflow_version_id=ver1.id,
                environment_fingerprint="env-fp-synthetic-01",
                required_permissions=manifest["requests"],
                expected_outputs=[{"type": "SUBMISSION_ZIP", "name": "Week4_Submission.zip"}],
                steps=[
                    ExecutionPlanStepSchema(
                        step_key="scan_ws",
                        sequence_number=1,
                        action="read_folder_dir",
                        parameters={"path": "assignment_workspace"},
                        resource_references=["assignment_workspace"],
                    ),
                    ExecutionPlanStepSchema(
                        step_key="zip_ws",
                        sequence_number=2,
                        action="zip_folder",
                        parameters={"folder_path": "assignment_workspace"},
                        resource_references=["assignment_workspace"],
                        dependency_keys=["scan_ws"],
                        risk_level=RiskLevel.MEDIUM,
                        approval_required=True,
                    ),
                ],
            )
            plan = svc.create_validated_execution_plan(profile_id=profile.id, payload=plan_payload)
            ExecutionPlanRepository(session).transition_status(plan.id, ExecutionPlanStatus.APPROVED)

            # 11-12. Verify zero automatic grants, then record explicit synthetic decision
            grants = PermissionGrantRepository(session)
            assert grants.list_by_profile_and_version(profile.id, ver1.id) == []
            grant = grants.create_grant_record(
                profile_id=profile.id,
                workflow_version_id=ver1.id,
                execution_plan_id=plan.id,
                resource_reference="assignment_workspace",
                operation=PermissionOperation.ARCHIVE,
                scope="assignment_workspace/**",
                status=PermissionGrantStatus.GRANTED,
            )
            assert grant.status == PermissionGrantStatus.GRANTED.value

            # 13-14. Pending run + synthetic step execution metadata
            runs = WorkflowRunRepository(session)
            run = runs.create_pending_run(
                workflow_version_id=ver1.id,
                execution_plan_id=plan.id,
                profile_id=profile.id,
                idempotency_key="scenario-run-001",
            )
            step_execs = StepExecutionRepository(session)
            step_exec = step_execs.create_attempt(
                workflow_run_id=run.id,
                execution_plan_step_id=plan.steps[1].id,
                attempt_number=1,
                idempotency_key="scenario-step-002-att-1",
                status=StepExecutionStatus.AWAITING_APPROVAL,
            )

            # 15-17. Pending HITL approval -> decision + audit event
            approvals = HITLApprovalRepository(session)
            fp = compute_action_fingerprint(
                action="zip_folder",
                parameters={"folder_path": "assignment_workspace"},
                resource_references=["assignment_workspace"],
            )
            apr = approvals.create_pending_approval(
                workflow_run_id=run.id,
                step_execution_id=step_exec.id,
                profile_id=profile.id,
                approval_type=ApprovalType.OVERWRITE_ACTION,
                action_fingerprint=fp,
                plan_hash=plan.plan_hash,
                request_summary="Approve synthetic archive creation",
            )
            svc.record_approval_decision_with_audit(
                approval_id=apr.id,
                profile_id=profile.id,
                decision=HITLApprovalStatus.APPROVED,
                decision_reason="Approved in persistence scenario",
            )

            # 18-20. Synthetic artifact, transaction journal & rollback snapshot metadata
            artifacts = ExecutionArtifactRepository(session)
            artifacts.record_metadata(
                workflow_run_id=run.id,
                step_execution_id=step_exec.id,
                artifact_type=ArtifactType.SUBMISSION_ZIP,
                display_name="Week4_Submission.zip",
                storage_reference="synthetic://artifacts/Week4_Submission.zip",
                size_bytes=1024,
                checksum=sha256_canonical({"synthetic": True}),
                verification_status=VerificationStatus.UNVERIFIED,
            )
            journals = TransactionJournalRepository(session)
            j_entry = journals.create_entry(
                workflow_run_id=run.id,
                step_execution_id=step_exec.id,
                operation_type="zip_folder",
                operation_fingerprint=fp,
                source_reference="assignment_workspace",
                destination_reference="submissions/Week4_Submission.zip",
                status=TransactionJournalStatus.PREPARED,
            )
            snapshots = RollbackSnapshotRepository(session)
            snapshots.create_snapshot_metadata(
                workflow_run_id=run.id,
                journal_entry_id=j_entry.id,
                resource_reference="submissions/Week4_Submission.zip",
                snapshot_type=SnapshotType.EXISTENCE_MARKER,
                original_existed=False,
                status=RollbackSnapshotStatus.CAPTURED,
            )
            runs.transition_status(run.id, WorkflowRunStatus.RUNNING)
            runs.transition_status(run.id, WorkflowRunStatus.COMPLETED)
            AuditLogRepository(session).append(
                event_type=AuditEventType.VERIFICATION_COMPLETED,
                workflow_run_id=run.id,
                profile_id=profile.id,
                message="Synthetic persistence scenario completed.",
            )
            session.commit()

            saved_wf_id = wf.id
            saved_ver1_id = ver1.id
            saved_plan_id = plan.id
            saved_run_id = run.id
            saved_profile_id = profile.id

        # 21-26. Close sessions, reopen DB, verify historical integrity, create v2
        dispose_database(engine)
        engine2, session_factory2 = init_database(settings)
        try:
            with session_factory2() as session2:
                v_repo2 = WorkflowVersionRepository(session2)
                ver2 = v_repo2.create_version(
                    workflow_id=saved_wf_id,
                    created_by_profile_id=saved_profile_id,
                    version_number=v_repo2.next_version_number(saved_wf_id),
                    schema_version="1.0.0",
                    goal_template="Archive Week4_Project v2",
                    workflow_definition={"nodes": ["scanner", "planner", "executor", "report"], "v": 2},
                )
                session2.commit()

                loaded_run = WorkflowRunRepository(session2).require_run(saved_run_id)
                assert loaded_run.workflow_version_id == saved_ver1_id
                assert loaded_run.execution_plan_id == saved_plan_id
                assert ver2.version_number == 2
                assert len(AuditLogRepository(session2).list_by_run(saved_run_id)) >= 2
                assert len(ExecutionArtifactRepository(session2).list_by_run(saved_run_id)) == 1
                assert len(TransactionJournalRepository(session2).list_by_run(saved_run_id)) == 1
                assert len(RollbackSnapshotRepository(session2).list_by_run(saved_run_id)) == 1
        finally:
            dispose_database(engine2)
    finally:
        dispose_database(engine)
