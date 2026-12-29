"""Firestore repository for user workflow library references (users/{uid}/library/{entry_id})."""

from __future__ import annotations

from typing import Any

from backend.domain.identifiers import utc_now
from backend.schemas.cloud import CloudWorkflowLibraryEntry


class FirestoreLibraryRepository:
    def __init__(self, client: Any) -> None:
        self.client = client
        self.users = client.collection("users")

    def save_entry(
        self,
        *,
        uid: str,
        workflow_id: str,
        version_id: str,
        source: str = "CLOUD",
    ) -> CloudWorkflowLibraryEntry:
        entry_id = f"{workflow_id}_{version_id}"
        doc_ref = self.users.document(uid).collection("library").document(entry_id)
        payload = {
            "workflow_id": workflow_id,
            "version_id": version_id,
            "source": source,
            "added_at": utc_now(),
        }
        doc_ref.set(payload)
        return CloudWorkflowLibraryEntry(**payload)

    def list_entries(self, uid: str, *, limit: int = 50) -> list[CloudWorkflowLibraryEntry]:
        bounded_limit = min(max(limit, 1), 50)
        query = self.users.document(uid).collection("library").limit(bounded_limit)
        return [CloudWorkflowLibraryEntry(**(doc.to_dict() or {})) for doc in query.stream()]
