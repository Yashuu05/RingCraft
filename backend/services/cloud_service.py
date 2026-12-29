"""Cloud domain services enforcing ownership and data isolation over Admin SDK."""

from __future__ import annotations

from fastapi import status

from backend.core.exceptions import RingCraftAPIError
from backend.integrations.firebase.auth import AuthenticatedPrincipal
from backend.repositories.cloud import (
    FirestoreLibraryRepository,
    FirestoreProfileRepository,
    FirestoreWorkflowRepository,
    FirestoreWorkflowVersionRepository,
)
from backend.schemas.cloud import (
    CloudProfileRead,
    CloudProfileUpdate,
    CloudWorkflowCreate,
    CloudWorkflowLibraryEntry,
    CloudWorkflowRead,
    CloudWorkflowVersionCreate,
    CloudWorkflowVersionRead,
)


class CloudWorkflowService:
    """Enforces authenticated ownership because Firebase Admin SDK bypasses Firestore Rules."""

    def __init__(self, firestore_client) -> None:
        self.profiles = FirestoreProfileRepository(firestore_client)
        self.workflows = FirestoreWorkflowRepository(firestore_client)
        self.versions = FirestoreWorkflowVersionRepository(firestore_client)
        self.library = FirestoreLibraryRepository(firestore_client)

    def bootstrap_profile(self, principal: AuthenticatedPrincipal) -> CloudProfileRead:
        return self.profiles.bootstrap_profile(principal)

    def get_my_profile(self, principal: AuthenticatedPrincipal) -> CloudProfileRead:
        profile = self.profiles.get_profile(principal.firebase_uid)
        if profile is None:
            raise RingCraftAPIError(
                code="PROFILE_NOT_FOUND",
                message="Cloud profile has not been bootstrapped.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return profile

    def update_my_preferences(
        self,
        principal: AuthenticatedPrincipal,
        payload: CloudProfileUpdate,
    ) -> CloudProfileRead:
        updated = self.profiles.update_preferences(principal.firebase_uid, payload)
        if updated is None:
            raise RingCraftAPIError(
                code="PROFILE_NOT_FOUND",
                message="Cloud profile has not been bootstrapped.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return updated

    def create_workflow(
        self,
        principal: AuthenticatedPrincipal,
        payload: CloudWorkflowCreate,
    ) -> CloudWorkflowRead:
        return self.workflows.create_workflow(owner_uid=principal.firebase_uid, payload=payload)

    def list_my_workflows(self, principal: AuthenticatedPrincipal, limit: int = 25) -> list[CloudWorkflowRead]:
        return self.workflows.list_by_owner(owner_uid=principal.firebase_uid, limit=limit)

    def get_authorized_workflow(
        self,
        principal: AuthenticatedPrincipal,
        workflow_id: str,
    ) -> CloudWorkflowRead:
        wf = self.workflows.get_workflow(workflow_id)
        # Return uniform 404 to prevent leaking existence of another user's private workflow
        if wf is None or wf.owner_uid != principal.firebase_uid:
            raise RingCraftAPIError(
                code="NOT_FOUND",
                message="Workflow not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return wf

    def create_workflow_version(
        self,
        principal: AuthenticatedPrincipal,
        workflow_id: str,
        payload: CloudWorkflowVersionCreate,
    ) -> CloudWorkflowVersionRead:
        try:
            return self.versions.create_version_atomic(
                workflow_id=workflow_id,
                actor_uid=principal.firebase_uid,
                payload=payload,
            )
        except (LookupError, PermissionError) as exc:
            raise RingCraftAPIError(
                code="NOT_FOUND",
                message="Workflow not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            ) from exc

    def list_workflow_versions(
        self,
        principal: AuthenticatedPrincipal,
        workflow_id: str,
        limit: int = 25,
    ) -> list[CloudWorkflowVersionRead]:
        self.get_authorized_workflow(principal, workflow_id)
        return self.versions.list_versions(workflow_id, limit=limit)

    def get_workflow_version(
        self,
        principal: AuthenticatedPrincipal,
        workflow_id: str,
        version_id: str,
    ) -> CloudWorkflowVersionRead:
        self.get_authorized_workflow(principal, workflow_id)
        ver = self.versions.get_version(workflow_id, version_id)
        if ver is None:
            raise RingCraftAPIError(
                code="NOT_FOUND",
                message="Workflow version not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return ver

    def publish_workflow(
        self,
        principal: AuthenticatedPrincipal,
        workflow_id: str,
    ) -> CloudWorkflowRead:
        try:
            return self.workflows.publish_workflow(
                workflow_id=workflow_id,
                owner_uid=principal.firebase_uid,
            )
        except (LookupError, PermissionError) as exc:
            raise RingCraftAPIError(
                code="NOT_FOUND",
                message="Workflow not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            ) from exc
        except ValueError as exc:
            raise RingCraftAPIError(
                code="CANNOT_PUBLISH_EMPTY_WORKFLOW",
                message=str(exc),
                status_code=status.HTTP_409_CONFLICT,
            ) from exc

    def discover_public_workflows(
        self,
        *,
        category: str | None = None,
        limit: int = 25,
    ) -> list[CloudWorkflowRead]:
        return self.workflows.list_public_workflows(category=category, limit=limit)

    def get_public_workflow_version(
        self,
        workflow_id: str,
        version_id: str,
    ) -> CloudWorkflowVersionRead:
        wf = self.workflows.get_workflow(workflow_id)
        if wf is None or wf.visibility != "PUBLIC" or wf.publication_status != "PUBLISHED":
            raise RingCraftAPIError(
                code="NOT_FOUND",
                message="Published workflow not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        ver = self.versions.get_version(workflow_id, version_id)
        if ver is None:
            raise RingCraftAPIError(
                code="NOT_FOUND",
                message="Published workflow version not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return ver

    def import_shared_version(
        self,
        principal: AuthenticatedPrincipal,
        workflow_id: str,
        version_id: str,
    ) -> CloudWorkflowVersionRead:
        ver = self.get_public_workflow_version(workflow_id, version_id)
        self.library.save_entry(
            uid=principal.firebase_uid,
            workflow_id=workflow_id,
            version_id=version_id,
            source="CLOUD",
        )
        return ver

    def list_my_library(
        self,
        principal: AuthenticatedPrincipal,
        limit: int = 25,
    ) -> list[CloudWorkflowLibraryEntry]:
        return self.library.list_entries(principal.firebase_uid, limit=limit)
