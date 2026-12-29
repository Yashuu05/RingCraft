from typing import Any, Literal
from pydantic import BaseModel, Field


class InventoryEntry(BaseModel):
    """Sanitised non-sensitive file or directory metadata discovered in authorised scopes."""

    binding_key: str
    relative_path: str
    name: str
    item_type: Literal["file", "directory"]
    size_bytes: int = 0
    modified_at: str = ""


class ArtifactCandidate(BaseModel):
    """Ranked candidate file for a requested workflow input."""

    binding_key: str
    relative_path: str
    name: str
    confidence: float = Field(ge=0.0, le=1.0)
    match_reason: str


class InputResolution(BaseModel):
    """Resolution outcome for a required workflow input."""

    input_name: str
    expected_path: str = ""
    status: Literal["FOUND", "MISSING", "AMBIGUOUS"]
    selected_candidate: ArtifactCandidate | None = None
    candidates: list[ArtifactCandidate] = Field(default_factory=list)
    clarification_required: bool = False
    evidence: str = ""


class EnvironmentInventory(BaseModel):
    """Structured read-only inventory of authorised workspace bindings."""

    entries: list[InventoryEntry] = Field(default_factory=list)
    directory_structure: list[str] = Field(default_factory=list)
    project_artifacts: list[str] = Field(default_factory=list)
    environment_bindings: dict[str, str] = Field(default_factory=dict)


class ScannerResult(BaseModel):
    """Structured scanner output consumed directly by the Planner Agent."""

    inventory: EnvironmentInventory = Field(default_factory=EnvironmentInventory)
    resolved_inputs: list[InputResolution] = Field(default_factory=list)
    unresolved_inputs: list[str] = Field(default_factory=list)
    available_inputs: list[str] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    ambiguous_inputs: list[str] = Field(default_factory=list)
    clarification_requirements: list[str] = Field(default_factory=list)
    blocked_sensitive_count: int = 0
    scan_summary: str = ""


class PlannedTaskSpec(BaseModel):
    """Structured task proposed by the Planner Agent using symbolic resource references."""

    step_key: str = Field(min_length=1, max_length=80)
    sequence_number: int = Field(ge=1)
    action: Literal[
        "read_folder_dir",
        "create_single_folder",
        "create_multiple_folders",
        "create_file",
        "rename_file",
        "move_file",
        "delete_file",
        "zip_folder",
        "copy_file",
        "read_file_metadata",
        "search_files",
        "read_text_file",
        "calculate_checksum",
        "verify_archive",
    ]
    parameters: dict[str, Any] = Field(default_factory=dict)
    resource_references: list[str] = Field(default_factory=list)
    dependency_keys: list[str] = Field(default_factory=list)
    reasoning_summary: str = ""
    expected_postconditions: list[str] = Field(default_factory=list)


class DynamicPlanProposal(BaseModel):
    """Structured LLM output for Phase 08 dynamic workflow & plan generation."""

    workflow_name: str = Field(min_length=1, max_length=160)
    goal_summary: str = Field(min_length=1)
    required_inputs: list[str] = Field(default_factory=list)
    expected_outputs: list[dict[str, Any]] = Field(default_factory=list)
    steps: list[PlannedTaskSpec] = Field(default_factory=list)


class ScannerAiResponse(BaseModel):
    """Structured output returned by the Scanner Agent."""

    project_files: list[str] = Field(
        default_factory=list,
        description="List of all file and folder paths discovered in allowed directories",
    )
    missing_files: list[str] = Field(
        default_factory=list,
        description="List of expected or requested files not found in their nominal locations",
    )
    scan_summary: str = Field(
        default="",
        description="Plain-language summary of discovered files, missing items, and adapted candidates",
    )


class PlanStep(BaseModel):
    """A single atomic step in the planner's execution plan."""

    step_id: int = Field(description="1-based sequential identifier for this step")
    action: Literal[
        "read_folder_dir",
        "create_single_folder",
        "create_multiple_folders",
        "create_file",
        "rename_file",
        "move_file",
        "delete_file",
        "zip_folder",
        "copy_file",
        "read_file_metadata",
        "search_files",
        "read_text_file",
        "calculate_checksum",
        "verify_archive",
    ] = Field(description="Registered tool name to execute for this step")
    parameters: dict[str, Any] = Field(
        default_factory=dict,
        description="Keyword arguments matching the chosen tool's signature",
    )
    reasoning: str = Field(description="Why this step is needed to achieve the user's goal")
    depends_on: list[int] = Field(
        default_factory=list,
        description="List of prerequisite step_id integers that must complete before this step",
    )


class PlannerAiResponse(BaseModel):
    """Structured output returned by the Planner Agent."""

    goal_summary: str = Field(description="Brief one-sentence summary of the objective")
    steps: list[PlanStep] = Field(
        default_factory=list,
        description="Ordered list of atomic steps to execute",
    )


# Backward-compatible alias
PlannerAgent = PlannerAiResponse


class ExecutorAiResponse(BaseModel):
    """Structured output returned by the Executor Agent."""

    completed_steps: list[int] = Field(
        default_factory=list,
        description="List of step_id integers that completed successfully",
    )
    execution_logs: list[str] = Field(
        default_factory=list,
        description="Plain-language log entry for each step attempted",
    )
    archive_path: str = Field(
        default="",
        description="Path to the created zip archive if zip_folder was executed, otherwise empty string",
    )
    errors: list[str] = Field(
        default_factory=list,
        description="List of errors or blocked actions encountered during execution",
    )


class ReportAiResponse(BaseModel):
    """Structured output returned by the Report Agent."""

    report_path: str = Field(
        default="",
        description="Filesystem path where the plain-language Markdown report was saved",
    )
    summary_en: str = Field(description="Plain-language summary of the workflow run in English")
    summary_hi: str = Field(
        default="",
        description="Plain-language summary of the workflow run in Hindi",
    )
    status: Literal["completed", "completed_with_errors", "failed"] = Field(
        description="Overall outcome status of the workflow run"
    )
