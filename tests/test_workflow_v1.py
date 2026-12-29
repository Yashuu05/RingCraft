"""Tests for RingCraft Agentic Workflow Version 1."""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

from langchain.messages import SystemMessage
from langgraph.checkpoint.memory import InMemorySaver

from backend.configs.system_prompt import SystemInstructions
from backend.synthetic.generator import create_demo_workspace
from backend.workflow.agents import RingflowAgents
from backend.workflow.graph import build_workflow_graph, graph
from backend.workflow.response_schema import (
    ExecutorAiResponse,
    PlanStep,
    PlannerAiResponse,
    ReportAiResponse,
    ScannerAiResponse,
)
from backend.workflow.tool_registry import create_file, read_folder_dir, zip_folder


class _StubRunnableAgent:
    """Minimal agent stub mimicking CompiledStateGraph.invoke for deterministic unit tests."""

    def __init__(self, handler):
        self._handler = handler
        self.calls: list[dict[str, Any]] = []

    def invoke(self, inputs: dict[str, Any], config: dict[str, Any] | None = None):
        self.calls.append({"inputs": inputs, "config": config})
        return self._handler(inputs, config)


class _StubAgentsFactory(RingflowAgents):
    """Stub factory that runs real filesystem tools while mocking LLM structured outputs."""

    def __init__(self, sandbox_dir: Path, should_fail_scanner: bool = False):
        super().__init__(checkpointer=InMemorySaver())
        self.sandbox_dir = sandbox_dir
        self.should_fail_scanner = should_fail_scanner

    def ScannerAgent(self):
        def _run(inputs, config):
            if self.should_fail_scanner:
                raise RuntimeError("Simulated scanner failure")
            discovered = sorted(str(p) for p in self.sandbox_dir.rglob("*"))
            return {
                "structured_response": ScannerAiResponse(
                    project_files=discovered,
                    missing_files=[],
                    scan_summary=f"Scanned {len(discovered)} entries inside {self.sandbox_dir}.",
                )
            }

        return _StubRunnableAgent(_run)

    def PlannerAgent(self):
        def _run(inputs, config):
            projects_dir = self.sandbox_dir / "Projects" / "Week4_Project"
            submissions_zip = self.sandbox_dir / "Submissions" / "Week4_Submission.zip"
            return {
                "structured_response": PlannerAiResponse(
                    goal_summary="Archive Week4_Project into Submissions.",
                    steps=[
                        PlanStep(
                            step_id=1,
                            action="zip_folder",
                            parameters={
                                "folder_path": str(projects_dir),
                                "output_zip_path": str(submissions_zip),
                            },
                            reasoning="Package Week4_Project for submission.",
                            depends_on=[],
                        )
                    ],
                )
            }

        return _StubRunnableAgent(_run)

    def ExecutorAgent(self):
        def _run(inputs, config):
            projects_dir = self.sandbox_dir / "Projects" / "Week4_Project"
            submissions_zip = self.sandbox_dir / "Submissions" / "Week4_Submission.zip"
            submissions_zip.parent.mkdir(parents=True, exist_ok=True)
            archive_out = shutil.make_archive(
                str(submissions_zip.with_suffix("")), "zip", root_dir=projects_dir
            )
            zip_msg = f"Zip archive created successfully at '{archive_out}'."
            return {
                "structured_response": ExecutorAiResponse(
                    completed_steps=[1],
                    execution_logs=[f"[Executor] Step 1: {zip_msg}"],
                    archive_path=str(submissions_zip),
                    errors=[],
                )
            }

        return _StubRunnableAgent(_run)

    def ReportAgent(self):
        def _run(inputs, config):
            report_file = self.sandbox_dir / "Submissions" / "workflow_report.md"
            report_content = (
                "# RingCraft Workflow v1 Report\n\n"
                "- Status: completed\n"
                "- Archive: Week4_Submission.zip\n"
            )
            report_file.parent.mkdir(parents=True, exist_ok=True)
            report_file.write_text(report_content, encoding="utf-8")
            return {
                "structured_response": ReportAiResponse(
                    report_path=str(report_file),
                    summary_en="Scanned workspace, archived Week4_Project, and generated report.",
                    summary_hi="कार्यक्षेत्र स्कैन किया गया, Week4_Project का ज़िप बनाया गया और रिपोर्ट सहेजी गई।",
                    status="completed",
                )
            }

        return _StubRunnableAgent(_run)


class TestWorkflowV1(unittest.TestCase):
    def test_system_prompts_defined(self):
        prompts = SystemInstructions()
        for method_name in (
            "ScannerAgentPrompt",
            "PlannerAgentPrompt",
            "ExecutorAgentPrompt",
            "ReportAgentPrompt",
        ):
            msg = getattr(prompts, method_name)()
            self.assertIsInstance(msg, SystemMessage)
            self.assertTrue(len(msg.content.strip()) > 20)

    def test_response_schemas_valid(self):
        scanner = ScannerAiResponse(project_files=["a.py"], missing_files=[], scan_summary="ok")
        self.assertEqual(scanner.project_files, ["a.py"])

        step = PlanStep(
            step_id=1,
            action="create_file",
            parameters={"path": "a.txt", "content": "hi"},
            reasoning="create file",
            depends_on=[],
        )
        planner = PlannerAiResponse(goal_summary="Create a file", steps=[step])
        self.assertEqual(len(planner.steps), 1)

        executor = ExecutorAiResponse(completed_steps=[1], execution_logs=["done"], errors=[])
        self.assertEqual(executor.completed_steps, [1])

        report = ReportAiResponse(
            report_path="report.md",
            summary_en="Done",
            summary_hi="पूर्ण",
            status="completed",
        )
        self.assertEqual(report.status, "completed")

    def test_ringflow_agents_instantiation_with_in_memory_saver(self):
        factory = RingflowAgents()
        self.assertIsInstance(factory.in_memory_saver, InMemorySaver)
        for builder_name in ("ScannerAgent", "PlannerAgent", "ExecutorAgent", "ReportAgent"):
            compiled = getattr(factory, builder_name)()
            self.assertIsNotNone(compiled)
            self.assertIs(compiled.checkpointer, factory.in_memory_saver)

    def test_default_graph_compiles(self):
        self.assertIsNotNone(graph)

    def test_end_to_end_workflow_v1_with_synthetic_workspace(self):
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                os.chdir(tmpdir)
                create_demo_workspace(scenerio="normal")
                sandbox_dir = Path(tmpdir) / "demo_workspace" / "RingCraft_Sandbox"

                stub_factory = _StubAgentsFactory(sandbox_dir=sandbox_dir)
                wf_graph = build_workflow_graph(agents_factory=stub_factory)

                final_state = wf_graph.invoke(
                    {
                        "user_goal": "Archive Week4_Project into Submissions/Week4_Submission.zip and generate a summary report.",
                        "thread_id": "test-run-001",
                        "allowed_directory": [str(sandbox_dir)],
                        "sensitive_directory": [str(sandbox_dir / "Documents" / "Personal")],
                    }
                )

                self.assertGreater(len(final_state["project_files"]), 0)
                self.assertEqual(final_state["completed_steps"], [1])
                self.assertTrue(Path(final_state["archive_path"]).exists())
                self.assertTrue(Path(final_state["report_path"]).exists())
                self.assertEqual(final_state["status"], "completed")
                self.assertEqual(final_state["errors"], [])
                self.assertGreaterEqual(len(final_state["execution_logs"]), 4)
            finally:
                os.chdir(orig_cwd)

    def test_node_error_handling_does_not_crash_graph(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            stub_factory = _StubAgentsFactory(
                sandbox_dir=Path(tmpdir),
                should_fail_scanner=True,
            )
            wf_graph = build_workflow_graph(agents_factory=stub_factory)
            final_state = wf_graph.invoke(
                {
                    "user_goal": "Test error handling",
                    "thread_id": "test-err-001",
                    "allowed_directory": [tmpdir],
                }
            )
            self.assertTrue(
                any("Simulated scanner failure" in err for err in final_state["errors"])
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
