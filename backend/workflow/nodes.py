import json
from typing import Any, Callable

from langchain.messages import HumanMessage

from backend.workflow.agents import RingflowAgents
from backend.workflow.states import WorkflowState


def _normalize_dirs(value: list[str] | str | None) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def _agent_config(state: WorkflowState, role: str) -> dict[str, Any]:
    base_thread = state.get("thread_id") or "default-thread"
    return {"configurable": {"thread_id": f"{base_thread}:{role}"}}


def _extract_structured(result: dict[str, Any]) -> Any:
    return result.get("structured_response")


def build_workflow_nodes(
    agents_factory: RingflowAgents | None = None,
) -> dict[str, Callable[[WorkflowState], dict[str, Any]]]:
    """Create LangGraph node callables bound to a RingflowAgents factory."""

    factory = agents_factory or RingflowAgents()
    _agents_cache: dict[str, Any] = {}

    def _get_agent(name: str):
        if name not in _agents_cache:
            _agents_cache[name] = getattr(factory, name)()
        return _agents_cache[name]

    def scanner_node(state: WorkflowState) -> dict[str, Any]:
        allowed = _normalize_dirs(state.get("allowed_directory"))
        sensitive = _normalize_dirs(state.get("sensitive_directory"))
        user_goal = state.get("user_goal", "")

        prompt = (
            f"User Goal: {user_goal}\n"
            f"Allowed Directories: {json.dumps(allowed)}\n"
            f"Prohibited Sensitive Directories (DO NOT ACCESS): {json.dumps(sensitive)}\n\n"
            "Scan all allowed directories using `read_folder_dir` and return the discovered "
            "`project_files`, any `missing_files` relative to the goal, and `scan_summary`."
        )

        try:
            agent = _get_agent("ScannerAgent")
            result = agent.invoke(
                {"messages": [HumanMessage(content=prompt)]},
                config=_agent_config(state, "scanner"),
            )
            structured = _extract_structured(result)
            if structured is None:
                return {
                    "project_files": [],
                    "missing_files": [],
                    "scan_summary": "Scanner returned no structured response.",
                    "execution_logs": ["[Scanner] No structured response returned."],
                    "errors": ["ScannerAgent returned no structured_response."],
                }

            project_files = list(structured.project_files or [])
            missing_files = list(structured.missing_files or [])
            scan_summary = structured.scan_summary or ""
            return {
                "project_files": project_files,
                "missing_files": missing_files,
                "scan_summary": scan_summary,
                "execution_logs": [
                    f"[Scanner] Found {len(project_files)} entries; {len(missing_files)} missing."
                ],
                "errors": [],
            }
        except Exception as exc:
            return {
                "project_files": [],
                "missing_files": [],
                "scan_summary": "",
                "execution_logs": [f"[Scanner] Failed: {exc}"],
                "errors": [f"ScannerAgent error: {exc}"],
            }

    def planner_node(state: WorkflowState) -> dict[str, Any]:
        allowed = _normalize_dirs(state.get("allowed_directory"))
        sensitive = _normalize_dirs(state.get("sensitive_directory"))
        prompt = (
            f"User Goal: {state.get('user_goal', '')}\n"
            f"Allowed Directories: {json.dumps(allowed)}\n"
            f"Prohibited Sensitive Directories (DO NOT TOUCH): {json.dumps(sensitive)}\n"
            f"Discovered Project Files: {json.dumps(state.get('project_files', []))}\n"
            f"Missing Files: {json.dumps(state.get('missing_files', []))}\n"
            f"Scan Summary: {state.get('scan_summary', '')}\n\n"
            "Generate an atomic, ordered execution plan using only the registered tools."
        )

        try:
            agent = _get_agent("PlannerAgent")
            result = agent.invoke(
                {"messages": [HumanMessage(content=prompt)]},
                config=_agent_config(state, "planner"),
            )
            structured = _extract_structured(result)
            if structured is None:
                return {
                    "goal_summary": "",
                    "execution_plan": [],
                    "execution_logs": ["[Planner] No structured response returned."],
                    "errors": ["PlannerAgent returned no structured_response."],
                }

            plan_steps = [
                step.model_dump() if hasattr(step, "model_dump") else dict(step)
                for step in (structured.steps or [])
            ]
            return {
                "goal_summary": structured.goal_summary,
                "execution_plan": plan_steps,
                "execution_logs": [
                    f"[Planner] Planned {len(plan_steps)} step(s): {structured.goal_summary}"
                ],
                "errors": [],
            }
        except Exception as exc:
            return {
                "goal_summary": "",
                "execution_plan": [],
                "execution_logs": [f"[Planner] Failed: {exc}"],
                "errors": [f"PlannerAgent error: {exc}"],
            }

    def executor_node(state: WorkflowState) -> dict[str, Any]:
        plan = state.get("execution_plan", [])
        if not plan:
            return {
                "completed_steps": [],
                "archive_path": "",
                "execution_logs": ["[Executor] No steps to execute."],
                "errors": [],
            }

        allowed = _normalize_dirs(state.get("allowed_directory"))
        sensitive = _normalize_dirs(state.get("sensitive_directory"))
        prompt = (
            f"Allowed Directories: {json.dumps(allowed)}\n"
            f"Prohibited Sensitive Directories (DO NOT TOUCH): {json.dumps(sensitive)}\n"
            f"Execution Plan:\n{json.dumps(plan, indent=2)}\n\n"
            "Execute each step in order using the registered tools and report logs, "
            "completed step IDs, archive path (if created), and any errors."
        )

        try:
            agent = _get_agent("ExecutorAgent")
            result = agent.invoke(
                {"messages": [HumanMessage(content=prompt)]},
                config=_agent_config(state, "executor"),
            )
            if result.get("__interrupt__"):
                return {
                    "completed_steps": [],
                    "archive_path": "",
                    "status": "awaiting_approval",
                    "execution_logs": [
                        "[Executor] Paused: human approval required before executing delete_file."
                    ],
                    "errors": [],
                }
            structured = _extract_structured(result)
            if structured is None:
                return {
                    "completed_steps": [],
                    "archive_path": "",
                    "execution_logs": ["[Executor] No structured response returned."],
                    "errors": ["ExecutorAgent returned no structured_response."],
                }

            return {
                "completed_steps": list(structured.completed_steps or []),
                "archive_path": structured.archive_path or "",
                "execution_logs": list(structured.execution_logs or []),
                "errors": list(structured.errors or []),
            }
        except Exception as exc:
            return {
                "completed_steps": [],
                "archive_path": "",
                "execution_logs": [f"[Executor] Failed: {exc}"],
                "errors": [f"ExecutorAgent error: {exc}"],
            }

    def report_node(state: WorkflowState) -> dict[str, Any]:
        allowed = _normalize_dirs(state.get("allowed_directory"))
        prompt = (
            f"User Goal: {state.get('user_goal', '')}\n"
            f"Allowed Directories: {json.dumps(allowed)}\n"
            f"Goal Summary: {state.get('goal_summary', '')}\n"
            f"Discovered Files Count: {len(state.get('project_files', []))}\n"
            f"Missing Files: {json.dumps(state.get('missing_files', []))}\n"
            f"Execution Plan: {json.dumps(state.get('execution_plan', []))}\n"
            f"Completed Steps: {json.dumps(state.get('completed_steps', []))}\n"
            f"Archive Path: {state.get('archive_path', '')}\n"
            f"Execution Logs: {json.dumps(state.get('execution_logs', []))}\n"
            f"Errors: {json.dumps(state.get('errors', []))}\n\n"
            "Write a plain-language Markdown report file inside the allowed workspace using "
            "`create_file`, and return `report_path`, `summary_en`, `summary_hi`, and `status`."
        )

        try:
            agent = _get_agent("ReportAgent")
            result = agent.invoke(
                {"messages": [HumanMessage(content=prompt)]},
                config=_agent_config(state, "report"),
            )
            structured = _extract_structured(result)
            if structured is None:
                return {
                    "report_path": "",
                    "report_summary_en": "Report agent returned no structured response.",
                    "report_summary_hi": "",
                    "status": "failed",
                    "execution_logs": ["[Report] No structured response returned."],
                    "errors": ["ReportAgent returned no structured_response."],
                }

            return {
                "report_path": structured.report_path or "",
                "report_summary_en": structured.summary_en or "",
                "report_summary_hi": structured.summary_hi or "",
                "status": structured.status,
                "execution_logs": [
                    f"[Report] Saved report to '{structured.report_path}' (status={structured.status})."
                ],
                "errors": [],
            }
        except Exception as exc:
            return {
                "report_path": "",
                "report_summary_en": "",
                "report_summary_hi": "",
                "status": "failed",
                "execution_logs": [f"[Report] Failed: {exc}"],
                "errors": [f"ReportAgent error: {exc}"],
            }

    return {
        "scanner": scanner_node,
        "planner": planner_node,
        "executor": executor_node,
        "report": report_node,
    }


_default_nodes = build_workflow_nodes()
scanner_node = _default_nodes["scanner"]
planner_node = _default_nodes["planner"]
executor_node = _default_nodes["executor"]
report_node = _default_nodes["report"]
