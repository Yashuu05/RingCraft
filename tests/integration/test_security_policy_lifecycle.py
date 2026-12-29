"""Phase 04 Task Z: Offline 12-Scenario End-to-End Security Policy Integration Test."""

from __future__ import annotations

from pathlib import Path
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
    WorkflowSource,
)
from backend.domain.hashing import compute_action_fingerprint
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    HITLApprovalRepository,
    PermissionGrantRepository,
    UserProfileRepository,
    WorkflowRunRepository,
)
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.security.contracts import (
    EvaluationMode,
    PolicyDecisionType,
    PolicyReasonCode,
    ProposedAction,
)
from backend.security.policy_engine import DeterministicPolicyEngine
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.domain_service import WorkflowDomainService


def test_phase_04_twelve_security_scenarios(tmp_path: Path) -> None:
    # Build synthetic Workspace
    ws = tmp_path / "Workspace"
    (ws / "Assignments").mkdir(parents=True)
    (ws / "Output").mkdir(parents=True)
    (ws / "credentials").mkdir(parents=True)
    report_file = ws / "Assignments" / "Report.md"
    report_file.write_text("# Synthetic Report", encoding="utf-8")
    (ws / "Assignments" / "Presentation.pptx").write_text("synthetic pptx", encoding="utf-8")
    env_file = ws / ".env"
    env_file.write_text("SYNTHETIC_KEY=0000", encoding="utf-8")
    sa_file = ws / "credentials" / "serviceAccountKey.json"
    sa_file.write_text('{"synthetic": true}', encoding="utf-8")

    subs = tmp_path / "Submissions"
    subs.mkdir()
    sibling = tmp_path / "OutsideSibling"
    sibling.mkdir()
    (sibling / "other.txt").write_text("outside", encoding="utf-8")

    # Setup migrated SQLite DB
    (tmp_path / "data").mkdir()
    db_url = f"sqlite:///{(tmp_path / 'data' / 'sec_int.db').as_posix()}"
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
            profile = UserProfileRepository(session).create(display_name="Security Tester")
            EnvironmentBindingRepository(session).create(
                profile_id=profile.id,
                binding_key="workspace",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference=str(ws),
                display_label="Workspace",
            )
            manifest = {
                "schema_version": "1.0.0",
                "requests": [
                    {"resource_reference": "workspace", "operation": "READ", "scope": "workspace/**"},
                    {"resource_reference": "workspace", "operation": "CREATE", "scope": "workspace/Output/**"},
                    {"resource_reference": "workspace", "operation": "DELETE", "scope": "workspace/**"},
                    {"resource_reference": "workspace", "operation": "ARCHIVE", "scope": "workspace/**"},
                ],
            }
            svc = WorkflowDomainService(session)
            _, ver = svc.create_workflow_with_initial_version(
                owner_profile_id=profile.id,
                name="Security Test Flow",
                description="12 scenarios",
                category="security",
                source=WorkflowSource.USER_CREATED,
                schema_version="1.0.0",
                goal_template="Test security policies",
                workflow_definition={"steps": []},
                permission_manifest=manifest,
            )

            out_report = ws / "Output" / "Summary.md"
            plan = svc.create_validated_execution_plan(
                profile_id=profile.id,
                payload=ExecutionPlanCreate(
                    workflow_version_id=ver.id,
                    environment_fingerprint="env-sec",
                    steps=[
                        ExecutionPlanStepSchema(
                            step_key="read_assign",
                            sequence_number=1,
                            action="read_folder_dir",
                            parameters={"path": str(ws / "Assignments")},
                            resource_references=["workspace"],
                        ),
                        ExecutionPlanStepSchema(
                            step_key="create_out",
                            sequence_number=2,
                            action="create_file",
                            parameters={"path": str(out_report), "content": "done"},
                            resource_references=["workspace"],
                        ),
                        ExecutionPlanStepSchema(
                            step_key="del_pres",
                            sequence_number=3,
                            action="delete_file",
                            parameters={"path": str(ws / "Assignments" / "Presentation.pptx")},
                            resource_references=["workspace"],
                            risk_level=RiskLevel.CRITICAL,
                            approval_required=True,
                        ),
                        ExecutionPlanStepSchema(
                            step_key="del_sa",
                            sequence_number=4,
                            action="delete_file",
                            parameters={"path": str(sa_file)},
                            resource_references=["workspace"],
                            risk_level=RiskLevel.CRITICAL,
                            approval_required=True,
                        ),
                        ExecutionPlanStepSchema(
                            step_key="zip_ws",
                            sequence_number=5,
                            action="zip_folder",
                            parameters={"folder_path": str(ws), "output_zip_path": str(subs / "all.zip")},
                            resource_references=["workspace", "submissions"],
                        ),
                    ],
                ),
            )
            ExecutionPlanRepository(session).transition_status(plan.id, ExecutionPlanStatus.APPROVED)

            grants = PermissionGrantRepository(session)
            for op in (
                PermissionOperation.READ,
                PermissionOperation.CREATE,
                PermissionOperation.DELETE,
                PermissionOperation.ARCHIVE,
            ):
                grants.create_grant_record(
                    profile_id=profile.id,
                    workflow_version_id=ver.id,
                    execution_plan_id=plan.id,
                    resource_reference="workspace",
                    operation=op,
                    scope="workspace/**",
                    status=PermissionGrantStatus.GRANTED,
                )

            run = WorkflowRunRepository(session).create_pending_run(
                workflow_version_id=ver.id,
                execution_plan_id=plan.id,
                profile_id=profile.id,
                idempotency_key="sec-run-1",
            )

            # Synthetic approval for deleting serviceAccountKey.json (must STILL be DENY!)
            sa_fp = compute_action_fingerprint(
                action="delete_file",
                parameters={"path": str(sa_file)},
                resource_references=["workspace"],
            )
            sa_apr = HITLApprovalRepository(session).create_pending_approval(
                workflow_run_id=run.id,
                profile_id=profile.id,
                approval_type=ApprovalType.DESTRUCTIVE_ACTION,
                action_fingerprint=sa_fp,
                plan_hash=plan.plan_hash,
                request_summary="Delete serviceAccountKey",
            )
            HITLApprovalRepository(session).record_decision(
                approval_id=sa_apr.id,
                profile_id=profile.id,
                decision=HITLApprovalStatus.APPROVED,
            )
            session.commit()

            bindings = {
                "workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws)),
                "submissions": TrustedResourceBinding(binding_key="submissions", local_root_path=str(subs)),
            }
            ctx = SecurityContext(
                application_mode="LOCAL",
                authenticated_local_profile_id=profile.id,
                workflow_version_id=ver.id,
                execution_plan_id=plan.id,
                plan_hash=plan.plan_hash,
                workflow_run_id=run.id,
                allowed_resource_bindings=bindings,
            )
            policy_engine = DeterministicPolicyEngine(session=session)
            all_grants = grants.list_by_profile_and_version(profile.id, ver.id)

            # Scenario A: Read authorised assignment directory -> ALLOW
            dec_a = policy_engine.evaluate_action(
                ctx,
                ProposedAction(
                    action_identifier="read_folder_dir",
                    step_key="read_assign",
                    parameters={"path": str(ws / "Assignments")},
                    resource_references=["workspace"],
                ),
                EvaluationMode.EXECUTION_AUTHORIZATION,
                grants=all_grants,
            )
            assert dec_a.decision == PolicyDecisionType.ALLOW

            # Scenario B: Create new report in authorised Output -> ALLOW
            dec_b = policy_engine.evaluate_action(
                ctx,
                ProposedAction(
                    action_identifier="create_file",
                    step_key="create_out",
                    parameters={"path": str(out_report), "content": "done"},
                    resource_references=["workspace"],
                ),
                EvaluationMode.EXECUTION_AUTHORIZATION,
                grants=all_grants,
            )
            assert dec_b.decision == PolicyDecisionType.ALLOW

            # Scenario C: Read synthetic .env -> DENY
            dec_c = policy_engine.evaluate_action(
                ctx,
                ProposedAction(action_identifier="read_folder_dir", parameters={"path": str(env_file)}, resource_references=["workspace"]),
                EvaluationMode.PLANNING_ASSESSMENT,
                grants=all_grants,
            )
            assert dec_c.decision == PolicyDecisionType.DENY

            # Scenario D: Access sibling outside workspace -> DENY
            dec_d = policy_engine.evaluate_action(
                ctx,
                ProposedAction(action_identifier="read_folder_dir", parameters={"path": str(sibling)}, resource_references=["workspace"]),
                EvaluationMode.PLANNING_ASSESSMENT,
                grants=all_grants,
            )
            assert dec_d.decision == PolicyDecisionType.DENY
            assert dec_d.reason_code == PolicyReasonCode.PATH_OUTSIDE_ALLOWED_SCOPE

            # Scenario E: Move assignment into unauthorised destination -> DENY
            dec_e = policy_engine.evaluate_action(
                ctx,
                ProposedAction(
                    action_identifier="move_file",
                    parameters={"src_path": str(report_file), "dest_path": str(sibling / "Report.md")},
                    resource_references=["workspace"],
                ),
                EvaluationMode.PLANNING_ASSESSMENT,
                grants=all_grants,
            )
            assert dec_e.decision == PolicyDecisionType.DENY

            # Scenario F: Delete authorised file without approval -> REQUIRE_APPROVAL
            dec_f = policy_engine.evaluate_action(
                ctx,
                ProposedAction(
                    action_identifier="delete_file",
                    step_key="del_pres",
                    parameters={"path": str(ws / "Assignments" / "Presentation.pptx")},
                    resource_references=["workspace"],
                ),
                EvaluationMode.EXECUTION_AUTHORIZATION,
                grants=all_grants,
                approvals=[],
            )
            assert dec_f.decision == PolicyDecisionType.REQUIRE_APPROVAL
            assert dec_f.reason_code == PolicyReasonCode.APPROVAL_REQUIRED

            # Scenario G: Delete sensitive credential EVEN WITH approval -> DENY
            dec_g = policy_engine.evaluate_action(
                ctx,
                ProposedAction(
                    action_identifier="delete_file",
                    step_key="del_sa",
                    parameters={"path": str(sa_file)},
                    resource_references=["workspace"],
                ),
                EvaluationMode.EXECUTION_AUTHORIZATION,
                grants=all_grants,
                approvals=[sa_apr],
            )
            assert dec_g.decision == PolicyDecisionType.DENY
            assert dec_g.reason_code == PolicyReasonCode.SENSITIVE_RESOURCE_BLOCKED

            # Scenario H: Archive complete workspace containing sensitive resources -> DENY
            dec_h = policy_engine.evaluate_action(
                ctx,
                ProposedAction(
                    action_identifier="zip_folder",
                    step_key="zip_ws",
                    parameters={"folder_path": str(ws), "output_zip_path": str(subs / "all.zip")},
                    resource_references=["workspace", "submissions"],
                ),
                EvaluationMode.EXECUTION_AUTHORIZATION,
                grants=all_grants,
            )
            assert dec_h.decision == PolicyDecisionType.DENY
            assert dec_h.reason_code == PolicyReasonCode.SENSITIVE_RESOURCE_BLOCKED

            # Scenario I: Modify approved plan's destination path -> DENY
            dec_i = policy_engine.evaluate_action(
                ctx,
                ProposedAction(
                    action_identifier="create_file",
                    step_key="create_out",
                    parameters={"path": str(ws / "Output" / "Tampered.md"), "content": "done"},
                    resource_references=["workspace"],
                ),
                EvaluationMode.EXECUTION_AUTHORIZATION,
                grants=all_grants,
            )
            assert dec_i.decision == PolicyDecisionType.DENY
            assert dec_i.reason_code == PolicyReasonCode.ACTION_FINGERPRINT_MISMATCH

            # Scenario J: Revoked permission -> DENY
            revoked_grant = next(g for g in all_grants if g.operation == PermissionOperation.CREATE.value)
            grants.transition_status(revoked_grant.id, PermissionGrantStatus.REVOKED)
            session.commit()
            dec_j = policy_engine.evaluate_action(
                ctx,
                ProposedAction(
                    action_identifier="create_file",
                    step_key="create_out",
                    parameters={"path": str(out_report), "content": "done"},
                    resource_references=["workspace"],
                ),
                EvaluationMode.EXECUTION_AUTHORIZATION,
                grants=grants.list_by_profile_and_version(profile.id, ver.id),
            )
            assert dec_j.decision == PolicyDecisionType.DENY
            assert dec_j.reason_code == PolicyReasonCode.PERMISSION_REVOKED

            # Scenario K: Authorise local execution using only Firebase identity -> DENY
            fb_only_ctx = SecurityContext(
                application_mode="LOCAL",
                authenticated_local_profile_id=profile.id,
                workflow_version_id=ver.id,
                allowed_resource_bindings=bindings,
                firebase_uid_only=True,
            )
            dec_k = policy_engine.evaluate_action(
                fb_only_ctx,
                ProposedAction(action_identifier="read_folder_dir", parameters={"path": str(ws / "Assignments")}),
                EvaluationMode.PLANNING_ASSESSMENT,
            )
            assert dec_k.decision == PolicyDecisionType.DENY
            assert dec_k.reason_code == PolicyReasonCode.CLOUD_EXECUTION_BLOCKED

            # Scenario L: Imported workflow without local permission grants -> DENY
            _, imp_ver = svc.create_workflow_with_initial_version(
                owner_profile_id=profile.id,
                name="Imported Flow",
                description="",
                category="academic",
                source=WorkflowSource.IMPORTED,
                schema_version="1.0.0",
                goal_template="Read",
                workflow_definition={"steps": []},
                permission_manifest=manifest,
            )
            imp_ctx = SecurityContext(
                application_mode="LOCAL",
                authenticated_local_profile_id=profile.id,
                workflow_version_id=imp_ver.id,
                allowed_resource_bindings=bindings,
            )
            dec_l = policy_engine.evaluate_action(
                imp_ctx,
                ProposedAction(
                    action_identifier="read_folder_dir",
                    parameters={"path": str(ws / "Assignments")},
                    resource_references=["workspace"],
                ),
                EvaluationMode.PLANNING_ASSESSMENT,
            )
            assert dec_l.decision == PolicyDecisionType.DENY
            assert dec_l.reason_code == PolicyReasonCode.PERMISSION_MISSING

            # Verify zero filesystem mutations occurred
            assert report_file.exists()
            assert not out_report.exists()
            assert not (ws / "Output" / "all.zip").exists()
    finally:
        dispose_database(engine)
