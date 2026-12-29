# RingCraft — Database Migrations Guide (Alembic)

**Configuration:** `alembic.ini` + `migrations/env.py` (resolves `DATABASE_URL` from `backend.core.config.get_settings()`).  
**Initial Revision:** `824fd2fccd0f` (`phase_03_domain_schema`)

---

## 1. Common Commands (`.venv`)

```powershell
# Upgrade local database to latest revision
.\.venv\Scripts\python.exe -m alembic upgrade head

# Inspect current revision
.\.venv\Scripts\python.exe -m alembic current

# View migration history
.\.venv\Scripts\python.exe -m alembic history

# Generate a new migration (after updating backend/models/)
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe_change"
```

## 2. Safety Rules
- **Backup First:** Before running migrations on an existing database, copy `runtime_data/ringcraft.db` to a backup file.
- **No Auto-Destructive Startup Migrations:** FastAPI startup does **not** run destructive migrations automatically; `GET /api/v1/health/ready` returns `503` with `"Run: python -m alembic upgrade head"` if the schema is uninitialized or behind head.
- **SQLite Batch Mode:** `migrations/env.py` enables `render_as_batch=True` and `PRAGMA foreign_keys=ON` for SQLite.
- **Disposable Downgrade Testing:** Always test `alembic downgrade base` on a temporary database (`DATABASE_URL=sqlite:///.../temp.db`), never on the active development database.
