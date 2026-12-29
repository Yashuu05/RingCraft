# RingCraft — Local Backend Setup Guide (Phase 02)

---

## 1. Prerequisites
- **OS:** Windows 10 / 11
- **Python:** **Python 3.11** (matching `langgraph.json`). Verify with:
  ```powershell
  py -0p
  ```

## 2. Virtual Environment Setup (`.venv`)
Create and use the repository-local Python 3.11 virtual environment:
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

## 3. Environment Configuration
1. Copy `.env.example` to `.env` (never commit `.env`):
   ```powershell
   Copy-Item .env.example .env
   ```
2. **Local API Token:** Set `LOCAL_API_TOKEN` in `.env` for local testing (or leave blank to auto-generate an ephemeral token per process start).
3. **LLM Keys:** Optional for Phase 02. The FastAPI server starts and passes health/readiness checks without `GROQ_API_KEY` or `GEMINI_API_KEY`.

## 4. Database Configuration & Migrations (Alembic)
- Default `DATABASE_URL`: `sqlite:///./runtime_data/ringcraft.db`
- Apply schema migrations before starting or checking `/api/v1/health/ready`:
  ```powershell
  .\.venv\Scripts\python.exe -m alembic upgrade head
  ```
- Existing databases are never overwritten on startup. FastAPI `/api/v1/health/ready` returns `503` if migrations have not been applied.

## 5. Starting the Backend Server
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **OpenAPI JSON:** `http://127.0.0.1:8000/openapi.json`

## 6. Running Automated Tests
```powershell
# Verify test collection
.\.venv\Scripts\python.exe -m pytest --collect-only -q

# Run all Phase 02 unit & integration tests (offline, no LLM keys required)
.\.venv\Scripts\python.exe -m pytest tests/integration tests/unit_tests/test_app_config.py tests/unit_tests/test_database.py tests/unit_tests/test_api_security.py tests/unit_tests/test_api_errors.py tests/unit_tests/test_tools_pytest.py -v
```

## 7. Frontend Connection Configuration (Akhilesh)
- Frontend runs on `http://localhost:5173` (`npm run dev`).
- CORS allows `http://localhost:5173` and `http://127.0.0.1:5173`.
- Protected `POST` endpoints require `X-RingCraft-Token: <LOCAL_API_TOKEN>`.

## 8. Troubleshooting & Known Limitations
- **401 Unauthorized on `/sandbox/generate`:** Ensure `X-RingCraft-Token` matches `LOCAL_API_TOKEN` in `.env`.
- **400 Invalid Host header:** Only `127.0.0.1`, `localhost`, and `testserver` are permitted by `TrustedHostMiddleware`.
- **Pre-existing v1 Test Failure:** `tests/test_workflow_v1.py::TestWorkflowV1::test_end_to_end_workflow_v1_with_synthetic_workspace` fails due to pre-existing direct call to `read_folder_dir(str(...))` instead of `.invoke(...)`.
- **Disabled / Blocked Features:** Workflow execution endpoints are disabled in Phase 02, and official Rings integration remains `blocked`.
