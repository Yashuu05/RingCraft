"""Explicit cloud <-> local portable workflow conversion contracts (no automatic sync or grants)."""

from __future__ import annotations

from backend.domain.hashing import compute_workflow_version_hash
from backend.models.workflow_version import WorkflowVersion
from backend.schemas.cloud import CloudWorkflowVersionCreate, CloudWorkflowVersionRead
from backend.schemas.workflow import PortableWorkflowDefinition, WorkflowVersionCreate


def local_version_to_cloud_payload(
    *,
    local_version: WorkflowVersion,
    workflow_name: str,
    workflow_description: str = "",
    workflow_category: str = "general",
) -> CloudWorkflowVersionCreate:
    """Convert a local WorkflowVersion into a validated cloud-safe payload, stripping local-only fields."""
    if local_version.schema_version != "1.0.0":
        raise ValueError(f"Unsupported schema_version '{local_version.schema_version}'.")

    portable = PortableWorkflowDefinition(
        schema_version=local_version.schema_version,
        name=workflow_name,
        description=workflow_description,
        category=workflow_category,
        goal_template=local_version.goal_template,
        required_binding_keys=list(local_version.workflow_definition.get("required_binding_keys", [])),
        steps_template=list(local_version.workflow_definition.get("steps_template", [])),
        input_schema=dict(local_version.input_schema),
        output_schema=dict(local_version.output_schema),
        permission_manifest=dict(local_version.permission_manifest),
        supported_languages=list(local_version.supported_languages),
    )
    return CloudWorkflowVersionCreate(
        schema_version="1.0.0",
        portable_definition=portable,
        permission_manifest=dict(local_version.permission_manifest),
    )


def cloud_version_to_local_portable(cloud_version: CloudWorkflowVersionRead) -> WorkflowVersionCreate:
    """
    Convert a retrieved cloud workflow version into a local WorkflowVersionCreate contract.
    Verifies content hash integrity; never grants local permissions automatically.
    """
    portable = cloud_version.portable_definition
    expected_hash = compute_workflow_version_hash(
        schema_version=cloud_version.schema_version,
        version_number=cloud_version.version_number,
        goal_template=portable.goal_template,
        workflow_definition={
            "required_binding_keys": portable.required_binding_keys,
            "steps_template": portable.steps_template,
        },
        input_schema=portable.input_schema,
        output_schema=portable.output_schema,
        permission_manifest=cloud_version.permission_manifest,
        supported_languages=portable.supported_languages,
    )
    if expected_hash != cloud_version.content_hash:
        raise ValueError("Cloud workflow version content_hash mismatch; integrity check failed.")

    return WorkflowVersionCreate(
        schema_version=cloud_version.schema_version,
        goal_template=portable.goal_template,
        workflow_definition={
            "required_binding_keys": portable.required_binding_keys,
            "steps_template": portable.steps_template,
        },
        input_schema=portable.input_schema,
        output_schema=portable.output_schema,
        permission_manifest=cloud_version.permission_manifest,
        supported_languages=portable.supported_languages,
    )
