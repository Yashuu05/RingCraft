"""Authenticated local API routes for UserProfile and ExecutionPlan listing."""

from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.api_security import require_local_api_auth
from backend.core.lifecycle import get_db
from backend.models.execution_plan import ExecutionPlan
from backend.repositories import UserProfileRepository
from backend.schemas.profile import UserProfileCreate, UserProfileRead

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
