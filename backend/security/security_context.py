"""Trusted server-side SecurityContext constructed from verified DB state (never raw client/LLM inputs)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TrustedResourceBinding(BaseModel):
    """Verified local resource root bound to a profile's EnvironmentBinding."""

    model_config = ConfigDict(frozen=True)

    binding_key: str
    local_root_path: str
    resource_type: str = "DIRECTORY"


class SecurityContext(BaseModel):
    """Authoritative security context passed to DeterministicPolicyEngine."""

    model_config = ConfigDict(frozen=True)

    application_mode: Literal["LOCAL", "CLOUD", "TEST"] = "LOCAL"
    authenticated_local_profile_id: str
    workflow_version_id: str
    execution_plan_id: str | None = None
    plan_hash: str | None = None
    workflow_run_id: str | None = None
    step_key: str | None = None
    action_fingerprint: str | None = None
    allowed_resource_bindings: dict[str, TrustedResourceBinding] = Field(default_factory=dict)
    approved_scope_references: tuple[str, ...] = Field(default_factory=tuple)
    policy_version: str = "1.0.0"
    request_id: str | None = None
    firebase_uid_only: bool = False
