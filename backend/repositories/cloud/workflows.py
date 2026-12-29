"""Firestore repository for reusable cloud workflows (workflows/{workflow_id})."""

from __future__ import annotations

from typing import Any

from backend.domain.identifiers import new_uuid, utc_now
from backend.schemas.cloud import CloudWorkflowCreate, CloudWorkflowRead


class FirestoreWorkflowRepository:
    def __init__(self, client: Any) -> None:
        self.client = client
        self.collection = client.collection("workflows")

    def create_workflow(self, *, owner_uid: str, payload: CloudWorkflowCreate) -> CloudWorkflowRead:
        workflow_id = new_uuid()
        now = utc_now()
        doc_data = {
            "workflow_id": workflow_id,
            "owner_uid": owner_uid,
            "name": payload.name,
            "description": payload.description,
            "category": payload.category,
            "visibility": "PRIVATE",
            "publication_status": "DRAFT",
            "latest_version_id": None,
            "latest_version_number": 0,
            "schema_version": "1.0.0",
            "created_at": now,
            "updated_at": now,
        }
        self.collection.document(workflow_id).set(doc_data)
        return CloudWorkflowRead(**doc_data)

    def get_workflow(self, workflow_id: str) -> CloudWorkflowRead | None:
        snap = self.collection.document(workflow_id).get()
        if not snap.exists:
            return None
        data = snap.to_dict() or {}
        return CloudWorkflowRead(**data)

    def list_by_owner(self, *, owner_uid: str, limit: int = 25) -> list[CloudWorkflowRead]:
        bounded_limit = min(max(limit, 1), 50)
        query = (
            self.collection.where("owner_uid", "==", owner_uid)
            .order_by("updated_at", direction="DESCENDING")
            .limit(bounded_limit)
        )
        return [CloudWorkflowRead(**(doc.to_dict() or {})) for doc in query.stream()]
