"""Firestore repository for immutable cloud workflow versions."""

from __future__ import annotations

from typing import Any

from backend.domain.hashing import compute_workflow_version_hash
from backend.domain.identifiers import new_uuid, utc_now
from backend.schemas.cloud import CloudWorkflowVersionCreate, CloudWorkflowVersionRead


class FirestoreWorkflowVersionRepository:
    def __init__(self, client: Any) -> None:
        self.client = client
        self.workflows = client.collection("workflows")

    def create_version_atomic(
        self,
        *,
        workflow_id: str,
        actor_uid: str,
        payload: CloudWorkflowVersionCreate,
    ) -> CloudWorkflowVersionRead:
        """
        Atomically allocate the next version_number and persist an immutable version
        inside a Firestore transaction.
        """
        wf_ref = self.workflows.document(workflow_id)
        versions_col = wf_ref.collection("versions")

        def _tx_body(transaction: Any) -> CloudWorkflowVersionRead:
            wf_snap = wf_ref.get(transaction=transaction)
            if not wf_snap.exists:
                raise LookupError("Workflow not found.")
            wf_data = wf_snap.to_dict() or {}
            if wf_data.get("owner_uid") != actor_uid:
                raise PermissionError("Access denied.")

            next_num = int(wf_data.get("latest_version_number", 0)) + 1
            version_id = new_uuid()
            now = utc_now()
            portable = payload.portable_definition
            content_hash = compute_workflow_version_hash(
                schema_version=payload.schema_version,
                version_number=next_num,
                goal_template=portable.goal_template,
                workflow_definition={
                    "required_binding_keys": portable.required_binding_keys,
                    "steps_template": portable.steps_template,
                },
                input_schema=portable.input_schema,
                output_schema=portable.output_schema,
                permission_manifest=payload.permission_manifest,
                supported_languages=portable.supported_languages,
            )

            ver_doc = {
                "version_id": version_id,
                "workflow_id": workflow_id,
                "version_number": next_num,
                "schema_version": payload.schema_version,
                "portable_definition": portable.model_dump(),
                "permission_manifest": payload.permission_manifest,
                "content_hash": content_hash,
                "created_by_uid": actor_uid,
                "created_at": now,
            }
            ver_ref = versions_col.document(version_id)
            transaction.set(ver_ref, ver_doc)
            transaction.update(
                wf_ref,
                {
                    "latest_version_id": version_id,
                    "latest_version_number": next_num,
                    "updated_at": now,
                },
            )
            return CloudWorkflowVersionRead(**ver_doc)

        transaction = self.client.transaction()
        return transaction.run(_tx_body)

    def get_version(self, workflow_id: str, version_id: str) -> CloudWorkflowVersionRead | None:
        snap = self.workflows.document(workflow_id).collection("versions").document(version_id).get()
        if not snap.exists:
            return None
        return CloudWorkflowVersionRead(**(snap.to_dict() or {}))

    def list_versions(self, workflow_id: str, *, limit: int = 25) -> list[CloudWorkflowVersionRead]:
        bounded_limit = min(max(limit, 1), 50)
        query = (
            self.workflows.document(workflow_id)
            .collection("versions")
            .order_by("version_number", direction="ASCENDING")
            .limit(bounded_limit)
        )
        return [CloudWorkflowVersionRead(**(doc.to_dict() or {})) for doc in query.stream()]
