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
from backend.workflow.response_schema import PlannerAiResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("RingCraft.PlannerUnitTest")
GROQ_MODEL = "openai/gpt-oss-120b"


def extract_structured(result: dict[str, Any]) -> Any:
    return result.get("structured_response")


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
    project_files: list[str]
    missing_files: list[str]
    scan_summary: str
    goal_summary: str
    execution_plan: list[dict[str, Any]]
    execution_logs: list[str]
    errors: list[str]


def PlannerAgentNode(state: InternalState) -> dict[str, Any]:
    user_goal = state.get("user_goal", "")
    allowed_dir = _normalize_dirs(state.get("allowed_directory"))
    sensitive_dir = _normalize_dirs(state.get("sensitive_directory"))
    project_files = state.get("project_files", [])
    missing_files = state.get("missing_files", [])
    scan_summary = state.get("scan_summary", "")

    logger.info("Building prompt for PlannerAgent")

    prompt = (
        f"User Goal: {user_goal}\n"
        f"Allowed Directories: {json.dumps(allowed_dir)}\n"
        f"Prohibited Sensitive Directories (DO NOT TOUCH): {json.dumps(sensitive_dir)}\n"
        f"Discovered Project Files: {json.dumps(project_files)}\n"
        f"Missing Files: {json.dumps(missing_files)}\n"
        f"Scan Summary: {scan_summary}\n\n"
        "Generate an atomic, ordered execution plan using only the registered tools."
    )

    planner_agent = create_agent(
        model=ChatGroq(
            model=GROQ_MODEL,
            temperature=0.1,
        ),
        tools=[],
        response_format=ToolStrategy(PlannerAiResponse),
        system_prompt=SystemInstructions().PlannerAgentPrompt(),
        checkpointer=InMemorySaver(),
        name="planner_agent_test",
    )

    thread_config = {"configurable": {"thread_id": "planner-unit-test-1"}}
    logger.info("Starting PlannerAgent execution (model=%s)", GROQ_MODEL)
    step_num = 0
    structured_response = None
    start_time = time.perf_counter()

    for event in planner_agent.stream(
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
    logger.info("PlannerAgent finished in %.2fs across %d event(s)", elapsed, step_num)

    if structured_response is None:
        logger.warning("PlannerAgent returned no structured_response")
        return {
            "goal_summary": "",
            "execution_plan": [],
            "execution_logs": ["[Planner] No structured response returned."],
            "errors": ["PlannerAgent returned no structured_response."],
        }

    plan_steps = [
        step.model_dump() if hasattr(step, "model_dump") else dict(step)
        for step in (structured_response.steps or [])
    ]
    return {
        "goal_summary": structured_response.goal_summary,
        "execution_plan": plan_steps,
        "execution_logs": [
            f"[Planner] Planned {len(plan_steps)} step(s): {structured_response.goal_summary}"
        ],
        "errors": [],
    }


def build_graph():
    logger.info("Building single-node LangGraph: START -> planner -> END")
    builder = StateGraph(InternalState)
    builder.add_node("planner", PlannerAgentNode)
    builder.add_edge(START, "planner")
    builder.add_edge("planner", END)
    return builder.compile()


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("PLANNER NODE UNIT TEST START")
    logger.info("=" * 60)

    USER_GOAL = "Archive Week4_Project into Submissions/Week4_Submission.zip and generate a summary report."
    ALLOWED_DIR = ["D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox"]
    SENSITIVE_DIR = ["D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Documents/Personal"]

    initial_state: InternalState = {
        "user_goal": USER_GOAL,
        "allowed_directory": ALLOWED_DIR,
        "sensitive_directory": SENSITIVE_DIR,
        "project_files": [
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Documents",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Documents\Lecture_Notes",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Documents\Lecture_Notes\week4_testing_notes.md",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Documents\Personal",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Documents\Personal\reading_list.md",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Downloads",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Downloads\Course_Materials",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Downloads\Course_Materials\sample_dataset.csv",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Downloads\Course_Materials\syllabus_2026.txt",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Downloads\Installers",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Downloads\Installers\python-3.12-installer.exe.txt",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Downloads\notes_scratchpad.txt",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week3_CLI_Tool",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week3_CLI_Tool\README.md",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week3_CLI_Tool\src",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week3_CLI_Tool\src\converter.py",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\.gitignore",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\README.md",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\Week4_Report.md",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\docs",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\docs\architecture.md",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\main.py",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\project_details.md",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\requirements.txt",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\src",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\src\__init__.py",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\src\task_manager",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\src\task_manager\__init__.py",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\src\task_manager\app.py",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\src\task_manager\models.py",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\tests",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Projects\Week4_Project\tests\test_app.py",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Submissions",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Submissions\Week1_Submission",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Submissions\Week1_Submission\summary.txt",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Submissions\Week2_Submission",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Submissions\Week2_Submission\summary.txt",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Submissions\Week3_Submission",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Submissions\Week3_Submission\summary.txt",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Synthetic_Inbox",
            r"D:\projects\ringcraft\demo_workspace\RingCraft_Sandbox\Synthetic_Inbox\inbox.json",
        ],
        "missing_files": ["Submissions/Week4_Submission.zip"],
        "scan_summary": (
            "The allowed workspace was scanned successfully. All expected project files "
            "for Week4_Project are present, including source code, documentation, and tests. "
            "The Submissions folder contains Week1-3 submission folders with summary.txt files, "
            "but there is no Week4_Submission folder or the expected archive file "
            "Week4_Submission.zip. Therefore, the archive required by the user goal is missing "
            "and should be created, after which a summary report can be generated."
        ),
    }

    graph = build_graph()
    result = graph.invoke(initial_state)

    logger.info("=" * 60)
    logger.info("PLANNER FINAL OUTPUT")
    logger.info("=" * 60)
    logger.info("Goal Summary: %s", result.get("goal_summary", ""))
    logger.info("Execution Plan (%d step(s)):", len(result.get("execution_plan", [])))
    for step in result.get("execution_plan", []):
        logger.info("  - %s", json.dumps(step, indent=2))
    logger.info("=" * 60)
    logger.info("PLANNER NODE UNIT TEST END")
    logger.info("=" * 60)
