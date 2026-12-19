import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.append(project_root)

from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver

from backend.configs.system_prompt import SystemInstructions
from backend.workflow.response_schema import (
    ExecutorAiResponse,
    PlannerAiResponse,
    ReportAiResponse,
    ScannerAiResponse,
)
from backend.workflow.tool_registry import (
    create_file,
    create_multiple_folders,
    create_single_folder,
    delete_file,
    read_folder_dir,
    rename_file,
    zip_folder,
)


class RingflowAgents:
    """Factory for all RingCraft v1 workflow agents with structured output and in-memory checkpointing."""

    def __init__(
        self,
        model: BaseChatModel | str | None = None,
        checkpointer: InMemorySaver | None = None,
    ) -> None:
        self.in_memory_saver = checkpointer or InMemorySaver()
        self.model = model
        self.prompts = SystemInstructions()

    def _get_model(self, temperature: float = 0.2) -> BaseChatModel | str:
        if self.model is not None:
            return self.model
        return ChatOllama(
            model="qwen3:8b",
            temperature=temperature,
        )

    def ScannerAgent(self):
        return create_agent(
            model=self._get_model(temperature=0.1),
            tools=[read_folder_dir],
            system_prompt=self.prompts.ScannerAgentPrompt(),
            response_format=ScannerAiResponse,
            checkpointer=self.in_memory_saver,
            name="scanner_agent",
        )

    def PlannerAgent(self):
        return create_agent(
            model=self._get_model(temperature=0.2),
            tools=[],
            system_prompt=self.prompts.PlannerAgentPrompt(),
            response_format=PlannerAiResponse,
            checkpointer=self.in_memory_saver,
            name="planner_agent",
        )

    def ExecutorAgent(self):
        return create_agent(
            model=self._get_model(temperature=0.0),
            tools=[
                read_folder_dir,
                create_single_folder,
                create_multiple_folders,
                create_file,
                rename_file,
                delete_file,
                zip_folder,
            ],
            system_prompt=self.prompts.ExecutorAgentPrompt(),
            response_format=ExecutorAiResponse,
            checkpointer=self.in_memory_saver,
            name="executor_agent",
        )

    def ReportAgent(self):
        return create_agent(
            model=self._get_model(temperature=0.2),
            tools=[create_file],
            system_prompt=self.prompts.ReportAgentPrompt(),
            response_format=ReportAiResponse,
            checkpointer=self.in_memory_saver,
            name="report_agent",
        )
