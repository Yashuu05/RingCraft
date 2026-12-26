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
from backend.workflow.response_schema import ScannerAiResponse
from backend.workflow.tool_registry import tool_inventory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("RingCraft.ScannerUnitTest")

GROQ_MODEL = "openai/gpt-oss-120b"
read_dir_tool = tool_inventory["read_folder_dir"]


def _normalize_dirs(value: list[str] | str | None) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def extract_structured(result: dict[str, Any]) -> Any:
    return result.get("structured_response")


# Internal state of the standalone scanner test graph
class InternalState(TypedDict, total=False):
    user_goal: str
    allowed_directory: list[str] | str
    sensitive_directory: list[str] | str
    project_files: list[str]
    missing_files: list[str]
    scan_summary: str


# Actual scanner agent node
def scanner_node_test(state: InternalState) -> dict[str, Any]:
    allowed_dir = _normalize_dirs(state.get("allowed_directory"))
    sensitive_dir = _normalize_dirs(state.get("sensitive_directory"))
    user_goal = state.get("user_goal", "")

    logger.info("Building prompt for ScannerAgent")
    prompt = (
        f"User Goal: {user_goal}\n"
        f"Allowed Directories: {json.dumps(allowed_dir)}\n"
        f"Prohibited Sensitive Directories (DO NOT ACCESS): {json.dumps(sensitive_dir)}\n\n"
        "Scan all allowed directories using `read_folder_dir` and return the discovered "
        "`project_files`, any `missing_files` relative to the goal, and `scan_summary`."
    )
    logger.info("Prompt prepared (%d chars)", len(prompt))

    logger.info("Initializing ChatGroq model=%s (GROQ_API_KEY=%s)", GROQ_MODEL, "SET" if os.getenv("GROQ_API_KEY") else "MISSING")
    scanner_agent = create_agent(
        model=ChatGroq(
            model=GROQ_MODEL,
            temperature=0.1,
        ),
        tools=[read_dir_tool],
        system_prompt=SystemInstructions().ScannerAgentPrompt(),
        response_format=ToolStrategy(ScannerAiResponse),
        checkpointer=InMemorySaver(),
        name="scanner_agent_test",
    )

    thread_config = {"configurable": {"thread_id": "scanner-unit-test-1"}}
    logger.info("Starting ScannerAgent execution (thread_id=scanner-unit-test-1)")

    step_num = 0
    structured_response = None
    start_time = time.perf_counter()

    for event in scanner_agent.stream(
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
                            logger.info("  [%s] tool_call: name=%s args=%s", msg_type, tc.get("name"), tc.get("args"))
                    else:
                        content_preview = str(getattr(msg, "content", ""))[:200]
                        logger.info("  [%s] content: %s", msg_type, content_preview)

            if "structured_response" in update and update["structured_response"] is not None:
                structured_response = update["structured_response"]
                logger.info("  [StructuredResponse] received: %s", type(structured_response).__name__)

    elapsed = time.perf_counter() - start_time
    logger.info("ScannerAgent finished in %.2fs across %d event(s)", elapsed, step_num)

    if structured_response is None:
        logger.warning("Scanner returned no structured_response")
        return {
            "project_files": [],
            "missing_files": [],
            "scan_summary": "Scanner returned no structured response.",
        }

    project_files = list(structured_response.project_files or [])
    missing_files = list(structured_response.missing_files or [])
    scan_summary = structured_response.scan_summary or ""
    logger.info(
        "Parsed output: project_files=%d, missing_files=%d",
        len(project_files),
        len(missing_files),
    )
    return {
        "project_files": project_files,
        "missing_files": missing_files,
        "scan_summary": scan_summary,
    }


def build_graph():
    logger.info("Building single-node LangGraph: START -> scanner -> END")
    builder = StateGraph(InternalState)
    builder.add_node("scanner", scanner_node_test)
    builder.add_edge(START, "scanner")
    builder.add_edge("scanner", END)
    return builder.compile()


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("SCANNER NODE UNIT TEST START")
    logger.info("=" * 60)

    USER_GOAL = "Archive Week4_Project into Submissions/Week4_Submission.zip and generate a summary report."
    ALLOWED_DIR = ["D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox"]
    SENSITIVE_DIR = ["D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Documents/Personal"]

    initial_state: InternalState = {
        "user_goal": USER_GOAL,
        "allowed_directory": ALLOWED_DIR,
        "sensitive_directory": SENSITIVE_DIR,
    }

    logger.info("user_goal           : %s", initial_state["user_goal"])
    logger.info("allowed_directory   : %s", initial_state["allowed_directory"])
    logger.info("sensitive_directory : %s", initial_state["sensitive_directory"])

    graph = build_graph()
    result = graph.invoke(initial_state)

    logger.info("=" * 60)
    logger.info("SCANNER FINAL OUTPUT")
    logger.info("=" * 60)
    logger.info("project_files (%d entries):", len(result.get("project_files", [])))
    for entry in result.get("project_files", []):
        logger.info("  - %s", entry)
    logger.info("missing_files (%d entries):", len(result.get("missing_files", [])))
    for entry in result.get("missing_files", []):
        logger.info("  - %s", entry)
    logger.info("scan_summary: %s", result.get("scan_summary", ""))
    logger.info("=" * 60)
    logger.info("SCANNER NODE UNIT TEST END")
    logger.info("=" * 60)