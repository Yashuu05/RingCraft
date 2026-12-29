"""Unit tests for sanitised error responses."""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app


def test_unhandled_exception_does_not_leak_stack_trace(tmp_path: Path) -> None:
    settings = Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'data' / 'err.db').as_posix()}",
        SANDBOX_ROOT=tmp_path / "sandboxes",
        LOCAL_API_TOKEN="secret-do-not-leak",
    )
    app = create_app(settings_override=settings)

    @app.get("/api/v1/_test_boom")
    def _boom():
        raise RuntimeError("Sensitive internal path C:\\Users\\secret\\file.txt")

    with TestClient(app, raise_server_exceptions=False) as client:
        res = client.get("/api/v1/_test_boom")
        assert res.status_code == 500
        body = res.json()
        assert body["error"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "Sensitive internal path" not in res.text
        assert "secret-do-not-leak" not in res.text
