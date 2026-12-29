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

    def publish_workflow(self, *, workflow_id: str, owner_uid: str) -> CloudWorkflowRead:
        doc_ref = self.collection.document(workflow_id)
        snap = doc_ref.get()
        if not snap.exists:
            raise LookupError("Workflow not found.")
        data = snap.to_dict() or {}
        if data.get("owner_uid") != owner_uid:
            raise PermissionError("Not owner.")
        if int(data.get("latest_version_number") or 0) < 1 or not data.get("latest_version_id"):
            raise ValueError("Cannot publish a workflow without at least one immutable version.")
        updates = {
            "visibility": "PUBLIC",
            "publication_status": "PUBLISHED",
            "updated_at": utc_now(),
        }
        doc_ref.update(updates)
        data.update(updates)
        return CloudWorkflowRead(**data)

    def list_public_workflows(
        self,
        *,
        category: str | None = None,
        limit: int = 25,
    ) -> list[CloudWorkflowRead]:
        bounded_limit = min(max(limit, 1), 50)
        query = (
            self.collection.where("visibility", "==", "PUBLIC")
            .where("publication_status", "==", "PUBLISHED")
        )
        if category:
            query = query.where("category", "==", category)
        query = query.order_by("updated_at", direction="DESCENDING").limit(bounded_limit)
        return [CloudWorkflowRead(**(doc.to_dict() or {})) for doc in query.stream()]
