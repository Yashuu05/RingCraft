"""Capability discovery endpoint reflecting actual Phase 03 implementation status."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.core.config import Settings, get_settings
from backend.schemas.capabilities import CapabilitiesMap, CapabilitiesResponse

router = APIRouter()


@router.get(
    "/capabilities",
    response_model=CapabilitiesResponse,
    summary="Discover implemented API capabilities",
)
def get_capabilities(settings: Settings = Depends(get_settings)) -> CapabilitiesResponse:
    return CapabilitiesResponse(
        api_version="v1",
        execution_enabled=False,
        capabilities=CapabilitiesMap(
            synthetic_sandbox="available",
            local_database="available",
            domain_persistence="available",
            workflow_versioning_foundation="available",
            execution_plan_persistence="available",
            approval_persistence="available",
            workflow_creation="not_available",
            dry_run="not_available",
            workflow_execution="disabled",
            human_approval="not_available",
            rollback="not_available",
            package_import="not_available",
            package_export="not_available",
            rings_integration="available" if settings.RINGS_ENABLED else "blocked",
        ),
        supported_product_languages=["en", "hi"],
        implemented_api_languages=["en"],
    )
