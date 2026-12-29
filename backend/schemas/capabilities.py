"""API capability discovery response schemas."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel


CapabilityState = Literal["available", "not_available", "disabled", "blocked"]


class CapabilitiesMap(BaseModel):
    synthetic_sandbox: CapabilityState
    local_database: CapabilityState
    domain_persistence: CapabilityState
    workflow_versioning_foundation: CapabilityState
    execution_plan_persistence: CapabilityState
    approval_persistence: CapabilityState
    workflow_creation: CapabilityState
    dry_run: CapabilityState
    workflow_execution: CapabilityState
    human_approval: CapabilityState
    rollback: CapabilityState
    package_import: CapabilityState
    package_export: CapabilityState
    rings_integration: CapabilityState


class CapabilitiesResponse(BaseModel):
    api_version: str = "v1"
    execution_enabled: bool = False
    capabilities: CapabilitiesMap
    supported_product_languages: list[str]
    implemented_api_languages: list[str]
