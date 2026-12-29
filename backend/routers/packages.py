"""Authenticated local API endpoints for .ringflow Workflow Package Export, Import, and Installation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from backend.core.api_security import require_local_api_auth
from backend.core.lifecycle import get_db
from backend.schemas.package import (
    PackageExportRequest,
    PackageExportResponse,
    PackageImportRequest,
    PackageImportResponse,
    PackageInstallRequest,
    PackageInstallResponse,
)
from backend.services.package_service import WorkflowPackageService

router = APIRouter(
    prefix="/packages",
    tags=["Workflow Packages (.ringflow)"],
    dependencies=[Depends(require_local_api_auth)],
)


@router.post("/export", response_model=PackageExportResponse)
def export_workflow_package(
    payload: PackageExportRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PackageExportResponse:
    req_id = getattr(request.state, "request_id", None)
    return WorkflowPackageService(db).export_ringflow(
        profile_id=payload.profile_id,
        workflow_version_id=payload.workflow_version_id,
        package_name=payload.package_name,
        request_id=req_id,
    )


@router.post("/import", response_model=PackageImportResponse, status_code=status.HTTP_201_CREATED)
def import_workflow_package(
    payload: PackageImportRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PackageImportResponse:
    req_id = getattr(request.state, "request_id", None)
    return WorkflowPackageService(db).import_ringflow(
        profile_id=payload.profile_id,
        package_base64=payload.package_base64,
        source_type=payload.source_type,
        request_id=req_id,
    )


@router.post("/install", response_model=PackageInstallResponse)
def install_imported_workflow(
    payload: PackageInstallRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PackageInstallResponse:
    req_id = getattr(request.state, "request_id", None)
    return WorkflowPackageService(db).install_workflow_for_profile(
        profile_id=payload.profile_id,
        workflow_version_id=payload.workflow_version_id,
        goal_override=payload.goal_override,
        request_id=req_id,
    )
