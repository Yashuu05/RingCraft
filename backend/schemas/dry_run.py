"""Pydantic v2 contracts for Phase 10 Dry-Run Preview, Permission Consent, and Plan Approval."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.domain.enums import ExecutionPlanStatus, PermissionOperation, RiskLevel
from backend.schemas.permissions import PermissionGrantRead


class DryRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    execution_plan_id: str


class DryRunStepPreview(BaseModel):
    step_key: str
    sequence_number: int
    action: str
    dependency_keys: list[str]
    affected_paths: list[str]
    planned_destinations: list[str]
    required_permissions: list[str]
    risk_level: RiskLevel
    approval_required: bool
    policy_status: Literal["READY", "MISSING_CONSENT", "BLOCKED"]
    reason_code: str
    message: str
    rollback_supported: bool


class DryRunPreviewResponse(BaseModel):
    execution_plan_id: str
    workflow_version_id: str
    plan_revision: int
    plan_hash: str
    plan_status: ExecutionPlanStatus
    environment_fingerprint: str
    environment_changed: bool
    can_approve: bool
    steps: list[DryRunStepPreview]
    expected_outputs: list[dict[str, Any]]
    required_permissions: list[dict[str, Any]]
    missing_permissions: list[dict[str, Any]]
    blocked_actions: list[str]
    approval_required_steps: list[str]
    rollback_available: bool


class PermissionConsentItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resource_reference: str = Field(min_length=1, max_length=255)
    operation: PermissionOperation
    scope: str = Field(min_length=1, max_length=255)
    decision: Literal["GRANTED", "DENIED"]
    expires_at: datetime | None = None


class PermissionConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    execution_plan_id: str
    expected_plan_hash: str = Field(min_length=64, max_length=64)
    decisions: list[PermissionConsentItem] = Field(min_length=1)


class PermissionConsentResponse(BaseModel):
    execution_plan_id: str
    plan_hash: str
    granted_count: int
    denied_count: int
    grants: list[PermissionGrantRead]


class PlanApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    execution_plan_id: str
    expected_plan_hash: str = Field(min_length=64, max_length=64)


class PlanApprovalResponse(BaseModel):
    execution_plan_id: str
    plan_hash: str
    status: ExecutionPlanStatus
    approved_at: datetime | None


class PlanGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str = Field(min_length=1, max_length=128)
    goal: str = Field(min_length=3, max_length=2000)
    required_inputs: list[str] = Field(default_factory=list)
    requested_paths: list[str] = Field(default_factory=list)

    @field_validator("goal")
    @classmethod
    def _validate_goal(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Goal must contain at least 3 non-whitespace characters.")
        return cleaned


class PlanGenerateScanSummary(BaseModel):
    summary: str = ""
    available_inputs: list[str] = Field(default_factory=list)
    discovered_files: list[str] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    ambiguous_inputs: list[str] = Field(default_factory=list)
    blocked_sensitive_count: int = 0


class ClarificationCandidateSchema(BaseModel):
    binding_key: str
    relative_path: str
    name: str
    confidence: float
    match_reason: str


class ClarificationItemSchema(BaseModel):
    input_name: str
    status: Literal["FOUND", "MISSING", "AMBIGUOUS"]
    evidence: str = ""
    candidates: list[ClarificationCandidateSchema] = Field(default_factory=list)


class PlanGenerateResponse(BaseModel):
    status: Literal["planned", "clarification_required"]
    profile_id: str
    workflow_id: str | None = None
    workflow_version_id: str | None = None
    execution_plan_id: str | None = None
    plan_hash: str | None = None
    plan_status: ExecutionPlanStatus | None = None
    superseded_plan_id: str | None = None
    plan_revision: int | None = None
    step_count: int = 0
    required_permissions_count: int = 0
    scan_summary: PlanGenerateScanSummary
    clarification_requirements: list[str] = Field(default_factory=list)
    clarification_items: list[ClarificationItemSchema] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class PlanClarifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str = Field(min_length=1, max_length=128)
    goal: str = Field(min_length=3, max_length=2000)
    required_inputs: list[str] = Field(default_factory=list)
    requested_paths: list[str] = Field(default_factory=list)
    clarifications: dict[str, str] = Field(min_length=1)

    @field_validator("goal")
    @classmethod
    def _validate_clarify_goal(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Goal must contain at least 3 non-whitespace characters.")
        return cleaned


class PlanReplanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str = Field(min_length=1, max_length=128)
    execution_plan_id: str = Field(min_length=1, max_length=128)
    resolution_strategy: Literal["adapt_destination", "rescan_bindings", "select_candidate"] = "adapt_destination"
    clarifications: dict[str, str] = Field(default_factory=dict)
    replan_attempt: int = Field(default=1, ge=1, le=5)
