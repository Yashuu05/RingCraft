"""Unit/integration tests for local API authentication, Host, and Origin enforcement."""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'data' / 'sec.db').as_posix()}",
        SANDBOX_ROOT=tmp_path / "sandboxes",
        LOCAL_API_TOKEN="valid-local-token",
    )


def test_missing_or_invalid_token_rejected(tmp_path: Path) -> None:
    app = create_app(settings_override=_make_settings(tmp_path))
    with TestClient(app) as client:
        r_missing = client.post("/api/v1/sandbox/generate", json={"scenario": "normal"})
        assert r_missing.status_code == 401
        assert r_missing.json()["error"]["code"] == "UNAUTHORIZED"

        r_invalid = client.post(
            "/api/v1/sandbox/generate",
            json={"scenario": "normal"},
            headers={"X-RingCraft-Token": "wrong-token"},
        )
        assert r_invalid.status_code == 401
        assert r_invalid.json()["error"]["code"] == "INVALID_TOKEN"


def test_untrusted_origin_and_host_rejected(tmp_path: Path) -> None:
    app = create_app(settings_override=_make_settings(tmp_path))
    with TestClient(app) as client:
        r_origin = client.post(
            "/api/v1/sandbox/generate",
            json={"scenario": "normal"},
            headers={
                "X-RingCraft-Token": "valid-local-token",
                "Origin": "https://evil.example.com",
            },
        )
        assert r_origin.status_code == 403
        assert r_origin.json()["error"]["code"] == "UNTRUSTED_ORIGIN"

        r_host = client.get("/api/v1/health", headers={"Host": "evil.example.com"})
        assert r_host.status_code == 400
