"""Firestore repository for cloud user profiles (users/{uid})."""

from __future__ import annotations

from typing import Any

from backend.domain.identifiers import utc_now
from backend.integrations.firebase.auth import AuthenticatedPrincipal
from backend.schemas.cloud import CloudPreferences, CloudProfileRead, CloudProfileUpdate


class FirestoreProfileRepository:
    def __init__(self, client: Any) -> None:
        self.client = client
        self.collection = client.collection("users")

    def bootstrap_profile(self, principal: AuthenticatedPrincipal) -> CloudProfileRead:
        """Idempotently create or retrieve users/{uid} without overwriting existing preferences."""
        doc_ref = self.collection.document(principal.firebase_uid)
        snap = doc_ref.get()
        if snap.exists:
            data = snap.to_dict() or {}
            return CloudProfileRead(
                uid=data.get("uid", principal.firebase_uid),
                display_name=data.get("display_name", principal.display_name or "RingCraft User"),
                photo_url=data.get("photo_url"),
                preferred_language=data.get("preferred_language", "en"),
                account_status=data.get("account_status", "ACTIVE"),
                preferences=CloudPreferences(**(data.get("preferences") or {})),
                schema_version=data.get("schema_version", "1.0.0"),
                created_at=data.get("created_at"),
                updated_at=data.get("updated_at"),
            )

        now = utc_now()
        default_prefs = CloudPreferences().model_dump()
        payload = {
            "uid": principal.firebase_uid,
            "display_name": principal.display_name or "RingCraft User",
            "photo_url": None,
            "preferred_language": default_prefs["preferred_language"],
            "account_status": "ACTIVE",
            "preferences": default_prefs,
            "schema_version": "1.0.0",
            "created_at": now,
            "updated_at": now,
        }
        doc_ref.set(payload)
        return CloudProfileRead(**payload)

    def get_profile(self, uid: str) -> CloudProfileRead | None:
        snap = self.collection.document(uid).get()
        if not snap.exists:
            return None
        data = snap.to_dict() or {}
        return CloudProfileRead(
            uid=data.get("uid", uid),
            display_name=data.get("display_name", "RingCraft User"),
            photo_url=data.get("photo_url"),
            preferred_language=data.get("preferred_language", "en"),
            account_status=data.get("account_status", "ACTIVE"),
            preferences=CloudPreferences(**(data.get("preferences") or {})),
            schema_version=data.get("schema_version", "1.0.0"),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )

    def update_preferences(self, uid: str, payload: CloudProfileUpdate) -> CloudProfileRead | None:
        doc_ref = self.collection.document(uid)
        snap = doc_ref.get()
        if not snap.exists:
            return None

        updates: dict[str, Any] = {"updated_at": utc_now()}
        if payload.display_name is not None:
            updates["display_name"] = payload.display_name
        if payload.preferences is not None:
            prefs_dict = payload.preferences.model_dump()
            updates["preferences"] = prefs_dict
            updates["preferred_language"] = prefs_dict["preferred_language"]

        doc_ref.update(updates)
        return self.get_profile(uid)
