"""Integration tests for POST /api/v1/plans/generate."""

from __future__ import annotations

from pathlib import Path
import shutil
from uuid import uuid4
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import BindingResourceType, ExecutionPlanStatus, ProfileStatus
from backend.main import create_app
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    UserProfileRepository,
)
from backend.routers.plans import get_llm_planner
from backend.workflow.response_schema import DynamicPlanProposal, PlannedTaskSpec


def _setup_app(tmp_path: Path, *, with_binding: bool = True, active_profile: bool = True):
    ws = Path(__file__).resolve().parents[2] / "demo_workspace" / f"pg_test_{uuid4().hex[:8]}"
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "notes.txt").write_text("RingCraft integration notes", encoding="utf-8")
    (tmp_path / "data").mkdir()

    db_url = f"sqlite:///{(tmp_path / 'data' / 'plan_gen.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        APP_MODE="LOCAL",
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sb",
        LOCAL_API_TOKEN="pg-test-token",
    )
    engine, session_factory = init_database(settings)
    with session_factory() as session:
        profile = UserProfileRepository(session).create(display_name="Planner User")
        if not active_profile:
            profile.status = ProfileStatus.DISABLED
            session.flush()
        other_profile = UserProfileRepository(session).create(display_name="Other User")
        if with_binding:
            EnvironmentBindingRepository(session).create(
                profile_id=profile.id,
                binding_key="workspace",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference=str(ws),
                display_label="Workspace",
            )
        session.commit()
        profile_id = profile.id
        other_profile_id = other_profile.id

    app = create_app(settings)
    return app, engine, session_factory, profile_id, other_profile_id, ws


def _headers(profile_id: str | None = None) -> dict[str, str]:
    headers = {"X-RingCraft-Token": "pg-test-token"}
    if profile_id is not None:
        headers["X-RingCraft-Profile-Id"] = profile_id
    return headers


def test_generate_plan_valid_goal_persists_and_supports_dry_run(tmp_path: Path) -> None:
    app, engine, session_factory, profile_id, _, ws = _setup_app(tmp_path)

    def _mock_planner(prompt: str) -> DynamicPlanProposal:
        assert "Summarize notes.txt" in prompt
        return DynamicPlanProposal(
            workflow_name="Summarize Notes Flow",
            goal_summary="Read notes.txt and write summary.md in workspace",
            required_inputs=["notes.txt"],
            expected_outputs=[{"binding_key": "workspace", "relative_path": "summary.md"}],
            steps=[
                PlannedTaskSpec(
                    step_key="read_notes",
                    sequence_number=1,
                    action="read_text_file",
                    parameters={"path": str(ws / "notes.txt")},
                    resource_references=["workspace"],
                    reasoning_summary="Read existing notes file",
                ),
                PlannedTaskSpec(
                    step_key="create_summary",
                    sequence_number=2,
                    action="create_file",
                    parameters={"path": str(ws / "summary.md"), "content": "Summary"},
                    resource_references=["workspace"],
                    dependency_keys=["read_notes"],
                    reasoning_summary="Create summary output file",
                ),
            ],
        )

    app.dependency_overrides[get_llm_planner] = lambda: _mock_planner
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/plans/generate",
                headers=_headers(profile_id),
                json={
                    "profile_id": profile_id,
                    "goal": "Summarize notes.txt into summary.md",
                    "required_inputs": ["notes.txt"],
                },
            )
            assert resp.status_code == 201, resp.text
            body = resp.json()
            assert body["status"] == "planned"
            assert body["profile_id"] == profile_id
            assert body["execution_plan_id"]
            assert body["workflow_id"]
            assert body["workflow_version_id"]
            assert body["plan_hash"]
            assert body["step_count"] == 2
            assert body["plan_status"] == ExecutionPlanStatus.DRAFT.value

            # Verify plan is genuinely persisted in DB and not auto-approved/executed
            with session_factory() as session:
                persisted = ExecutionPlanRepository(session).get_plan(body["execution_plan_id"])
                assert persisted is not None
                assert persisted.profile_id == profile_id
                assert persisted.plan_hash == body["plan_hash"]
                assert persisted.approved_at is None
                assert persisted.status == ExecutionPlanStatus.DRAFT

            # Verify downstream dry-run endpoint works with the generated execution_plan_id
            dry_resp = client.post(
                "/api/v1/plans/dry-run",
                headers=_headers(),
                json={
                    "profile_id": profile_id,
                    "execution_plan_id": body["execution_plan_id"],
                },
            )
            assert dry_resp.status_code == 200, dry_resp.text
            assert dry_resp.json()["execution_plan_id"] == body["execution_plan_id"]
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_generate_plan_invalid_goal_and_extra_fields(tmp_path: Path) -> None:
    app, engine, _, profile_id, _, ws = _setup_app(tmp_path)
    try:
        with TestClient(app) as client:
            r_short = client.post(
                "/api/v1/plans/generate",
                headers=_headers(),
                json={"profile_id": profile_id, "goal": "   "},
            )
            assert r_short.status_code == 422
            assert r_short.json()["error"]["code"] == "VALIDATION_ERROR"

            r_extra = client.post(
                "/api/v1/plans/generate",
                headers=_headers(),
                json={"profile_id": profile_id, "goal": "Valid goal", "unexpected": True},
            )
            assert r_extra.status_code == 422
            assert r_extra.json()["error"]["code"] == "VALIDATION_ERROR"
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_generate_plan_missing_and_unauthorized_profile(tmp_path: Path) -> None:
    app, engine, _, profile_id, other_profile_id, ws = _setup_app(tmp_path, active_profile=False)
    try:
        with TestClient(app) as client:
            # Missing auth token -> 401
            r_unauth = client.post(
                "/api/v1/plans/generate",
                json={"profile_id": profile_id, "goal": "Organize workspace"},
            )
            assert r_unauth.status_code == 401

            # Missing profile -> 404
            r_missing = client.post(
                "/api/v1/plans/generate",
                headers=_headers(),
                json={"profile_id": "non-existent-profile-id", "goal": "Organize workspace"},
            )
            assert r_missing.status_code == 404
            assert r_missing.json()["error"]["code"] == "PROFILE_NOT_FOUND"

            # Disabled profile -> 403
            r_disabled = client.post(
                "/api/v1/plans/generate",
                headers=_headers(),
                json={"profile_id": profile_id, "goal": "Organize workspace"},
            )
            assert r_disabled.status_code == 403
            assert r_disabled.json()["error"]["code"] == "PROFILE_UNAUTHORIZED"

            # Ownership mismatch via X-RingCraft-Profile-Id -> 403
            r_mismatch = client.post(
                "/api/v1/plans/generate",
                headers=_headers(profile_id),
                json={"profile_id": other_profile_id, "goal": "Organize workspace"},
            )
            assert r_mismatch.status_code == 403
            assert r_mismatch.json()["error"]["code"] == "PROFILE_UNAUTHORIZED"
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_generate_plan_missing_environment_configuration(tmp_path: Path) -> None:
    app, engine, _, profile_id, _, ws = _setup_app(tmp_path, with_binding=False)
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/plans/generate",
                headers=_headers(),
                json={"profile_id": profile_id, "goal": "Organize workspace files"},
            )
            assert resp.status_code == 422
            assert resp.json()["error"]["code"] == "MISSING_ENVIRONMENT_CONFIG"
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_generate_plan_scanner_failure(tmp_path: Path, monkeypatch) -> None:
    app, engine, _, profile_id, _, ws = _setup_app(tmp_path)

    def _boom(*args, **kwargs):
        raise RuntimeError("secret-internal-scanner-trace")

    monkeypatch.setattr(
        "backend.routers.plans.DeterministicScannerService.scan_environment",
        _boom,
    )
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/plans/generate",
                headers=_headers(),
                json={"profile_id": profile_id, "goal": "Organize workspace files"},
            )
            assert resp.status_code == 502
            body = resp.json()
            assert body["error"]["code"] == "SCANNER_FAILED"
            assert "secret-internal-scanner-trace" not in resp.text
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_generate_plan_planner_failure(tmp_path: Path) -> None:
    app, engine, _, profile_id, _, ws = _setup_app(tmp_path)

    def _failing_planner(prompt: str) -> DynamicPlanProposal:
        raise RuntimeError("secret-api-key-leak-check")

    app.dependency_overrides[get_llm_planner] = lambda: _failing_planner
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/plans/generate",
                headers=_headers(),
                json={"profile_id": profile_id, "goal": "Organize workspace files"},
            )
            assert resp.status_code == 502
            body = resp.json()
            assert body["error"]["code"] == "PLANNER_FAILED"
            assert "secret-api-key-leak-check" not in resp.text
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_generate_plan_clarification_required(tmp_path: Path) -> None:
    app, engine, _, profile_id, _, ws = _setup_app(tmp_path)

    def _should_not_be_called(prompt: str) -> DynamicPlanProposal:
        raise AssertionError("Planner should not be called when clarification is required")

    app.dependency_overrides[get_llm_planner] = lambda: _should_not_be_called
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/plans/generate",
                headers=_headers(),
                json={
                    "profile_id": profile_id,
                    "goal": "Process missing report",
                    "required_inputs": ["missing_quarterly_report.pdf"],
                },
            )
            assert resp.status_code == 200, resp.text
            body = resp.json()
            assert body["status"] == "clarification_required"
            assert body["execution_plan_id"] is None
            assert len(body["clarification_requirements"]) >= 1
            assert "missing_quarterly_report.pdf" in body["scan_summary"]["missing_inputs"]
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_generate_plan_policy_rejected_on_ungrounded_path(tmp_path: Path) -> None:
    app, engine, _, profile_id, _, ws = _setup_app(tmp_path)

    def _bad_path_planner(prompt: str) -> DynamicPlanProposal:
        return DynamicPlanProposal(
            workflow_name="Bad Path Flow",
            goal_summary="Read relative path",
            required_inputs=[],
            expected_outputs=[],
            steps=[
                PlannedTaskSpec(
                    step_key="bad_read",
                    sequence_number=1,
                    action="read_text_file",
                    parameters={"path": "relative/ungrounded.txt"},
                    resource_references=["workspace"],
                    reasoning_summary="Attempt relative path",
                ),
            ],
        )

    app.dependency_overrides[get_llm_planner] = lambda: _bad_path_planner
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/plans/generate",
                headers=_headers(),
                json={"profile_id": profile_id, "goal": "Read ungrounded path"},
            )
            assert resp.status_code == 422, resp.text
            assert resp.json()["error"]["code"] == "PLAN_REJECTED"
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)
