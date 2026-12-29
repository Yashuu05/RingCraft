"""Unit tests for Firebase ID token verification, cloud data isolation, and auth separation."""

from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.core.config import Settings
from backend.integrations.firebase.auth import AuthenticatedPrincipal, get_firebase_auth_service
from backend.integrations.firebase.exceptions import FirebaseAuthError
from backend.main import create_app
from backend.schemas.cloud import CloudWorkflowVersionCreate
from backend.schemas.workflow import PortableWorkflowDefinition
from backend.services.cloud_service import CloudWorkflowService
from tests.fakes.firebase_fake import FakeFirestoreClient, FakeTokenVerifier


def _build_test_cloud_app(tmp_path: Path):
    settings = Settings(
        APP_MODE="TEST",
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'data' / 'fb.db').as_posix()}",
        SANDBOX_ROOT=tmp_path / "sandboxes",
        LOCAL_API_TOKEN="local-only-secret",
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
            "tok_alice": AuthenticatedPrincipal(firebase_uid="uid_alice", email_verified=True, display_name="Alice"),
            "tok_bob": AuthenticatedPrincipal(firebase_uid="uid_bob", email_verified=True, display_name="Bob"),
        }
    )
    verifier.errors["tok_expired"] = FirebaseAuthError("TOKEN_EXPIRED", "Token expired.")
    verifier.errors["tok_revoked"] = FirebaseAuthError("TOKEN_REVOKED", "Token revoked.")
    verifier.errors["tok_disabled"] = FirebaseAuthError("USER_DISABLED", "User disabled.", 403)
    verifier.errors["tok_wrong_proj"] = FirebaseAuthError("WRONG_PROJECT", "Wrong project.")

    app.dependency_overrides[get_firebase_auth_service] = lambda: verifier
    return app


def test_firebase_token_errors_and_local_token_separation(tmp_path: Path) -> None:
    app = _build_test_cloud_app(tmp_path)
    with TestClient(app) as client:
        assert client.post("/api/v1/auth/bootstrap").status_code == 401
        assert client.post("/api/v1/auth/bootstrap", headers={"Authorization": "Bearer bad"}).status_code == 401
        assert client.post("/api/v1/auth/bootstrap", headers={"Authorization": "Bearer tok_expired"}).status_code == 401
        assert client.post("/api/v1/auth/bootstrap", headers={"Authorization": "Bearer tok_revoked"}).status_code == 401
        assert client.post("/api/v1/auth/bootstrap", headers={"Authorization": "Bearer tok_disabled"}).status_code == 403
        assert client.post("/api/v1/auth/bootstrap", headers={"Authorization": "Bearer tok_wrong_proj"}).status_code == 401

        # Firebase token must NOT bypass X-RingCraft-Token on local sandbox endpoint
        local_res = client.post(
            "/api/v1/sandbox/generate",
            json={"scenario": "normal"},
            headers={"Authorization": "Bearer tok_alice"},
        )
        assert local_res.status_code == 401


def test_cloud_workflow_version_rejects_local_paths_and_secrets() -> None:
    with pytest.raises(ValidationError):
        CloudWorkflowVersionCreate(
            portable_definition=PortableWorkflowDefinition(
                name="Bad",
                goal_template="Goal",
                steps_template=[{"action": "read", "path": "C:\\Users\\Alex\\secret.txt"}],
            )
        )

    with pytest.raises(ValidationError):
        CloudWorkflowVersionCreate(
            portable_definition=PortableWorkflowDefinition(
                name="BadSecret",
                goal_template="Goal",
                steps_template=[{"private_key": "should-never-be-in-cloud"}],
            )
        )
