"""Repositories for UserProfile and EnvironmentBinding."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.domain.enums import BindingResourceType, ProfileStatus
from backend.domain.exceptions import DuplicateEntityError, EntityNotFoundError
from backend.domain.identifiers import new_uuid
from backend.models.environment_binding import EnvironmentBinding
from backend.models.user_profile import UserProfile


class UserProfileRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(
        self,
        *,
        display_name: str,
        preferred_language: str = "en",
        timezone: str = "UTC",
        preferences_json: dict | None = None,
    ) -> UserProfile:
        profile = UserProfile(
            id=new_uuid(),
            display_name=display_name,
            preferred_language=preferred_language,
            timezone=timezone,
            preferences_json=preferences_json or {},
            status=ProfileStatus.ACTIVE.value,
        )
        self.session.add(profile)
        self.session.flush()
        return profile

    def get_by_id(self, profile_id: str) -> UserProfile | None:
        return self.session.get(UserProfile, profile_id)

    def require_by_id(self, profile_id: str) -> UserProfile:
        profile = self.get_by_id(profile_id)
        if profile is None:
            raise EntityNotFoundError(f"UserProfile '{profile_id}' not found.")
        return profile

    def list_profiles(self, *, limit: int = 50, offset: int = 0) -> list[UserProfile]:
        stmt = select(UserProfile).order_by(UserProfile.created_at.desc()).limit(limit).offset(offset)
        return list(self.session.scalars(stmt))

    def get_by_firebase_uid(self, firebase_uid: str) -> UserProfile | None:
        stmt = select(UserProfile).where(UserProfile.firebase_uid == firebase_uid)
        return self.session.scalar(stmt)

    def link_firebase_uid(
        self,
        *,
        profile_id: str,
        firebase_uid: str,
        explicit_consent: bool,
    ) -> UserProfile:
        if not explicit_consent:
            raise ValueError("Explicit user consent is required to link a Firebase account.")
        profile = self.require_by_id(profile_id)
        if profile.firebase_uid and profile.firebase_uid != firebase_uid:
            raise DuplicateEntityError("Local profile is already linked to a different Firebase identity.")
        existing = self.get_by_firebase_uid(firebase_uid)
        if existing is not None and existing.id != profile.id:
            raise DuplicateEntityError("Firebase identity is already linked to another local profile.")
        profile.firebase_uid = firebase_uid
        self.session.flush()
        return profile


class EnvironmentBindingRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(
        self,
        *,
        profile_id: str,
        binding_key: str,
        resource_type: BindingResourceType,
        local_reference: str,
        display_label: str,
    ) -> EnvironmentBinding:
        binding = EnvironmentBinding(
            id=new_uuid(),
            profile_id=profile_id,
            binding_key=binding_key,
            resource_type=resource_type.value,
            local_reference=local_reference,
            display_label=display_label,
        )
        self.session.add(binding)
        try:
            self.session.flush()
        except IntegrityError as exc:
            raise DuplicateEntityError(
                f"Binding key '{binding_key}' already exists for profile '{profile_id}'."
            ) from exc
        return binding

    def get_by_key(self, profile_id: str, binding_key: str) -> EnvironmentBinding | None:
        stmt = select(EnvironmentBinding).where(
            EnvironmentBinding.profile_id == profile_id,
            EnvironmentBinding.binding_key == binding_key,
        )
        return self.session.scalar(stmt)

    def list_by_profile(self, profile_id: str, *, limit: int = 100) -> list[EnvironmentBinding]:
        stmt = (
            select(EnvironmentBinding)
            .where(EnvironmentBinding.profile_id == profile_id)
            .order_by(EnvironmentBinding.binding_key.asc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt))
