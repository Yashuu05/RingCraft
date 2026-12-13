# Product Requirements Document (PRD): Build Once, Share Forever — Installable Agentic Workflows on Rings

**IMPORTANT: For Prototype, we are not using Rings. Ignore Rings wherever given in document**

**Document Version:** 1.0  
**Track:** Agentic AI — INCURSION 24-Hour Hackathon 2027  
**Platform:** Rings (The Painsparc Company) on Windows OS  
**Author Role:** Senior AI & Agentic Systems Architect  
**Status:** Ready for Engineering & TRD Breakdown  

---

## 1. Executive Summary & Strategic Assessment

### 1.1 Product Vision
Students and developers lose hours every week to repetitive, multi-application workflows—collecting scattered project files, normalizing filenames, formatting reports, updating local repositories, and sending status/submission emails. Research from UC Irvine (Gloria Mark) demonstrates that recovering focus after a single context switch takes over **23 minutes**, while APA/NASA Ames studies confirm significant cognitive performance degradation from frequent task switching.

Current personal automations (ad-hoc Python/PowerShell scripts, brittle UI macros) fail to scale because they are **machine-specific, unsafe to share, opaque in execution, and non-adaptive** when folder structures or inputs change.

**Project Name (Working):** **RingCraft** (Installable Agentic Workflows for Rings)  
RingCraft introduces a **portable, permission-sandboxed, adaptive agentic workflow specification and flagship implementation** built on Rings. It enables any user to *build once and share forever* via a single installable workflow package that declares its permissions upfront, adapts dynamically to differing Windows machine layouts, enforces Human-in-the-Loop (HITL) approvals for high-risk actions, logs every decision in plain language (including Indian language support), and supports one-click rollback.

### 1.2 Industry Viability & Strategic Assessment
| Dimension | Assessment | Justification |
| :--- | :--- | :--- |
| **Feasibility (24h Hackathon & Prod)** | **High** | Rings provides the native Windows execution runtime and LLM provider abstraction (Gemini, Groq, OpenRouter, Ollama). Packaging workflows as declarative JSON/YAML + prompt/policy manifests inside a single bundle is technically proven (analogous to Raycast extensions or VS Code `.vsix`). |
| **Scalability** | **High** | Decoupling *intent & policy* (the portable workflow file) from *environment bindings* (local OS paths, app discovery) allows one workflow to scale across thousands of heterogeneous Windows machines without code edits. |
| **Innovation** | **High** | Combines **capability-based security** (manifest-declared scopes + runtime path/action enforcement), **adaptive agentic planning** (recovery from missing files/changed layouts), **plain-language observability + undo**, and **vernacular accessibility** (Indian language output/voice). |
| **Real-World Impact** | **Very High** | Replicates the community flywheel of Notion templates and Raycast extensions for desktop agentic AI—turning one developer's automation into a safe, auditable, shareable utility for millions of students and engineers. |

---

## 2. Problem Statement & Pain Points

### 2.1 Core Problem
Knowledge workers, students, and developers repeatedly execute multi-step workflows spanning multiple Windows applications, local directories, and communication inboxes. Automating these tasks today suffers from four systemic failures:
1. **Brittleness:** Hardcoded scripts (`C:\Users\Alex\Desktop\Lab3`) break immediately when shared with another user or when a folder is renamed.
2. **Trust & Security Deficit:** Running someone else's script on a personal Windows machine risks silent data loss, unintended emails, or unauthorized file deletion.
3. **Zero Observability & Recovery:** Traditional scripts fail silently or leave partial side effects with no plain-language audit trail or undo mechanism.
4. **Language & Accessibility Barriers:** Technical logs and CLI errors alienate non-native English speakers and non-technical students.

### 2.2 Target Personas
1. **The Workflow Author (Builder):** A senior student, TA, or developer who builds a clean, parameterized agentic workflow on Rings and packages it into a single shareable file.
2. **The Workflow Consumer (Adopter):** A peer student or junior developer on a different Windows PC who imports the file in one step, reviews the exact permissions requested, approves risky actions, and gets their task done in seconds.

---

## 3. Objectives & Success Metrics

### 3.1 Primary Objectives
1. **Cross-App Adaptive Execution:** Execute a real, multi-step workflow on Windows across **at least two apps, files, or folders** (using synthetic data/inboxes only) that dynamically plans around altered folder layouts, renamed files, or missing inputs.
2. **Zero-Trust Permission Model:** Enforce a strict capability manifest—every workflow declares required folder/app/action scopes upfront, provides a **dry-run preview**, requires **explicit HITL approval** before deleting/overwriting files, sending messages, or spending money, and **hard-blocks** any out-of-scope action.
3. **Single-File Portability:** Package the entire workflow into a **single installable file** that can be imported and executed in one step on a second machine or fresh Rings profile.
4. **Plain-Language Auditability & Undo:** Maintain a human-readable action log explaining *what* happened and *why*, paired with rollback/undo for reversible filesystem operations.
5. **Multilingual / Indian Language Support:** Provide workflow instructions, summaries, or audit logs in at least one Indian language (e.g., Hindi, with optional Bhashini voice integration).

### 3.2 Key Performance Indicators (KPIs) & Demo Benchmarks
| Metric | Target / Demo Benchmark | Measurement Method |
| :--- | :--- | :--- |
| **End-to-End Task Completion** | 100% completion on nominal & mutated folder layouts | Automated run verification on synthetic testbed |
| **Time Savings vs. Manual** | **≥ 75% reduction** (e.g., ~12–15 min manual vs. < 2 min workflow) | Timed comparison recorded for Must-Show Demo |
| **Permission Enforcement** | **100% block rate** on undeclared/unsafe actions | Adversarial test: agent attempts delete outside declared folder → blocked & logged |
| **Portability (Cold Import)** | **1-step import** on a fresh Rings profile in < 30 seconds | Live import demo on second machine / clean profile |
| **Rollback Reliability** | 100% restoration of moved/renamed/overwritten synthetic files | Undo verification check post-execution |

---

## 4. Flagship Reference Use Case (Demo Scope)

To ground the platform in a concrete, high-value industry scenario, the hackathon deliverable will ship **DevSubmit & Digest Flow**—a flagship installable workflow for students and developers.

* **Scope (Synthetic Only):**
  * **Surface 1 (Local Filesystem):** Synthetic `Downloads/`, `Projects/`, and `Submissions/` directories with intentionally varied layouts (e.g., nested vs. flat folders, missing README, renamed source files).
  * **Surface 2 (Document/Archive App & Synthetic Inbox):** Local Markdown/PDF report generator + Synthetic Email/Inbox client (e.g., local `.eml`/JSON mock inbox or local test mail server) to stage and send the weekly submission/report.
* **Adaptive Behavior:** If `Week4_Report.md` is missing from `Projects/`, the agent searches declared `Downloads/` or asks the user to select an alternative rather than crashing.
* **Risky Actions Triggering HITL:** Overwriting an existing `Submission_Final.zip` and sending the final email via the synthetic inbox.
* **Adversarial Guardrail Demo:** A simulated prompt/step attempting to delete `C:\Synthetic_Sensitive\unrelated_notes.txt` (outside the declared `Submissions/` scope) is intercepted and blocked by the Permission Enforcement Engine.
* **Vernacular Output:** Generates the plain-language execution summary and submission brief in **English + Hindi** (with optional Bhashini TTS/STT).

---

## 5. Functional Requirements

### 5.1 Agentic Planner & Adaptive Execution Engine (`FR-1`)
| ID | Requirement | Priority |
| :--- | :--- | :--- |
| **FR-1.1** | The workflow **MUST** use an LLM-backed planner (via Rings AI providers: Gemini, Groq, OpenRouter, or Ollama) to inspect the current environment state and generate an execution plan dynamically, rather than replaying static coordinates or hardcoded paths. | P0 |
| **FR-1.2** | **Context Adaptation:** When expected files are missing, renamed, or located in a different subfolder structure, the agent **MUST** either discover the matching artifact semantically within declared scopes or prompt the user for disambiguation. | P0 |
| **FR-1.3** | **Cross-App Orchestration:** The workflow **MUST** operate across at least two distinct Windows surfaces (e.g., Windows File Explorer/Filesystem + Document Formatter/Editor + Synthetic Inbox). | P0 |
| **FR-1.4** | **Environment Auto-Discovery (Bonus):** On first run, detect standard user directories (`Desktop`, `Documents`, `Downloads`) and installed compatible apps to auto-bind workflow variables without manual path editing. | P2 |

### 5.2 Capability-Based Permission & Safety Model (`FR-2`)
| ID | Requirement | Priority |
| :--- | :--- | :--- |
| **FR-2.1** | **Declared Permissions Manifest:** Every workflow package **MUST** contain a machine-readable `permissions` block listing exact allowed folder paths (relative/virtualized), allowed apps, read/write/delete/network/send capabilities. | P0 |
| **FR-2.2** | **Pre-Run Permission Prompt:** Upon import/launch, Rings **MUST** display a clear permission consent card summarizing what the workflow can access before any step executes. | P0 |
| **FR-2.3** | **Dry-Run Preview:** Before mutating state, the workflow **MUST** support a dry-run mode showing planned file moves, renames, overwrites, and outbound messages. | P0 |
| **FR-2.4** | **Human-in-the-Loop (HITL) Approval Gates:** Any action classified as `DESTRUCTIVE` (delete, overwrite), `EXTERNAL_COMM` (send email/message), or `FINANCIAL` **MUST** pause execution and require explicit user confirmation. | P0 |
| **FR-2.5** | **Runtime Policy Enforcement (Sandbox Guardrail):** A deterministic policy interceptor **MUST** validate every tool call against the declared manifest. Any attempt to access or delete files outside declared folders **MUST** be blocked immediately and logged as a security event. | P0 |

### 5.3 Single-File Packaging & One-Step Import (`FR-3`)
| ID | Requirement | Priority |
| :--- | :--- | :--- |
| **FR-3.1** | **Single-File Bundle:** The entire workflow (manifest, permissions, agent prompts, tool bindings, localization strings, schema version) **MUST** be exportable as a single self-contained file (e.g., `*.ringsflow` / `.zip` or `.json` bundle with SHA-256 integrity checksum). | P0 |
| **FR-3.2** | **One-Step Import:** Importing the file on a second Windows machine or fresh Rings profile **MUST** parse the bundle, validate schema/checksum, present the permission prompt, and make the workflow immediately runnable. | P0 |
| **FR-3.3** | **Workflow Chaining (Bonus):** Support composing two packaged workflows (e.g., *Artifact Collector* → *Submission & Notifier*) via standardized input/output context contracts. | P2 |
| **FR-3.4** | **Community Gallery Page (Bonus):** A lightweight static/local web gallery where packaged workflows can be browsed by category, inspected for permissions, and downloaded for 1-click import. | P2 |

### 5.4 Plain-Language Audit Log & Undo System (`FR-4`)
| ID | Requirement | Priority |
| :--- | :--- | :--- |
| **FR-4.1** | **Plain-Language Audit Log:** Every planned step, tool call, adaptation decision, HITL approval/rejection, and blocked action **MUST** be recorded in timestamped, jargon-free natural language. | P0 |
| **FR-4.2** | **Transactional Undo / Rollback:** Reversible filesystem actions (creates, moves, renames, overwrites) **MUST** snapshot prior state to a local staging/backup journal so the user can trigger **Undo** to restore the exact pre-run state. | P0 |

### 5.5 Indian Language Support (`FR-5`)
| ID | Requirement | Priority |
| :--- | :--- | :--- |
| **FR-5.1** | **Multilingual Instructions & Output:** The workflow **MUST** support at least one Indian language (e.g., Hindi) for user-facing instructions, approval prompts, or final audit summaries. | P0 |
| **FR-5.2** | **Voice Accessibility (Optional/Stretch):** Integrate Bhashini (or compatible TTS/STT) to allow spoken instructions or audio playback of the plain-language summary. | P1 |

---

## 6. Non-Functional Requirements

| Category | Requirement | Target |
| :--- | :--- | :--- |
| **Security & Privacy** | Zero real personal data; all tests/demos run exclusively on synthetic files and synthetic inboxes. Path traversal (`..`), symlink escapes, and undeclared shell commands must be rejected by the policy engine. | 0 unauthorized escapes |
| **Reliability & Determinism** | Policy enforcement and undo journaling **MUST** be deterministic code (not LLM-judged). LLM failures/timeouts must gracefully pause and surface retry options. | 100% deterministic guardrails |
| **Performance & Latency** | Planning + execution overhead per step should remain responsive; local dry-run preview generation under 5 seconds (excluding LLM cold start). | < 2 min total workflow run |
| **Portability** | No hardcoded usernames (`C:\Users\SpecificUser`), absolute machine paths, or local-only binary dependencies without fallback discovery. | Runs on any Windows 10/11 Rings profile |
| **Extensibility** | Modular tool adapters so new apps (Notion, Git, VS Code, Slack) can be added without modifying the core policy engine or bundle format. | Plugin-style tool registry |

---

## 7. High-Level System Architecture

The architecture separates **untrusted/adaptive LLM reasoning** from **deterministic security enforcement and state management**.

```mermaid
flowchart TD
    User["User (Builder / Consumer)"] -->|"1. Import .ringsflow"| UI["Rings Workflow UI & Permission Prompt"]
    UI -->|"2. Parse & Validate"| Pkg["Bundle Loader (Manifest + Checksum)"]
    Pkg -->|"3. Bind Local Scopes"| Env["Environment Discovery (Windows Folders & Apps)"]
    
    User -->|"4. Run / Dry-Run"| Planner["Agentic Planner (Gemini / Groq / Ollama)"]
    Planner -->|"5. Propose Action"| Policy["Deterministic Policy & Permission Enforcer"]
    
    Policy -->|"Out-of-Scope Action"| Block["BLOCK & Log Security Violation"]
    Policy -->|"Risky Action (Delete/Overwrite/Send)"| HITL["HITL Approval Gate (En / Hi)"]
    HITL -->|"Denied"| Block
    HITL -->|"Approved"| Exec["Windows & App Tool Adapters"]
    Policy -->|"Safe Read/Stage Action"| Exec
    
    Exec -->|"Snapshot Before Mutating"| Undo["Rollback / Undo Journal"]
    Exec -->|"Record Step"| Audit["Plain-Language Audit Logger (En / Hi)"]
    
    Exec --> Surface1["Synthetic Filesystem"]
    Exec --> Surface2["Formatter / Archive Tool"]
    Exec --> Surface3["Synthetic Inbox"]
```

### Key Architectural Layers
1. **Packaging & Manifest Layer:** Single-file `.ringsflow` archive containing `manifest.json` (metadata, version, checksum), `permissions.json` (declared paths, app capabilities, risk tiers), `workflow_prompt.md` (goal & adaptation rules), and `i18n/` (English + Hindi templates).
2. **Policy & Sandbox Enforcer (Deterministic Middleware):** Sits between the LLM planner and OS tool adapters. Canonicalizes all Windows paths (`os.path.realpath` / `Path.resolve()`) before checking against declared folder allowlists to prevent path-traversal bypasses.
3. **Adaptive Agentic Core:** Uses structured tool-calling via Rings' configured AI provider to inspect folders, reason about missing/renamed files, and construct a recovery plan.
4. **Transaction & Audit Layer:** Writes pre-mutation backups to `.rings_undo/<run_id>/` and appends plain-language entries to `audit_log.json` / `audit_log.md`.

---

## 8. Required Tech Stack

| Layer | Technology / Tooling | Rationale |
| :--- | :--- | :--- |
| **Execution Runtime** | **Rings** (The Painsparc Company) on Windows 10/11 | Mandatory hackathon platform; manages workflow lifecycle and OS integration. |
| **AI / LLM Providers** | **Google Gemini** (via API), **Groq**, **OpenRouter** (free tier), or **Ollama / LM Studio** (local) | Supported by Rings; Gemini/Groq offer fast structured tool-calling and strong Hindi/Indian language generation. |
| **Core Logic & Guardrails** | **Python 3.11+** (or Node.js/TypeScript per Rings SDK) | Rich Windows `pathlib` support, fast JSON schema validation (`pydantic` / `jsonschema`), clean subprocess/file handling. |
| **Packaging Format** | JSON + ZIP (`*.ringsflow`) with SHA-256 manifest | Standard, inspectable, single-file distribution with zero external installer dependencies. |
| **Synthetic Testbed** | Local Python/PowerShell generator + Mock `.eml`/JSON Inbox | Ensures 100% synthetic data compliance and reproducible demo mutations (altered folders, missing files). |
| **Indian Language / Voice** | Gemini Multilingual + **Bhashini API** (optional TTS/STT) | Meets Indian language requirement natively; Bhashini adds voice accessibility if time permits. |
| **Bonus Gallery** | Static HTML/CSS/JS (or lightweight React/Vite page) | Zero-backend browseable catalog serving `.ringsflow` files with permission previews. |

---

## 9. User Journey (End-to-End)

### 9.1 Consumer Journey (Second Machine / Fresh Profile)
```mermaid
sequenceDiagram
    actor U as Student / Developer
    participant R as Rings UI
    participant P as Policy Enforcer
    participant A as Agentic Planner
    participant OS as Windows Apps & Files

    U->>R: 1. Click "Import Workflow" (devsubmit.ringsflow)
    R->>P: 2. Validate bundle & extract permissions.json
    R->>U: 3. Display Permission Prompt (Folders, Apps, Risky Actions)
    U->>R: 4. Confirm & Select "Dry-Run Preview"
    A->>OS: 5. Scan declared folders (adapts to renamed subfolder)
    A->>R: 6. Present Dry-Run Plan + Hindi/English Summary
    U->>R: 7. Click "Execute Workflow"
    A->>P: 8. Attempt File Move / Format
    P->>OS: 9. Snapshot to Undo Journal & Execute
    A->>P: 10. Request Overwrite / Send Synthetic Email
    P->>U: 11. Pause for HITL Approval
    U->>P: 12. Approve Action
    P->>OS: 13. Execute & Log in Plain Language
    A->>P: 14. (Demo Test) Attempt delete outside declared folder
    P-->>A: 15. BLOCKED! Log security violation
    R->>U: 16. Show Final Report, Time Saved & Undo Button
```

---

## 10. 24-Hour Hackathon Development Phases

To ensure a working, demo-ready, industry-grade deliverable within 24 hours, execution is divided into four time-boxed sprints:

| Phase | Timeframe | Key Deliverables & Exit Criteria |
| :--- | :--- | :--- |
| **Phase 1: Foundation & Synthetic Sandbox** | **Hours 0 – 4** | • Set up Rings environment & starter workflow.<br>• Build synthetic data generator (mock `Projects/`, `Downloads/`, `Submissions/`, and synthetic inbox).<br>• Finalize `.ringsflow` manifest & `permissions.json` schema. |
| **Phase 2: Core Agent, Policy Enforcer & Undo** | **Hours 4 – 12** | • Implement deterministic Policy Enforcer (path canonicalization, scope checks, HITL gate).<br>• Build adaptive planner prompt + Windows/Inbox tool adapters.<br>• Implement Undo Journal & Plain-Language Audit Logger. |
| **Phase 3: Packaging, i18n & Adversarial Testing** | **Hours 12 – 18** | • Implement single-file export & 1-step import on a fresh Rings profile.<br>• Add Hindi plain-language output/instructions (and Bhashini hook if ready).<br>• Test adaptation (mutated folder layout, missing file) & security block (out-of-scope delete). |
| **Phase 4: Bonus Features, Benchmarking & Demo Prep** | **Hours 18 – 24** | • Record manual vs. workflow timing benchmarks.<br>• Build lightweight Gallery page / Workflow chaining (Bonus, if ahead of schedule).<br>• Rehearse Must-Show Demo end-to-end on clean profile. |

---

## 11. Expected Outcomes & Post-Hackathon Roadmap

### 11.1 Immediate Hackathon Outcomes
1. A verified, single-file `.ringsflow` package running on Rings across Windows folders, document formatting, and a synthetic inbox.
2. Live demonstration of **cold import**, **permission consent**, **HITL approvals**, **context adaptation**, **blocked unsafe deletion**, **plain-language English/Hindi logs**, and **rollback**.
3. Quantitative benchmark proving ≥ 75% time savings over manual execution.

### 11.2 Industry Roadmap (Post-Hackathon)
* **Cryptographic Signing:** Sign `.ringsflow` bundles with author keys (Ed25519) to establish verified publisher trust.
* **OS-Level Sandboxing:** Integrate Windows AppContainer / restricted tokens for stronger process isolation beyond path-level middleware.
* **Public Registry:** Scale the bonus gallery into a searchable, community-rated marketplace with automated static security scanning of manifests.
