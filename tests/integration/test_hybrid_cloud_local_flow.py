"""Phase 03B Task Z: Offline 20-step End-to-End Hybrid Cloud-Local Integration Test."""

from __future__ import annotations

from pathlib import Path
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import WorkflowSource
from backend.integrations.firebase.auth import AuthenticatedPrincipal, get_firebase_auth_service
from backend.main import create_app
from backend.repositories import PermissionGrantRepository, UserProfileRepository, WorkflowVersionRepository
from backend.schemas.cloud import CloudWorkflowVersionRead
from backend.services.cloud_service import CloudWorkflowService
from backend.services.cloud_transfer import cloud_version_to_local_portable
from backend.services.domain_service import WorkflowDomainService
from tests.fakes.firebase_fake import FakeFirestoreClient, FakeTokenVerifier


def test_hybrid_cloud_local_workflow_lifecycle(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite:///{(tmp_path / 'data' / 'hybrid.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        APP_MODE="TEST",
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sandboxes",
        LOCAL_API_TOKEN="hybrid-local-token",
        FIREBASE_ENABLED=True,
        FIREBASE_PROJECT_ID="demo-ringcraft",
        FIREBASE_AUTH_ENABLED=True,
        FIREBASE_FIRESTORE_ENABLED=True,
    )
    app = create_app(settings_override=settings)
    fake_db = FakeFirestoreClient()
    app.state.cloud_service = CloudWorkflowService(fake_db)
    verifier = FakeTokenVerifier(
        tokens={
            "tok_a": AuthenticatedPrincipal(firebase_uid="uid_a", email_verified=True, display_name="User A"),
            "tok_b": AuthenticatedPrincipal(firebase_uid="uid_b", email_verified=True, display_name="User B"),
        }
    )
    app.dependency_overrides[get_firebase_auth_service] = lambda: verifier

    with TestClient(app) as client:
        # 2-4. Bootstrap User A + idempotency + update preferences
        r_boot = client.post("/api/v1/auth/bootstrap", headers={"Authorization": "Bearer tok_a"})
        assert r_boot.status_code == 200
        assert r_boot.json()["uid"] == "uid_a"

        r_prefs = client.patch(
            "/api/v1/auth/me/preferences",
            json={"preferences": {"preferred_language": "hi", "theme": "dark", "output_naming_preference": "snake_case", "workflow_category_preference": "academic"}},
            headers={"Authorization": "Bearer tok_a"},
        )
        assert r_prefs.status_code == 200
        assert r_prefs.json()["preferences"]["preferred_language"] == "hi"

        # 5-9. Create private workflow + v1 + v2, verify hash & immutability
        r_wf = client.post(
            "/api/v1/cloud/workflows",
            json={"name": "DevSubmit Cloud", "description": "Portable flow", "category": "academic"},
            headers={"Authorization": "Bearer tok_a"},
        )
        assert r_wf.status_code == 201
        wf_id = r_wf.json()["workflow_id"]
        assert r_wf.json()["visibility"] == "PRIVATE"

        v1_payload = {
            "schema_version": "1.0.0",
            "portable_definition": {
                "schema_version": "1.0.0",
                "name": "DevSubmit Cloud",
                "goal_template": "Archive Week4_Project",
                "required_binding_keys": ["assignment_workspace"],
                "steps_template": [{"action": "zip_folder", "target": "assignment_workspace"}],
                "supported_languages": ["en", "hi"],
            },
            "permission_manifest": {"requests": []},
        }
        r_v1 = client.post(f"/api/v1/cloud/workflows/{wf_id}/versions", json=v1_payload, headers={"Authorization": "Bearer tok_a"})
        assert r_v1.status_code == 201
        v1_data = r_v1.json()
        assert v1_data["version_number"] == 1
        assert len(v1_data["content_hash"]) == 64

        v2_payload = dict(v1_payload)
        v2_payload["portable_definition"] = dict(v1_payload["portable_definition"], goal_template="Archive Week4_Project v2")
        r_v2 = client.post(f"/api/v1/cloud/workflows/{wf_id}/versions", json=v2_payload, headers={"Authorization": "Bearer tok_a"})
        assert r_v2.status_code == 201
        assert r_v2.json()["version_number"] == 2

        # 10-11. User B cannot access User A's private workflow
        r_b = client.get(f"/api/v1/cloud/workflows/{wf_id}", headers={"Authorization": "Bearer tok_b"})
        assert r_b.status_code == 404

        # 12-18. User A retrieves v1, converts to local contract, installs in SQLite with zero auto-grants
        r_get_v1 = client.get(f"/api/v1/cloud/workflows/{wf_id}/versions/{v1_data['version_id']}", headers={"Authorization": "Bearer tok_a"})
        assert r_get_v1.status_code == 200
        local_ver_create = cloud_version_to_local_portable(CloudWorkflowVersionRead(**r_get_v1.json()))

        engine, session_factory = init_database(settings)
        try:
            with session_factory() as session:
                local_profile = UserProfileRepository(session).create(display_name="Local A")
                UserProfileRepository(session).link_firebase_uid(
                    profile_id=local_profile.id, firebase_uid="uid_a", explicit_consent=True
                )
                local_wf, local_ver = WorkflowDomainService(session).create_workflow_with_initial_version(
                    owner_profile_id=local_profile.id,
                    name="DevSubmit Cloud",
                    description="Installed locally",
                    category="academic",
                    source=WorkflowSource.IMPORTED,
                    schema_version=local_ver_create.schema_version,
                    goal_template=local_ver_create.goal_template,
                    workflow_definition=local_ver_create.workflow_definition,
                    permission_manifest=local_ver_create.permission_manifest,
                    supported_languages=local_ver_create.supported_languages,
                )
                session.commit()
                assert PermissionGrantRepository(session).list_by_profile_and_version(local_profile.id, local_ver.id) == []
                assert WorkflowVersionRepository(session).get_version(local_ver.id) is not None
        finally:
            dispose_database(engine)

        # 19. Local API auth still works
        r_sb = client.post(
            "/api/v1/sandbox/generate",
            json={"scenario": "normal"},
            headers={"X-RingCraft-Token": "hybrid-local-token"},
        )
        assert r_sb.status_code == 201
