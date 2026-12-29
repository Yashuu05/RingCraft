"""Typed security decision contracts, reason codes, and policy configuration."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.domain.enums import RiskLevel, StrEnum
from backend.domain.identifiers import new_uuid, utc_now


class PolicyDecisionType(StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"


class EvaluationMode(StrEnum):
    PLANNING_ASSESSMENT = "PLANNING_ASSESSMENT"
    EXECUTION_AUTHORIZATION = "EXECUTION_AUTHORIZATION"


class PolicyReasonCode(StrEnum):
    POLICY_ALLOWED = "POLICY_ALLOWED"
    EXECUTION_DISABLED = "EXECUTION_DISABLED"
    INVALID_SECURITY_CONTEXT = "INVALID_SECURITY_CONTEXT"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    INVALID_ACTION_PARAMETERS = "INVALID_ACTION_PARAMETERS"
    PATH_OUTSIDE_ALLOWED_SCOPE = "PATH_OUTSIDE_ALLOWED_SCOPE"
    PATH_TRAVERSAL_DETECTED = "PATH_TRAVERSAL_DETECTED"
    INVALID_PATH = "INVALID_PATH"
    UNC_PATH_BLOCKED = "UNC_PATH_BLOCKED"
    DEVICE_PATH_BLOCKED = "DEVICE_PATH_BLOCKED"
    SYMLINK_BLOCKED = "SYMLINK_BLOCKED"
    REPARSE_POINT_BLOCKED = "REPARSE_POINT_BLOCKED"
    SENSITIVE_RESOURCE_BLOCKED = "SENSITIVE_RESOURCE_BLOCKED"
    OVERWRITE_BLOCKED = "OVERWRITE_BLOCKED"
    PERMISSION_MISSING = "PERMISSION_MISSING"
    PERMISSION_EXPIRED = "PERMISSION_EXPIRED"
    PERMISSION_REVOKED = "PERMISSION_REVOKED"
    PERMISSION_SCOPE_MISMATCH = "PERMISSION_SCOPE_MISMATCH"
    MANIFEST_SCOPE_MISMATCH = "MANIFEST_SCOPE_MISMATCH"
    PLAN_HASH_MISMATCH = "PLAN_HASH_MISMATCH"
    ACTION_FINGERPRINT_MISMATCH = "ACTION_FINGERPRINT_MISMATCH"
    PLAN_NOT_APPROVED = "PLAN_NOT_APPROVED"
    PLAN_EXPIRED = "PLAN_EXPIRED"
    PLAN_SUPERSEDED = "PLAN_SUPERSEDED"
    CROSS_PROFILE_ACCESS = "CROSS_PROFILE_ACCESS"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    APPROVAL_EXPIRED = "APPROVAL_EXPIRED"
    APPROVAL_REJECTED = "APPROVAL_REJECTED"
    APPROVAL_MISMATCH = "APPROVAL_MISMATCH"
    RECURSIVE_SCOPE_VIOLATION = "RECURSIVE_SCOPE_VIOLATION"
    RESOURCE_LIMIT_EXCEEDED = "RESOURCE_LIMIT_EXCEEDED"
    CLOUD_EXECUTION_BLOCKED = "CLOUD_EXECUTION_BLOCKED"
    POLICY_EVALUATION_FAILED = "POLICY_EVALUATION_FAILED"


class SecurityPolicyConfig(BaseModel):
    """Conservative server-owned security policy configuration."""

    model_config = ConfigDict(frozen=True)

    policy_version: str = "1.0.0"
    max_recursive_depth: int = 10
    max_inspected_entries: int = 1000
    max_aggregate_size_bytes: int = 50 * 1024 * 1024  # 50 MiB
    allow_symlinks: bool = False
    allow_junctions: bool = False
    allow_overwrite: bool = False
    protected_directory_names: tuple[str, ...] = (
        ".git",
        ".venv",
        ".rings_undo",
        "runtime_data",
        "credentials",
        ".ssh",
        ".aws",
    )


class PathValidationResult(BaseModel):
    """Structured result returned by PathPolicyGuard (never exposed raw in public cloud responses)."""

    decision: PolicyDecisionType
    reason_code: PolicyReasonCode
    message: str
    canonical_path: str | None = None
    binding_key: str | None = None
    scope_verified: bool = False
    sensitive_blocked: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class RecursiveValidationResult(BaseModel):
    decision: PolicyDecisionType
    reason_code: PolicyReasonCode
    message: str
    inspected_entries: int = 0
    total_size_bytes: int = 0
    max_depth_reached: int = 0
    blocked_entries_count: int = 0


class ProposedAction(BaseModel):
    """Typed action proposal evaluated by DeterministicPolicyEngine."""

    model_config = ConfigDict(extra="forbid")

    action_identifier: str = Field(min_length=1, max_length=80)
    step_key: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    resource_references: list[str] = Field(default_factory=list)
    expected_action_fingerprint: str | None = None


class PolicyDecision(BaseModel):
    """Structured deterministic policy decision (not a reusable bearer token or execution proof)."""

    decision_id: str = Field(default_factory=new_uuid)
    decision: PolicyDecisionType
    reason_code: PolicyReasonCode
    message: str
    risk_level: RiskLevel
    action_identifier: str
    profile_id: str | None = None
    workflow_version_id: str | None = None
    execution_plan_id: str | None = None
    plan_hash: str | None = None
    step_key: str | None = None
    action_fingerprint: str | None = None
    required_permissions: list[str] = Field(default_factory=list)
    approval_required: bool = False
    evaluated_at: datetime = Field(default_factory=utc_now)
    policy_version: str = "1.0.0"
