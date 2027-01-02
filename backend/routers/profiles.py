"""Authenticated local API routes for UserProfile and ExecutionPlan listing."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, Header, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.api_security import require_local_api_auth
from backend.core.exceptions import RingCraftAPIError
from backend.core.lifecycle import get_db
from backend.domain.enums import BindingResourceType, ProfileStatus
from backend.models.execution_plan import ExecutionPlan
from backend.repositories import (
    EnvironmentBindingRepository,
    UserProfileRepository,
    WorkflowRepository,
    WorkflowVersionRepository,
)
from backend.domain.exceptions import DuplicateEntityError
from backend.schemas.profile import (
    EnvironmentBindingCreate,
    EnvironmentBindingRead,
    UserProfileCreate,
    UserProfileRead,
)
from backend.security.contracts import PolicyDecisionType
from backend.security.path_policy import PathPolicyGuard
from backend.security.security_context import TrustedResourceBinding

router = APIRouter(
    prefix="/profiles",
    tags=["Local Profiles & Plans"],
    dependencies=[Depends(require_local_api_auth)],
)


class ExecutionPlanSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_version_id: str
    profile_id: str
    plan_revision: int
    plan_hash: str
    status: str
    created_at: datetime


class LocalWorkflowVersionSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    version_number: int
    goal_template: str
    schema_version: str
    content_hash: str
    created_at: datetime


class LocalWorkflowSummaryRead(BaseModel):
    id: str
    name: str
    description: str
    category: str
    source: str
    status: str
    created_at: datetime
    updated_at: datetime
    versions: list[LocalWorkflowVersionSummaryRead] = []


@router.get("", response_model=list[UserProfileRead], summary="List local user profiles")
def list_local_profiles(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[UserProfileRead]:
    rows = UserProfileRepository(db).list_profiles(limit=limit, offset=offset)
    return [UserProfileRead.model_validate(r) for r in rows]


@router.post(
    "",
    response_model=UserProfileRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a local user profile",
)
def create_local_profile(
    payload: UserProfileCreate,
    db: Session = Depends(get_db),
) -> UserProfileRead:
    row = UserProfileRepository(db).create(
        display_name=payload.display_name,
        preferred_language=payload.preferred_language,
        timezone=payload.timezone,
        preferences_json=payload.preferences.model_dump(),
    )
    return UserProfileRead.model_validate(row)


@router.get(
    "/{profile_id}/plans",
    response_model=list[ExecutionPlanSummaryRead],
    summary="List execution plans for a local profile",
)
def list_profile_plans(
    profile_id: str,
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[ExecutionPlanSummaryRead]:
    stmt = (
        select(ExecutionPlan)
        .where(ExecutionPlan.profile_id == profile_id)
        .order_by(ExecutionPlan.created_at.desc())
        .limit(limit)
    )
    rows = list(db.scalars(stmt))
    return [ExecutionPlanSummaryRead.model_validate(r) for r in rows]


def _require_owned_active_profile(
    db: Session,
    profile_id: str,
    x_ringcraft_profile_id: str | None,
):
    profile = UserProfileRepository(db).get_by_id(profile_id)
    if profile is None:
        raise RingCraftAPIError(
            code="PROFILE_NOT_FOUND",
            message="User profile was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if profile.status != ProfileStatus.ACTIVE:
        raise RingCraftAPIError(
            code="PROFILE_UNAUTHORIZED",
            message="User profile is disabled or unauthorized.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if x_ringcraft_profile_id is not None and x_ringcraft_profile_id.strip() != profile.id:
        raise RingCraftAPIError(
            code="PROFILE_UNAUTHORIZED",
            message="Authenticated profile does not own the requested profile.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return profile


@router.get(
    "/{profile_id}/bindings",
    response_model=list[EnvironmentBindingRead],
    summary="List environment bindings for a local profile",
)
def list_profile_bindings(
    profile_id: str,
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    x_ringcraft_profile_id: str | None = Header(default=None, alias="X-RingCraft-Profile-Id"),
) -> list[EnvironmentBindingRead]:
    profile = _require_owned_active_profile(db, profile_id, x_ringcraft_profile_id)
    rows = EnvironmentBindingRepository(db).list_by_profile(profile.id, limit=limit)
    return [EnvironmentBindingRead.model_validate(r) for r in rows]


@router.post(
    "/{profile_id}/bindings",
    response_model=EnvironmentBindingRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a validated environment binding for a local profile",
)
def create_profile_binding(
    profile_id: str,
    payload: EnvironmentBindingCreate,
    db: Session = Depends(get_db),
    x_ringcraft_profile_id: str | None = Header(default=None, alias="X-RingCraft-Profile-Id"),
) -> EnvironmentBindingRead:
    profile = _require_owned_active_profile(db, profile_id, x_ringcraft_profile_id)

    raw_ref = payload.local_reference.strip()
    guard = PathPolicyGuard()
    if payload.resource_type in (BindingResourceType.DIRECTORY, BindingResourceType.FILE):
        candidate_binding = TrustedResourceBinding(
            binding_key=payload.binding_key,
            local_root_path=raw_ref,
            resource_type=payload.resource_type.value,
        )
        validation = guard.validate_against_bindings(
            raw_ref,
            {payload.binding_key: candidate_binding},
            must_exist=True,
            must_be_dir=(payload.resource_type == BindingResourceType.DIRECTORY),
        )
        if validation.decision != PolicyDecisionType.ALLOW:
            raise RingCraftAPIError(
                code="INVALID_ENVIRONMENT_PATH",
                message=validation.message,
                status_code=getattr(
                    status,
                    "HTTP_422_UNPROCESSABLE_CONTENT",
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                ),
            )
        normalized_ref = str(Path(raw_ref).resolve(strict=False))
        if payload.resource_type == BindingResourceType.FILE and not Path(normalized_ref).is_file():
            raise RingCraftAPIError(
                code="INVALID_ENVIRONMENT_PATH",
                message="Target path must be an existing file for FILE bindings.",
                status_code=getattr(
                    status,
                    "HTTP_422_UNPROCESSABLE_CONTENT",
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                ),
            )
    else:
        lex_err = guard._lexical_check(raw_ref)
        if lex_err is not None:
            raise RingCraftAPIError(
                code="INVALID_ENVIRONMENT_PATH",
                message=lex_err[1],
                status_code=getattr(
                    status,
                    "HTTP_422_UNPROCESSABLE_CONTENT",
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                ),
            )
        normalized_ref = raw_ref

    try:
        binding = EnvironmentBindingRepository(db).create(
            profile_id=profile.id,
            binding_key=payload.binding_key,
            resource_type=payload.resource_type,
            local_reference=normalized_ref,
            display_label=payload.display_label.strip(),
        )
    except DuplicateEntityError as exc:
        raise RingCraftAPIError(
            code="DUPLICATE_BINDING",
            message=str(exc),
            status_code=status.HTTP_409_CONFLICT,
        ) from exc

    return EnvironmentBindingRead.model_validate(binding)


@router.get(
    "/{profile_id}/workflows",
    response_model=list[LocalWorkflowSummaryRead],
    summary="List local workflow definitions and versions owned by a profile",
)
def list_profile_workflows(
    profile_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    x_ringcraft_profile_id: str | None = Header(default=None, alias="X-RingCraft-Profile-Id"),
) -> list[LocalWorkflowSummaryRead]:
    profile = _require_owned_active_profile(db, profile_id, x_ringcraft_profile_id)
    wf_rows = WorkflowRepository(db).list_by_owner(profile.id, limit=limit, offset=offset)
    ver_repo = WorkflowVersionRepository(db)
    results: list[LocalWorkflowSummaryRead] = []
    for wf in wf_rows:
        versions = ver_repo.list_versions(wf.id)
        results.append(
            LocalWorkflowSummaryRead(
                id=wf.id,
                name=wf.name,
                description=wf.description,
                category=wf.category,
                source=wf.source,
                status=wf.status,
                created_at=wf.created_at,
                updated_at=wf.updated_at,
                versions=[LocalWorkflowVersionSummaryRead.model_validate(v) for v in versions],
            )
        )
    return results
