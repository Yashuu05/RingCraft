"""Phase 09 tests for AdaptiveWorkflowService across 3 environments & 2 profiles."""

from __future__ import annotations

from pathlib import Path
from alembic import command
from alembic.config import Config

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import (
    BindingResourceType,
    ExecutionPlanStatus,
    PermissionGrantStatus,
    PermissionOperation,
    WorkflowSource,
)
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    PermissionGrantRepository,
    UserProfileRepository,
    WorkflowVersionRepository,
)
from backend.schemas.profile import UserPreferences
from backend.services.domain_service import WorkflowDomainService
from backend.workflow.adaptive_planner import AdaptiveWorkflowService
from backend.workflow.response_schema import (
    ArtifactCandidate,
    DynamicPlanProposal,
    EnvironmentInventory,
    InputResolution,
    InventoryEntry,
    PlannedTaskSpec,
    ScannerResult,
)


def _setup_db(tmp_path: Path):
    (tmp_path / "data").mkdir(exist_ok=True)
    db_url = f"sqlite:///{(tmp_path / 'data' / 'p9.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    settings = Settings(DATA_DIR=tmp_path / "data", DATABASE_URL=db_url, SANDBOX_ROOT=tmp_path / "sb")
    engine, session_factory = init_database(settings)
    return engine, session_factory


def test_adaptive_personalisation_across_three_envs_and_two_profiles(tmp_path: Path) -> None:
    # Env 1 (Profile A: en, snake_case)
    env1_ws = tmp_path / "Env1" / "Projects"
    env1_out = tmp_path / "Env1" / "Submissions"
    env1_ws.mkdir(parents=True)
    env1_out.mkdir(parents=True)
    (env1_ws / "Week4_Report.md").write_text("# W4", encoding="utf-8")

    # Env 2 (Profile B: hi, kebab-case, relocated/renamed in Downloads + existing output collision)
    env2_ws = tmp_path / "Env2" / "My_Projects"
    env2_dl = tmp_path / "Env2" / "Downloads"
    env2_out = tmp_path / "Env2" / "Outbox"
    env2_ws.mkdir(parents=True)
    env2_dl.mkdir(parents=True)
    env2_out.mkdir(parents=True)
    (env2_dl / "Week4_Report_Draft.md").write_text("# Draft", encoding="utf-8")
    (env2_out / "final-report.md").write_text("existing", encoding="utf-8")

    engine, session_factory = _setup_db(tmp_path)
    try:
        with session_factory() as session:
            profiles = UserProfileRepository(session)
            p_a = profiles.create(
                display_name="Alice",
                preferred_language="en",
                preferences_json=UserPreferences(
                    output_naming_convention="snake_case",
                    default_output_folder_key="submissions",
                ).model_dump(),
            )
            p_b = profiles.create(
                display_name="Bala",
                preferred_language="hi",
                preferences_json=UserPreferences(
                    output_naming_convention="kebab-case",
                    default_output_folder_key="submissions",
                ).model_dump(),
            )

            bindings = EnvironmentBindingRepository(session)
            bindings.create(profile_id=p_a.id, binding_key="workspace", resource_type=BindingResourceType.DIRECTORY, local_reference=str(env1_ws), display_label="Projects")
            bindings.create(profile_id=p_a.id, binding_key="submissions", resource_type=BindingResourceType.DIRECTORY, local_reference=str(env1_out), display_label="Submissions")

            bindings.create(profile_id=p_b.id, binding_key="workspace", resource_type=BindingResourceType.DIRECTORY, local_reference=str(env2_dl), display_label="Downloads")
            bindings.create(profile_id=p_b.id, binding_key="submissions", resource_type=BindingResourceType.DIRECTORY, local_reference=str(env2_out), display_label="Outbox")

            manifest = {
                "schema_version": "1.0.0",
                "requests": [
                    {"resource_reference": "workspace", "operation": "READ", "scope": "workspace/**"},
                    {"resource_reference": "workspace", "operation": "COPY", "scope": "workspace/**"},
                    {"resource_reference": "submissions", "operation": "COPY", "scope": "submissions/**"},
                    {"resource_reference": "submissions", "operation": "CREATE", "scope": "submissions/**"},
                ],
            }
            _, ver = WorkflowDomainService(session).create_workflow_with_initial_version(
                owner_profile_id=p_a.id,
                name="Portable Digest Flow",
                description="Portable workflow",
                category="academic",
                source=WorkflowSource.TEMPLATE,
                schema_version="1.0.0",
                goal_template="Copy report to submissions",
                workflow_definition={"required_binding_keys": ["workspace", "submissions"], "steps_template": []},
                permission_manifest=manifest,
                supported_languages=["en", "hi"],
            )
            orig_hash = ver.content_hash
            session.commit()

            adaptive = AdaptiveWorkflowService(session=session, max_replan_attempts=2)

            def _adapter(_summary, _prof, _prefs, scan: ScannerResult) -> DynamicPlanProposal:
                chosen = scan.resolved_inputs[0].selected_candidate
                src_ref = f"{{{chosen.binding_key}}}/{chosen.relative_path}"
                return DynamicPlanProposal(
                    workflow_name="Adapted",
                    goal_summary="Copy report",
                    steps=[
                        PlannedTaskSpec(
                            step_key="copy_rep",
                            sequence_number=1,
                            action="copy_file",
                            parameters={"src_path": src_ref, "dest_path": "{submissions}/Final Report.md"},
                            resource_references=[chosen.binding_key, "submissions"],
                        )
                    ],
                )

            # Env 1 (Profile A): exact match -> snake_case 'final_report.md'
            scan1 = ScannerResult(
                inventory=EnvironmentInventory(
                    entries=[InventoryEntry(binding_key="workspace", relative_path="Week4_Report.md", name="Week4_Report.md", item_type="file")],
                    environment_bindings={"workspace": "Projects", "submissions": "Submissions"},
                ),
                resolved_inputs=[
                    InputResolution(
                        input_name="Week4_Report.md",
                        status="FOUND",
                        selected_candidate=ArtifactCandidate(binding_key="workspace", relative_path="Week4_Report.md", name="Week4_Report.md", confidence=1.0, match_reason="exact_path_match"),
                    )
                ],
            )
            out1 = adaptive.adapt_and_plan_for_profile(
                profile_id=p_a.id, workflow_version_id=ver.id, scanner_result=scan1, llm_adapter=_adapter
            )
            assert out1.status == "planned"
            assert out1.plan_revision == 1
            assert out1.resolved_paths_summary["copy_rep"] == "final_report.md"

            # Approve rev 1 and grant perm for Profile A, then replan -> rev 2 supersedes rev 1
            ExecutionPlanRepository(session).transition_status(out1.execution_plan_id, ExecutionPlanStatus.APPROVED)
            PermissionGrantRepository(session).create_grant_record(
                profile_id=p_a.id, workflow_version_id=ver.id, execution_plan_id=out1.execution_plan_id,
                resource_reference="workspace", operation=PermissionOperation.READ, scope="workspace/**", status=PermissionGrantStatus.GRANTED,
            )
            out1_replan = adaptive.adapt_and_plan_for_profile(
                profile_id=p_a.id, workflow_version_id=ver.id, scanner_result=scan1, llm_adapter=_adapter, replan_attempt=1
            )
            assert out1_replan.status == "planned"
            assert out1_replan.plan_revision == 2
            assert out1_replan.superseded_plan_id == out1.execution_plan_id
            assert ExecutionPlanRepository(session).require_plan(out1.execution_plan_id).status == ExecutionPlanStatus.SUPERSEDED.value

            # Env 2 & 3 (Profile B): ambiguous -> clarification_required -> user selects Draft -> kebab-case + collision -> final-report_v2.md
            scan2 = ScannerResult(
                inventory=EnvironmentInventory(
                    entries=[InventoryEntry(binding_key="workspace", relative_path="Week4_Report_Draft.md", name="Week4_Report_Draft.md", item_type="file")],
                    environment_bindings={"workspace": "Downloads", "submissions": "Outbox"},
                ),
                ambiguous_inputs=["Week4_Report.md"],
                clarification_requirements=["Confirm Week4_Report_Draft.md"],
                resolved_inputs=[
                    InputResolution(
                        input_name="Week4_Report.md",
                        status="AMBIGUOUS",
                        clarification_required=True,
                        candidates=[ArtifactCandidate(binding_key="workspace", relative_path="Week4_Report_Draft.md", name="Week4_Report_Draft.md", confidence=0.82, match_reason="fuzzy")],
                    )
                ],
            )
            out2_wait = adaptive.adapt_and_plan_for_profile(
                profile_id=p_b.id, workflow_version_id=ver.id, scanner_result=scan2, llm_adapter=_adapter
            )
            assert out2_wait.status == "clarification_required"

            # Fabricated clarification rejected
            out2_bad = adaptive.adapt_and_plan_for_profile(
                profile_id=p_b.id, workflow_version_id=ver.id, scanner_result=scan2, llm_adapter=_adapter,
                clarifications={"Week4_Report.md": "workspace/fabricated.md"},
            )
            assert out2_bad.status == "rejected"

            # Valid user clarification -> adapted kebab-case + collision avoidance
            out2_ok = adaptive.adapt_and_plan_for_profile(
                profile_id=p_b.id, workflow_version_id=ver.id, scanner_result=scan2, llm_adapter=_adapter,
                clarifications={"Week4_Report.md": "workspace/Week4_Report_Draft.md"},
            )
            assert out2_ok.status == "planned"
            assert out2_ok.preferred_language == "hi"
            assert out2_ok.resolved_paths_summary["copy_rep"] == "final-report_v2.md"

            # Profile B has zero grants inherited from Profile A, and original WorkflowVersion hash is unchanged
            assert PermissionGrantRepository(session).list_by_profile_and_version(p_b.id, ver.id) == []
            assert WorkflowVersionRepository(session).require_version(ver.id).content_hash == orig_hash

            # Replan loop limit enforced
            out_lim = adaptive.adapt_and_plan_for_profile(
                profile_id=p_a.id, workflow_version_id=ver.id, scanner_result=scan1, llm_adapter=_adapter, replan_attempt=3
            )
            assert out_lim.status == "replan_limit_exceeded"

            # Silent permission expansion blocked (delete_file not in manifest)
            out_exp = adaptive.adapt_and_plan_for_profile(
                profile_id=p_a.id,
                workflow_version_id=ver.id,
                scanner_result=scan1,
                llm_adapter=lambda _s, _p, _pr, _sc: DynamicPlanProposal(
                    workflow_name="Expand",
                    goal_summary="Delete",
                    steps=[PlannedTaskSpec(step_key="d1", sequence_number=1, action="delete_file", parameters={"path": "{workspace}/Week4_Report.md"}, resource_references=["workspace"])],
                ),
            )
            assert out_exp.status == "rejected"
            assert any("Silent permission expansion" in e for e in out_exp.errors)
    finally:
        dispose_database(engine)
