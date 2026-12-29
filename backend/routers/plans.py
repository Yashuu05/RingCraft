"""Authenticated local API routes for Dry-Run Preview, Permission Consent, and Plan Approval."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.core.api_security import require_local_api_auth
from backend.core.lifecycle import get_db
from backend.schemas.dry_run import (
    DryRunPreviewResponse,
    DryRunRequest,
    PermissionConsentRequest,
    PermissionConsentResponse,
    PlanApprovalRequest,
    PlanApprovalResponse,
)
from backend.services.dry_run_service import DryRunService

router = APIRouter(
    prefix="/plans",
    tags=["Dry-Run & Consent"],
    dependencies=[Depends(require_local_api_auth)],
)


@router.post("/dry-run", response_model=DryRunPreviewResponse, summary="Preview execution plan without mutations")
def dry_run_plan(
    payload: DryRunRequest,
    db: Session = Depends(get_db),
) -> DryRunPreviewResponse:
    return DryRunService(db).preview_plan(
        profile_id=payload.profile_id,
        execution_plan_id=payload.execution_plan_id,
    )


@router.post("/consent", response_model=PermissionConsentResponse, summary="Record explicit permission consent")
def grant_plan_consent(
    payload: PermissionConsentRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PermissionConsentResponse:
    req_id = getattr(request.state, "request_id", None)
    return DryRunService(db).record_permission_consent(payload, request_id=req_id)


@router.post("/approve", response_model=PlanApprovalResponse, summary="Approve exact previewed execution plan")
def approve_execution_plan(
    payload: PlanApprovalRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PlanApprovalResponse:
    req_id = getattr(request.state, "request_id", None)
    return DryRunService(db).approve_plan(payload, request_id=req_id)
