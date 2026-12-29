"""WorkflowRun and StepExecution Pydantic v2 contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.domain.enums import (
    StepExecutionStatus,
    VerificationStatus,
    WorkflowRunStatus,
)


class WorkflowRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_version_id: str
    execution_plan_id: str
    idempotency_key: str = Field(min_length=1, max_length=128)


class WorkflowRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_version_id: str
    execution_plan_id: str
    profile_id: str
    thread_id: str
    status: WorkflowRunStatus
    idempotency_key: str
    plan_hash: str
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    failure_code: str | None
    failure_summary: str | None


class StepExecutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    execution_plan_step_id: str
    attempt_number: int
    status: StepExecutionStatus
    started_at: datetime | None
    completed_at: datetime | None
    duration_ms: int | None
    result_metadata: dict[str, Any]
    error_code: str | None
    error_summary: str | None
    verification_status: VerificationStatus
    idempotency_key: str
