"""Integration tests for POST and GET /api/v1/profiles/{profile_id}/bindings."""

from __future__ import annotations

from pathlib import Path
import shutil
from uuid import uuid4
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import BindingResourceType, ProfileStatus
from backend.main import create_app
from backend.repositories import EnvironmentBindingRepository, UserProfileRepository


def _setup_app(tmp_path: Path, *, active_profile: bool = True):
    ws = Path(__file__).resolve().parents[2] / "demo_workspace" / f"pb_test_{uuid4().hex[:8]}"
    ws.mkdir(parents=True, exist_ok=True)
    sample_file = ws / "readme.txt"
    sample_file.write_text("workspace file", encoding="utf-8")
    (tmp_path / "data").mkdir()

    db_url = f"sqlite:///{(tmp_path / 'data' / 'bindings.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        APP_MODE="LOCAL",
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sb",
        LOCAL_API_TOKEN="pb-test-token",
    )
    engine, session_factory = init_database(settings)
    with session_factory() as session:
        profile = UserProfileRepository(session).create(display_name="Binding User")
        if not active_profile:
            profile.status = ProfileStatus.DISABLED
            session.flush()
        other_profile = UserProfileRepository(session).create(display_name="Other Binding User")
        session.commit()
        profile_id = profile.id
        other_profile_id = other_profile.id

    app = create_app(settings)
    return app, engine, session_factory, profile_id, other_profile_id, ws, sample_file


def _headers(profile_id: str | None = None) -> dict[str, str]:
    headers = {"X-RingCraft-Token": "pb-test-token"}
    if profile_id is not None:
        headers["X-RingCraft-Profile-Id"] = profile_id
    return headers


def test_create_and_retrieve_valid_bindings_persists(tmp_path: Path) -> None:
    app, engine, session_factory, profile_id, _, ws, sample_file = _setup_app(tmp_path)
    try:
        with TestClient(app) as client:
            r_dir = client.post(
                f"/api/v1/profiles/{profile_id}/bindings",
                headers=_headers(profile_id),
                json={
                    "binding_key": "workspace",
                    "resource_type": BindingResourceType.DIRECTORY.value,
                    "local_reference": str(ws),
                    "display_label": "Primary Workspace",
                },
            )
            assert r_dir.status_code == 201, r_dir.text
            body = r_dir.json()
            assert body["profile_id"] == profile_id
            assert body["binding_key"] == "workspace"
            assert body["resource_type"] == "DIRECTORY"
            assert body["display_label"] == "Primary Workspace"
            assert "local_reference" not in body

            r_file = client.post(
                f"/api/v1/profiles/{profile_id}/bindings",
                headers=_headers(profile_id),
                json={
                    "binding_key": "readme_file",
                    "resource_type": BindingResourceType.FILE.value,
                    "local_reference": str(sample_file),
                    "display_label": "Readme File",
                },
            )
            assert r_file.status_code == 201, r_file.text

            # Verify DB persistence
            with session_factory() as session:
                stored = EnvironmentBindingRepository(session).list_by_profile(profile_id)
                assert len(stored) == 2
                keys = {b.binding_key for b in stored}
                assert keys == {"workspace", "readme_file"}

            # Verify retrieval endpoint
            r_list = client.get(
                f"/api/v1/profiles/{profile_id}/bindings",
                headers=_headers(profile_id),
            )
            assert r_list.status_code == 200, r_list.text
            listed = r_list.json()
            assert len(listed) == 2
            assert {item["binding_key"] for item in listed} == {"workspace", "readme_file"}
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_create_duplicate_binding_returns_409(tmp_path: Path) -> None:
    app, engine, _, profile_id, _, ws, _ = _setup_app(tmp_path)
    try:
        with TestClient(app) as client:
            payload = {
                "binding_key": "workspace",
                "resource_type": BindingResourceType.DIRECTORY.value,
                "local_reference": str(ws),
                "display_label": "Primary Workspace",
            }
            first = client.post(
                f"/api/v1/profiles/{profile_id}/bindings",
                headers=_headers(profile_id),
                json=payload,
            )
            assert first.status_code == 201

            dup = client.post(
                f"/api/v1/profiles/{profile_id}/bindings",
                headers=_headers(profile_id),
                json=payload,
            )
            assert dup.status_code == 409
            assert dup.json()["error"]["code"] == "DUPLICATE_BINDING"
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_create_binding_rejects_invalid_and_traversal_paths(tmp_path: Path) -> None:
    app, engine, _, profile_id, _, ws, _ = _setup_app(tmp_path)
    env_file = ws / ".env"
    env_file.write_text("SECRET=1", encoding="utf-8")
    try:
        with TestClient(app) as client:
            invalid_refs = [
                ("rel", BindingResourceType.DIRECTORY.value, "relative/folder"),
                ("trav", BindingResourceType.DIRECTORY.value, f"{ws}\\..\\outside"),
                ("unc", BindingResourceType.DIRECTORY.value, "\\\\server\\share\\folder"),
                ("missing", BindingResourceType.DIRECTORY.value, str(ws / "does_not_exist")),
                ("sensitive", BindingResourceType.FILE.value, str(env_file)),
                ("wrong_type", BindingResourceType.FILE.value, str(ws)),
            ]
            for key, rtype, ref in invalid_refs:
                resp = client.post(
                    f"/api/v1/profiles/{profile_id}/bindings",
                    headers=_headers(profile_id),
                    json={
                        "binding_key": key,
                        "resource_type": rtype,
                        "local_reference": ref,
                        "display_label": f"Invalid {key}",
                    },
                )
                assert resp.status_code == 422, f"Expected 422 for {key}, got {resp.status_code}: {resp.text}"
                assert resp.json()["error"]["code"] == "INVALID_ENVIRONMENT_PATH"
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)


def test_create_binding_missing_and_unauthorized_profile(tmp_path: Path) -> None:
    app, engine, _, profile_id, other_profile_id, ws, _ = _setup_app(tmp_path, active_profile=False)
    try:
        with TestClient(app) as client:
            payload = {
                "binding_key": "workspace",
                "resource_type": BindingResourceType.DIRECTORY.value,
                "local_reference": str(ws),
                "display_label": "Workspace",
            }
            # Missing token -> 401
            r_unauth = client.post(f"/api/v1/profiles/{profile_id}/bindings", json=payload)
            assert r_unauth.status_code == 401

            # Missing profile -> 404
            r_missing = client.post(
                "/api/v1/profiles/non-existent-profile/bindings",
                headers=_headers(),
                json=payload,
            )
            assert r_missing.status_code == 404
            assert r_missing.json()["error"]["code"] == "PROFILE_NOT_FOUND"

            # Disabled profile -> 403
            r_disabled = client.post(
                f"/api/v1/profiles/{profile_id}/bindings",
                headers=_headers(),
                json=payload,
            )
            assert r_disabled.status_code == 403
            assert r_disabled.json()["error"]["code"] == "PROFILE_UNAUTHORIZED"

            # Cross-profile ownership mismatch -> 403
            r_mismatch = client.post(
                f"/api/v1/profiles/{other_profile_id}/bindings",
                headers=_headers(profile_id),
                json=payload,
            )
            assert r_mismatch.status_code == 403
            assert r_mismatch.json()["error"]["code"] == "PROFILE_UNAUTHORIZED"
    finally:
        dispose_database(engine)
        shutil.rmtree(ws, ignore_errors=True)
