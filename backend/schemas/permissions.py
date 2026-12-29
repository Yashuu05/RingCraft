"""Permission manifest and local PermissionGrant Pydantic contracts."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.domain.enums import (
    PermissionGrantStatus,
    PermissionOperation,
    RiskLevel,
)


class PermissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resource_reference: str = Field(min_length=1, max_length=255)
    operation: PermissionOperation
    scope: str = Field(min_length=1, max_length=255)
    required: bool = True
    risk_level: RiskLevel = RiskLevel.LOW
    approval_required: bool = False
    justification: str = Field(min_length=1, max_length=500)

    @field_validator("scope")
    @classmethod
    def _reject_wildcard_root_scope(cls, value: str) -> str:
        cleaned = value.strip()
        if cleaned in {"*", "/", "\\", "C:\\", "C:/"}:
            raise ValueError("Overly broad root/wildcard permission scope is prohibited.")
        return cleaned


class PermissionManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0.0"
    requests: list[PermissionRequest] = Field(default_factory=list)


class PermissionGrantCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_version_id: str
    execution_plan_id: str | None = None
    resource_reference: str = Field(min_length=1, max_length=255)
    operation: PermissionOperation
    scope: str = Field(min_length=1, max_length=255)
    expires_at: datetime | None = None

    @field_validator("scope")
    @classmethod
    def _reject_broad_scope(cls, value: str) -> str:
        cleaned = value.strip()
        if cleaned in {"*", "/", "\\", "C:\\", "C:/"}:
            raise ValueError("Overly broad root/wildcard permission scope is prohibited.")
        return cleaned


class PermissionGrantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    profile_id: str
    workflow_version_id: str
    execution_plan_id: str | None
    resource_reference: str
    operation: PermissionOperation
    scope: str
    status: PermissionGrantStatus
    grant_fingerprint: str
    created_at: datetime
    granted_at: datetime | None
    expires_at: datetime | None
    revoked_at: datetime | None
