"""Internal RingCraft WorkflowPackage & .ringflow portability contracts (not an official Rings schema)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.domain.enums import PackageValidationStatus
from backend.schemas.cloud import _assert_cloud_safe_value
from backend.schemas.workflow import PortableWorkflowDefinition


class WorkflowPackageMetadataCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_version_id: str
    package_schema_version: str = "1.0.0"
    package_name: str = Field(min_length=1, max_length=160)
    package_format: str = Field(default="ringcraft_internal", max_length=64)
    package_checksum: str = Field(min_length=64, max_length=64)
    package_size_bytes: int = Field(ge=0)
    storage_reference: str = Field(default="", max_length=512)
    source_type: str = Field(default="LOCAL", max_length=32)


class WorkflowPackageMetadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_version_id: str
    package_schema_version: str
    package_name: str
    package_format: str
    package_checksum: str
    package_size_bytes: int
    source_type: str
    validation_status: PackageValidationStatus
    created_at: datetime
    imported_at: datetime | None


class RingflowPackageManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    package_format: Literal["ringcraft_internal"] = "ringcraft_internal"
    package_schema_version: Literal["1.0.0"] = "1.0.0"
    package_name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)
    category: str = Field(default="general", min_length=1, max_length=64)
    exported_at: datetime
    content_checksum: str = Field(min_length=64, max_length=64)
    supported_tools: list[str] = Field(default_factory=list)
    required_binding_keys: list[str] = Field(default_factory=list)
    required_inputs: list[str] = Field(default_factory=list)
    expected_outputs: list[dict[str, Any]] = Field(default_factory=list)
    permission_manifest: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_safe_manifest(self) -> "RingflowPackageManifest":
        _assert_cloud_safe_value(self.model_dump(mode="json"), "manifest")
        return self


class RingflowPackagePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    portable_definition: PortableWorkflowDefinition
    required_inputs: list[str] = Field(default_factory=list)
    expected_outputs: list[dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_safe_payload(self) -> "RingflowPackagePayload":
        _assert_cloud_safe_value(self.model_dump(mode="json"), "workflow")
        return self


class PackageExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    workflow_version_id: str
    package_name: str | None = Field(default=None, min_length=1, max_length=160)


class PackageExportResponse(BaseModel):
    package_id: str
    workflow_version_id: str
    package_name: str
    package_format: str = "ringcraft_internal"
    package_schema_version: str = "1.0.0"
    package_checksum: str
    package_size_bytes: int
    package_base64: str


class PackageImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    package_base64: str = Field(min_length=1)
    source_type: Literal["LOCAL", "CLOUD"] = "LOCAL"


class PackageImportResponse(BaseModel):
    package_id: str
    workflow_id: str
    workflow_version_id: str
    workflow_name: str
    package_checksum: str
    validation_status: PackageValidationStatus
    required_binding_keys: list[str] = Field(default_factory=list)
    required_permissions_count: int = 0
    inherited_permissions_count: int = 0


class PackageInstallRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    workflow_version_id: str
    goal_override: str | None = Field(default=None, max_length=1000)


class PackageInstallResponse(BaseModel):
    status: Literal["planned", "clarification_required", "rejected"]
    workflow_version_id: str
    execution_plan_id: str | None = None
    plan_hash: str | None = None
    missing_bindings: list[str] = Field(default_factory=list)
    clarification_requirements: list[str] = Field(default_factory=list)
    requires_fresh_consent: bool = True
    inherited_permissions_count: int = 0
    errors: list[str] = Field(default_factory=list)
