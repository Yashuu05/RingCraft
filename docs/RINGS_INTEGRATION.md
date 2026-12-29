# RingCraft — Official Rings Integration Discovery

**Phase:** 01 / 18  
**Date:** 2026-12-29  
**Integration Readiness Status:** `BLOCKED_MISSING_OFFICIAL_DOCUMENTATION` (and `BLOCKED_RUNTIME_UNAVAILABLE` locally)

---

## 1. Verified Information & Sources

Based on repository documents (`docs/PROBLEM_STATEMENT.md`, `docs/PRD.md`) and public information from the sponsor (**The Painsparc Company**, [thepainsparccompany.com](https://www.thepainsparccompany.com)):

1. **What Rings Is (Verified):** Rings is a Windows 11 desktop application (supporting x64 and native ARM64) developed by **The Painsparc Company** (Pune, India). Its core function is workspace and workflow state persistence—capturing active apps, open folders, and windows for a project and restoring them later.
2. **Licensing & Setup (Verified):** Distributed as a Windows 11 beta installer configured via GitHub or invite codes under `Settings > License`.
3. **Local Machine Availability (Verified):** `Get-Command rings` returned no installed executable, and `pip list` returned no `rings` Python package on this machine.
4. **Repository Contradiction (Verified):**
   - `docs/PROBLEM_STATEMENT.md` states: *"Build an agentic workflow on Rings... Package the workflow as a single installable file that another user can import and run in one step"*.
   - `docs/PRD.md` line 3 states: **`IMPORTANT: For Prototype, we are not using Rings. Ignore Rings wherever given in document`**.

---

## 2. Capabilities & Schema Verification Matrix

| Investigation Area | Status | Evidence / Finding |
| :--- | :--- | :--- |
| 1. Official Rings runtime requirements | **UNVERIFIED (Public)** | Windows 11 (x64/ARM64) noted publicly; no CLI/SDK runtime spec found. |
| 2. Windows installation procedure | **PARTIAL** | Beta installer via `thepainsparccompany.com` + invite code; no silent/SDK setup documented. |
| 3. Supported workflow file formats | **UNVERIFIED** | No public schema or format specification found. |
| 4. Official package extensions (`.ringflow` / `.ringsflow`) | **UNVERIFIED (Internal Proposal)** | `.ringflow` (PDF/backend.md) and `.ringsflow` (PRD.md) are **internal RingCraft proposals**, NOT verified official Rings extensions. |
| 5. Workflow manifest structure | **UNVERIFIED** | `manifest.json` / `permissions.json` in `PRD.md` are RingCraft-proposed, not sponsor-verified. |
| 6–8. Desktop, filesystem & app connectors | **UNVERIFIED** | Workspace window/app restoration is documented for the GUI app; no public programmatic connector API found. |
| 9–10. Import/export & programmatic execution interfaces | **UNVERIFIED** | No public SDK, CLI, or REST API documentation exists on `thepainsparccompany.com`. |
| 11–15. Permissions, HITL, state, logging, recovery | **UNVERIFIED** | No public Rings runtime APIs for HITL, audit logs, or rollback were found. |
| 16–18. Python / FastAPI / LangGraph integration | **UNVERIFIED** | No official Python SDK or LangGraph adapter exists publicly. |
| 19–20. RP-3 Compliance & Adapter Requirement | **BLOCKED** | Cannot claim RP-3 compliance without sponsor-provided Rings starter workflow & docs. |

---

## 3. Compatibility Assessment & Smoke Test

* **Smoke Test:** **NOT PERFORMED** (`BLOCKED_RUNTIME_UNAVAILABLE` — Rings is not installed and no official starter workflow is present in the repository).
* **Architectural Impact:**
  * Independent **FastAPI + SQLite + LangGraph + Deterministic Policy Engine** foundation work (Phases 02–05) **CAN proceed** locally without Rings.
  * **Finalizing `.ringflow` / `.ringsflow` package export/import and Rings runtime adapters** **CANNOT be finalized** until sponsor-provided Rings documentation / starter workflows are obtained.

---

## 4. Unanswered Questions for INCURSION 2027 / Rings Organisers

1. Where is the official Rings starter workflow and developer documentation referenced in `docs/PROBLEM_STATEMENT.md` (*"The organizers supply Rings setup steps, workflow documentation and a starter example workflow before prototype work begins"*)?
2. Does Rings expose a CLI, local REST/IPC API, or Python/Node SDK to trigger workflows, or is Rings strictly a GUI launcher/workspace restorer?
3. What is the exact official file extension and manifest schema for an installable Rings workflow package?
4. How does Rings handle pre-run permission prompts, HITL approval callbacks, and plain-language audit logs?
5. Given `docs/PRD.md` line 3 (*"For Prototype, we are not using Rings"*), is standalone execution via RingCraft's FastAPI + React + LangGraph stack accepted for RP-3 evaluation, or is a Rings runtime wrapper mandatory?
