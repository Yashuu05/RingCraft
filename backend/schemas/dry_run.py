"""Pydantic v2 contracts for Phase 10 Dry-Run Preview, Permission Consent, and Plan Approval."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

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
