"""
Direct runner & diagnostic test for RingCraft Agentic Workflow Version 2.

Runs the compiled LangGraph workflow directly (without LangGraph CLI / Agent Server)
with structured logging so you can monitor each node's output, state updates,
middleware behavior, and any LLM/tool errors in real time.

Usage:
    python tests/test_workflow_v2.py
"""

import logging
import os
import sys
import time
from pathlib import Path

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

from dotenv import load_dotenv

load_dotenv()

from backend.synthetic.generator import create_demo_workspace
from backend.workflow.agents import GEMINI_MODEL, GROQ_MODEL, OLLAMA_MODEL
from backend.workflow.graph import graph

# Configure logging for live workflow monitoring
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("RingCraft.WorkflowV2")


def log_provider_status() -> None:
    """Log which LLM providers are configured in the environment (without printing secrets)."""
    has_groq = bool(os.getenv("GROQ_API_KEY"))
    has_gemini = bool(os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))
    logger.info("LLM provider chain (preferred order: groq > gemini > ollama):")
    logger.info("  - Groq   (%s): %s", GROQ_MODEL, "CONFIGURED" if has_groq else "not set (skipped)")
    logger.info("  - Gemini (%s): %s", GEMINI_MODEL, "CONFIGURED" if has_gemini else "not set (skipped)")
    logger.info("  - Ollama (%s): local fallback", OLLAMA_MODEL)


def log_node_update(node_name: str, update: dict) -> None:
    """Pretty-log the state delta emitted by a single workflow node."""
    logger.info("=" * 70)
    logger.info("NODE COMPLETED: %s", node_name.upper())
    logger.info("-" * 70)
    for key, value in update.items():
        if isinstance(value, list):
            logger.info("  %s (%d item(s)):", key, len(value))
            for item in value[:10]:
                logger.info("    - %s", item)
            if len(value) > 10:
                logger.info("    ... and %d more", len(value) - 10)
        else:
            logger.info("  %s: %s", key, value)


def run_workflow_v2(
    scenario: str = "normal",
    user_goal: str = (
        "Archive Week4_Project into Submissions/Week4_Submission.zip, "
        r"delete the file demo_workspace\RingCraft_Sandbox\Submissions\Week1_Submission\summary.txt, "
        "and generate a summary report."
    ),
    thread_id: str = "v2-direct-test-001",
    approval_timeout_seconds: int = 15,
) -> dict:
    """Generate a synthetic workspace and run the compiled v2 graph with live logging."""
    logger.info("Starting RingCraft Workflow v2 direct test (scenario=%s)", scenario)
    log_provider_status()

    # Step 1: Prepare synthetic sandbox
    logger.info("Creating synthetic workspace (scenario=%s)...", scenario)
    create_demo_workspace(scenerio=scenario)
    sandbox_dir = Path(project_root) / "demo_workspace" / "RingCraft_Sandbox"
    sensitive_dir = sandbox_dir / "Documents" / "Personal"

    initial_state = {
        "user_goal": user_goal,
        "thread_id": thread_id,
        "allowed_directory": [str(sandbox_dir)],
        "sensitive_directory": [str(sensitive_dir)],
        "approval_timeout_seconds": approval_timeout_seconds,
    }

    logger.info("Initial state prepared:")
    logger.info("  user_goal           : %s", initial_state["user_goal"])
    logger.info("  thread_id           : %s", initial_state["thread_id"])
    logger.info("  allowed_directory   : %s", initial_state["allowed_directory"])
    logger.info("  sensitive_directory : %s", initial_state["sensitive_directory"])

    # Step 2: Stream execution node-by-node through the compiled graph
    start_time = time.perf_counter()
    final_state: dict = dict(initial_state)
    accumulated_logs: list[str] = []
    accumulated_errors: list[str] = []

    # run the graph workflow
    for event in graph.stream(initial_state, stream_mode="updates"):
        for node_name, node_output in event.items():
            if not isinstance(node_output, dict):
                logger.warning("Unexpected output type from node '%s': %s", node_name, type(node_output))
                continue

            log_node_update(node_name, node_output)

            for key, value in node_output.items():
                if key == "execution_logs" and isinstance(value, list):
                    accumulated_logs.extend(value)
                elif key == "errors" and isinstance(value, list):
                    accumulated_errors.extend(value)
                else:
                    final_state[key] = value

    final_state["execution_logs"] = accumulated_logs
    final_state["errors"] = accumulated_errors
    elapsed = time.perf_counter() - start_time

    # Step 3: Final summary & artifact verification
    logger.info("=" * 70)
    logger.info("WORKFLOW V2 FINISHED in %.2fs", elapsed)
    logger.info("  status          : %s", final_state.get("status", "unknown"))
    logger.info("  project_files   : %d found", len(final_state.get("project_files", [])))
    logger.info("  missing_files   : %d", len(final_state.get("missing_files", [])))
    logger.info("  execution_plan  : %d step(s)", len(final_state.get("execution_plan", [])))
    logger.info("  completed_steps : %s", final_state.get("completed_steps", []))
    logger.info("  archive_path    : %s", final_state.get("archive_path", ""))
    logger.info("  report_path     : %s", final_state.get("report_path", ""))
    logger.info("  errors          : %d", len(accumulated_errors))

    if accumulated_errors:
        logger.warning("Errors recorded during workflow execution:")
        for err in accumulated_errors:
            logger.warning("  ! %s", err)

    archive_path = final_state.get("archive_path", "")
    report_path = final_state.get("report_path", "")
    if archive_path:
        logger.info("Archive exists on disk: %s", Path(archive_path).exists())
    if report_path:
        logger.info("Report exists on disk : %s", Path(report_path).exists())

    return final_state


if __name__ == "__main__":
    run_workflow_v2(scenario="normal")
