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
from backend.workflow.response_schema import ExecutorAiResponse
from backend.workflow.tool_registry import (
    create_file,
    create_multiple_folders,
    create_single_folder,
    delete_file,
    read_folder_dir,
    rename_file,
    zip_folder,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("RingCraft.ExecutorUnitTest")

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
    sensitive_directory: list[str] | str
    goal_summary: str
    execution_plan: list[dict[str, Any]]
    completed_steps: list[int]
    archive_path: str
    execution_logs: list[str]
    errors: list[str]


def executor_node_test(state: InternalState) -> dict[str, Any]:
    plan = state.get("execution_plan", [])
    if not plan:
        logger.warning("No execution_plan steps provided.")
        return {
            "completed_steps": [],
            "archive_path": "",
            "execution_logs": ["[Executor] No steps to execute."],
            "errors": [],
        }

    allowed_dir = _normalize_dirs(state.get("allowed_directory"))
    sensitive_dir = _normalize_dirs(state.get("sensitive_directory"))

    logger.info("Building prompt for ExecutorAgent (%d step(s))", len(plan))
    prompt = (
        f"Allowed Directories: {json.dumps(allowed_dir)}\n"
        f"Prohibited Sensitive Directories (DO NOT TOUCH): {json.dumps(sensitive_dir)}\n"
        f"Execution Plan:\n{json.dumps(plan, indent=2)}\n\n"
        "Execute each step in order using the registered tools and report logs, "
        "completed step IDs, archive path (if created), and any errors."
    )

    executor_agent = create_agent(
        model=ChatGroq(
            model=GROQ_MODEL,
            temperature=0.0,
        ),
        tools=[
            read_folder_dir,
            create_single_folder,
            create_multiple_folders,
            create_file,
            rename_file,
            delete_file,
            zip_folder,
        ],
        system_prompt=SystemInstructions().ExecutorAgentPrompt(),
        response_format=ToolStrategy(ExecutorAiResponse),
        checkpointer=InMemorySaver(),
        name="executor_agent_test",
    )

    thread_config = {"configurable": {"thread_id": "executor-unit-test-1"}}
    logger.info("Starting ExecutorAgent execution (model=%s)", GROQ_MODEL)

    step_num = 0
    structured_response = None
    start_time = time.perf_counter()

    for event in executor_agent.stream(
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
    logger.info("ExecutorAgent finished in %.2fs across %d event(s)", elapsed, step_num)

    if structured_response is None:
        logger.warning("ExecutorAgent returned no structured_response")
        return {
            "completed_steps": [],
            "archive_path": "",
            "execution_logs": ["[Executor] No structured response returned."],
            "errors": ["ExecutorAgent returned no structured_response."],
        }

    return {
        "completed_steps": list(structured_response.completed_steps or []),
        "archive_path": structured_response.archive_path or "",
        "execution_logs": list(structured_response.execution_logs or []),
        "errors": list(structured_response.errors or []),
    }


def build_graph():
    logger.info("Building single-node LangGraph: START -> executor -> END")
    builder = StateGraph(InternalState)
    builder.add_node("executor", executor_node_test)
    builder.add_edge(START, "executor")
    builder.add_edge("executor", END)
    return builder.compile()


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("EXECUTOR NODE UNIT TEST START")
    logger.info("=" * 60)

    # Recorded output from tests/unit_tests/test_planner_node.py
    initial_state: InternalState = {
        "user_goal": "Archive Week4_Project into Submissions/Week4_Submission.zip and generate a summary report.",
        "allowed_directory": ["D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox"],
        "sensitive_directory": ["D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Documents/Personal"],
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
    }

    graph = build_graph()
    result = graph.invoke(initial_state)

    logger.info("=" * 60)
    logger.info("EXECUTOR FINAL OUTPUT")
    logger.info("=" * 60)
    logger.info("completed_steps : %s", result.get("completed_steps", []))
    logger.info("archive_path    : %s", result.get("archive_path", ""))
    logger.info("execution_logs (%d item(s)):", len(result.get("execution_logs", [])))
    for log_entry in result.get("execution_logs", []):
        logger.info("  - %s", log_entry)
    logger.info("errors (%d item(s)):", len(result.get("errors", [])))
    for err in result.get("errors", []):
        logger.warning("  ! %s", err)
    logger.info("=" * 60)
    logger.info("EXECUTOR NODE UNIT TEST END")
    logger.info("=" * 60)
