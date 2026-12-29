"""Unit tests for Firebase config validation, credential masking, and APP_MODE isolation."""

from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.core.config import Settings
from backend.integrations.firebase.app import FirebaseAppManager
from backend.integrations.firebase.exceptions import FirebaseConfigError
from backend.main import create_app


def test_cloud_mode_fails_closed_without_firebase_or_with_emulators() -> None:
    with pytest.raises(ValidationError):
        Settings(APP_MODE="CLOUD", FIREBASE_ENABLED=False)

    with pytest.raises(ValidationError):
        Settings(
            APP_MODE="CLOUD",
            FIREBASE_ENABLED=True,
            FIREBASE_PROJECT_ID="incursion-ringcraft",
            FIREBASE_AUTH_ENABLED=True,
            FIREBASE_FIRESTORE_ENABLED=True,
            FIRESTORE_EMULATOR_HOST="127.0.0.1:8080",
        )


def test_google_application_credentials_masked_in_repr() -> None:
    settings = Settings(GOOGLE_APPLICATION_CREDENTIALS="C:/secret/firebase-adminsdk.json")
    assert "firebase-adminsdk.json" not in repr(settings)


def test_cloud_mode_omits_local_sandbox_route(tmp_path: Path) -> None:
    settings = Settings(
        APP_MODE="CLOUD",
        FIREBASE_ENABLED=True,
        FIREBASE_PROJECT_ID="demo-ringcraft",
        FIREBASE_AUTH_ENABLED=True,
        FIREBASE_FIRESTORE_ENABLED=True,
        LOCAL_API_TOKEN="tok",
    )
    app = create_app(settings_override=settings)
    app.state.cloud_service = object()  # Skip real ADC init in unit test

    with TestClient(app) as client:
        res = client.post("/api/v1/sandbox/generate", json={"scenario": "normal"})
        assert res.status_code == 404

        caps = client.get("/api/v1/capabilities")
        assert caps.status_code == 200
        assert caps.json()["app_mode"] == "CLOUD"
        assert caps.json()["capabilities"]["synthetic_sandbox"] == "disabled"
        assert caps.json()["capabilities"]["local_execution"] == "disabled"


def test_firebase_manager_rejects_missing_credential_file() -> None:
    settings = Settings(
        APP_MODE="TEST",
        FIREBASE_ENABLED=True,
        FIREBASE_PROJECT_ID="demo-ringcraft",
        GOOGLE_APPLICATION_CREDENTIALS="C:/nonexistent/missing.json",
    )
    mgr = FirebaseAppManager(settings)
    with pytest.raises(FirebaseConfigError):
        mgr.initialize()
