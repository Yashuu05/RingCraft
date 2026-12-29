"""Deterministic canonical JSON serialization and SHA-256 hashing for RingCraft."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json_bytes(payload: Any) -> bytes:
    """
    Serialize arbitrary JSON-compatible structures deterministically:
    - UTF-8 encoding
    - Keys sorted lexicographically at every nesting level
    - Compact separators (no insignificant whitespace)
    """
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def sha256_canonical(payload: Any) -> str:
    """Return lowercase hex SHA-256 digest of canonically serialized payload."""
    return hashlib.sha256(canonical_json_bytes(payload)).hexdigest()


def compute_workflow_version_hash(
    *,
    schema_version: str,
    version_number: int,
    goal_template: str,
    workflow_definition: dict[str, Any],
    input_schema: dict[str, Any],
    output_schema: dict[str, Any],
    permission_manifest: dict[str, Any],
    supported_languages: list[str],
) -> str:
    """
    Compute deterministic SHA-256 content hash for an immutable WorkflowVersion.
    Excludes: owner/creator profile IDs, timestamps, local paths, API keys, and local grants.
    Note: An unsigned SHA-256 checksum verifies content integrity, not publisher authenticity.
    """
    canonical_payload = {
        "schema_version": schema_version,
        "version_number": version_number,
        "goal_template": goal_template,
        "workflow_definition": workflow_definition,
        "input_schema": input_schema,
        "output_schema": output_schema,
        "permission_manifest": permission_manifest,
        "supported_languages": list(supported_languages),
    }
    return sha256_canonical(canonical_payload)


def compute_execution_plan_hash(
    *,
    workflow_version_id: str,
    profile_id: str,
    plan_revision: int,
    environment_fingerprint: str,
    required_permissions: list[dict[str, Any]],
    expected_outputs: list[dict[str, Any]],
    steps: list[dict[str, Any]],
) -> str:
    """
    Compute deterministic SHA-256 hash for an ExecutionPlan and its ordered steps.
    Any change to actions, parameters, bindings, dependencies, permissions, or postconditions
    produces a distinct hash, invalidating prior approvals.
    """
    normalized_steps = sorted(
        [
            {
                "step_key": s["step_key"],
                "sequence_number": s["sequence_number"],
                "action": s["action"],
                "parameters": s.get("parameters", {}),
                "resource_references": s.get("resource_references", []),
                "dependency_keys": sorted(s.get("dependency_keys", [])),
                "risk_level": str(s.get("risk_level", "LOW")),
                "approval_required": bool(s.get("approval_required", False)),
                "expected_postconditions": s.get("expected_postconditions", []),
            }
            for s in steps
        ],
        key=lambda item: (item["sequence_number"], item["step_key"]),
    )
    canonical_payload = {
        "workflow_version_id": workflow_version_id,
        "profile_id": profile_id,
        "plan_revision": plan_revision,
        "environment_fingerprint": environment_fingerprint,
        "required_permissions": required_permissions,
        "expected_outputs": expected_outputs,
        "steps": normalized_steps,
    }
    return sha256_canonical(canonical_payload)


def compute_action_fingerprint(
    *,
    action: str,
    parameters: dict[str, Any],
    resource_references: list[str],
) -> str:
    """Compute deterministic fingerprint binding an HITL approval to an exact action & parameters."""
    return sha256_canonical(
        {
            "action": action,
            "parameters": parameters,
            "resource_references": sorted(resource_references),
        }
    )


def compute_grant_fingerprint(
    *,
    profile_id: str,
    workflow_version_id: str,
    execution_plan_id: str | None,
    resource_reference: str,
    operation: str,
    scope: str,
) -> str:
    """Compute deterministic fingerprint for a local PermissionGrant."""
    return sha256_canonical(
        {
            "profile_id": profile_id,
            "workflow_version_id": workflow_version_id,
            "execution_plan_id": execution_plan_id,
            "resource_reference": resource_reference,
            "operation": operation,
            "scope": scope,
        }
    )
