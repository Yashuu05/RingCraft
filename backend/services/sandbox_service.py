"""Confined synthetic sandbox generation service wrapping backend.synthetic.generator."""

from __future__ import annotations

import threading
import uuid
from pathlib import Path

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.core.exceptions import RingCraftAPIError
from backend.domain.enums import BindingResourceType, ProfileStatus
from backend.domain.identifiers import utc_now
from backend.models.environment_binding import EnvironmentBinding
from backend.repositories import EnvironmentBindingRepository, UserProfileRepository
from backend.schemas.sandbox import (
    RegisteredSandboxBinding,
    SandboxGenerateResponse,
    ScenarioType,
)
from backend.security.contracts import PolicyDecisionType
from backend.security.path_policy import PathPolicyGuard
from backend.security.security_context import TrustedResourceBinding
from backend.synthetic import generator

_SANDBOX_LOCK = threading.Lock()


def _upsert_sandbox_binding(
    db: Session,
    *,
    profile_id: str,
    binding_key: str,
    local_path: Path,
    display_label: str,
) -> EnvironmentBinding:
    """Validate path via PathPolicyGuard and register/update EnvironmentBinding without granting permissions."""
    resolved = str(local_path.resolve(strict=False))
    guard = PathPolicyGuard()
    candidate = TrustedResourceBinding(
        binding_key=binding_key,
        local_root_path=resolved,
        resource_type=BindingResourceType.DIRECTORY.value,
    )
    validation = guard.validate_against_bindings(
        resolved,
        {binding_key: candidate},
        must_exist=True,
        must_be_dir=True,
    )
    if validation.decision != PolicyDecisionType.ALLOW:
        raise RingCraftAPIError(
            code="SANDBOX_PATH_VIOLATION",
            message=validation.message,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    existing = db.scalar(
        select(EnvironmentBinding).where(
            EnvironmentBinding.profile_id == profile_id,
            EnvironmentBinding.binding_key == binding_key,
        )
    )
    if existing is not None:
        existing.local_reference = resolved
        existing.display_label = display_label
        existing.verification_status = "VERIFIED"
        existing.last_verified_at = utc_now()
        db.flush()
        return existing

    binding = EnvironmentBindingRepository(db).create(
        profile_id=profile_id,
        binding_key=binding_key,
        resource_type=BindingResourceType.DIRECTORY,
        local_reference=resolved,
        display_label=display_label,
    )
    binding.verification_status = "VERIFIED"
    binding.last_verified_at = utc_now()
    db.flush()
    return binding


def generate_isolated_sandbox(
    scenario: ScenarioType,
    settings: Settings,
    *,
    db: Session | None = None,
    profile_id: str | None = None,
    bind_as: str = "workspace",
    x_ringcraft_profile_id: str | None = None,
) -> SandboxGenerateResponse:
    """
    Generate a synthetic workspace inside an isolated, application-owned UUID directory
    under settings.SANDBOX_ROOT without overwriting any existing directories.
    Optionally registers validated EnvironmentBindings for a local profile with zero permission grants.
    """
    if profile_id is not None:
        if db is None:
            raise RingCraftAPIError(
                code="DATABASE_UNAVAILABLE",
                message="Database session is required to register sandbox bindings.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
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

    sandbox_root = settings.SANDBOX_ROOT.resolve()
    sandbox_root.mkdir(parents=True, exist_ok=True)

    existing_count = sum(1 for item in sandbox_root.iterdir() if item.is_dir())
    if existing_count >= settings.MAX_SANDBOX_COUNT:
        raise RingCraftAPIError(
            code="SANDBOX_LIMIT_REACHED",
            message="Maximum number of local synthetic sandboxes has been reached.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    sandbox_id = uuid.uuid4().hex
    target_dir = (sandbox_root / sandbox_id).resolve()

    if not target_dir.is_relative_to(sandbox_root):
        raise RingCraftAPIError(
            code="SANDBOX_PATH_VIOLATION",
            message="Sandbox target resolved outside approved sandbox root.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if target_dir.exists():
        raise RingCraftAPIError(
            code="SANDBOX_COLLISION",
            message="Generated sandbox identifier already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    with _SANDBOX_LOCK:
        original_sandbox = generator.SANDBOX
        try:
            generator.SANDBOX = target_dir
            generator.create_demo_workspace(scenerio=scenario)
            entries = sorted(
                p for p in target_dir.rglob("*")
                if not p.is_symlink() and p.resolve().is_relative_to(target_dir)
            )
            entry_count = len(entries)
        except RingCraftAPIError:
            raise
        except Exception as exc:
            raise RingCraftAPIError(
                code="SANDBOX_GENERATION_FAILED",
                message="Failed to generate synthetic sandbox workspace.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ) from exc
        finally:
            generator.SANDBOX = original_sandbox

    workspace_label = f"Synthetic {scenario.title()} Workspace ({sandbox_id[:8]})"
    registered: list[RegisteredSandboxBinding] = []

    if profile_id is not None and db is not None:
        primary = _upsert_sandbox_binding(
            db,
            profile_id=profile_id,
            binding_key=bind_as,
            local_path=target_dir,
            display_label=workspace_label,
        )
        registered.append(
            RegisteredSandboxBinding(
                binding_id=primary.id,
                binding_key=primary.binding_key,
                display_label=primary.display_label,
                resource_type=primary.resource_type,
                verification_status=primary.verification_status,
            )
        )
        submissions_dir = target_dir / "Submissions"
        if submissions_dir.is_dir() and bind_as != "submissions":
            sub_b = _upsert_sandbox_binding(
                db,
                profile_id=profile_id,
                binding_key="submissions",
                local_path=submissions_dir,
                display_label=f"Synthetic Submissions ({sandbox_id[:8]})",
            )
            registered.append(
                RegisteredSandboxBinding(
                    binding_id=sub_b.id,
                    binding_key=sub_b.binding_key,
                    display_label=sub_b.display_label,
                    resource_type=sub_b.resource_type,
                    verification_status=sub_b.verification_status,
                )
            )

    return SandboxGenerateResponse(
        sandbox_id=sandbox_id,
        scenario=scenario,
        status="created",
        entry_count=entry_count,
        workspace_label=workspace_label,
        registered_bindings=registered,
    )
