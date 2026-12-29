"""Phase 07 tests for DeterministicScannerService across 7 synthetic scenarios."""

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
)
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.domain_service import WorkflowDomainService
from backend.workflow.nodes import scanner_node
from backend.workflow.scanner_service import DeterministicScannerService


def _setup_scanner_ctx(tmp_path: Path, roots: dict[str, Path]):
    (tmp_path / "data").mkdir(exist_ok=True)
    db_url = f"sqlite:///{(tmp_path / 'data' / 'p7.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    settings = Settings(DATA_DIR=tmp_path / "data", DATABASE_URL=db_url, SANDBOX_ROOT=tmp_path / "sb")
    engine, session_factory = init_database(settings)

    session = session_factory()
    profile = UserProfileRepository(session).create(display_name="Scanner User")
    for key, path in roots.items():
        EnvironmentBindingRepository(session).create(
            profile_id=profile.id,
            binding_key=key,
            resource_type=BindingResourceType.DIRECTORY,
            local_reference=str(path),
            display_label=key.title(),
        )
    manifest = {
        "schema_version": "1.0.0",
        "requests": [
            {"resource_reference": key, "operation": "READ", "scope": f"{key}/**"}
            for key in roots.keys()
        ],
    }
    svc = WorkflowDomainService(session)
    _, ver = svc.create_workflow_with_initial_version(
        owner_profile_id=profile.id,
        name="Scan Flow",
        description="",
        category="dev",
        source=WorkflowSource.USER_CREATED,
        schema_version="1.0.0",
        goal_template="Scan workspace",
        workflow_definition={"steps": []},
        permission_manifest=manifest,
    )
    steps = [
        ExecutionPlanStepSchema(
            step_key=f"scan_{key}",
            sequence_number=idx + 1,
            action="read_folder_dir",
            parameters={"path": str(path)},
            resource_references=[key],
        )
        for idx, (key, path) in enumerate(roots.items())
    ]
    plan = svc.create_validated_execution_plan(
        profile_id=profile.id,
        payload=ExecutionPlanCreate(workflow_version_id=ver.id, environment_fingerprint="env7", steps=steps),
    )
    ExecutionPlanRepository(session).transition_status(plan.id, ExecutionPlanStatus.APPROVED)
    grants = PermissionGrantRepository(session)
    for key in roots.keys():
        grants.create_grant_record(
            profile_id=profile.id,
            workflow_version_id=ver.id,
            execution_plan_id=plan.id,
            resource_reference=key,
            operation=PermissionOperation.READ,
            scope=f"{key}/**",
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
            key: TrustedResourceBinding(binding_key=key, local_root_path=str(path))
            for key, path in roots.items()
        },
    )
    step_keys = {key: f"scan_{key}" for key in roots.keys()}
    return engine, session, ctx, step_keys


def test_unguarded_scanner_node_blocked() -> None:
    res = scanner_node({"user_goal": "Scan", "allowed_directory": ["."]})
    assert any("LEGACY_UNGUARDED_BLOCKED" in e for e in res["errors"])


def test_scanner_seven_synthetic_scenarios_read_only(tmp_path: Path) -> None:
    proj = tmp_path / "Projects"
    dl = tmp_path / "Downloads"
    unauth = tmp_path / "Unauthorised"
    (proj / "Week4").mkdir(parents=True)
    dl.mkdir()
    unauth.mkdir()

    # 1. Normal exact file + 6. Sensitive files
    (proj / "Week4" / "main.py").write_text("print('ok')", encoding="utf-8")
    (proj / "Week4" / ".env").write_text("SECRET=1", encoding="utf-8")
    (proj / "Week4" / "bank_statement.json").write_text("{}", encoding="utf-8")

    # 2. Renamed candidates (Draft vs old)
    (dl / "Week4_Report_Draft.md").write_text("# Draft", encoding="utf-8")
    (dl / "Week4_Report_old.md").write_text("# Old", encoding="utf-8")

    # 3. Relocated exact filename
    (dl / "relocated_notes.txt").write_text("notes", encoding="utf-8")

    # 5. Duplicate exact filename across bindings (neither at exact expected path)
    (proj / "Other").mkdir(parents=True)
    (proj / "Other" / "dup.txt").write_text("copy1", encoding="utf-8")
    (dl / "dup.txt").write_text("copy2", encoding="utf-8")

    # 7. Unauthorised directory file
    (unauth / "secret_outside.txt").write_text("outside", encoding="utf-8")

    engine, session, ctx, step_keys = _setup_scanner_ctx(tmp_path, {"projects": proj, "downloads": dl})
    try:
        scanner = DeterministicScannerService(session=session)
        result, errs = scanner.scan_environment(
            context=ctx,
            required_inputs=[
                "Week4/main.py",
                "Week4/Week4_Report.md",
                "Week4/relocated_notes.txt",
                "Week4/dup.txt",
                "Week4/nonexistent_artifact.pdf",
            ],
            binding_labels={"projects": "Projects", "downloads": "Downloads"},
            step_keys_by_binding=step_keys,
        )
        assert errs == []
        assert result.blocked_sensitive_count >= 2
        # Sensitive files must never appear in inventory
        all_names = {e.name for e in result.inventory.entries}
        assert ".env" not in all_names
        assert "bank_statement.json" not in all_names
        # Environment bindings expose symbolic labels, not absolute paths
        assert result.inventory.environment_bindings == {"projects": "Projects", "downloads": "Downloads"}

        by_input = {r.input_name: r for r in result.resolved_inputs}
        assert by_input["Week4/main.py"].status == "FOUND"
        assert by_input["Week4/main.py"].selected_candidate.confidence == 1.0

        assert by_input["Week4/relocated_notes.txt"].status == "FOUND"
        assert by_input["Week4/relocated_notes.txt"].selected_candidate.match_reason == "relocated_exact_name"

        assert by_input["Week4/Week4_Report.md"].status == "AMBIGUOUS"
        assert by_input["Week4/Week4_Report.md"].clarification_required is True
        assert by_input["Week4/Week4_Report.md"].candidates[0].name == "Week4_Report_Draft.md"

        assert by_input["Week4/dup.txt"].status == "AMBIGUOUS"
        assert len(by_input["Week4/dup.txt"].candidates) == 2

        assert by_input["Week4/nonexistent_artifact.pdf"].status == "MISSING"

        # 7. Attempt to scan unauthorised directory -> blocked
        _, sec_errs = scanner.scan_environment(
            context=ctx,
            requested_paths=[str(unauth)],
            step_keys_by_binding=step_keys,
        )
        assert len(sec_errs) == 1
        assert (
            "PATH_OUTSIDE_ALLOWED_SCOPE" in sec_errs[0]
            or "ACTION_FINGERPRINT_MISMATCH" in sec_errs[0]
        )
    finally:
        session.close()
        dispose_database(engine)
