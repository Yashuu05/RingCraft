"""Integration tests for POST /api/v1/sandbox/generate."""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app


def _make_settings(tmp_path: Path, max_sandboxes: int = 50) -> Settings:
    return Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'data' / 'sb.db').as_posix()}",
        SANDBOX_ROOT=tmp_path / "sandboxes",
        LOCAL_API_TOKEN="sandbox-secret-token",
        MAX_SANDBOX_COUNT=max_sandboxes,
    )


def test_sandbox_generate_all_scenarios_isolated(tmp_path: Path) -> None:
    app = create_app(settings_override=_make_settings(tmp_path))
    headers = {"X-RingCraft-Token": "sandbox-secret-token"}
    seen_ids: set[str] = set()

    with TestClient(app) as client:
        for scenario in ("normal", "mutated", "security"):
            res = client.post("/api/v1/sandbox/generate", json={"scenario": scenario}, headers=headers)
            assert res.status_code == 201
            data = res.json()
            assert data["scenario"] == scenario
            assert data["status"] == "created"
            assert data["entry_count"] > 0
            assert data["sandbox_id"] not in seen_ids
            seen_ids.add(data["sandbox_id"])
            assert "path" not in data

            created_dir = (tmp_path / "sandboxes" / data["sandbox_id"]).resolve()
            assert created_dir.exists()
            assert created_dir.is_relative_to((tmp_path / "sandboxes").resolve())


def test_sandbox_rejects_invalid_scenario_and_extra_fields(tmp_path: Path) -> None:
    app = create_app(settings_override=_make_settings(tmp_path))
    headers = {"X-RingCraft-Token": "sandbox-secret-token"}

    with TestClient(app) as client:
        r1 = client.post("/api/v1/sandbox/generate", json={"scenario": "invalid_mode"}, headers=headers)
        assert r1.status_code == 422
        assert r1.json()["error"]["code"] == "VALIDATION_ERROR"

        r2 = client.post(
            "/api/v1/sandbox/generate",
            json={"scenario": "normal", "output_path": "C:/Windows/System32"},
            headers=headers,
        )
        assert r2.status_code == 422
        assert r2.json()["error"]["code"] == "VALIDATION_ERROR"


def test_sandbox_enforces_max_limit(tmp_path: Path) -> None:
    app = create_app(settings_override=_make_settings(tmp_path, max_sandboxes=1))
    headers = {"X-RingCraft-Token": "sandbox-secret-token"}

    with TestClient(app) as client:
        r1 = client.post("/api/v1/sandbox/generate", json={"scenario": "normal"}, headers=headers)
        assert r1.status_code == 201
        r2 = client.post("/api/v1/sandbox/generate", json={"scenario": "normal"}, headers=headers)
        assert r2.status_code == 429
        assert r2.json()["error"]["code"] == "SANDBOX_LIMIT_REACHED"
