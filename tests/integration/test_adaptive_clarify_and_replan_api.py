"""Integration tests for POST /api/v1/plans/clarify and POST /api/v1/plans/replan."""

from __future__ import annotations

from pathlib import Path
import shutil
from uuid import uuid4
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import BindingResourceType, ExecutionPlanStatus
from backend.main import create_app
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    UserProfileRepository,
)
from backend.routers.plans import get_llm_planner
from backend.workflow.response_schema import DynamicPlanProposal, PlannedTaskSpec


def _setup_app(tmp_path: Path):
    ws = Path(__file__).resolve().parents[2] / "demo_workspace" / f"ac_test_{uuid4().hex[:8]}"
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "notes_draft.txt").write_text("Draft notes content", encoding="utf-8")
    (tmp_path / "data").mkdir()

    db_url = f"sqlite:///{(tmp_path / 'data' / 'adaptive.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        APP_MODE="LOCAL",
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sb",
        LOCAL_API_TOKEN="ac-test-token",
    )
    engine, session_factory = init_database(settings)
    with session_factory() as session:
        profile = UserProfileRepository(session).create(display_name="Adaptive User")
        other_profile = UserProfileRepository(session).create(display_name="Other User")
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
    headers = {"X-RingCraft-Token": "ac-test-token"}
    if profile_id is not None:
        headers["X-RingCraft-Profile-Id"] = profile_id
    return headers


def test_clarification_required_and_successful_resolution(tmp_path: Path) -> None:
    app, engine, session_factory, profile_id, _, ws = _setup_app(tmp_path)

    def _mock_planner(prompt: str) -> DynamicPlanProposal:
        return DynamicPlanProposal(
            workflow_name="Clarified Summary Flow",
            goal_summary="Read clarified notes file and write summary.md",
            required_inputs=["notes.txt"],
            expected_outputs=[{"binding_key": "workspace", "relative_path": "summary.md"}],
            steps=[
                PlannedTaskSpec(
                    step_key="read_notes",
                    sequence_number=1,
                    action="read_text_file",
                    parameters={"path": str(ws / "notes_draft.txt")},
                    resource_references=["workspace"],
                    reasoning_summary="Read user-clarified file",
                ),
                PlannedTaskSpec(
                    step_key="write_summary",
                    sequence_number=2,
                    action="create_file",
                    parameters={"path": str(ws / "summary.md"), "content": "Summary"},
                    resource_references=["workspace"],
                    dependency_keys=["read_notes"],
                    reasoning_summary="Write summary output",
                ),
            ],
        )

    app.dependency_overrides[get_llm_planner] = lambda: _mock_planner
    try:
        with TestClient(app) as client:
            # Step 1: initial generate triggers clarification_required
            gen_resp = client.post(
                "/api/v1/plans/generate",
                headers=_headers(profile_id),
                json={
                    "profile_id": profile_id,
                    "goal": "Summarize notes.txt into summary.md",
                    "required_inputs": ["notes.txt"],
                },
            )
            assert gen_resp.status_code == 200, gen_resp.text
            gen_body = gen_resp.json()
            assert gen_body["status"] == "clarification_required"
            assert gen_body["execution_plan_id"] is None
            assert len(gen_body["clarification_items"]) == 1
            assert gen_body["clarification_items"][0]["input_name"] == "notes.txt"
            assert "workspace/notes_draft.txt" in gen_body["scan_summary"]["discovered_files"]

            # Step 2: submit clarification selecting discovered file
            clar_resp = client.post(
                "/api/v1/plans/clarify",
                headers=_headers(profile_id),
                json={
                    "profile_id": profile_id,
                    "goal": "Summarize notes.txt into summary.md",
                    "required_inputs": ["notes.txt"],
                    "clarifications": {"notes.txt": "workspace/notes_draft.txt"},
                },
            )
            assert clar_resp.status_code == 201, clar_resp.text
            clar_body = clar_resp.json()
            assert clar_body["status"] == "planned"
            assert clar_body["execution_plan_id"]
            assert clar_body["plan_status"] == ExecutionPlanStatus.DRAFT.value

            with session_factory() as session:
                persisted = ExecutionPlanRepository(session).get_plan(clar_body["execution_plan_id"])
                assert persisted is not None
                assert persisted.approved_at is None
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_clarification_rejects_ungrounded_path(tmp_path: Path) -> None:
    app, engine, _, profile_id, _, ws = _setup_app(tmp_path)
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/plans/clarify",
                headers=_headers(profile_id),
                json={
                    "profile_id": profile_id,
                    "goal": "Summarize notes.txt into summary.md",
                    "required_inputs": ["notes.txt"],
                    "clarifications": {"notes.txt": "workspace/../../etc/passwd"},
                },
            )
            assert resp.status_code == 422
            assert resp.json()["error"]["code"] == "CLARIFICATION_REJECTED"
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_replan_adapts_destination_collision_and_supersedes_old_plan(tmp_path: Path) -> None:
    app, engine, session_factory, profile_id, other_profile_id, ws = _setup_app(tmp_path)

    def _mock_planner(prompt: str) -> DynamicPlanProposal:
        return DynamicPlanProposal(
            workflow_name="Summary Collision Flow",
            goal_summary="Read notes_draft.txt and write summary.md",
            required_inputs=["notes_draft.txt"],
            expected_outputs=[{"binding_key": "workspace", "relative_path": "summary.md"}],
            steps=[
                PlannedTaskSpec(
                    step_key="read_notes",
                    sequence_number=1,
                    action="read_text_file",
                    parameters={"path": str(ws / "notes_draft.txt")},
                    resource_references=["workspace"],
                    reasoning_summary="Read notes",
                ),
                PlannedTaskSpec(
                    step_key="create_summary",
                    sequence_number=2,
                    action="create_file",
                    parameters={"path": str(ws / "summary.md"), "content": "Summary"},
                    resource_references=["workspace"],
                    dependency_keys=["read_notes"],
                    reasoning_summary="Write summary",
                ),
            ],
        )

    app.dependency_overrides[get_llm_planner] = lambda: _mock_planner
    try:
        with TestClient(app) as client:
            gen_resp = client.post(
                "/api/v1/plans/generate",
                headers=_headers(profile_id),
                json={
                    "profile_id": profile_id,
                    "goal": "Summarize notes_draft.txt into summary.md",
                    "required_inputs": ["notes_draft.txt"],
                },
            )
            assert gen_resp.status_code == 201, gen_resp.text
            orig_plan_id = gen_resp.json()["execution_plan_id"]

            # Introduce destination collision in workspace
            (ws / "summary.md").write_text("existing file", encoding="utf-8")

            # Cross-profile replan -> 403
            r_unauth = client.post(
                "/api/v1/plans/replan",
                headers=_headers(other_profile_id),
                json={
                    "profile_id": other_profile_id,
                    "execution_plan_id": orig_plan_id,
                    "resolution_strategy": "adapt_destination",
                    "replan_attempt": 1,
                },
            )
            assert r_unauth.status_code == 403

            # Valid replan -> 201 with new DRAFT plan & superseded old plan
            replan_resp = client.post(
                "/api/v1/plans/replan",
                headers=_headers(profile_id),
                json={
                    "profile_id": profile_id,
                    "execution_plan_id": orig_plan_id,
                    "resolution_strategy": "adapt_destination",
                    "replan_attempt": 1,
                },
            )
            assert replan_resp.status_code == 201, replan_resp.text
            replan_body = replan_resp.json()
            assert replan_body["status"] == "planned"
            assert replan_body["execution_plan_id"] != orig_plan_id
            assert replan_body["superseded_plan_id"] == orig_plan_id
            assert replan_body["plan_revision"] == 2
            assert replan_body["plan_status"] == ExecutionPlanStatus.DRAFT.value

            # Verify old plan is superseded & new plan has adapted filename
            with session_factory() as session:
                repo = ExecutionPlanRepository(session)
                old_plan = repo.get_plan(orig_plan_id)
                new_plan = repo.get_plan(replan_body["execution_plan_id"])
                assert old_plan is not None and old_plan.status == ExecutionPlanStatus.SUPERSEDED.value
                assert new_plan is not None and new_plan.approved_at is None
                create_step = next(s for s in new_plan.steps if s.step_key == "create_summary")
                assert create_step.parameters["path"].endswith("summary_v3.md")

            # Exceeding max replan attempts -> 422 REPLAN_LIMIT_EXCEEDED
            limit_resp = client.post(
                "/api/v1/plans/replan",
                headers=_headers(profile_id),
                json={
                    "profile_id": profile_id,
                    "execution_plan_id": replan_body["execution_plan_id"],
                    "resolution_strategy": "adapt_destination",
                    "replan_attempt": 3,
                },
            )
            assert limit_resp.status_code == 422
            assert limit_resp.json()["error"]["code"] == "REPLAN_LIMIT_EXCEEDED"
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)
