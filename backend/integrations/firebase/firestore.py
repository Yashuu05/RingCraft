"""Firestore client factory bound to FirebaseAppManager."""

from __future__ import annotations

from firebase_admin import firestore

from backend.integrations.firebase.app import FirebaseAppManager
from backend.integrations.firebase.exceptions import FirebaseConfigError


def create_firestore_client(app_manager: FirebaseAppManager):
    """Create a Firestore client for the initialized Firebase app."""
    if not app_manager.is_initialized:
        raise FirebaseConfigError("Cannot create Firestore client before Firebase app initialization.")
    return firestore.client(app=app_manager.app)
