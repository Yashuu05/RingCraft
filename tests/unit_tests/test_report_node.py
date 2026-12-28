import json
import logging
import os
import sys
import time
from typing import Any
from typing_extensions import TypedDict

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.append(project_root)

from dotenv import load_dotenv

load_dotenv()

from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain.messages import HumanMessage
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from backend.configs.system_prompt import SystemInstructions
from backend.workflow.response_schema import ReportAiResponse
from backend.workflow.tool_registry import create_file

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("RingCraft.ReportUnitTest")

GROQ_MODEL = "openai/gpt-oss-120b"


def _normalize_dirs(value: list[str] | str | None) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


class InternalState(TypedDict, total=False):
    user_goal: str
    allowed_directory: list[str] | str
    project_files: list[str]
    missing_files: list[str]
    goal_summary: str
    execution_plan: list[dict[str, Any]]
    completed_steps: list[int]
    archive_path: str
    execution_logs: list[str]
    errors: list[str]
    report_path: str
    report_summary_en: str
    report_summary_hi: str
    status: str


def report_node_test(state: InternalState) -> dict[str, Any]:
    allowed_dir = _normalize_dirs(state.get("allowed_directory"))

    logger.info("Building prompt for ReportAgent")
    prompt = (
        f"User Goal: {state.get('user_goal', '')}\n"
        f"Allowed Directories: {json.dumps(allowed_dir)}\n"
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

    report_agent = create_agent(
        model=ChatGroq(
            model=GROQ_MODEL,
            temperature=0.2,
        ),
        tools=[create_file],
        system_prompt=SystemInstructions().ReportAgentPrompt(),
        response_format=ToolStrategy(ReportAiResponse),
        checkpointer=InMemorySaver(),
        name="report_agent_test",
    )

    thread_config = {"configurable": {"thread_id": "report-unit-test-1"}}
    logger.info("Starting ReportAgent execution (model=%s)", GROQ_MODEL)

    step_num = 0
    structured_response = None
    start_time = time.perf_counter()

    for event in report_agent.stream(
        {"messages": [HumanMessage(content=prompt)]},
        config=thread_config,
        stream_mode="updates",
    ):
        for node_name, update in event.items():
            step_num += 1
            logger.info("--- Event #%d | internal_node=%s ---", step_num, node_name)
            if not isinstance(update, dict):
                logger.info("  raw_update: %s", update)
                continue

            if "messages" in update:
                for msg in update["messages"]:
                    msg_type = type(msg).__name__
                    tool_calls = getattr(msg, "tool_calls", None)
                    if tool_calls:
                        for tc in tool_calls:
                            logger.info(
                                "  [%s] tool_call: name=%s args=%s",
                                msg_type,
                                tc.get("name"),
                                tc.get("args"),
                            )
                    else:
                        content_preview = str(getattr(msg, "content", ""))[:200]
                        logger.info("  [%s] content: %s", msg_type, content_preview)

            if "structured_response" in update and update["structured_response"] is not None:
                structured_response = update["structured_response"]
                logger.info(
                    "  [StructuredResponse] received: %s",
                    type(structured_response).__name__,
                )

    elapsed = time.perf_counter() - start_time
    logger.info("ReportAgent finished in %.2fs across %d event(s)", elapsed, step_num)

    if structured_response is None:
        logger.warning("ReportAgent returned no structured_response")
        return {
            "report_path": "",
            "report_summary_en": "Report agent returned no structured response.",
            "report_summary_hi": "",
            "status": "failed",
            "execution_logs": ["[Report] No structured response returned."],
            "errors": ["ReportAgent returned no structured_response."],
        }

    return {
        "report_path": structured_response.report_path or "",
        "report_summary_en": structured_response.summary_en or "",
        "report_summary_hi": structured_response.summary_hi or "",
        "status": structured_response.status,
        "execution_logs": [
            f"[Report] Saved report to '{structured_response.report_path}' (status={structured_response.status})."
        ],
        "errors": [],
    }


def build_graph():
    logger.info("Building single-node LangGraph: START -> report -> END")
    builder = StateGraph(InternalState)
    builder.add_node("report", report_node_test)
    builder.add_edge(START, "report")
    builder.add_edge("report", END)
    return builder.compile()


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("REPORT NODE UNIT TEST START")
    logger.info("=" * 60)

    # Recorded output from test_planner_node.py and test_executer_node.py
    initial_state: InternalState = {
        "user_goal": "Archive Week4_Project into Submissions/Week4_Submission.zip and generate a summary report.",
        "allowed_directory": ["D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox"],
        "project_files": [f"entry_{i}" for i in range(44)],
        "missing_files": ["Submissions/Week4_Submission.zip"],
        "goal_summary": "Archive the Week4_Project folder into Submissions/Week4_Submission.zip and create a summary report.",
        "execution_plan": [
            {
                "step_id": 1,
                "action": "create_single_folder",
                "parameters": {
                    "path": "D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission"
                },
                "reasoning": "Create a dedicated folder for the Week4 submission so the summary report can be stored alongside the archive.",
                "depends_on": [],
            },
            {
                "step_id": 2,
                "action": "zip_folder",
                "parameters": {
                    "folder_path": "D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Projects/Week4_Project",
                    "output_zip_path": "D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission.zip",
                },
                "reasoning": "Compress the entire Week4_Project directory into the required archive location.",
                "depends_on": [1],
            },
            {
                "step_id": 3,
                "action": "create_file",
                "parameters": {
                    "content": (
                        "Week4_Project archive created successfully.\n\n"
                        "Contents include source code, documentation, tests, and project details.\n\n"
                        "Ready for submission."
                    ),
                    "path": "D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission/summary.txt",
                },
                "reasoning": "Generate a summary report describing the archive and its contents, stored in the Week4 submission folder.",
                "depends_on": [1, 2],
            },
        ],
        "completed_steps": [1, 2, 3],
        "archive_path": "D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission.zip",
        "execution_logs": [
            "Step 1: Created folder 'D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission'.",
            "Step 2: Zipped folder 'D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Projects/Week4_Project' to 'D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission.zip'.",
            "Step 3: Created file 'D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission/summary.txt' with summary content.",
        ],
        "errors": [],
    }

    graph = build_graph()
    result = graph.invoke(initial_state)

    logger.info("=" * 60)
    logger.info("REPORT FINAL OUTPUT")
    logger.info("=" * 60)
    logger.info("status            : %s", result.get("status", ""))
    logger.info("report_path       : %s", result.get("report_path", ""))
    logger.info("report_summary_en : %s", result.get("report_summary_en", ""))
    logger.info("report_summary_hi : %s", result.get("report_summary_hi", ""))
    logger.info("errors (%d item(s)):", len(result.get("errors", [])))
    for err in result.get("errors", []):
        logger.warning("  ! %s", err)
    logger.info("=" * 60)
    logger.info("REPORT NODE UNIT TEST END")
    logger.info("=" * 60)
