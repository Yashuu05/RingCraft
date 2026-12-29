"""Phase 05 tests for GuardedToolDispatcher, 14-tool consistency, and security enforcement."""

from __future__ import annotations

import json
import os
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import (
    BindingResourceType,
    ExecutionPlanStatus,
    PermissionGrantStatus,
    PermissionOperation,
    RiskLevel,
    WorkflowSource,
)
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    PermissionGrantRepository,
    UserProfileRepository,
)
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.security.contracts import PolicyReasonCode, ProposedAction
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.domain_service import WorkflowDomainService
from backend.workflow.guarded_tools import GuardedToolDispatcher
from backend.workflow.nodes import executor_node
from backend.workflow.response_schema import PlanStep
from backend.workflow.tool_registry import tool_inventory


def test_move_file_and_14_tools_consistent_across_contracts() -> None:
    metadata = json.loads(Path("backend/configs/tool_metadata.json").read_text(encoding="utf-8"))
    meta_names = {v["tool_name"] for v in metadata.values()}
    assert len(tool_inventory) == 14
    assert set(tool_inventory.keys()) == meta_names

    # PlanStep accepts move_file and new tools
    step = PlanStep(
        step_id=1,
        action="move_file",
        parameters={"src_path": "a", "dest_path": "b"},
        reasoning="move",
        depends_on=[],
    )
    assert step.action == "move_file"


def test_langgraph_studio_unguarded_executor_node_blocked() -> None:
    res = executor_node({"execution_plan": [{"step_id": 1, "action": "create_file"}]})
    assert res["status"] == "failed"
    assert any("LEGACY_UNGUARDED_BLOCKED" in e for e in res["errors"])


def test_guarded_tool_dispatcher_authorised_and_blocked_flows(tmp_path: Path) -> None:
    ws = tmp_path / "Workspace"
    ws.mkdir()
    subs = tmp_path / "Submissions"
    subs.mkdir()
    (ws / ".env").write_text("SECRET=1", encoding="utf-8")

    (tmp_path / "data").mkdir()
    db_url = f"sqlite:///{(tmp_path / 'data' / 'p5.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    settings = Settings(DATA_DIR=tmp_path / "data", DATABASE_URL=db_url, SANDBOX_ROOT=tmp_path / "sb")
    engine, session_factory = init_database(settings)

    try:
        with session_factory() as session:
            profile = UserProfileRepository(session).create(display_name="Phase5 User")
            EnvironmentBindingRepository(session).create(
                profile_id=profile.id,
                binding_key="workspace",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference=str(ws),
                display_label="Workspace",
            )
            EnvironmentBindingRepository(session).create(
                profile_id=profile.id,
                binding_key="submissions",
                resource_type=BindingResourceType.DIRECTORY,
                local_reference=str(subs),
                display_label="Submissions",
            )
            manifest = {
                "schema_version": "1.0.0",
                "requests": [
                    {"resource_reference": ref, "operation": op.value, "scope": f"{ref}/**"}
                    for ref in ("workspace", "submissions")
                    for op in (
                        PermissionOperation.READ,
                        PermissionOperation.CREATE,
                        PermissionOperation.COPY,
                        PermissionOperation.RENAME,
                        PermissionOperation.MOVE,
                        PermissionOperation.ARCHIVE,
                        PermissionOperation.DELETE,
                    )
                ],
            }
            svc = WorkflowDomainService(session)
            _, ver = svc.create_workflow_with_initial_version(
                owner_profile_id=profile.id,
                name="Guarded Flow",
                description="",
                category="dev",
                source=WorkflowSource.USER_CREATED,
                schema_version="1.0.0",
                goal_template="Test guarded tools",
                workflow_definition={"steps": []},
                permission_manifest=manifest,
            )

            f_src = ws / "notes.txt"
            f_copy = ws / "notes_copy.txt"
            f_zip = subs / "ws.zip"

            steps = [
                ExecutionPlanStepSchema(step_key="s_mkdir", sequence_number=1, action="create_single_folder", parameters={"path": str(ws / "docs")}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_create", sequence_number=2, action="create_file", parameters={"path": str(f_src), "content": "hello ringcraft"}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_read", sequence_number=3, action="read_text_file", parameters={"path": str(f_src), "max_bytes": 5}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_meta", sequence_number=4, action="read_file_metadata", parameters={"path": str(f_src)}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_chk", sequence_number=5, action="calculate_checksum", parameters={"path": str(f_src)}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_copy", sequence_number=6, action="copy_file", parameters={"src_path": str(f_src), "dest_path": str(f_copy)}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_search", sequence_number=7, action="search_files", parameters={"path": str(ws), "pattern": "*"}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_zip", sequence_number=8, action="zip_folder", parameters={"folder_path": str(ws / "docs"), "output_zip_path": str(f_zip)}, resource_references=["workspace", "submissions"]),
                ExecutionPlanStepSchema(step_key="s_vzip", sequence_number=9, action="verify_archive", parameters={"path": str(f_zip)}, resource_references=["submissions"]),
                ExecutionPlanStepSchema(step_key="s_ren", sequence_number=10, action="rename_file", parameters={"src_path": str(f_copy), "new_name": "notes_ren.txt"}, resource_references=["workspace"]),
                ExecutionPlanStepSchema(step_key="s_del", sequence_number=11, action="delete_file", parameters={"path": str(f_src)}, resource_references=["workspace"], risk_level=RiskLevel.CRITICAL, approval_required=True),
            ]
            plan = svc.create_validated_execution_plan(
                profile_id=profile.id,
                payload=ExecutionPlanCreate(workflow_version_id=ver.id, environment_fingerprint="env5", steps=steps),
            )
            ExecutionPlanRepository(session).transition_status(plan.id, ExecutionPlanStatus.APPROVED)

            grants_repo = PermissionGrantRepository(session)
            for ref in ("workspace", "submissions"):
                for op in (
                    PermissionOperation.READ,
                    PermissionOperation.CREATE,
                    PermissionOperation.COPY,
                    PermissionOperation.RENAME,
                    PermissionOperation.ARCHIVE,
                    PermissionOperation.DELETE,
                ):
                    grants_repo.create_grant_record(
                        profile_id=profile.id,
                        workflow_version_id=ver.id,
                        execution_plan_id=plan.id,
                        resource_reference=ref,
                        operation=op,
                        scope=f"{ref}/**",
                        status=PermissionGrantStatus.GRANTED,
                    )
            session.commit()

            ctx = SecurityContext(
                application_mode="LOCAL",
                authenticated_local_profile_id=profile.id,
                workflow_version_id=ver.id,
                execution_plan_id=plan.id,
                plan_hash=plan.plan_hash,
                allowed_resource_bindings={
                    "workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws)),
                    "submissions": TrustedResourceBinding(binding_key="submissions", local_root_path=str(subs)),
                },
            )
            dispatcher = GuardedToolDispatcher(session=session, allow_destructive_execution=False)

            # Authorised steps succeed with verification evidence
            assert dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="create_single_folder", step_key="s_mkdir", parameters={"path": str(ws / "docs")}, resource_references=["workspace"])).status == "succeeded"
            assert dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="create_file", step_key="s_create", parameters={"path": str(f_src), "content": "hello ringcraft"}, resource_references=["workspace"])).status == "succeeded"

            # Atomic no-overwrite blocks second create_file
            r_dup = dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="create_file", step_key="s_create", parameters={"path": str(f_src), "content": "hello ringcraft"}, resource_references=["workspace"]))
            assert r_dup.status == "blocked"
            assert r_dup.reason_code == PolicyReasonCode.OVERWRITE_BLOCKED.value

            # Bounded read truncates cleanly
            r_read = dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="read_text_file", step_key="s_read", parameters={"path": str(f_src), "max_bytes": 5}, resource_references=["workspace"]))
            assert r_read.status == "succeeded"
            assert r_read.outputs == {"content": "hello", "truncated": True}

            assert dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="read_file_metadata", step_key="s_meta", parameters={"path": str(f_src)}, resource_references=["workspace"])).outputs["size_bytes"] == 15
            assert len(dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="calculate_checksum", step_key="s_chk", parameters={"path": str(f_src)}, resource_references=["workspace"])).outputs["sha256"]) == 64
            assert dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="copy_file", step_key="s_copy", parameters={"src_path": str(f_src), "dest_path": str(f_copy)}, resource_references=["workspace"])).status == "succeeded"

            # search_files filters out .env
            r_search = dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="search_files", step_key="s_search", parameters={"path": str(ws), "pattern": "*"}, resource_references=["workspace"]))
            assert r_search.status == "succeeded"
            assert ".env" not in r_search.outputs["matches"]

            assert dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="zip_folder", step_key="s_zip", parameters={"folder_path": str(ws / "docs"), "output_zip_path": str(f_zip)}, resource_references=["workspace", "submissions"])).status == "succeeded"
            assert dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="verify_archive", step_key="s_vzip", parameters={"path": str(f_zip)}, resource_references=["submissions"])).outputs["valid"] is True
            assert dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="rename_file", step_key="s_ren", parameters={"src_path": str(f_copy), "new_name": "notes_ren.txt"}, resource_references=["workspace"])).status == "succeeded"

            # Tampered parameter blocked
            r_tamper = dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="read_text_file", step_key="s_read", parameters={"path": str(ws / ".env"), "max_bytes": 5}, resource_references=["workspace"]))
            assert r_tamper.status == "blocked"
            assert r_tamper.reason_code == PolicyReasonCode.ACTION_FINGERPRINT_MISMATCH.value

            # Destructive delete_file requires approval / disabled
            r_del = dispatcher.execute(context=ctx, proposed=ProposedAction(action_identifier="delete_file", step_key="s_del", parameters={"path": str(f_src)}, resource_references=["workspace"]))
            assert r_del.status == "blocked"
    finally:
        dispose_database(engine)
