"""HITLApproval Pydantic v2 contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.domain.enums import ApprovalType, HITLApprovalStatus, RiskLevel


class HITLApprovalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_run_id: str
    step_execution_id: str | None = None
    approval_type: ApprovalType
    action_fingerprint: str = Field(min_length=64, max_length=64)
    plan_hash: str = Field(min_length=64, max_length=64)
    request_summary: str = Field(min_length=1, max_length=1000)
    risk_level: RiskLevel = RiskLevel.HIGH
    expires_at: datetime | None = None


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["APPROVED", "REJECTED"]
    decision_reason: str = Field(default="", max_length=500)


class HITLApprovalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    step_execution_id: str | None
    profile_id: str
    approval_type: ApprovalType
    action_fingerprint: str
    plan_hash: str
    request_summary: str
    risk_level: RiskLevel
    status: HITLApprovalStatus
    requested_at: datetime
    expires_at: datetime | None
    decided_at: datetime | None
    decision_reason: str | None
