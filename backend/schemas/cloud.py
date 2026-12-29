"""Cloud-safe Pydantic v2 contracts for Firebase profiles, workflows, and versions."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.schemas.workflow import PortableWorkflowDefinition

_ABS_WIN_RE = re.compile(r"^[a-zA-Z]:[\\/]")
_UNC_RE = re.compile(r"^\\\\[^\\]+\\")
_FORBIDDEN_NESTED_KEYS = {
    "private_key",
    "private_key_id",
    "client_email",
    "api_key",
    "local_reference",
    "permission_grants",
    "hitl_approvals",
    "audit_logs",
    "rollback_snapshots",
    "transaction_journal_entries",
    "service_account",
}

CloudWorkflowVisibility = Literal["PRIVATE", "PUBLIC"]
CloudPublicationStatus = Literal["DRAFT", "PUBLISHED", "ARCHIVED"]


def _assert_cloud_safe_value(value: Any, path: str = "root") -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            key_str = str(k).lower()
            if key_str in _FORBIDDEN_NESTED_KEYS:
                raise ValueError(f"Forbidden field '{k}' at '{path}' is not allowed in cloud storage.")
            _assert_cloud_safe_value(v, f"{path}.{k}")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _assert_cloud_safe_value(item, f"{path}[{idx}]")
    elif isinstance(value, str):
        if _ABS_WIN_RE.match(value) or _UNC_RE.match(value) or value.startswith("/Users/") or value.startswith("/home/"):
            raise ValueError(f"Absolute local path detected at '{path}'; use symbolic binding references.")


class CloudPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preferred_language: Literal["en", "hi"] = "en"
    theme: Literal["light", "dark", "system"] = "system"
    output_naming_preference: str = Field(default="snake_case", max_length=64)
    workflow_category_preference: str = Field(default="general", max_length=64)


class CloudProfileRead(BaseModel):
    uid: str
    display_name: str
    photo_url: str | None = None
    preferred_language: str = "en"
    account_status: Literal["ACTIVE", "DISABLED"] = "ACTIVE"
    preferences: CloudPreferences
    schema_version: str = "1.0.0"
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CloudProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    preferences: CloudPreferences | None = None


class CloudWorkflowCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)
    category: str = Field(default="general", min_length=1, max_length=64)


class CloudWorkflowUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, min_length=1, max_length=64)
    publication_status: CloudPublicationStatus | None = None


class CloudWorkflowRead(BaseModel):
    workflow_id: str
    owner_uid: str
    name: str
    description: str
    category: str
    visibility: CloudWorkflowVisibility = "PRIVATE"
    publication_status: CloudPublicationStatus = "DRAFT"
    latest_version_id: str | None = None
    latest_version_number: int = 0
    schema_version: str = "1.0.0"
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CloudWorkflowVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0.0"] = "1.0.0"
    portable_definition: PortableWorkflowDefinition
    permission_manifest: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_cloud_safety(self) -> "CloudWorkflowVersionCreate":
        _assert_cloud_safe_value(self.portable_definition.model_dump(), "portable_definition")
        _assert_cloud_safe_value(self.permission_manifest, "permission_manifest")
        return self


class CloudWorkflowVersionRead(BaseModel):
    version_id: str
    workflow_id: str
    version_number: int
    schema_version: str
    portable_definition: PortableWorkflowDefinition
    permission_manifest: dict[str, Any]
    content_hash: str
    created_by_uid: str
    created_at: datetime | None = None


class CloudWorkflowLibraryEntry(BaseModel):
    workflow_id: str
    version_id: str
    source: str
    added_at: datetime | None = None


class CloudStatusResponse(BaseModel):
    app_mode: Literal["LOCAL", "CLOUD", "TEST"]
    sdk_installed: bool
    firebase_enabled: bool
    project_id_configured: bool
    app_initialized: bool
    auth_enabled: bool
    firestore_enabled: bool
    storage_enabled: bool
    auth_verification_status: str
    firestore_verification_status: str
    storage_verification_status: str
