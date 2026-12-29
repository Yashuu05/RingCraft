import operator
from typing import Annotated, Any
from typing_extensions import TypedDict


class WorkflowState(TypedDict, total=False):
    """Shared LangGraph state passed across RingCraft v1 workflow nodes."""

    # Request & session context
    user_goal: str
    thread_id: str

    # Environment & scope configuration
    allowed_directory: list[str] | str
    sensitive_directory: list[str] | str
    project_files: list[str]
    missing_files: list[str]
    scan_summary: str
    scanner_result: dict[str, Any]
    security_context_id: str

    # AI planning
    goal_summary: str
    execution_plan: list[dict[str, Any]]

    # Execution & generated artifacts
    completed_steps: list[int]
    archive_path: str
    report_path: str
    report_summary_en: str
    report_summary_hi: str
    status: str

    # Security & approval configuration
    approval_timeout_seconds: int

    # Audit & error tracking (accumulated across nodes)
    execution_logs: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
