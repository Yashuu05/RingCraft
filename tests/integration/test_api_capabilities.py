"""Integration tests for GET /api/v1/capabilities."""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app


def test_capabilities_reflect_phase_03_boundaries(tmp_path: Path) -> None:
    settings = Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'data' / 'cap.db').as_posix()}",
        SANDBOX_ROOT=tmp_path / "sandboxes",
        RINGS_ENABLED=False,
    )
    app = create_app(settings_override=settings)
    with TestClient(app) as client:
        res = client.get("/api/v1/capabilities")
        assert res.status_code == 200
        body = res.json()
        assert body["api_version"] == "v1"
        assert body["execution_enabled"] is True
        caps = body["capabilities"]
        assert caps["synthetic_sandbox"] == "available"
        assert caps["local_database"] == "available"
        assert caps["domain_persistence"] == "available"
        assert caps["workflow_versioning_foundation"] == "available"
        assert caps["execution_plan_persistence"] == "available"
        assert caps["approval_persistence"] == "available"
        assert caps["deterministic_policy_engine"] == "available"
        assert caps["filesystem_scope_validation"] == "available"
        assert caps["permission_evaluation"] == "available"
        assert caps["plan_integrity_validation"] == "available"
        assert caps["approval_policy_evaluation"] == "available"
        assert caps["guarded_tool_execution"] == "available"
        assert caps["rollback_execution"] == "available"
        assert caps["dry_run"] == "available"
        assert caps["workflow_execution"] == "available"
        assert caps["human_approval"] == "available"
        assert caps["rollback"] == "available"
        assert caps["rings_integration"] == "blocked"
        assert body["supported_product_languages"] == ["en", "hi"]
        assert body["implemented_api_languages"] == ["en", "hi"]
