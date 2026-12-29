"""Capability discovery endpoint reflecting actual Phase 04 mode & feature status."""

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
    is_local_or_test = settings.APP_MODE in ("LOCAL", "TEST")
    cloud_ready = settings.FIREBASE_ENABLED and settings.FIREBASE_AUTH_ENABLED and settings.FIREBASE_FIRESTORE_ENABLED

    return CapabilitiesResponse(
        api_version="v1",
        app_mode=settings.APP_MODE,
        execution_enabled=is_local_or_test,
        capabilities=CapabilitiesMap(
            synthetic_sandbox="available" if is_local_or_test else "disabled",
            local_database="available" if is_local_or_test else "disabled",
            domain_persistence="available" if is_local_or_test else "disabled",
            workflow_versioning_foundation="available",
            execution_plan_persistence="available" if is_local_or_test else "disabled",
            approval_persistence="available" if is_local_or_test else "disabled",
            local_domain_persistence="available" if is_local_or_test else "disabled",
            local_execution="available" if is_local_or_test else "disabled",
            deterministic_policy_engine="available",
            filesystem_scope_validation="available",
            permission_evaluation="available",
            plan_integrity_validation="available",
            approval_policy_evaluation="available",
            guarded_tool_execution="available",
            rollback_execution="available",
            firebase_authentication="available" if (settings.FIREBASE_ENABLED and settings.FIREBASE_AUTH_ENABLED) else "not_available",
            cloud_profiles="available" if cloud_ready else "not_available",
            cloud_workflow_library="available" if cloud_ready else "not_available",
            cloud_workflow_versioning="available" if cloud_ready else "not_available",
            cloud_publication="available" if cloud_ready else "not_available",
            firebase_storage="available" if settings.FIREBASE_STORAGE_ENABLED else "not_available",
            workflow_creation="available" if cloud_ready else "not_available",
            dry_run="available" if is_local_or_test else "disabled",
            workflow_execution="available" if is_local_or_test else "disabled",
            human_approval="available" if is_local_or_test else "disabled",
            rollback="available" if is_local_or_test else "disabled",
            package_import="available" if is_local_or_test else "disabled",
            package_export="available" if is_local_or_test else "disabled",
            rings_integration="available" if settings.RINGS_ENABLED else "blocked",
        ),
        supported_product_languages=["en", "hi"],
        implemented_api_languages=["en", "hi"] if is_local_or_test else ["en"],
    )
