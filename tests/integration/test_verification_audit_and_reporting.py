"""Phase 12 integration tests for Post-Execution Verification, Audit Logs, Artifacts, and Bilingual Reporting."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import ArtifactType, BindingResourceType, VerificationStatus
from backend.main import create_app
from backend.repositories import EnvironmentBindingRepository, UserProfileRepository
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.workflow.planner_service import DynamicPlannerService
from backend.workflow.response_schema import DynamicPlanProposal, PlannedTaskSpec
from backend.workflow.scanner_service import DeterministicScannerService


def _setup_env(tmp_path: Path):
    ws = tmp_path / "ProjectWorkspace"
    (ws / "src").mkdir(parents=True)
    (ws / "src" / "main.py").write_text("print('RingCraft Submission')\n", encoding="utf-8")
    (ws / "README.txt").write_text("Project README\n", encoding="utf-8")
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    undo_dir = tmp_path / "undo"
    undo_dir.mkdir()

    db_url = f"sqlite:///{(data_dir / 'p12.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        APP_MODE="LOCAL",
        DATA_DIR=data_dir,
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sb",
        UNDO_ROOT=undo_dir,
        LOCAL_API_TOKEN="p12-token",
    )
    engine, session_factory = init_database(settings)
    with session_factory() as session:
        alice = UserProfileRepository(session).create(display_name="Alice")
        bob = UserProfileRepository(session).create(display_name="Bob")
        EnvironmentBindingRepository(session).create(
            profile_id=alice.id,
            binding_key="workspace",
            resource_type=BindingResourceType.DIRECTORY,
            local_reference=str(ws),
            display_label="Project Workspace",
        )
        session.commit()
        alice_id, bob_id = alice.id, bob.id
    dispose_database(engine)
    return settings, ws, alice_id, bob_id


def _headers(token: str = "p12-token") -> dict[str, str]:
    return {"X-RingCraft-Token": token}


def _plan_submission_workflow(settings: Settings, ws: Path, profile_id: str, *, include_move: bool = False):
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
                request_id="req-p12-plan",
            )
            scanner = DeterministicScannerService()
            scan_res, _ = scanner.scan_environment(
                context=ctx,
                requested_paths=[str(ws / "README.txt")],
                step_keys_by_binding={"workspace": "scan_ws"},
            )

            steps = [
                PlannedTaskSpec(
                    step_key="s1_read",
                    sequence_number=1,
                    action="read_text_file",
                    parameters={"path": "{workspace}/README.txt"},
                    resource_references=["workspace"],
                    dependency_keys=[],
                ),
                PlannedTaskSpec(
                    step_key="s2_readme",
                    sequence_number=2,
                    action="create_file",
                    parameters={
                        "path": "{workspace}/SUBMISSION_NOTES.md",
                        "content": "# Submission\nVerified project submission.",
                    },
                    resource_references=["workspace"],
                    dependency_keys=["s1_read"],
                    expected_postconditions=["SUBMISSION_NOTES.md exists"],
                ),
                PlannedTaskSpec(
                    step_key="s3_zip",
                    sequence_number=3,
                    action="zip_folder",
                    parameters={
                        "folder_path": "{workspace}/src",
                        "output_zip_path": "{workspace}/submission.zip",
                    },
                    resource_references=["workspace"],
                    dependency_keys=["s2_readme"],
                    expected_postconditions=["submission.zip exists and is valid"],
                ),
            ]
            if include_move:
                steps.append(
                    PlannedTaskSpec(
                        step_key="s4_move",
                        sequence_number=4,
                        action="move_file",
                        parameters={
                            "src_path": "{workspace}/README.txt",
                            "dest_path": "{workspace}/src/README.txt",
                        },
                        resource_references=["workspace"],
                        dependency_keys=["s3_zip"],
                    )
                )

            planner = DynamicPlannerService(session=session)
            persisted = planner.generate_and_persist_plan(
                user_goal="Prepare verified project submission ZIP with notes",
                scanner_result=scan_res,
                context=ctx,
                llm_planner=lambda _p: DynamicPlanProposal(
                    workflow_name="Project Submission Flow",
                    goal_summary="Create submission notes, zip src, and verify archive",
                    steps=steps,
                ),
            )
            assert persisted.status == "planned", persisted.errors
            session.commit()
            return persisted.execution_plan_id, persisted.plan_hash
    finally:
        dispose_database(engine)


def _consent_and_approve(client: TestClient, profile_id: str, plan_id: str, plan_hash: str) -> None:
    dry = client.post(
        "/api/v1/plans/dry-run",
        headers=_headers(),
        json={"profile_id": profile_id, "execution_plan_id": plan_id},
    )
    assert dry.status_code == 200
    decisions = [
        {
            "resource_reference": req["resource_reference"],
            "operation": req["operation"],
            "scope": req["scope"],
            "decision": "GRANTED",
        }
        for req in dry.json()["required_permissions"]
    ]
    c = client.post(
        "/api/v1/plans/consent",
        headers=_headers(),
        json={
            "profile_id": profile_id,
            "execution_plan_id": plan_id,
            "expected_plan_hash": plan_hash,
            "decisions": decisions,
        },
    )
    assert c.status_code == 200
    a = client.post(
        "/api/v1/plans/approve",
        headers=_headers(),
        json={"profile_id": profile_id, "execution_plan_id": plan_id, "expected_plan_hash": plan_hash},
    )
    assert a.status_code == 200


def test_complete_submission_workflow_verified_zip_bilingual_report_and_audit(tmp_path: Path) -> None:
    settings, ws, alice_id, bob_id = _setup_env(tmp_path)
    plan_id, plan_hash = _plan_submission_workflow(settings, ws, alice_id)
    app = create_app(settings_override=settings)

    with TestClient(app) as client:
        _consent_and_approve(client, alice_id, plan_id, plan_hash)
        run_resp = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": alice_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "p12-sub-1",
            },
        )
        assert run_resp.status_code == 201
        run_id = run_resp.json()["run_id"]
        assert run_resp.json()["status"] == "COMPLETED"

        # Auth & cross-profile protection
        assert client.get(f"/api/v1/runs/{run_id}/report", params={"profile_id": alice_id}).status_code == 401
        assert client.get(f"/api/v1/runs/{run_id}/report", headers=_headers(), params={"profile_id": bob_id}).status_code == 404

        # Artifacts endpoint
        arts_resp = client.get(f"/api/v1/runs/{run_id}/artifacts", headers=_headers(), params={"profile_id": alice_id})
        assert arts_resp.status_code == 200
        arts = arts_resp.json()
        assert len(arts) == 2
        by_name = {a["display_name"]: a for a in arts}
        assert by_name["submission.zip"]["artifact_type"] == ArtifactType.SUBMISSION_ZIP.value
        assert by_name["submission.zip"]["verification_status"] == VerificationStatus.VERIFIED.value
        assert len(by_name["submission.zip"]["checksum"]) == 64
        assert by_name["submission.zip"]["resource_reference"].startswith("{workspace}/")
        assert str(ws) not in by_name["submission.zip"]["resource_reference"]
        assert by_name["SUBMISSION_NOTES.md"]["artifact_type"] == ArtifactType.REPORT_MARKDOWN.value

        # Audit logs endpoint
        logs_resp = client.get(f"/api/v1/runs/{run_id}/logs", headers=_headers(), params={"profile_id": alice_id})
        assert logs_resp.status_code == 200
        event_types = [l["event_type"] for l in logs_resp.json()]
        assert "RUN_STARTED" in event_types
        assert "STEP_COMPLETED" in event_types
        assert "VERIFICATION_COMPLETED" in event_types
        for l in logs_resp.json():
            assert str(ws) not in l["message"]

        # Bilingual report endpoint
        rep_resp = client.get(f"/api/v1/runs/{run_id}/report", headers=_headers(), params={"profile_id": alice_id})
        assert rep_resp.status_code == 200
        rep = rep_resp.json()
        assert rep["outcome"] == "SUCCEEDED"
        assert len(rep["completed_tasks"]) == 3
        assert rep["failed_tasks"] == []
        assert rep["blocked_tasks"] == []
        assert rep["rollback_available"] is True
        assert "SUCCEEDED" in rep["summary_en"]
        assert "सफल" in rep["summary_hi"]
        assert "submission.zip" in rep["summary_en"]
        assert "submission.zip" in rep["summary_hi"]

        # Missing output detection: delete submission.zip and re-verify
        (ws / "submission.zip").unlink()
        ver_missing = client.post(
            f"/api/v1/runs/{run_id}/verify",
            headers=_headers(),
            params={"profile_id": alice_id},
        )
        assert ver_missing.status_code == 200
        vm = ver_missing.json()
        assert vm["overall_verified"] is False
        assert vm["outcome"] == "PARTIALLY_SUCCEEDED"
        assert "{workspace}/submission.zip" in vm["missing_outputs"]

        # Invalid archive detection: write corrupted bytes to submission.zip and re-verify
        (ws / "submission.zip").write_bytes(b"not-a-valid-zip-archive")
        ver_bad_zip = client.post(
            f"/api/v1/runs/{run_id}/verify",
            headers=_headers(),
            params={"profile_id": alice_id},
        )
        assert ver_bad_zip.status_code == 200
        vb = ver_bad_zip.json()
        assert vb["overall_verified"] is False
        assert "{workspace}/submission.zip" in vb["invalid_archives"]

        # Rollback refuses to delete externally modified submission.zip (conflict)
        rb_conflict = client.post(f"/api/v1/runs/{run_id}/rollback", headers=_headers(), json={"profile_id": alice_id})
        assert rb_conflict.status_code == 200
        assert rb_conflict.json()["status"] == "rollback_failed"

        # Clean run -> rollback -> ROLLED_BACK bilingual report
        (ws / "submission.zip").unlink(missing_ok=True)
        (ws / "SUBMISSION_NOTES.md").unlink(missing_ok=True)
        clean_run = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": alice_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "p12-rb-clean",
            },
        )
        assert clean_run.status_code == 201
        clean_run_id = clean_run.json()["run_id"]
        rb = client.post(f"/api/v1/runs/{clean_run_id}/rollback", headers=_headers(), json={"profile_id": alice_id})
        assert rb.status_code == 200
        assert rb.json()["status"] == "rolled_back"
        rep_rb = client.get(f"/api/v1/runs/{clean_run_id}/report", headers=_headers(), params={"profile_id": alice_id}).json()
        assert rep_rb["outcome"] == "ROLLED_BACK"
        assert rep_rb["rollback_available"] is False
        assert "रोलबैक" in rep_rb["summary_hi"]


def test_blocked_and_cancelled_workflow_reports(tmp_path: Path) -> None:
    settings, ws, alice_id, _ = _setup_env(tmp_path)
    plan_id, plan_hash = _plan_submission_workflow(settings, ws, alice_id, include_move=True)
    app = create_app(settings_override=settings)

    with TestClient(app) as client:
        _consent_and_approve(client, alice_id, plan_id, plan_hash)

        # Run 1: reject HITL on s4_move -> BLOCKED
        r1 = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": alice_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "p12-blk-1",
            },
        ).json()
        apr_id = r1["pending_approvals"][0]["id"]
        client.post(
            f"/api/v1/runs/{r1['run_id']}/approvals/{apr_id}",
            headers=_headers(),
            json={"profile_id": alice_id, "decision": "REJECTED", "decision_reason": "Keep README at root"},
        )
        rep_blk = client.get(
            f"/api/v1/runs/{r1['run_id']}/report",
            headers=_headers(),
            params={"profile_id": alice_id},
        ).json()
        assert rep_blk["outcome"] == "BLOCKED"
        assert "BLOCKED" in rep_blk["summary_en"]
        assert "अवरुद्ध" in rep_blk["summary_hi"]
        assert any(a["status"] == "REJECTED" for a in rep_blk["approvals"])

        # Clean generated outputs for run 2
        (ws / "SUBMISSION_NOTES.md").unlink(missing_ok=True)
        (ws / "submission.zip").unlink(missing_ok=True)

        # Run 2: cancel while awaiting approval -> CANCELLED
        r2 = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": alice_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "p12-can-1",
            },
        ).json()
        client.post(
            f"/api/v1/runs/{r2['run_id']}/cancel",
            headers=_headers(),
            json={"profile_id": alice_id, "reason": "User cancelled"},
        )
        rep_can = client.get(
            f"/api/v1/runs/{r2['run_id']}/report",
            headers=_headers(),
            params={"profile_id": alice_id},
        ).json()
        assert rep_can["outcome"] == "CANCELLED"
        assert "CANCELLED" in rep_can["summary_en"]
        assert "रद्द" in rep_can["summary_hi"]
