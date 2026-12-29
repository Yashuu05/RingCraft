"""Phase 08 tests for DynamicPlannerService across distinct goals and environments."""

from __future__ import annotations

from pathlib import Path
from alembic import command
from alembic.config import Config

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import ExecutionPlanStatus, WorkflowStatus
from backend.repositories import (
    ExecutionPlanRepository,
    PermissionGrantRepository,
    UserProfileRepository,
    WorkflowRepository,
)
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.workflow.planner_service import DynamicPlannerService
from backend.workflow.response_schema import (
    DynamicPlanProposal,
    EnvironmentInventory,
    InputResolution,
    InventoryEntry,
    PlannedTaskSpec,
    ScannerResult,
)


def _setup_db(tmp_path: Path):
    (tmp_path / "data").mkdir(exist_ok=True)
    db_url = f"sqlite:///{(tmp_path / 'data' / 'p8.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    settings = Settings(DATA_DIR=tmp_path / "data", DATABASE_URL=db_url, SANDBOX_ROOT=tmp_path / "sb")
    engine, session_factory = init_database(settings)
    session = session_factory()
    profile = UserProfileRepository(session).create(display_name="Planner User")
    session.commit()
    return engine, session, profile


def _make_scanner_result(ws: Path, subs: Path) -> ScannerResult:
    return ScannerResult(
        inventory=EnvironmentInventory(
            entries=[
                InventoryEntry(binding_key="workspace", relative_path="Week4/report.md", name="report.md", item_type="file", size_bytes=120),
                InventoryEntry(binding_key="workspace", relative_path="Week4/notes.txt", name="notes.txt", item_type="file", size_bytes=60),
            ],
            directory_structure=["workspace/Week4"],
            project_artifacts=["workspace/Week4/report.md", "workspace/Week4/notes.txt"],
            environment_bindings={"workspace": "Workspace", "submissions": "Submissions"},
        ),
        resolved_inputs=[],
        scan_summary="Scanned 2 files.",
    )


def test_four_distinct_goals_and_changed_environment_adaptation(tmp_path: Path) -> None:
    ws = tmp_path / "Projects"
    subs = tmp_path / "Submissions"
    (ws / "Week4").mkdir(parents=True)
    (ws / "Week4" / "report.md").write_text("# Report", encoding="utf-8")
    (ws / "Week4" / "notes.txt").write_text("Notes", encoding="utf-8")
    subs.mkdir()

    ws_alt = tmp_path / "My_Projects"
    (ws_alt / "Week4").mkdir(parents=True)
    (ws_alt / "Week4" / "report.md").write_text("# Report", encoding="utf-8")
    (ws_alt / "Week4" / "notes.txt").write_text("Notes", encoding="utf-8")

    engine, session, profile = _setup_db(tmp_path)
    try:
        planner = DynamicPlannerService(session=session)
        scan_res = _make_scanner_result(ws, subs)
        ctx = SecurityContext(
            application_mode="LOCAL",
            authenticated_local_profile_id=profile.id,
            workflow_version_id="pending",
            allowed_resource_bindings={
                "workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws)),
                "submissions": TrustedResourceBinding(binding_key="submissions", local_root_path=str(subs)),
            },
        )

        # Goal 1: Organise project files
        g1 = planner.generate_and_persist_plan(
            user_goal="Organise project files into Week4/Organized",
            scanner_result=scan_res,
            context=ctx,
            llm_planner=lambda _p: DynamicPlanProposal(
                workflow_name="Organise Project Files",
                goal_summary="Create organized folder and move notes.",
                steps=[
                    PlannedTaskSpec(step_key="mk", sequence_number=1, action="create_single_folder", parameters={"path": "{workspace}/Week4/Organized"}, resource_references=["workspace"]),
                    PlannedTaskSpec(step_key="mv", sequence_number=2, action="move_file", parameters={"src_path": "{workspace}/Week4/notes.txt", "dest_path": "{workspace}/Week4/Organized/notes.txt"}, resource_references=["workspace"], dependency_keys=["mk"]),
                ],
            ),
        )
        assert g1.status == "planned"
        assert g1.execution_plan.steps[1].approval_required is True  # move_file high risk

        # Goal 2: Prepare a submission ZIP
        g2 = planner.generate_and_persist_plan(
            user_goal="Prepare a submission ZIP",
            scanner_result=scan_res,
            context=ctx,
            llm_planner=lambda _p: DynamicPlanProposal(
                workflow_name="Prepare Submission ZIP",
                goal_summary="Zip Week4 into Submissions.",
                expected_outputs=[{"type": "SUBMISSION_ZIP", "name": "Week4.zip"}],
                steps=[
                    PlannedTaskSpec(step_key="zp", sequence_number=1, action="zip_folder", parameters={"folder_path": "{workspace}/Week4", "output_zip_path": "{submissions}/Week4.zip"}, resource_references=["workspace", "submissions"]),
                ],
            ),
        )
        assert g2.status == "planned"

        # Goal 3: Collect and rename documents
        g3 = planner.generate_and_persist_plan(
            user_goal="Collect and rename documents",
            scanner_result=scan_res,
            context=ctx,
            llm_planner=lambda _p: DynamicPlanProposal(
                workflow_name="Collect and Rename",
                goal_summary="Copy report to Submissions and rename.",
                steps=[
                    PlannedTaskSpec(step_key="cp", sequence_number=1, action="copy_file", parameters={"src_path": "{workspace}/Week4/report.md", "dest_path": "{submissions}/draft.md"}, resource_references=["workspace", "submissions"]),
                ],
            ),
        )
        assert g3.status == "planned"

        # Goal 4: Generate a project summary
        g4 = planner.generate_and_persist_plan(
            user_goal="Generate a project summary",
            scanner_result=scan_res,
            context=ctx,
            llm_planner=lambda _p: DynamicPlanProposal(
                workflow_name="Generate Summary",
                goal_summary="Read report and write summary.",
                steps=[
                    PlannedTaskSpec(step_key="rd", sequence_number=1, action="read_text_file", parameters={"path": "{workspace}/Week4/report.md"}, resource_references=["workspace"]),
                    PlannedTaskSpec(step_key="wr", sequence_number=2, action="create_file", parameters={"path": "{submissions}/summary.md", "content": "# Summary"}, resource_references=["submissions"], dependency_keys=["rd"]),
                ],
            ),
        )
        assert g4.status == "planned"

        # Verify distinct plans & draft-only persistence with zero auto-grants
        assert g1.plan_hash != g2.plan_hash != g3.plan_hash != g4.plan_hash
        wf = WorkflowRepository(session).require_by_id(g1.workflow_id)
        plan_db = ExecutionPlanRepository(session).require_plan(g1.execution_plan_id)
        assert wf.status == WorkflowStatus.DRAFT.value
        assert plan_db.status == ExecutionPlanStatus.DRAFT.value
        assert PermissionGrantRepository(session).list_by_profile_and_version(profile.id, g1.workflow_version_id) == []

        # Changed environment produces different concrete plan & hash while portable def stays symbolic
        ctx_alt = ctx.model_copy(
            update={
                "allowed_resource_bindings": {
                    "workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws_alt)),
                    "submissions": TrustedResourceBinding(binding_key="submissions", local_root_path=str(subs)),
                }
            }
        )
        g2_alt = planner.generate_and_persist_plan(
            user_goal="Prepare a submission ZIP",
            scanner_result=scan_res,
            context=ctx_alt,
            llm_planner=lambda _p: DynamicPlanProposal(
                workflow_name="Prepare Submission ZIP",
                goal_summary="Zip Week4 into Submissions.",
                steps=[
                    PlannedTaskSpec(step_key="zp", sequence_number=1, action="zip_folder", parameters={"folder_path": "{workspace}/Week4", "output_zip_path": "{submissions}/Week4.zip"}, resource_references=["workspace", "submissions"]),
                ],
            ),
        )
        assert g2_alt.status == "planned"
        assert g2_alt.plan_hash != g2.plan_hash
        assert str(ws_alt) in g2_alt.execution_plan.steps[0].parameters["folder_path"]
        assert "{workspace}" in g2_alt.portable_definition.steps_template[0]["parameters"]["folder_path"]
    finally:
        session.close()
        dispose_database(engine)


def test_planner_clarification_llm_failure_and_invalid_plan_rejection(tmp_path: Path) -> None:
    ws = tmp_path / "Projects"
    ws.mkdir()
    engine, session, profile = _setup_db(tmp_path)
    try:
        planner = DynamicPlannerService(session=session)
        ctx = SecurityContext(
            application_mode="LOCAL",
            authenticated_local_profile_id=profile.id,
            workflow_version_id="pending",
            allowed_resource_bindings={"workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws))},
        )

        # Ambiguous input -> clarification_required
        ambig_scan = ScannerResult(
            ambiguous_inputs=["Week4_Report.md"],
            clarification_requirements=["Confirm Week4_Report_Draft.md"],
            resolved_inputs=[InputResolution(input_name="Week4_Report.md", status="AMBIGUOUS", clarification_required=True)],
        )
        r_clar = planner.generate_and_persist_plan(
            user_goal="Submit report",
            scanner_result=ambig_scan,
            context=ctx,
            llm_planner=lambda _p: DynamicPlanProposal(workflow_name="X", goal_summary="X", steps=[]),
        )
        assert r_clar.status == "clarification_required"

        # LLM provider failure -> failed without fabricating plan
        clean_scan = _make_scanner_result(ws, ws)
        def _boom(_p: str):
            raise RuntimeError("Groq timeout")

        r_fail = planner.generate_and_persist_plan(
            user_goal="Submit report",
            scanner_result=clean_scan,
            context=ctx,
            llm_planner=_boom,
        )
        assert r_fail.status == "failed"
        assert r_fail.execution_plan_id is None

        # Out-of-scope path -> rejected
        r_rej = planner.generate_and_persist_plan(
            user_goal="Read outside",
            scanner_result=clean_scan,
            context=ctx,
            llm_planner=lambda _p: DynamicPlanProposal(
                workflow_name="Evil",
                goal_summary="Read outside",
                steps=[PlannedTaskSpec(step_key="s1", sequence_number=1, action="read_folder_dir", parameters={"path": "C:/Windows/System32"}, resource_references=["workspace"])],
            ),
        )
        assert r_rej.status == "rejected"
    finally:
        session.close()
        dispose_database(engine)
