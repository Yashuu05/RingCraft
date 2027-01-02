"""Prompt 02 integration tests for Automatic Sandbox Binding, Local Workflow Discovery, and Offline Local Journey."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.main import create_app
from backend.models.permission_grant import PermissionGrant
from backend.workflow.response_schema import DynamicPlanProposal, PlannedTaskSpec


def _setup_app(tmp_path: Path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    db_url = f"sqlite:///{(data_dir / 'p2_seamless.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        APP_MODE="LOCAL",
        FIREBASE_ENABLED=False,
        DATA_DIR=data_dir,
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sandboxes",
        UNDO_ROOT=tmp_path / "undo",
        LOCAL_API_TOKEN="seamless-tok",
    )
    app = create_app(settings_override=settings)
    return app, settings


def _headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    base = {"X-RingCraft-Token": "seamless-tok"}
    if extra:
        base.update(extra)
    return base


def test_automatic_sandbox_binding_zero_grants_and_workflow_discovery(tmp_path: Path) -> None:
    app, settings = _setup_app(tmp_path)

    with TestClient(app) as client:
        # 1. Create two isolated local profiles
        p1 = client.post("/api/v1/profiles", headers=_headers(), json={"display_name": "Alice"}).json()
        p2 = client.post("/api/v1/profiles", headers=_headers(), json={"display_name": "Bob"}).json()
        p1_id, p2_id = p1["id"], p2["id"]

        # 2. Generate normal, mutated, and security sandboxes bound to Alice
        for scenario in ("normal", "mutated", "security"):
            sb = client.post(
                "/api/v1/sandbox/generate",
                headers=_headers(),
                json={"scenario": scenario, "profile_id": p1_id, "bind_as": "workspace"},
            )
            assert sb.status_code == 201
            body = sb.json()
            assert body["scenario"] == scenario
            assert body["workspace_label"].startswith(f"Synthetic {scenario.title()}")
            keys = {b["binding_key"] for b in body["registered_bindings"]}
            assert keys == {"workspace", "submissions"}

        # 3. Verify Alice's bindings exist (without exposing raw local_reference) and zero PermissionGrants were auto-created
        bindings = client.get(f"/api/v1/profiles/{p1_id}/bindings", headers=_headers()).json()
        assert {b["binding_key"] for b in bindings} == {"workspace", "submissions"}
        assert all("local_reference" not in b for b in bindings)
        assert all("Personal" not in b["display_label"] for b in bindings)

        engine, sf = init_database(settings)
        with sf() as session:
            assert session.query(PermissionGrant).count() == 0
        dispose_database(engine)

        # 4. Generate a plan on Alice's auto-bound mutated workspace (mocked LLM)
        from backend.routers.plans import get_llm_planner

        app.dependency_overrides[get_llm_planner] = lambda: (
            lambda _prompt: DynamicPlanProposal(
                workflow_name="Seamless Submission Prep",
                goal_summary="Create summary in submissions",
                steps=[
                    PlannedTaskSpec(
                        step_key="s1_create",
                        sequence_number=1,
                        action="create_file",
                        parameters={
                            "path": "{submissions}/manifest.md",
                            "content": "# Submission Manifest",
                        },
                        resource_references=["submissions"],
                    )
                ],
            )
        )
        gen = client.post(
            "/api/v1/plans/generate",
            headers=_headers(),
            json={"profile_id": p1_id, "goal": "Create a submission manifest"},
        )
        app.dependency_overrides.pop(get_llm_planner, None)
        assert gen.status_code == 201
        plan_id = gen.json()["execution_plan_id"]
        plan_hash = gen.json()["plan_hash"]

        # 5. Local workflow discovery lists Alice's workflow & version, isolated from Bob
        wfs = client.get(f"/api/v1/profiles/{p1_id}/workflows", headers=_headers())
        assert wfs.status_code == 200
        wf_list = wfs.json()
        assert len(wf_list) == 1
        assert wf_list[0]["name"] == "Seamless Submission Prep"
        assert len(wf_list[0]["versions"]) == 1
        ver_id = wf_list[0]["versions"][0]["id"]

        # Cross-profile isolation enforced
        assert client.get(
            f"/api/v1/profiles/{p1_id}/workflows",
            headers=_headers({"X-RingCraft-Profile-Id": p2_id}),
        ).status_code == 403
        assert client.get(f"/api/v1/profiles/{p2_id}/workflows", headers=_headers()).json() == []

        # 6. Dry-run shows MISSING_CONSENT (confirming zero automatic grants)
        dry = client.post(
            "/api/v1/plans/dry-run",
            headers=_headers(),
            json={"profile_id": p1_id, "execution_plan_id": plan_id},
        )
        assert dry.status_code == 200
        assert dry.json()["can_approve"] is False
        assert dry.json()["steps"][0]["policy_status"] == "MISSING_CONSENT"

        # 7. Consent -> Approve -> Execute -> Runs listing includes workflow_name -> Export .ringflow
        decisions = [
            {
                "resource_reference": req["resource_reference"],
                "operation": req["operation"],
                "scope": req["scope"],
                "decision": "GRANTED",
            }
            for req in dry.json()["required_permissions"]
        ]
        assert client.post(
            "/api/v1/plans/consent",
            headers=_headers(),
            json={
                "profile_id": p1_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "decisions": decisions,
            },
        ).status_code == 200
        assert client.post(
            "/api/v1/plans/approve",
            headers=_headers(),
            json={"profile_id": p1_id, "execution_plan_id": plan_id, "expected_plan_hash": plan_hash},
        ).status_code == 200

        run_resp = client.post(
            "/api/v1/runs",
            headers=_headers(),
            json={
                "profile_id": p1_id,
                "execution_plan_id": plan_id,
                "expected_plan_hash": plan_hash,
                "idempotency_key": "p2-e2e-1",
            },
        )
        assert run_resp.status_code == 201
        assert run_resp.json()["status"] == "COMPLETED"

        runs_list = client.get(f"/api/v1/runs?profile_id={p1_id}", headers=_headers()).json()
        assert len(runs_list) == 1
        assert runs_list[0]["workflow_name"] == "Seamless Submission Prep"
        assert runs_list[0]["pending_approvals_count"] == 0

        exp = client.post(
            "/api/v1/packages/export",
            headers=_headers(),
            json={"profile_id": p1_id, "workflow_version_id": ver_id},
        )
        assert exp.status_code == 200
        assert exp.json()["package_name"] == "Seamless Submission Prep"
