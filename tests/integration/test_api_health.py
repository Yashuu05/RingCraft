"""Integration tests for health, schema-aware readiness, providers, and version endpoints."""

from __future__ import annotations

from pathlib import Path
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'data' / 'test.db').as_posix()}",
        SANDBOX_ROOT=tmp_path / "sandboxes",
        LOCAL_API_TOKEN="test-token-123456",
        GROQ_API_KEY=None,
        GEMINI_API_KEY=None,
        GOOGLE_API_KEY=None,
    )


def _upgrade_temp_db(database_url: str) -> None:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(cfg, "head")


def test_health_and_version_without_llm_keys(tmp_path: Path) -> None:
    app = create_app(settings_override=_make_settings(tmp_path))
    with TestClient(app) as client:
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        assert res.json() == {"status": "ok", "service": "RingCraft", "version": "0.2.0"}
        assert "X-Request-ID" in res.headers

        ver = client.get("/api/v1/version")
        assert ver.status_code == 200
        assert ver.json()["api_version"] == "v1"
        assert ver.json()["rings_enabled"] is False


def test_readiness_fails_on_uninitialized_db_and_succeeds_after_migration(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    app = create_app(settings_override=settings)
    with TestClient(app) as client:
        uninit = client.get("/api/v1/health/ready")
        assert uninit.status_code == 503
        uninit_data = uninit.json()
        assert uninit_data["status"] == "not_ready"
        assert uninit_data["checks"]["database"] == "available"
        assert uninit_data["checks"]["schema_status"] == "uninitialized"
        assert "alembic upgrade head" in uninit_data["migration_hint"]

    _upgrade_temp_db(settings.DATABASE_URL)

    with TestClient(app) as client:
        ready = client.get("/api/v1/health/ready")
        assert ready.status_code == 200
        data = ready.json()
        assert data["status"] == "ready"
        assert data["checks"]["database"] == "available"
        assert data["checks"]["schema_status"] == "current"
        assert data["checks"]["migration_revision"] == data["checks"]["expected_revision"]


def test_providers_status_reports_not_verified(tmp_path: Path) -> None:
    app = create_app(settings_override=_make_settings(tmp_path))
    with TestClient(app) as client:
        res = client.get("/api/v1/health/providers")
        assert res.status_code == 200
        providers = {p["name"]: p for p in res.json()["providers"]}
        assert providers["groq"]["configured"] is False
        assert providers["gemini"]["configured"] is False
        for item in providers.values():
            assert item["verification_status"] == "not_verified"
            assert item["reachable"] == "not_checked"
