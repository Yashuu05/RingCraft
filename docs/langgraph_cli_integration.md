# LangGraph CLI Integration Guide (Local Agent Server)

**Project:** RingCraft (Agentic Workflow Version 2)  
**Official Reference:** [LangGraph CLI Documentation](https://docs.langchain.com/langsmith/cli)

---

## 1. Overview

The **LangGraph CLI** (`langgraph-cli`) lets you run a lightweight **Local Agent Server** directly on your Windows machine without Docker. It exposes your compiled LangGraph workflows over HTTP, provides hot reloading during development, and connects automatically to **LangSmith Studio** so you can visualize, test, debug, and inspect every node, middleware, and state transition in **Version 2** of RingCraft.

### Prerequisites
- `langgraph-cli` is already installed in your local Python environment.
  - For in-memory local dev without Docker, make sure the `[inmem]` extra is available:
    ```powershell
    pip install -U "langgraph-cli[inmem]"
    ```
- Your `.env` file at the project root contains your provider API keys (`GROQ_API_KEY`, `GEMINI_API_KEY`, and optionally `LANGSMITH_API_KEY` for tracing/Studio).
- For local fallback (`ollama`), ensure Ollama is running with `qwen3:8b` pulled.

---

## 2. Project Configuration: `langgraph.json`

`langgraph.json` is the **required configuration file** placed at the repository root (`d:\projects\ringcraft\langgraph.json`). It tells the LangGraph CLI where to find your dependencies, compiled graph entry points, and environment variables.

### Recommended `langgraph.json` for RingCraft

```json
{
  "dependencies": ["."],
  "graphs": {
    "ringcraft_v2": "./backend/workflow/graph.py:graph"
  },
  "env": ".env",
  "python_version": "3.10"
}
```

### Field Reference

| Key | Value in RingCraft | Purpose |
| :--- | :--- | :--- |
| **`dependencies`** | `["."]` | Lists package directories/paths to load. `"."` uses the project root so imports like `backend.workflow.graph` resolve properly alongside `requirements.txt`. |
| **`graphs`** | `{"ringcraft_v2": "./backend/workflow/graph.py:graph"}` | Maps a graph ID (endpoint name in the Agent Server and Studio) to `<file_path>:<variable_or_factory_name>`. Points directly to `graph` exported by [graph.py](../backend/workflow/graph.py). |
| **`env`** | `".env"` | Path to the dotenv file loaded into the Agent Server (`GROQ_API_KEY`, `GEMINI_API_KEY`, etc.). |
| **`python_version`** | `"3.10"` | Python runtime version targeted when building Docker images via `langgraph build` / `langgraph up`. |

> **Tip:** To expose individual Version 2 agents or alternate workflows in Studio alongside the full graph, add extra entries under `graphs` (for example, pointing to a factory function that returns a compiled agent).

---

## 3. Starting the Local Agent Server (`langgraph dev`)

Run `langgraph dev` from the repository root (the directory containing `langgraph.json`):

```powershell
langgraph dev
```

### Common Useful Flags

| Command | Description |
| :--- | :--- |
| `langgraph dev --port 2024` | Run the Agent Server on a specific port (default is `2024`). |
| `langgraph dev --host 127.0.0.1` | Bind strictly to localhost. |
| `langgraph dev --no-browser` | Start the server without automatically opening LangSmith Studio in the browser. |
| `langgraph dev --no-reload` | Disable file-watch hot reloading. |
| `langgraph dev --config path/to/langgraph.json` | Specify a non-default config file path. |

Once running, the CLI prints:
- **API URL:** `http://127.0.0.1:2024` (REST endpoints for runs, threads, state inspection, and streaming)
- **Studio URL:** Direct link to open **LangSmith Studio** connected to your local server

---

## 4. Visualizing & Testing RingCraft Version 2

With `langgraph dev` running, you can test the full `START -> scanner -> planner -> executor -> report -> END` graph interactively:

1. **Sample Input Payload** (pass in Studio or via API):
   ```json
   {
     "user_goal": "Archive Week4_Project into Submissions/Week4_Submission.zip and generate a summary report.",
     "thread_id": "studio-test-001",
     "allowed_directory": [
       "D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox"
     ],
     "sensitive_directory": [
       "D:/projects/ringcraft/demo_workspace/RingCraft_Sandbox/Documents/Personal"
     ]
   }
   ```
2. **Generate a Synthetic Test Sandbox First:**
   ```powershell
   python backend\synthetic\generator.py
   ```
   Choose `normal`, `mutated`, or `security` to test adaptation and middleware guardrails.
3. **What to Observe in Studio:**
   - **Graph Visualization:** Execution path across `scanner`, `planner`, `executor`, and `report`.
   - **State Inspection:** Live values of `project_files`, `missing_files`, `execution_plan`, `completed_steps`, `archive_path`, `report_path`, `execution_logs`, and `errors`.
   - **`HumanInTheLoopMiddleware`:** Pauses execution on `delete_file` calls with `approve` / `reject` decisions (`status: "awaiting_approval"` in `executor_node`).
   - **`PIIMiddleware`:** Blocks sensitive/confidential filenames matching `SENSITIVE_FILE_REGEX` in [policy.py](../backend/security/policy.py) and redacts credit card patterns.
   - **`ModelFallbackMiddleware`:** Falls back automatically across `groq` (`gpt-oss-120b`) -> `gemini` (`gemini-3.8-flash`) -> `ollama` (`qwen3:8b`).

---

## 5. Optional: Docker-Based Server (`langgraph build` / `langgraph up`)

When you are ready to test a containerized Agent Server closer to production:

```powershell
# Build a Docker image from langgraph.json
langgraph build -t ringcraft-agent-server

# Start the containerized Agent Server
langgraph up
```

Use `langgraph dev` for fast local iteration; reserve `langgraph build` / `langgraph up` for containerized testing and deployment checks.

---

## 6. Troubleshooting Notes for RingCraft

- **Checkpointer Compatibility:** The LangGraph Agent Server manages persistence automatically for the top-level graph. [graph.py](../backend/workflow/graph.py) already exports `graph = build_workflow_graph()` with `checkpointer=None`, which is compatible with `langgraph dev`.
- **Windows Path Formatting:** In JSON payloads, use forward slashes (`D:/projects/ringcraft/...`) or escaped backslashes (`D:\\projects\\ringcraft\\...`).
- **Missing API Keys:** If `GROQ_API_KEY` or `GEMINI_API_KEY` are not set in `.env`, `RingflowAgents._build_model_chain` automatically skips that provider and falls back to `ollama` (`qwen3:8b`).
- **`langgraph` Command Not Found:** Run via Python module if Scripts is not on `PATH`:
  ```powershell
  python -m langgraph_cli dev
  ```
