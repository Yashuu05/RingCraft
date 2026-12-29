"""Structured exceptions for Firebase Admin SDK, Auth, and Firestore."""

from __future__ import annotations


class FirebaseIntegrationError(Exception):
    """Base error for Firebase integration failures."""


class FirebaseConfigError(FirebaseIntegrationError):
    """Raised when Firebase configuration or credentials are missing or invalid."""


class FirebaseAuthError(FirebaseIntegrationError):
    """Raised when Firebase ID token verification fails."""

    def __init__(self, code: str, message: str, status_code: int = 401) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class FirestoreError(FirebaseIntegrationError):
    """Raised when a Firestore operation fails."""
