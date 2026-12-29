"""Unit tests for Pydantic domain contracts, DAG validation, and canonical SHA-256 hashing."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.domain.hashing import (
    compute_execution_plan_hash,
    compute_workflow_version_hash,
)
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.schemas.permissions import PermissionRequest
from backend.schemas.workflow import PortableWorkflowDefinition


def test_portable_workflow_rejects_absolute_paths() -> None:
    with pytest.raises(ValidationError):
        PortableWorkflowDefinition(
            name="Bad Workflow",
            goal_template="Do thing",
            required_binding_keys=["C:\\Users\\Alex\\Desktop"],
        )


def test_permission_request_rejects_wildcard_scope() -> None:
    with pytest.raises(ValidationError):
        PermissionRequest(
            resource_reference="workspace",
            operation="READ",
            scope="*",
            justification="Read files",
        )


def test_execution_plan_dag_validation_rejects_cycles_and_missing_deps() -> None:
    # Self-dependency
    with pytest.raises(ValidationError):
        ExecutionPlanCreate(
            workflow_version_id="v1",
            environment_fingerprint="env1",
            steps=[
                ExecutionPlanStepSchema(
                    step_key="s1",
                    sequence_number=1,
                    action="read_folder_dir",
                    dependency_keys=["s1"],
                )
            ],
        )

    # Missing dependency
    with pytest.raises(ValidationError):
        ExecutionPlanCreate(
            workflow_version_id="v1",
            environment_fingerprint="env1",
            steps=[
                ExecutionPlanStepSchema(
                    step_key="s1",
                    sequence_number=1,
                    action="read_folder_dir",
                    dependency_keys=["s99"],
                )
            ],
        )

    # Cycle s1 -> s2 -> s1
    with pytest.raises(ValidationError):
        ExecutionPlanCreate(
            workflow_version_id="v1",
            environment_fingerprint="env1",
            steps=[
                ExecutionPlanStepSchema(
                    step_key="s1", sequence_number=1, action="read_folder_dir", dependency_keys=["s2"]
                ),
                ExecutionPlanStepSchema(
                    step_key="s2", sequence_number=2, action="create_file", dependency_keys=["s1"]
                ),
            ],
        )


def test_canonical_hashing_is_deterministic_and_sensitive_to_changes() -> None:
    h1 = compute_workflow_version_hash(
        schema_version="1.0.0",
        version_number=1,
        goal_template="Archive project",
        workflow_definition={"b": 2, "a": 1},
        input_schema={},
        output_schema={},
        permission_manifest={},
        supported_languages=["en", "hi"],
    )
    h2 = compute_workflow_version_hash(
        schema_version="1.0.0",
        version_number=1,
        goal_template="Archive project",
        workflow_definition={"a": 1, "b": 2},
        input_schema={},
        output_schema={},
        permission_manifest={},
        supported_languages=["en", "hi"],
    )
    assert h1 == h2

    p1 = compute_execution_plan_hash(
        workflow_version_id="v1",
        profile_id="p1",
        plan_revision=1,
        environment_fingerprint="env1",
        required_permissions=[],
        expected_outputs=[],
        steps=[{"step_key": "s1", "sequence_number": 1, "action": "zip_folder", "parameters": {"x": 1}}],
    )
    p2 = compute_execution_plan_hash(
        workflow_version_id="v1",
        profile_id="p1",
        plan_revision=1,
        environment_fingerprint="env1",
        required_permissions=[],
        expected_outputs=[],
        steps=[{"step_key": "s1", "sequence_number": 1, "action": "zip_folder", "parameters": {"x": 2}}],
    )
    assert p1 != p2
