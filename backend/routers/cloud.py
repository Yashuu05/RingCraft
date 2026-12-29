"""Authenticated cloud endpoints (Firebase Auth + Cloud Firestore)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status

from backend.core.config import Settings, get_settings
from backend.core.exceptions import RingCraftAPIError
from backend.integrations.firebase.auth import AuthenticatedPrincipal, get_current_principal
from backend.integrations.firebase.health import inspect_firebase_status
from backend.schemas.cloud import (
    CloudProfileRead,
    CloudProfileUpdate,
    CloudStatusResponse,
    CloudWorkflowCreate,
    CloudWorkflowLibraryEntry,
    CloudWorkflowRead,
    CloudWorkflowVersionCreate,
    CloudWorkflowVersionRead,
)
from backend.services.cloud_service import CloudWorkflowService

router = APIRouter()


def get_cloud_service(request: Request) -> CloudWorkflowService:
    injected = getattr(request.app.state, "cloud_service", None)
    if injected is not None:
        return injected
    client = getattr(request.app.state, "firestore_client", None)
    if client is None:
        raise RingCraftAPIError(
            code="FIRESTORE_UNAVAILABLE",
            message="Cloud Firestore is not enabled or initialized.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return CloudWorkflowService(client)


@router.get("/cloud/status", response_model=CloudStatusResponse, tags=["Cloud"])
def get_cloud_status(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> CloudStatusResponse:
    manager = getattr(request.app.state, "firebase_manager", None)
    fb = inspect_firebase_status(settings, manager)
    return CloudStatusResponse(app_mode=settings.APP_MODE, **fb)


@router.post("/auth/bootstrap", response_model=CloudProfileRead, tags=["Cloud Auth"])
def bootstrap_cloud_profile(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudProfileRead:
    return service.bootstrap_profile(principal)


@router.get("/auth/me", response_model=CloudProfileRead, tags=["Cloud Auth"])
def get_my_cloud_profile(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudProfileRead:
    return service.get_my_profile(principal)


@router.patch("/auth/me/preferences", response_model=CloudProfileRead, tags=["Cloud Auth"])
def update_my_cloud_preferences(
    payload: CloudProfileUpdate,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudProfileRead:
    return service.update_my_preferences(principal, payload)


@router.post(
    "/cloud/workflows",
    response_model=CloudWorkflowRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Cloud Workflows"],
)
def create_cloud_workflow(
    payload: CloudWorkflowCreate,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudWorkflowRead:
    return service.create_workflow(principal, payload)


@router.get("/cloud/workflows", response_model=list[CloudWorkflowRead], tags=["Cloud Workflows"])
def list_cloud_workflows(
    limit: int = Query(default=25, ge=1, le=50),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> list[CloudWorkflowRead]:
    return service.list_my_workflows(principal, limit=limit)


@router.get("/cloud/workflows/{workflow_id}", response_model=CloudWorkflowRead, tags=["Cloud Workflows"])
def get_cloud_workflow(
    workflow_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudWorkflowRead:
    return service.get_authorized_workflow(principal, workflow_id)


@router.post(
    "/cloud/workflows/{workflow_id}/versions",
    response_model=CloudWorkflowVersionRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Cloud Workflows"],
)
def create_cloud_workflow_version(
    workflow_id: str,
    payload: CloudWorkflowVersionCreate,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudWorkflowVersionRead:
    return service.create_workflow_version(principal, workflow_id, payload)


@router.get(
    "/cloud/workflows/{workflow_id}/versions",
    response_model=list[CloudWorkflowVersionRead],
    tags=["Cloud Workflows"],
)
def list_cloud_workflow_versions(
    workflow_id: str,
    limit: int = Query(default=25, ge=1, le=50),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> list[CloudWorkflowVersionRead]:
    return service.list_workflow_versions(principal, workflow_id, limit=limit)


@router.get(
    "/cloud/workflows/{workflow_id}/versions/{version_id}",
    response_model=CloudWorkflowVersionRead,
    tags=["Cloud Workflows"],
)
def get_cloud_workflow_version(
    workflow_id: str,
    version_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudWorkflowVersionRead:
    return service.get_workflow_version(principal, workflow_id, version_id)


@router.post(
    "/cloud/workflows/{workflow_id}/publish",
    response_model=CloudWorkflowRead,
    tags=["Cloud Sharing"],
)
def publish_cloud_workflow(
    workflow_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudWorkflowRead:
    return service.publish_workflow(principal, workflow_id)


@router.get(
    "/cloud/discover",
    response_model=list[CloudWorkflowRead],
    tags=["Cloud Sharing"],
)
def discover_shared_workflows(
    category: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=50),
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> list[CloudWorkflowRead]:
    return service.discover_public_workflows(category=category, limit=limit)


@router.get(
    "/cloud/discover/{workflow_id}/versions/{version_id}",
    response_model=CloudWorkflowVersionRead,
    tags=["Cloud Sharing"],
)
def get_shared_workflow_version(
    workflow_id: str,
    version_id: str,
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudWorkflowVersionRead:
    return service.get_public_workflow_version(workflow_id, version_id)


@router.post(
    "/cloud/discover/{workflow_id}/versions/{version_id}/import",
    response_model=CloudWorkflowVersionRead,
    tags=["Cloud Sharing"],
)
def import_shared_workflow_version(
    workflow_id: str,
    version_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> CloudWorkflowVersionRead:
    return service.import_shared_version(principal, workflow_id, version_id)


@router.get(
    "/cloud/library",
    response_model=list[CloudWorkflowLibraryEntry],
    tags=["Cloud Sharing"],
)
def list_my_cloud_library(
    limit: int = Query(default=25, ge=1, le=50),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CloudWorkflowService = Depends(get_cloud_service),
) -> list[CloudWorkflowLibraryEntry]:
    return service.list_my_library(principal, limit=limit)
