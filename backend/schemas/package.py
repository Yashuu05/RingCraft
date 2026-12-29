"""Internal RingCraft WorkflowPackage metadata contracts (not an official Rings schema)."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from backend.domain.enums import PackageValidationStatus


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
