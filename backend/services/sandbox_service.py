"""Confined synthetic sandbox generation service wrapping backend.synthetic.generator."""

from __future__ import annotations

import threading
import uuid
from pathlib import Path

from fastapi import status

from backend.core.config import Settings
from backend.core.exceptions import RingCraftAPIError
from backend.schemas.sandbox import SandboxGenerateResponse, ScenarioType
from backend.synthetic import generator

_SANDBOX_LOCK = threading.Lock()


def generate_isolated_sandbox(scenario: ScenarioType, settings: Settings) -> SandboxGenerateResponse:
    """
    Generate a synthetic workspace inside an isolated, application-owned UUID directory
    under settings.SANDBOX_ROOT without overwriting any existing directories.
    """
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

    return SandboxGenerateResponse(
        sandbox_id=sandbox_id,
        scenario=scenario,
        status="created",
        entry_count=entry_count,
    )
