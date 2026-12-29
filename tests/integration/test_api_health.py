"""Integration tests for health, readiness, providers, and version endpoints."""

from __future__ import annotations

from pathlib import Path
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


def test_readiness_succeeds_with_temp_sqlite(tmp_path: Path) -> None:
    app = create_app(settings_override=_make_settings(tmp_path))
    with TestClient(app) as client:
        res = client.get("/api/v1/health/ready")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ready"
        assert data["checks"]["database"] == "available"
        assert data["checks"]["configuration"] == "valid"
        assert data["checks"]["runtime_storage"] == "available"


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
