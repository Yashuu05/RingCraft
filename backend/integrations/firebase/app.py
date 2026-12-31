"""Controlled Firebase Admin SDK lifecycle manager (no import-time init or network calls)."""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

import firebase_admin
from firebase_admin import credentials
from google.auth.credentials import AnonymousCredentials

from backend.core.config import Settings
from backend.integrations.firebase.exceptions import FirebaseConfigError


class _EmulatorCredential(credentials.Base):
    """Anonymous credential for Firebase Emulator mode so ADC lookup is skipped."""

    def get_credential(self):
        return AnonymousCredentials()


class FirebaseAppManager:
    """Manages an isolated firebase_admin.App instance bound to application lifespan."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._app: firebase_admin.App | None = None
        self._app_name = f"ringcraft_{uuid.uuid4().hex[:12]}"

    @property
    def is_initialized(self) -> bool:
        return self._app is not None

    @property
    def app(self) -> firebase_admin.App:
        if self._app is None:
            raise FirebaseConfigError("Firebase app is not initialized.")
        return self._app

    def _load_credential(self) -> Any:
        # Emulator mode does not require production service account credentials
        if self.settings.FIRESTORE_EMULATOR_HOST or self.settings.FIREBASE_AUTH_EMULATOR_HOST:
            return _EmulatorCredential()

        cred_secret = self.settings.GOOGLE_APPLICATION_CREDENTIALS
        if cred_secret is not None:
            cred_path = Path(cred_secret.get_secret_value().strip())
            if not cred_path.exists() or not cred_path.is_file():
                raise FirebaseConfigError("Configured GOOGLE_APPLICATION_CREDENTIALS file does not exist.")
            try:
                raw_meta = json.loads(cred_path.read_text(encoding="utf-8"))
            except Exception as exc:
                raise FirebaseConfigError("Invalid service account JSON format.") from exc
            file_project_id = raw_meta.get("project_id")
            if (
                self.settings.FIREBASE_PROJECT_ID
                and file_project_id
                and file_project_id != self.settings.FIREBASE_PROJECT_ID
            ):
                raise FirebaseConfigError("Service account project_id does not match FIREBASE_PROJECT_ID.")
            return credentials.Certificate(str(cred_path))

        # Application Default Credentials (e.g. Cloud Run attached service account)
        try:
            return credentials.ApplicationDefault()
        except Exception as exc:
            raise FirebaseConfigError("Unable to load Firebase Application Default Credentials.") from exc

    def initialize(self) -> firebase_admin.App:
        if self._app is not None:
            return self._app

        if not self.settings.FIREBASE_ENABLED:
            raise FirebaseConfigError("Firebase is disabled in current settings.")
        if not self.settings.FIREBASE_PROJECT_ID:
            raise FirebaseConfigError("FIREBASE_PROJECT_ID is required to initialize Firebase.")

        if self.settings.FIRESTORE_EMULATOR_HOST:
            os.environ["FIRESTORE_EMULATOR_HOST"] = self.settings.FIRESTORE_EMULATOR_HOST
        if self.settings.FIREBASE_AUTH_EMULATOR_HOST:
            os.environ["FIREBASE_AUTH_EMULATOR_HOST"] = self.settings.FIREBASE_AUTH_EMULATOR_HOST

        cred = self._load_credential()
        options: dict[str, Any] = {"projectId": self.settings.FIREBASE_PROJECT_ID}
        if self.settings.FIREBASE_STORAGE_ENABLED and self.settings.FIREBASE_STORAGE_BUCKET:
            options["storageBucket"] = self.settings.FIREBASE_STORAGE_BUCKET

        self._app = firebase_admin.initialize_app(credential=cred, options=options, name=self._app_name)
        return self._app

    def close(self) -> None:
        if self._app is not None:
            try:
                firebase_admin.delete_app(self._app)
            except ValueError:
                pass
            finally:
                self._app = None
