"""Pydantic v2 contracts for Phase 11 Controlled Workflow Execution & Persistent HITL."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.domain.enums import StepExecutionStatus, VerificationStatus, WorkflowRunStatus
from backend.schemas.approval import HITLApprovalRead


class StartRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    execution_plan_id: str
    expected_plan_hash: str = Field(min_length=64, max_length=64)
    idempotency_key: str = Field(min_length=1, max_length=128)


class RunStepStatusRead(BaseModel):
    step_execution_id: str
    step_key: str
    sequence_number: int
    action: str
    attempt_number: int
    status: StepExecutionStatus
    verification_status: VerificationStatus
    error_code: str | None = None
    error_summary: str | None = None
    result_metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowRunDetailResponse(BaseModel):
    run_id: str
    workflow_version_id: str
    execution_plan_id: str
    profile_id: str
    thread_id: str
    status: WorkflowRunStatus
    plan_hash: str
    idempotency_key: str
    started_at: datetime | None = None
    completed_at: datetime | None = None
    failure_code: str | None = None
    failure_summary: str | None = None
    steps: list[RunStepStatusRead] = Field(default_factory=list)
    pending_approvals: list[HITLApprovalRead] = Field(default_factory=list)


class RunApprovalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    decision: Literal["APPROVED", "REJECTED"]
    decision_reason: str = Field(default="", max_length=500)


class RunCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    reason: str = Field(default="Cancelled by user", max_length=500)


class RunRollbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
