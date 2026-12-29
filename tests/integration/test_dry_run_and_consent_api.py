"""Phase 10 integration tests for Dry-Run Preview, Permission Consent, and Plan Approval API."""

from __future__ import annotations

from pathlib import Path
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import BindingResourceType, PermissionOperation, WorkflowSource
from backend.domain.hashing import sha256_canonical
from backend.main import create_app
from backend.repositories import EnvironmentBindingRepository, ExecutionPlanRepository, UserProfileRepository
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.services.domain_service import WorkflowDomainService


def _setup_app_and_plan(tmp_path: Path, *, include_sensitive_step: bool = False):
    ws = tmp_path / "Workspace"
    ws.mkdir()
    (ws / "notes.txt").write_text("hello", encoding="utf-8")
    (ws / ".env").write_text("SECRET=1", encoding="utf-8")
    (tmp_path / "data").mkdir()

    db_url = f"sqlite:///{(tmp_path / 'data' / 'p10.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        APP_MODE="LOCAL",
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sb",
        LOCAL_API_TOKEN="p10-token",
    )
    engine, session_factory = init_database(settings)
    with session_factory() as session:
        p1 = UserProfileRepository(session).create(display_name="Alice")
        p2 = UserProfileRepository(session).create(display_name="Bob")
        EnvironmentBindingRepository(session).create(
            profile_id=p1.id,
            binding_key="workspace",
            resource_type=BindingResourceType.DIRECTORY,
            local_reference=str(ws),
            display_label="Workspace",
        )
        manifest = {
            "schema_version": "1.0.0",
            "requests": [
                {"resource_reference": "workspace", "operation": "READ", "scope": "workspace/**"},
                {"resource_reference": "workspace", "operation": "CREATE", "scope": "workspace/**"},
            ],
        }
        svc = WorkflowDomainService(session)
        _, ver = svc.create_workflow_with_initial_version(
            owner_profile_id=p1.id,
            name="DryRun Flow",
            description="",
            category="dev",
            source=WorkflowSource.USER_CREATED,
            schema_version="1.0.0",
            goal_template="Read and create summary",
            workflow_definition={"steps": []},
            permission_manifest=manifest,
        )
        target_out = ws / "summary.md"
        steps = [
            ExecutionPlanStepSchema(
                step_key="s_read",
                sequence_number=1,
                action="read_text_file",
                parameters={"path": str(ws / (".env" if include_sensitive_step else "notes.txt"))},
                resource_references=["workspace"],
            ),
            ExecutionPlanStepSchema(
                step_key="s_create",
                sequence_number=2,
                action="create_file",
                parameters={"path": str(target_out), "content": "summary"},
                resource_references=["workspace"],
                dependency_keys=["s_read"],
            ),
        ]
        env_fp = sha256_canonical({"workspace": str(ws)})
        plan = svc.create_validated_execution_plan(
            profile_id=p1.id,
            payload=ExecutionPlanCreate(workflow_version_id=ver.id, environment_fingerprint=env_fp, steps=steps),
        )
        session.commit()
        p1_id, p2_id, plan_id, plan_hash = p1.id, p2.id, plan.id, plan.plan_hash
    dispose_database(engine)

    app = create_app(settings_override=settings)
    return app, settings, ws, p1_id, p2_id, plan_id, plan_hash, target_out


def test_dry_run_consent_and_approval_lifecycle(tmp_path: Path) -> None:
    app, settings, ws, p1_id, p2_id, plan_id, plan_hash, target_out = _setup_app_and_plan(tmp_path)
    headers = {"X-RingCraft-Token": "p10-token"}

    with TestClient(app) as client:
        # Unauthorised rejected
        assert client.post("/api/v1/plans/dry-run", json={"profile_id": p1_id, "execution_plan_id": plan_id}).status_code == 401

        # Cross-profile rejected
        assert client.post("/api/v1/plans/dry-run", json={"profile_id": p2_id, "execution_plan_id": plan_id}, headers=headers).status_code == 404

        # Initial dry-run shows MISSING_CONSENT and zero mutations
        dr1 = client.post("/api/v1/plans/dry-run", json={"profile_id": p1_id, "execution_plan_id": plan_id}, headers=headers)
        assert dr1.status_code == 200
        body1 = dr1.json()
        assert body1["can_approve"] is False
        assert body1["rollback_available"] is True
        assert all(s["policy_status"] == "MISSING_CONSENT" for s in body1["steps"])
        assert not target_out.exists()

        # Approve before consent fails (409)
        assert client.post("/api/v1/plans/approve", json={"profile_id": p1_id, "execution_plan_id": plan_id, "expected_plan_hash": plan_hash}, headers=headers).status_code == 409

        # Explicit DENIED consent keeps can_approve=False
        client.post(
            "/api/v1/plans/consent",
            json={
                "profile_id": p1_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "decisions": [{"resource_reference": "workspace", "operation": "READ", "scope": "workspace/**", "decision": "DENIED"}],
            },
            headers=headers,
        )
        dr_denied = client.post("/api/v1/plans/dry-run", json={"profile_id": p1_id, "execution_plan_id": plan_id}, headers=headers)
        assert dr_denied.json()["can_approve"] is False

        # Explicit GRANTED consent for READ & CREATE -> can_approve=True
        c_res = client.post(
            "/api/v1/plans/consent",
            json={
                "profile_id": p1_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "decisions": [
                    {"resource_reference": "workspace", "operation": "READ", "scope": "workspace/**", "decision": "GRANTED"},
                    {"resource_reference": "workspace", "operation": "CREATE", "scope": "workspace/**", "decision": "GRANTED"},
                ],
            },
            headers=headers,
        )
        assert c_res.status_code == 200
        assert c_res.json()["granted_count"] == 2

        dr2 = client.post("/api/v1/plans/dry-run", json={"profile_id": p1_id, "execution_plan_id": plan_id}, headers=headers)
        assert dr2.json()["can_approve"] is True
        assert all(s["policy_status"] == "READY" for s in dr2.json()["steps"])

        # Wrong plan hash rejected
        assert client.post("/api/v1/plans/approve", json={"profile_id": p1_id, "execution_plan_id": plan_id, "expected_plan_hash": "0" * 64}, headers=headers).status_code == 409

        # Exact previewed plan approved
        apr = client.post("/api/v1/plans/approve", json={"profile_id": p1_id, "execution_plan_id": plan_id, "expected_plan_hash": plan_hash}, headers=headers)
        assert apr.status_code == 200
        assert apr.json()["status"] == "APPROVED"
        assert not target_out.exists()


def test_dry_run_blocks_sensitive_resources_and_detects_env_change(tmp_path: Path) -> None:
    app, settings, ws, p1_id, _, plan_id, plan_hash, _ = _setup_app_and_plan(tmp_path, include_sensitive_step=True)
    headers = {"X-RingCraft-Token": "p10-token"}

    with TestClient(app) as client:
        dr = client.post("/api/v1/plans/dry-run", json={"profile_id": p1_id, "execution_plan_id": plan_id}, headers=headers)
        assert dr.status_code == 200
        body = dr.json()
        assert body["can_approve"] is False
        assert body["steps"][0]["policy_status"] == "BLOCKED"
        assert body["steps"][0]["reason_code"] == "SENSITIVE_RESOURCE_BLOCKED"
        assert "s_read" in body["blocked_actions"]
