"""Pydantic v2 contracts for UserProfile, preferences, and EnvironmentBinding."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from backend.domain.enums import (
    BindingResourceType,
    BindingVerificationStatus,
    ProfileStatus,
)


class UserPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    output_naming_convention: str = "snake_case"
    default_output_folder_key: str = "submissions_dir"
    preferred_app_identifiers: list[str] = Field(default_factory=list)
    always_confirm_overwrites: bool = True


class UserProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=120)
    preferred_language: str = Field(default="en", min_length=2, max_length=16)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    preferences: UserPreferences = Field(default_factory=UserPreferences)


class UserProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    firebase_uid: str | None = None
    display_name: str
    preferred_language: str
    timezone: str
    preferences_json: dict
    status: ProfileStatus
    created_at: datetime
    updated_at: datetime


class EnvironmentBindingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    binding_key: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_.-]+$")
    resource_type: BindingResourceType
    local_reference: str = Field(min_length=1, max_length=512)
    display_label: str = Field(min_length=1, max_length=160)


class EnvironmentBindingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    profile_id: str
    binding_key: str
    resource_type: BindingResourceType
    display_label: str
    verification_status: BindingVerificationStatus
    last_verified_at: datetime | None
    created_at: datetime
    updated_at: datetime
