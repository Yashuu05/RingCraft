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


class SandboxGenerateResponse(BaseModel):
    sandbox_id: str
    scenario: ScenarioType
    status: Literal["created"] = "created"
    entry_count: int = Field(ge=0)
