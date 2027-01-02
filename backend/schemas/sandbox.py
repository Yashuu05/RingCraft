"""Synthetic sandbox generation request and response schemas."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


ScenarioType = Literal["normal", "mutated", "security"]


class SandboxGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario: ScenarioType = Field(
        default="normal",
        description="Synthetic workspace scenario to generate",
    )
    profile_id: str | None = Field(
        default=None,
        description="Optional local UserProfile ID to automatically register environment bindings for",
    )
    bind_as: str = Field(
        default="workspace",
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_.-]+$",
        description="Primary EnvironmentBinding key to register when profile_id is supplied",
    )


class RegisteredSandboxBinding(BaseModel):
    binding_id: str
    binding_key: str
    display_label: str
    resource_type: str
    verification_status: str


class SandboxGenerateResponse(BaseModel):
    sandbox_id: str
    scenario: ScenarioType
    status: Literal["created"] = "created"
    entry_count: int = Field(ge=0)
    workspace_label: str = ""
    registered_bindings: list[RegisteredSandboxBinding] = Field(default_factory=list)
