"""ExecutionPlan and ExecutionPlanStep contracts with dependency & cycle validation."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.domain.enums import ExecutionPlanStatus, RiskLevel


class ExecutionPlanStepSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_key: str = Field(min_length=1, max_length=80)
    sequence_number: int = Field(ge=1)
    action: str = Field(min_length=1, max_length=80)
    parameters: dict[str, Any] = Field(default_factory=dict)
    resource_references: list[str] = Field(default_factory=list)
    dependency_keys: list[str] = Field(default_factory=list)
    reasoning_summary: str = ""
    risk_level: RiskLevel = RiskLevel.LOW
    approval_required: bool = False
    expected_postconditions: list[str] = Field(default_factory=list)


class ExecutionPlanCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_version_id: str
    environment_fingerprint: str = Field(min_length=1, max_length=64)
    required_permissions: list[dict[str, Any]] = Field(default_factory=list)
    expected_outputs: list[dict[str, Any]] = Field(default_factory=list)
    steps: list[ExecutionPlanStepSchema] = Field(min_length=1)
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def _validate_steps_dag(self) -> "ExecutionPlanCreate":
        step_keys = [s.step_key for s in self.steps]
        if len(step_keys) != len(set(step_keys)):
            raise ValueError("Duplicate step_key values are not allowed in ExecutionPlan.")

        seq_nums = [s.sequence_number for s in self.steps]
        if len(seq_nums) != len(set(seq_nums)):
            raise ValueError("Duplicate sequence_number values are not allowed in ExecutionPlan.")

        key_set = set(step_keys)
        deps_map: dict[str, list[str]] = {}
        for step in self.steps:
            for dep in step.dependency_keys:
                if dep == step.step_key:
                    raise ValueError(f"Step '{step.step_key}' cannot depend on itself.")
                if dep not in key_set:
                    raise ValueError(f"Step '{step.step_key}' references missing dependency '{dep}'.")
            deps_map[step.step_key] = list(step.dependency_keys)

        # Cycle detection via DFS (0=unvisited, 1=visiting, 2=visited)
        state: dict[str, int] = {k: 0 for k in key_set}

        def _visit(node: str) -> None:
            if state[node] == 1:
                raise ValueError(f"Dependency cycle detected involving step '{node}'.")
            if state[node] == 2:
                return
            state[node] = 1
            for dep in deps_map[node]:
                _visit(dep)
            state[node] = 2

        for key in step_keys:
            _visit(key)

        return self


class ExecutionPlanStepRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    execution_plan_id: str
    step_key: str
    sequence_number: int
    action: str
    parameters: dict[str, Any]
    resource_references: list[str]
    dependency_keys: list[str]
    reasoning_summary: str
    risk_level: RiskLevel
    approval_required: bool
    expected_postconditions: list[str]


class ExecutionPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_version_id: str
    profile_id: str
    plan_revision: int
    environment_fingerprint: str
    plan_hash: str
    status: ExecutionPlanStatus
    required_permissions: list[dict[str, Any]]
    expected_outputs: list[dict[str, Any]]
    created_at: datetime
    approved_at: datetime | None
    expires_at: datetime | None
    superseded_at: datetime | None
    steps: list[ExecutionPlanStepRead] = Field(default_factory=list)
