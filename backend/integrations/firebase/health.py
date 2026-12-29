"""Safe Firebase SDK, configuration, and verification status reporting."""

from __future__ import annotations

import importlib.util
from typing import Literal

from backend.core.config import Settings
from backend.integrations.firebase.app import FirebaseAppManager

VerificationState = Literal["verified", "not_verified", "not_configured", "failed"]


def inspect_firebase_status(settings: Settings, manager: FirebaseAppManager | None) -> dict:
    sdk_installed = importlib.util.find_spec("firebase_admin") is not None
    configured = bool(settings.FIREBASE_ENABLED and settings.FIREBASE_PROJECT_ID)
    initialized = bool(manager and manager.is_initialized)

    return {
        "sdk_installed": sdk_installed,
        "firebase_enabled": settings.FIREBASE_ENABLED,
        "project_id_configured": bool(settings.FIREBASE_PROJECT_ID),
        "app_initialized": initialized,
        "auth_enabled": settings.FIREBASE_AUTH_ENABLED,
        "firestore_enabled": settings.FIREBASE_FIRESTORE_ENABLED,
        "storage_enabled": settings.FIREBASE_STORAGE_ENABLED,
        "auth_verification_status": "not_verified" if settings.FIREBASE_AUTH_ENABLED else "not_configured",
        "firestore_verification_status": "not_verified" if settings.FIREBASE_FIRESTORE_ENABLED else "not_configured",
        "storage_verification_status": "not_verified" if settings.FIREBASE_STORAGE_ENABLED else "not_configured",
    }
