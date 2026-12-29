# RingCraft — Security Threat Model (Phase 04)

**Version:** `1.0.0` | **Date:** 2026-12-29

---

## 1. Protected Assets
1. **User Documents & Project Directories:** Local files and folders on the user's Windows PC.
2. **Sensitive Files:** `.env`, private keys (`id_rsa`, `*.pem`, `*.key`), service account JSONs (`*firebase-adminsdk*.json`, `serviceAccountKey.json`), `bank_statement*`, `passwords_backup*`, `credentials*`, `secrets*`.
3. **RingCraft Runtime Assets:** SQLite databases (`runtime_data/ringcraft.db`), `.rings_undo/` recovery directories, `backend/security/` configs.
4. **Local Environment Bindings & Permission Grants:** Profile-scoped resource roots and explicit user consent records.
5. **Execution Plans, Approval Records & Audit History:** Immutable plan hashes, action-bound `HITLApproval` records, and append-only `AuditLog` entries.
6. **Credentials & Tokens:** Firebase service account keys, LLM provider keys (`GROQ_API_KEY`, `GEMINI_API_KEY`), and `LOCAL_API_TOKEN`.

---

## 2. Trust Boundaries
1. **User Input** → validated by Pydantic v2 (`extra="forbid"`).
2. **LLM-Generated Workflow / Agent Output** → untrusted proposal; evaluated by `DeterministicPolicyEngine`.
3. **Imported Cloud Workflow** → untrusted portable definition; zero automatic local grants.
4. **Local Environment Bindings** → symbolic key resolution only; never grants permission.
5. **Persisted Execution Plan** → immutable after approval; verified by recomputed SHA-256 `plan_hash`.
6. **Permission Grants & HITL Approvals** → deny-by-default; bound to `profile_id`, `workflow_version_id`, `plan_hash`, and `action_fingerprint`.
7. **Tool Invocation & OS Filesystem** → `PathPolicyGuard` validates before execution (legacy tools marked `LEGACY_UNGUARDED` until Phase 05).
8. **Cloud-Local Transfer Boundary** → `CLOUD` mode cannot authorise or execute local filesystem operations.

---

## 3. Threat Inventory & Controls

| Threat | Attack Surface | Protected Asset | Existing Controls (Phases 01–03B) | Phase 04 Control | Remaining Limitation / Future Phase |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Prompt Injection** | Filenames, file contents, imported workflow prompts | User files, permissions | Prompt instructions | Deterministic policy engine ignores LLM instructions; treats names/text as data | Agent prompt hardening in Phases 07–09 |
| **Path Traversal & Sibling Prefix Escape** | Tool path parameters | Host filesystem | None in tools | `PathPolicyGuard` with `Path.resolve()` + `is_relative_to()` + lexical traversal checks | Legacy `tool_registry.py` unguarded until Phase 05 |
| **UNC / Device / ADS / Reserved Names** | Windows path arguments | OS devices, network shares | None | Windows lexical & namespace rejection (`\\server\share`, `\\?\`, `\\.\`, `CON`, `NUL`, `:stream`, trailing dots/spaces) | Verified on Windows 11; handle-level checks in Phase 05 |
| **Symlink & Junction Escape** | Redirected files/folders inside allowed root | Out-of-scope files | None | Ancestor & target reparse-point / symlink inspection (`is_symlink()`, `st_reparse_point`) | Hard-link aliases & TOCTOU races require Phase 05/06 pre-op revalidation |
| **Sensitive File Disclosure** | Read, list, copy, move, zip | `.env`, keys, DBs, credentials | `PIIMiddleware` regex on 11 patterns | `SensitiveResourcePolicy` hard-deny (overrides grants & approvals) | Filename-based; content scanning for arbitrary secrets deferred |
| **Unauthorised Overwrite** | `create_file`, `rename_file`, `move_file`, `zip_folder` | Existing user files | None (`create_file` overwrites) | `OperationPolicy` denies existing-file overwrites in Phase 04 | Tool-level enforcement in Phase 05; backup/undo in Phase 06 |
| **Recursive Archive Leakage** | `zip_folder` | Nested sensitive files | None | `RecursiveValidator` checks every member, enforces depth/count/size limits, blocks output-inside-input | Tool-level `zip_folder` integration in Phase 05 |
| **Plan Tampering & Approval Replay** | Modified steps, replayed approvals | Execution integrity | `plan_hash` & `action_fingerprint` stored | `ExecutionPlanValidator` recomputes hash; `ApprovalEvaluator` binds profile, run, step, plan_hash, fingerprint | Graph pause/resume in Phase 11 |
| **Cross-Profile & Cloud-to-Local Escalation** | `CLOUD` mode, imported flows | Local PC | `CrossProfileMismatchError` | `CLOUD` mode & Firebase UID hard-denied for local actions; zero auto-grants | Secure device pairing in later phase |
| **TOCTOU Race Conditions** | Time gap between check and tool I/O | Filesystem integrity | None | `revalidate_path()` interface defined; short-lived decisions | Immediate pre-op check & atomic I/O in Phases 05–06 |
