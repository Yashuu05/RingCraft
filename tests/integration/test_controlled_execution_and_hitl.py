"""Phase 11 integration tests for Controlled Workflow Execution, Persistent HITL, Recovery, and Rollback."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import (
    BindingResourceType,
    HITLApprovalStatus,
    PermissionGrantStatus,
    StepExecutionStatus,
    TransactionJournalStatus,
    WorkflowRunStatus,
)
from backend.domain.hashing import compute_action_fingerprint
from backend.main import create_app
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    PermissionGrantRepository,
    StepExecutionRepository,
    TransactionJournalRepository,
    UserProfileRepository,
    WorkflowRunRepository,
)
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.execution_service import ControlledExecutionService
from backend.workflow.planner_service import DynamicPlannerService
from backend.workflow.response_schema import DynamicPlanProposal, PlannedTaskSpec
from backend.workflow.scanner_service import DeterministicScannerService


def _setup_env(tmp_path: Path):
    ws = tmp_path / "Workspace"
    ws.mkdir()
    (ws / "notes.txt").write_text("RingCraft Phase 11 notes", encoding="utf-8")
    (ws / "archive").mkdir()
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    undo_dir = tmp_path / "undo"
    undo_dir.mkdir()

    db_url = f"sqlite:///{(data_dir / 'p11.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        APP_MODE="LOCAL",
        DATA_DIR=data_dir,
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sb",
        UNDO_ROOT=undo_dir,
        LOCAL_API_TOKEN="p11-token",
    )
    engine, session_factory = init_database(settings)
    with session_factory() as session:
        profile = UserProfileRepository(session).create(display_name="Alice")
        binding = EnvironmentBindingRepository(session).create(
            profile_id=profile.id,
            binding_key="workspace",
            resource_type=BindingResourceType.DIRECTORY,
            local_reference=str(ws),
            display_label="Workspace",
        )
        session.commit()
        profile_id = profile.id
        binding_id = binding.id
    dispose_database(engine)
    return settings, ws, profile_id, binding_id


def _headers(token: str = "p11-token") -> dict[str, str]:
    return {"X-RingCraft-Token": token}


def _scan_and_plan(settings: Settings, ws: Path, profile_id: str, binding_id: str):
    engine, session_factory = init_database(settings)
    try:
        with session_factory() as session:
            ctx = SecurityContext(
                application_mode="LOCAL",
                authenticated_local_profile_id=profile_id,
                workflow_version_id="pending",
                allowed_resource_bindings={
                    "workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws)),
                },
                approved_scope_references=["workspace"],
                request_id="req-p11-plan",
            )
            scanner = DeterministicScannerService()
            scan_res, _ = scanner.scan_environment(
                context=ctx,
                requested_paths=[str(ws / "notes.txt")],
                step_keys_by_binding={"workspace": "scan_ws"},
            )

            def _mock_llm(prompt: str) -> DynamicPlanProposal:
                return DynamicPlanProposal(
                    workflow_name="Organise Notes Flow",
                    goal_summary="Read notes, create summary, and move summary to archive",
                    steps=[
                        PlannedTaskSpec(
                            step_key="s1_read",
                            sequence_number=1,
                            action="read_text_file",
                            parameters={"path": "{workspace}/notes.txt"},
                            resource_references=["workspace"],
                            dependency_keys=[],
                        ),
                        PlannedTaskSpec(
                            step_key="s2_create",
                            sequence_number=2,
                            action="create_file",
                            parameters={
                                "path": "{workspace}/summary.md",
                                "content": "Generated summary",
                            },
                            resource_references=["workspace"],
                            dependency_keys=["s1_read"],
                        ),
                        PlannedTaskSpec(
                            step_key="s3_move",
                            sequence_number=3,
                            action="move_file",
                            parameters={
                                "src_path": "{workspace}/notes.txt",
                                "dest_path": "{workspace}/archive/notes.txt",
                            },
                            resource_references=["workspace"],
                            dependency_keys=["s2_create"],
                        ),
                    ],
                )

            planner = DynamicPlannerService(session=session)
            persisted = planner.generate_and_persist_plan(
                user_goal="Read notes.txt, create summary.md, and move it into archive",
                scanner_result=scan_res,
                context=ctx,
                llm_planner=_mock_llm,
            )
            assert persisted.status == "planned", persisted.errors
            assert persisted.execution_plan_id is not None
            assert persisted.plan_hash is not None
            assert persisted.workflow_version_id is not None
            session.commit()
            return persisted.execution_plan_id, persisted.plan_hash, persisted.workflow_version_id
    finally:
        dispose_database(engine)


def _consent_and_approve(client: TestClient, profile_id: str, plan_id: str, plan_hash: str) -> None:
    dry = client.post(
        "/api/v1/plans/dry-run",
        headers=_headers(),
        json={"profile_id": profile_id, "execution_plan_id": plan_id},
    )
    assert dry.status_code == 200
    dry_body = dry.json()
    assert dry_body["can_approve"] is False
    assert all(s["policy_status"] == "MISSING_CONSENT" for s in dry_body["steps"])

    consent = client.post(
        "/api/v1/plans/consent",
        headers=_headers(),
        json={
            "profile_id": profile_id,
            "execution_plan_id": plan_id,
            "expected_plan_hash": plan_hash,
            "decisions": [
                {"resource_reference": "workspace", "operation": "READ", "scope": "workspace/**", "decision": "GRANTED"},
                {"resource_reference": "workspace", "operation": "CREATE", "scope": "workspace/**", "decision": "GRANTED"},
                {"resource_reference": "workspace", "operation": "MOVE", "scope": "workspace/**", "decision": "GRANTED"},
            ],
        },
    )
    assert consent.status_code == 200

    approve = client.post(
        "/api/v1/plans/approve",
        headers=_headers(),
        json={
            "profile_id": profile_id,
            "execution_plan_id": plan_id,
            "expected_plan_hash": plan_hash,
        },
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "APPROVED"


def test_end_to_end_goal_scan_plan_consent_execute_hitl_verify_rollback(tmp_path: Path) -> None:
    settings, ws, profile_id, binding_id = _setup_env(tmp_path)
    plan_id, plan_hash, _ = _scan_and_plan(settings, ws, profile_id, binding_id)
    app = create_app(settings_override=settings)

    with TestClient(app) as client:
        _consent_and_approve(client, profile_id, plan_id, plan_hash)

        # Start run -> executes s1_read & s2_create, pauses at s3_move (HITL required)
        start_resp = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": profile_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "e2e-run-001",
            },
        )
        assert start_resp.status_code == 201
        run_data = start_resp.json()
        run_id = run_data["run_id"]
        assert run_data["status"] == WorkflowRunStatus.AWAITING_APPROVAL.value
        assert (ws / "summary.md").exists()
        assert not (ws / "archive" / "notes.txt").exists()

        # Idempotent replay returns same run without duplicating steps
        replay_resp = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": profile_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "e2e-run-001",
            },
        )
        assert replay_resp.status_code == 201
        assert replay_resp.json()["run_id"] == run_id

        # Pending approvals endpoint
        approvals_resp = client.get(
            f"/api/v1/runs/{run_id}/approvals",
            headers=_headers(),
            params={"profile_id": profile_id},
        )
        assert approvals_resp.status_code == 200
        approvals = approvals_resp.json()
        assert len(approvals) == 1
        approval_id = approvals[0]["id"]
        assert approvals[0]["status"] == HITLApprovalStatus.PENDING.value

        # Approve HITL & resume -> completes s3_move
        decide_resp = client.post(
            f"/api/v1/runs/{run_id}/approvals/{approval_id}",
            headers=_headers(),
            json={
                "profile_id": profile_id,
                "decision": "APPROVED",
                "decision_reason": "Proceed with move",
            },
        )
        assert decide_resp.status_code == 200
        finished = decide_resp.json()
        assert finished["status"] == WorkflowRunStatus.COMPLETED.value
        assert [s["status"] for s in finished["steps"]] == [
            StepExecutionStatus.SUCCEEDED.value,
            StepExecutionStatus.SUCCEEDED.value,
            StepExecutionStatus.SUCCEEDED.value,
        ]
        assert not (ws / "notes.txt").exists()
        assert (ws / "archive" / "notes.txt").read_text(encoding="utf-8") == "RingCraft Phase 11 notes"

        # Rollback execution -> undoes s3_move and s2_create
        rb_resp = client.post(
            f"/api/v1/runs/{run_id}/rollback",
            headers=_headers(),
            json={"profile_id": profile_id},
        )
        assert rb_resp.status_code == 200
        rb_data = rb_resp.json()
        assert rb_data["status"] == "rolled_back"
        assert not (ws / "archive" / "notes.txt").exists()
        assert (ws / "notes.txt").read_text(encoding="utf-8") == "RingCraft Phase 11 notes"
        assert not (ws / "summary.md").exists()


def test_hitl_rejection_and_cancel_and_stale_plan_and_revoked_permission(tmp_path: Path) -> None:
    settings, ws, profile_id, binding_id = _setup_env(tmp_path)
    plan_id, plan_hash, ver_id = _scan_and_plan(settings, ws, profile_id, binding_id)
    app = create_app(settings_override=settings)

    with TestClient(app) as client:
        # Unapproved plan cannot start
        unapproved = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": profile_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "unapproved-1",
            },
        )
        assert unapproved.status_code == 409

        _consent_and_approve(client, profile_id, plan_id, plan_hash)

        # Stale hash cannot start
        stale = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": profile_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": "0" * 64,
                "idempotency_key": "stale-1",
            },
        )
        assert stale.status_code == 409

        # Start and reject HITL
        r1 = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": profile_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "reject-run-1",
            },
        ).json()
        approval_id = r1["pending_approvals"][0]["id"]
        rej = client.post(
            f"/api/v1/runs/{r1['run_id']}/approvals/{approval_id}",
            headers=_headers(),
            json={"profile_id": profile_id, "decision": "REJECTED", "decision_reason": "No move"},
        )
        assert rej.status_code == 200
        assert rej.json()["status"] == WorkflowRunStatus.FAILED.value
        assert not (ws / "archive" / "notes.txt").exists()

        # Remove created summary.md so next run can recreate it cleanly
        (ws / "summary.md").unlink(missing_ok=True)

        # Start and cancel while WAITING_APPROVAL
        r2 = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": profile_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "cancel-run-1",
            },
        ).json()
        cancel_resp = client.post(
            f"/api/v1/runs/{r2['run_id']}/cancel",
            headers=_headers(),
            json={"profile_id": profile_id, "reason": "Stop now"},
        )
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == WorkflowRunStatus.CANCELLED.value

        # Revoke permission grant and verify run start fails with 409
        (ws / "summary.md").unlink(missing_ok=True)
        engine, session_factory = init_database(settings)
        with session_factory() as session:
            grants = PermissionGrantRepository(session).list_by_profile_and_version(profile_id, ver_id)
            for g in grants:
                g.status = PermissionGrantStatus.REVOKED
            session.commit()
        dispose_database(engine)

        revoked = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": profile_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "revoked-run-1",
            },
        )
        assert revoked.status_code == 409


def test_recover_interrupted_run_reconciles_applied_journal_without_duplicate_mutation(tmp_path: Path) -> None:
    settings, ws, profile_id, binding_id = _setup_env(tmp_path)
    plan_id, plan_hash, _ = _scan_and_plan(settings, ws, profile_id, binding_id)
    app = create_app(settings_override=settings)

    with TestClient(app) as client:
        _consent_and_approve(client, profile_id, plan_id, plan_hash)

    # Simulate an interrupted run where s1_read & s2_create were APPLIED in journal but s2_create is still RUNNING
    engine, session_factory = init_database(settings)
    try:
        with session_factory() as session:
            plan = ExecutionPlanRepository(session).get_plan(plan_id)
            assert plan is not None
            plan_steps = sorted(plan.steps, key=lambda s: s.sequence_number)
            run = WorkflowRunRepository(session).create_pending_run(
                workflow_version_id=plan.workflow_version_id,
                execution_plan_id=plan.id,
                profile_id=profile_id,
                thread_id="thread-interrupted",
                idempotency_key="recover-1",
            )
            run.status = WorkflowRunStatus.RUNNING
            StepExecutionRepository(session).create_attempt(
                workflow_run_id=run.id,
                execution_plan_step_id=plan_steps[0].id,
                attempt_number=1,
                idempotency_key=f"{run.id}:s1_read:1",
                status=StepExecutionStatus.SUCCEEDED,
            )
            s2 = StepExecutionRepository(session).create_attempt(
                workflow_run_id=run.id,
                execution_plan_step_id=plan_steps[1].id,
                attempt_number=1,
                idempotency_key=f"{run.id}:s2_create:1",
                status=StepExecutionStatus.RUNNING,
            )
            (ws / "summary.md").write_text("Generated summary", encoding="utf-8")
            s2_fp = compute_action_fingerprint(
                action=plan_steps[1].action,
                parameters=plan_steps[1].parameters,
                resource_references=plan_steps[1].resource_references,
            )
            TransactionJournalRepository(session).create_entry(
                workflow_run_id=run.id,
                step_execution_id=s2.id,
                operation_type="create_file",
                operation_fingerprint=s2_fp,
                destination_reference=str(ws / "summary.md"),
                status=TransactionJournalStatus.APPLIED,
            )
            session.commit()

            svc = ControlledExecutionService(session, undo_root=settings.UNDO_ROOT)
            recovered = svc.recover_interrupted_run(run_id=run.id, profile_id=profile_id)
            session.commit()
            assert recovered.status == WorkflowRunStatus.AWAITING_APPROVAL
            s2_step = [s for s in recovered.steps if s.step_key == "s2_create"][0]
            assert s2_step.status == StepExecutionStatus.SUCCEEDED
            assert len(recovered.pending_approvals) == 1
    finally:
        dispose_database(engine)


def test_cloud_mode_omits_runs_endpoints(tmp_path: Path) -> None:
    settings = Settings(
        APP_MODE="CLOUD",
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'cloud.db').as_posix()}",
        SANDBOX_ROOT=tmp_path / "sb",
        FIREBASE_ENABLED=True,
        FIREBASE_PROJECT_ID="demo-ringcraft",
        FIREBASE_AUTH_ENABLED=True,
        FIREBASE_FIRESTORE_ENABLED=True,
        LOCAL_API_TOKEN="cloud-token",
    )
    app = create_app(settings_override=settings)
    client = TestClient(app)
    resp = client.post(
        "/api/v1/runs",
        headers=_headers("cloud-token"),
        json={
            "profile_id": "p",
            "execution_plan_id": "e",
            "expected_plan_hash": "a" * 64,
            "idempotency_key": "k",
        },
    )
    assert resp.status_code == 404
