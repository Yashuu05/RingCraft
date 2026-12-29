"""Pydantic v2 contracts for WorkflowDefinition, WorkflowVersion, and PortableWorkflowDefinition."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.domain.enums import WorkflowSource, WorkflowStatus

_ABS_WIN_PATH_RE = re.compile(r"^[a-zA-Z]:[\\/]")


class PortableWorkflowDefinition(BaseModel):
    """Internal RingCraft portable workflow contract (excludes local paths, tokens, and grants)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="1.0.0", min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=160)
    description: str = ""
    category: str = "general"
    goal_template: str = Field(min_length=1)
    required_binding_keys: list[str] = Field(default_factory=list)
    steps_template: list[dict[str, Any]] = Field(default_factory=list)
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    permission_manifest: dict[str, Any] = Field(default_factory=dict)
    supported_languages: list[str] = Field(default_factory=lambda: ["en"])

    @field_validator("required_binding_keys")
    @classmethod
    def _reject_absolute_paths(cls, keys: list[str]) -> list[str]:
        for key in keys:
            if _ABS_WIN_PATH_RE.match(key) or key.startswith("/") or key.startswith("\\\\"):
                raise ValueError("Portable workflow must use symbolic binding keys, not absolute paths.")
        return keys


class WorkflowCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    description: str = ""
    category: str = Field(default="general", max_length=80)
    source: WorkflowSource = WorkflowSource.USER_CREATED


class WorkflowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_profile_id: str
    name: str
    description: str
    category: str
    source: WorkflowSource
    status: WorkflowStatus
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class WorkflowVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="1.0.0", max_length=32)
    goal_template: str = Field(min_length=1)
    workflow_definition: dict[str, Any]
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    permission_manifest: dict[str, Any] = Field(default_factory=dict)
    supported_languages: list[str] = Field(default_factory=lambda: ["en"])


class WorkflowVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_id: str
    version_number: int
    schema_version: str
    goal_template: str
    workflow_definition: dict[str, Any]
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    permission_manifest: dict[str, Any]
    supported_languages: list[str]
    content_hash: str
    created_at: datetime
    created_by_profile_id: str
