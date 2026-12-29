import json
import sys
import time
from pathlib import Path
from typing import Any, Callable

from langchain.messages import HumanMessage
from langgraph.types import Command

from backend.workflow.agents import RingflowAgents
from backend.workflow.states import WorkflowState

DEFAULT_APPROVAL_TIMEOUT_SECONDS = 15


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


def _extract_action_requests(interrupts: Any) -> list[dict[str, Any]]:
    """Extract pending HumanInTheLoopMiddleware action requests from __interrupt__."""
    requests: list[dict[str, Any]] = []
    if not interrupts:
        return requests

    for item in interrupts:
        payload = getattr(item, "value", item)
        if isinstance(payload, dict):
            action_requests = payload.get("action_requests", [])
            if isinstance(action_requests, list):
                requests.extend(action_requests)
    return requests


def _read_line_with_timeout(timeout_seconds: float) -> str | None:
    """Read a line from stdin with a timeout without hanging interpreter shutdown on Windows."""
    deadline = time.monotonic() + timeout_seconds

    if sys.platform == "win32":
        if not sys.stdin or not sys.stdin.isatty():
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(min(remaining, timeout_seconds))
            return None

        import msvcrt

        buffer: list[str] = []
        while time.monotonic() < deadline:
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in ("\r", "\n"):
                    print()
                    return "".join(buffer)
                if ch == "\x08":  # Backspace
                    if buffer:
                        buffer.pop()
                        sys.stdout.write("\b \b")
                        sys.stdout.flush()
                elif ch == "\x03":  # Ctrl+C
                    raise KeyboardInterrupt
                else:
                    buffer.append(ch)
                    sys.stdout.write(ch)
                    sys.stdout.flush()
            else:
                time.sleep(0.05)
        return None

    import select

    remaining = max(0.0, deadline - time.monotonic())
    ready, _, _ = select.select([sys.stdin], [], [], remaining)
    if ready:
        return sys.stdin.readline()
    return None


def _prompt_for_approval(
    action_requests: list[dict[str, Any]],
    timeout_seconds: int = DEFAULT_APPROVAL_TIMEOUT_SECONDS,
) -> str | None:
    """
    Prompt the user in the terminal for HITL approval with a timeout.
    Returns:
        "approve", "reject", or None if timed out / no valid input received.
    """
    print("\n" + "=" * 60)
    print("HUMAN APPROVAL REQUIRED (HITL)")
    print("=" * 60)
    for idx, req in enumerate(action_requests, start=1):
        name = req.get("name", "unknown_tool")
        args = req.get("args", {})
        desc = req.get("description", "")
        print(f"  [{idx}] Action : {name}")
        print(f"      Args   : {json.dumps(args)}")
        if desc:
            print(f"      Details: {desc}")
    print("-" * 60)
    print(
        f"Enter 'accept' (or 'approve') to proceed, 'reject' to cancel "
        f"(timeout in {timeout_seconds}s): ",
        end="",
        flush=True,
    )

    raw = _read_line_with_timeout(timeout_seconds)
    if raw is None:
        print(f"\n[HITL] Timed out after {timeout_seconds}s with no input.")
        return None

    choice = raw.strip().lower()
    if choice in {"accept", "approve", "approved", "yes", "y"}:
        return "approve"
    if choice in {"reject", "rejected", "deny", "no", "n"}:
        return "reject"

    print(f"[HITL] Unrecognized input '{raw.strip()}'. Treating as reject.")
    return "reject"


def build_workflow_nodes(
    agents_factory: RingflowAgents | None = None,
    approval_handler: Callable[[list[dict[str, Any]], int], str | None] | None = None,
) -> dict[str, Callable[[WorkflowState], dict[str, Any]]]:
    """Create LangGraph node callables bound to a RingflowAgents factory."""

    factory = agents_factory or RingflowAgents()
    _hitl_handler = approval_handler or _prompt_for_approval
    _agents_cache: dict[str, Any] = {}

    def _get_agent(name: str):
        if name not in _agents_cache:
            _agents_cache[name] = getattr(factory, name)()
        return _agents_cache[name]

    def scanner_node(state: WorkflowState) -> dict[str, Any]:
        allowed = _normalize_dirs(state.get("allowed_directory"))
        sensitive = _normalize_dirs(state.get("sensitive_directory"))
        user_goal = state.get("user_goal", "")

        # Block unguarded live LLM scanning when no trusted security_context_id is bound
        if type(factory).__name__ == "RingflowAgents" and not state.get("security_context_id"):
            return {
                "project_files": [],
                "missing_files": [],
                "scan_summary": "Blocked: unguarded ScannerAgent execution requires SecurityContext.",
                "scanner_result": {},
                "execution_logs": ["[Scanner] Blocked: unguarded scan requires DeterministicScannerService."],
                "errors": ["LEGACY_UNGUARDED_BLOCKED: Scanner requires SecurityContext."],
            }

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

        # Block unguarded LangGraph Studio / legacy direct execution when no trusted SecurityContext is bound
        if type(factory).__name__ == "RingflowAgents" and not state.get("security_context_id"):
            return {
                "completed_steps": [],
                "archive_path": "",
                "status": "failed",
                "execution_logs": ["[Executor] Blocked: unguarded LangGraph Studio execution is disabled."],
                "errors": ["LEGACY_UNGUARDED_BLOCKED: Execution requires GuardedToolDispatcher and SecurityContext."],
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
            config = _agent_config(state, "executor")
            timeout_seconds = int(
                state.get("approval_timeout_seconds") or DEFAULT_APPROVAL_TIMEOUT_SECONDS
            )
            hitl_logs: list[str] = []

            result = agent.invoke(
                {"messages": [HumanMessage(content=prompt)]},
                config=config,
            )

            while result.get("__interrupt__"):
                action_requests = _extract_action_requests(result.get("__interrupt__"))
                decision = _hitl_handler(action_requests, timeout_seconds)

                if decision is None:
                    hitl_logs.append(
                        f"[Executor] HITL approval timed out after {timeout_seconds}s; execution stopped safely."
                    )
                    return {
                        "completed_steps": [],
                        "archive_path": "",
                        "status": "failed",
                        "execution_logs": hitl_logs,
                        "errors": [],
                    }

                num_requests = max(len(action_requests), 1)
                if decision == "approve":
                    hitl_logs.append(
                        f"[Executor] HITL approved for {num_requests} action(s)."
                    )
                    decisions = [{"type": "approve"} for _ in range(num_requests)]
                else:
                    hitl_logs.append(
                        f"[Executor] HITL rejected by user for {num_requests} action(s)."
                    )
                    decisions = [
                        {"type": "reject", "message": "Rejected by user during HITL review."}
                        for _ in range(num_requests)
                    ]

                result = agent.invoke(
                    Command(resume={"decisions": decisions}),
                    config=config,
                )

            structured = _extract_structured(result)
            if structured is None:
                return {
                    "completed_steps": [],
                    "archive_path": "",
                    "execution_logs": hitl_logs + ["[Executor] No structured response returned."],
                    "errors": ["ExecutorAgent returned no structured_response."],
                }

            return {
                "completed_steps": list(structured.completed_steps or []),
                "archive_path": structured.archive_path or "",
                "execution_logs": hitl_logs + list(structured.execution_logs or []),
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


    def if_allowed_dir_exists(state: WorkflowState) -> bool:
        """
        Conditional routing function that checks whether all allowed directories
        exist before invoking scanner_node (to avoid unnecessary LLM API calls).
        Returns True to route to `scanner`, or False to route to `END`.
        """
        try:
            allowed_dirs = _normalize_dirs(state.get("allowed_directory"))
            if not allowed_dirs:
                return False

            for raw_path in allowed_dirs:
                path = Path(raw_path)
                if not path.exists() or not path.is_dir():
                    return False

            return True
        except Exception:
            return False

    return {
        "scanner": scanner_node,
        "planner": planner_node,
        "executor": executor_node,
        "report": report_node,
        "if_allowed_dir_exists": if_allowed_dir_exists,
    }


_default_nodes = build_workflow_nodes()
scanner_node = _default_nodes["scanner"]
planner_node = _default_nodes["planner"]
executor_node = _default_nodes["executor"]
report_node = _default_nodes["report"]
if_allowed_dir_exists = _default_nodes["if_allowed_dir_exists"]
