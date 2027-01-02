import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.append(project_root)

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware,
    ModelCallLimitMiddleware,
    ModelFallbackMiddleware,
    ModelRetryMiddleware,
    PIIMiddleware,
    ToolRetryMiddleware,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver

from backend.configs.system_prompt import SystemInstructions
from backend.security.policy import SENSITIVE_FILE_REGEX
from backend.workflow.response_schema import (
    ExecutorAiResponse,
    PlannerAiResponse,
    ReportAiResponse,
    ScannerAiResponse,
)
from backend.workflow.tool_registry import (
    calculate_checksum,
    copy_file,
    create_file,
    create_multiple_folders,
    create_single_folder,
    delete_file,
    move_file,
    read_file_metadata,
    read_folder_dir,
    read_text_file,
    rename_file,
    search_files,
    verify_archive,
    zip_folder,
)

load_dotenv()

# Preferred LLM provider fallback order: groq > gemini > ollama
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:8b")


class RingflowAgents:
    """Factory for RingCraft v2 workflow agents with middlewares and in-memory checkpointing."""

    def __init__(
        self,
        model: BaseChatModel | str | None = None,
        checkpointer: InMemorySaver | None = None,
        max_tool_retries: int = 3,
        max_model_retries: int = 2,
        model_thread_limit: int = 15,
        model_run_limit: int = 8,
    ) -> None:
        self.in_memory_saver = checkpointer or InMemorySaver()
        self.model = model
        self.max_tool_retries = max_tool_retries
        self.max_model_retries = max_model_retries
        self.model_thread_limit = model_thread_limit
        self.model_run_limit = model_run_limit
        self.prompts = SystemInstructions()

    def _build_model_chain(
        self, temperature: float = 0.2
    ) -> tuple[BaseChatModel | str, list[BaseChatModel]]:
        """
        Build the primary model and fallback chain in preferred order:
        groq > gemini > ollama.
        """
        if self.model is not None:
            return self.model, []

        candidates: list[BaseChatModel] = []

        if os.getenv("GROQ_API_KEY"):
            candidates.append(
                ChatGroq(
                    model=GROQ_MODEL,
                    temperature=temperature,
                )
            )

        if os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"):
            candidates.append(
                ChatGoogleGenerativeAI(
                    model=GEMINI_MODEL,
                    temperature=temperature,
                )
            )

        candidates.append(
            ChatOllama(
                model=OLLAMA_MODEL,
                temperature=temperature,
            )
        )

        return candidates[0], candidates[1:]

    def _build_common_middlewares(
        self,
        fallback_models: list[BaseChatModel],
        include_tool_retry: bool = False,
    ) -> list:
        """Create shared v2 middlewares applied across agents."""
        middlewares: list = [
            PIIMiddleware(
                "sensitive_file",
                detector=SENSITIVE_FILE_REGEX,
                strategy="block",
                apply_to_input=True,
                apply_to_output=False,
                apply_to_tool_results=True,
            ),
            PIIMiddleware(
                "credit_card",
                strategy="redact",
                apply_to_input=True,
                apply_to_output=False,
                apply_to_tool_results=True,
            ),
            ModelCallLimitMiddleware(
                thread_limit=self.model_thread_limit,
                run_limit=self.model_run_limit,
                exit_behavior="end",
            ),
            ModelRetryMiddleware(
                max_retries = self.max_model_retries,
                backoff_factor=2.0,
                initial_delay=1.0
            )
        ]

        if include_tool_retry:
            middlewares.append(ToolRetryMiddleware(max_retries=self.max_tool_retries))

        if fallback_models:
            middlewares.append(ModelFallbackMiddleware(*fallback_models))

        return middlewares

    def ScannerAgent(self):
        primary_model, fallback_models = self._build_model_chain(temperature=0.1)
        return create_agent(
            model=primary_model,
            tools=[read_folder_dir],
            system_prompt=self.prompts.ScannerAgentPrompt(),
            response_format=ToolStrategy(ScannerAiResponse),
            checkpointer=self.in_memory_saver,
            name="scanner_agent",
            middleware=self._build_common_middlewares(
                fallback_models=fallback_models,
                include_tool_retry=True,
            ),
        )

    def PlannerAgent(self):
        primary_model, fallback_models = self._build_model_chain(temperature=0.2)
        return create_agent(
            model=primary_model,
            tools=[],
            system_prompt=self.prompts.PlannerAgentPrompt(),
            response_format=ToolStrategy(PlannerAiResponse),
            checkpointer=self.in_memory_saver,
            name="planner_agent",
            middleware=self._build_common_middlewares(
                fallback_models=fallback_models,
                include_tool_retry=False,
            ),
        )

    def ExecutorAgent(self):
        primary_model, fallback_models = self._build_model_chain(temperature=0.0)
        middlewares = self._build_common_middlewares(
            fallback_models=fallback_models,
            include_tool_retry=True,
        )
        middlewares.insert(
            0,
            HumanInTheLoopMiddleware(
                interrupt_on={
                    "delete_file": {
                        "allowed_decisions": ["approve", "reject"],
                    }
                },
                description_prefix="Deleting a file requires human approval",
            ),
        )
        return create_agent(
            model=primary_model,
            tools=[
                read_folder_dir,
                create_single_folder,
                create_multiple_folders,
                create_file,
                rename_file,
                delete_file,
                move_file,
                zip_folder,
                copy_file,
                read_file_metadata,
                search_files,
                read_text_file,
                calculate_checksum,
                verify_archive,
            ],
            system_prompt=self.prompts.ExecutorAgentPrompt(),
            response_format=ToolStrategy(ExecutorAiResponse),
            checkpointer=self.in_memory_saver,
            name="executor_agent",
            middleware=middlewares,
        )

    def ReportAgent(self):
        primary_model, fallback_models = self._build_model_chain(temperature=0.2)
        return create_agent(
            model=primary_model,
            tools=[create_file],
            system_prompt=self.prompts.ReportAgentPrompt(),
            response_format=ToolStrategy(ReportAiResponse),
            checkpointer=self.in_memory_saver,
            name="report_agent",
            middleware=self._build_common_middlewares(
                fallback_models=fallback_models,
                include_tool_retry=True,
            ),
        )
