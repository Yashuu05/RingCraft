"""Authenticated local API endpoints for Controlled Execution, Persistent HITL, and Rollback."""

from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from backend.core.api_security import require_local_api_auth
from backend.core.config import Settings, get_settings
from backend.core.lifecycle import get_db
from backend.domain.enums import HITLApprovalStatus
from backend.models.hitl_approval import HITLApproval
from backend.repositories import (
    WorkflowRepository,
    WorkflowRunRepository,
    WorkflowVersionRepository,
)
from sqlalchemy import select
from backend.schemas.approval import HITLApprovalRead
from backend.schemas.execution import (
    RunApprovalDecisionRequest,
    RunCancelRequest,
    RunRollbackRequest,
    StartRunRequest,
    WorkflowRunDetailResponse,
)
from backend.schemas.reporting import (
    AuditLogRead,
    ExecutionArtifactRead,
    ExecutionReportResponse,
    RunVerificationResponse,
)
from backend.services.execution_service import ControlledExecutionService
from backend.services.reporting_service import VerificationAndReportingService
from backend.services.rollback_service import RollbackResult

router = APIRouter(
    prefix="/runs",
    tags=["Controlled Execution & HITL"],
    dependencies=[Depends(require_local_api_auth)],
)


def _service(db: Session, settings: Settings) -> ControlledExecutionService:
    return ControlledExecutionService(
        db,
        undo_root=settings.UNDO_ROOT,
        allow_destructive_execution=False,
    )


class WorkflowRunSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_version_id: str
    workflow_name: str = ""
    execution_plan_id: str
    profile_id: str
    status: str
    pending_approvals_count: int = 0
    started_at: datetime | None = None
    completed_at: datetime | None = None


@router.get("", response_model=list[WorkflowRunSummaryRead])
def list_workflow_runs(
    profile_id: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[WorkflowRunSummaryRead]:
    rows = WorkflowRunRepository(db).list_runs(profile_id=profile_id, limit=limit, offset=offset)
    ver_repo = WorkflowVersionRepository(db)
    wf_repo = WorkflowRepository(db)
    results: list[WorkflowRunSummaryRead] = []
    for r in rows:
        ver = ver_repo.get_version(r.workflow_version_id)
        wf = wf_repo.get_by_id(ver.workflow_id) if ver else None
        pending_count = len(
            list(
                db.scalars(
                    select(HITLApproval).where(
                        HITLApproval.workflow_run_id == r.id,
                        HITLApproval.status == HITLApprovalStatus.PENDING.value,
                    )
                )
            )
        )
        results.append(
            WorkflowRunSummaryRead(
                id=r.id,
                workflow_version_id=r.workflow_version_id,
                workflow_name=wf.name if wf else "Workflow",
                execution_plan_id=r.execution_plan_id,
                profile_id=r.profile_id,
                status=r.status,
                pending_approvals_count=pending_count,
                started_at=r.started_at,
                completed_at=r.completed_at,
            )
        )
    return results


@router.post("", response_model=WorkflowRunDetailResponse, status_code=status.HTTP_201_CREATED)
def start_workflow_run(
    payload: StartRunRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkflowRunDetailResponse:
    req_id = getattr(request.state, "request_id", None)
    return _service(db, settings).start_run(payload, request_id=req_id)


@router.get("/{run_id}", response_model=WorkflowRunDetailResponse)
def get_workflow_run(
    run_id: str,
    profile_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkflowRunDetailResponse:
    return _service(db, settings).get_run_detail(run_id=run_id, profile_id=profile_id)


@router.get("/{run_id}/approvals", response_model=list[HITLApprovalRead])
def get_run_approvals(
    run_id: str,
    profile_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[HITLApprovalRead]:
    return _service(db, settings).list_pending_approvals(run_id=run_id, profile_id=profile_id)


@router.post("/{run_id}/approvals/{approval_id}", response_model=WorkflowRunDetailResponse)
def decide_run_approval(
    run_id: str,
    approval_id: str,
    payload: RunApprovalDecisionRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkflowRunDetailResponse:
    req_id = getattr(request.state, "request_id", None)
    return _service(db, settings).decide_approval(
        run_id=run_id,
        approval_id=approval_id,
        payload=payload,
        request_id=req_id,
    )


@router.post("/{run_id}/cancel", response_model=WorkflowRunDetailResponse)
def cancel_workflow_run(
    run_id: str,
    payload: RunCancelRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkflowRunDetailResponse:
    req_id = getattr(request.state, "request_id", None)
    return _service(db, settings).cancel_run(run_id=run_id, payload=payload, request_id=req_id)


@router.post("/{run_id}/rollback", response_model=RollbackResult)
def rollback_workflow_run(
    run_id: str,
    payload: RunRollbackRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RollbackResult:
    req_id = getattr(request.state, "request_id", None)
    return _service(db, settings).rollback_run(run_id=run_id, payload=payload, request_id=req_id)


@router.get("/{run_id}/logs", response_model=list[AuditLogRead])
def get_run_audit_logs(
    run_id: str,
    profile_id: str,
    limit: int = 200,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[AuditLogRead]:
    return VerificationAndReportingService(db).list_audit_logs(
        run_id=run_id,
        profile_id=profile_id,
        limit=min(max(limit, 1), 500),
        offset=max(offset, 0),
    )


@router.get("/{run_id}/artifacts", response_model=list[ExecutionArtifactRead])
def get_run_artifacts(
    run_id: str,
    profile_id: str,
    db: Session = Depends(get_db),
) -> list[ExecutionArtifactRead]:
    return VerificationAndReportingService(db).list_artifacts(
        run_id=run_id,
        profile_id=profile_id,
    )


@router.post("/{run_id}/verify", response_model=RunVerificationResponse)
def verify_workflow_run(
    run_id: str,
    profile_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> RunVerificationResponse:
    req_id = getattr(request.state, "request_id", None)
    return VerificationAndReportingService(db).verify_run(
        run_id=run_id,
        profile_id=profile_id,
        request_id=req_id,
    )


@router.get("/{run_id}/report", response_model=ExecutionReportResponse)
def get_workflow_run_report(
    run_id: str,
    profile_id: str,
    db: Session = Depends(get_db),
) -> ExecutionReportResponse:
    return VerificationAndReportingService(db).generate_report(
        run_id=run_id,
        profile_id=profile_id,
    )
