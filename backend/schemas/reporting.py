"""Pydantic v2 contracts for Phase 12 Post-Execution Verification, Audit Logs, Artifacts, and Bilingual Reports."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from backend.domain.enums import (
    ArtifactType,
    AuditSeverity,
    HITLApprovalStatus,
    PermissionGrantStatus,
    StepExecutionStatus,
    VerificationStatus,
    WorkflowRunStatus,
)

ReportOutcome = Literal[
    "SUCCEEDED",
    "PARTIALLY_SUCCEEDED",
    "FAILED",
    "BLOCKED",
    "CANCELLED",
    "ROLLED_BACK",
]


class ExecutionArtifactRead(BaseModel):
    id: str
    workflow_run_id: str
    step_execution_id: str | None = None
    artifact_type: ArtifactType
    display_name: str
    resource_reference: str
    content_type: str
    size_bytes: int
    checksum: str
    verification_status: VerificationStatus
    created_at: datetime


class AuditLogRead(BaseModel):
    id: str
    workflow_run_id: str | None = None
    step_execution_id: str | None = None
    event_type: str
    severity: AuditSeverity
    sequence_number: int
    message: str
    structured_metadata: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None
    created_at: datetime


class StepVerificationEvidence(BaseModel):
    step_key: str
    action: str
    step_status: StepExecutionStatus
    verification_status: VerificationStatus
    checked_paths: list[str] = Field(default_factory=list)
    missing_outputs: list[str] = Field(default_factory=list)
    invalid_archives: list[str] = Field(default_factory=list)
    checksums: dict[str, str] = Field(default_factory=dict)
    postconditions_checked: list[str] = Field(default_factory=list)
    notes: str = ""


class RunVerificationResponse(BaseModel):
    run_id: str
    run_status: WorkflowRunStatus
    outcome: ReportOutcome
    overall_verified: bool
    missing_outputs: list[str] = Field(default_factory=list)
    invalid_archives: list[str] = Field(default_factory=list)
    step_evidence: list[StepVerificationEvidence] = Field(default_factory=list)
    artifacts: list[ExecutionArtifactRead] = Field(default_factory=list)


class ReportTaskSummary(BaseModel):
    step_key: str
    action: str
    status: StepExecutionStatus
    verification_status: VerificationStatus
    duration_ms: int | None = None
    error_code: str | None = None
    error_summary: str | None = None


class ReportPermissionRecord(BaseModel):
    resource_reference: str
    operation: str
    scope: str
    status: PermissionGrantStatus


class ReportApprovalRecord(BaseModel):
    id: str
    action_type: str
    status: HITLApprovalStatus
    decision_reason: str = ""


class ExecutionReportResponse(BaseModel):
    run_id: str
    workflow_version_id: str
    execution_plan_id: str
    profile_id: str
    objective: str
    outcome: ReportOutcome
    run_status: WorkflowRunStatus
    completed_tasks: list[ReportTaskSummary] = Field(default_factory=list)
    failed_tasks: list[ReportTaskSummary] = Field(default_factory=list)
    blocked_tasks: list[ReportTaskSummary] = Field(default_factory=list)
    pending_tasks: list[ReportTaskSummary] = Field(default_factory=list)
    artifacts: list[ExecutionArtifactRead] = Field(default_factory=list)
    permissions: list[ReportPermissionRecord] = Field(default_factory=list)
    approvals: list[ReportApprovalRecord] = Field(default_factory=list)
    verification_evidence: list[StepVerificationEvidence] = Field(default_factory=list)
    missing_outputs: list[str] = Field(default_factory=list)
    invalid_archives: list[str] = Field(default_factory=list)
    execution_duration_ms: int = 0
    rollback_available: bool = False
    summary_en: str
    summary_hi: str
