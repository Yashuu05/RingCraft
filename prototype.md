# RingCraft --- Prototype Functional Blueprint

**Event:** INCURSION 2027 \| Rogue Protocol RP-3 --- Build Once, Share Forever\
**Team:** Avengers_Assemble\
**Document purpose:** Define the intended end-to-end prototype behaviour and implementation acceptance criteria.\
**Companion document:** `project.md` remains the source of truth for actual implementation status and architecture.

## 1. Product vision

RingCraft is a personalised agentic workflow platform that transforms natural-language objectives into secure, adaptive, executable and shareable automations. Users describe what they want; the system discovers authorised resources, determines how to accomplish the objective, requests consent, executes approved actions, verifies outcomes and makes the workflow reusable.

The product is the workflow engine, not a chatbot or a submission-packaging utility. The Smart Project Submission Packager is the flagship demonstration of that engine.

**Build once. Adapt anywhere. Execute safely. Share forever.**

## 2. Prototype scope and status

The latest confirmed implementation report is Phase 12: 79 deterministic tests passed, zero failed or skipped. These are reported results, not an independent repository audit. Phase 13 was requested but its completion is unconfirmed.

  ----------------------------------------------------------------------------------------------------------
  Capability                                       Status / prototype requirement
  ------------------------------------------------ ---------------------------------------------------------
  Local FastAPI, SQLite, typed tools               Reported implemented

  Scanner, dynamic planner, adaptive planning      Reported implemented; live LLM not verified

  Dry-run, consent, execution, persistent HITL     Reported implemented

  Journal, rollback, verification, EN/HI reports   Reported implemented

  Single-file export/import and installation       Phase 13; must demonstrate

  Firebase accounts and workflow library           Foundation implemented; live verification pending

  Official Rings runtime                           Required by problem statement; compatibility unverified

  Complete frontend integration                    Pending verification

  Real timing benchmarks and deployment            Pending
  ----------------------------------------------------------------------------------------------------------

The internal `.ringflow` package is not an official Rings format unless verified against sponsor documentation. Obtain official runtime documentation and confirm any prototype-round exemption with organisers. The internal prototype alone must not be represented as satisfying the official integration requirement.

## 3. Architecture and trust boundaries

``` mermaid
flowchart TD
    UI[React TypeScript Vite frontend] --> Local[Authenticated local FastAPI runtime]
    UI --> Cloud[Authenticated cloud API]
    Local --> Scan[Environment scanner]
    Scan --> Plan[Dynamic planner and adaptation]
    Plan --> Preview[Dry-run and consent]
    Preview --> Exec[Controlled executor and HITL]
    Exec --> Tools[Guarded tool dispatcher]
    Tools --> FS[Authorised local resources]
    Exec --> Verify[Verification and reporting]
    Local --> DB[(SQLite plans runs grants audit journal)]
    Cloud --> FB[(Firebase profiles and portable workflows)]
```

-   Local runtime: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy, Alembic, SQLite; LangGraph/LangChain planning foundation. Local endpoint is `127.0.0.1:8000` with authenticated requests and restricted origins.
-   Cloud: Firebase Authentication and Firestore via server-mediated APIs. Cloud authentication does not confer local filesystem access. Cloud mode must not expose local execution routes.
-   AI: configured Groq/Gemini/Ollama provider strategy; verify actual model availability and credentials before live demonstration. Provider failures must be explicit, not disguised as AI success.
-   Security: deterministic policies, not LLM decisions, authorise operations. Local tokens and service-account credentials must never be embedded in frontend bundles or packages.
-   Keep execution plans, private paths, grants, logs, snapshots and user documents local. Cloud sharing carries portable definitions only.
-   For the initial demo run frontend and local backend on the demonstration laptop. A hosted website alone cannot provide arbitrary local filesystem access. Any hosted-to-local bridge requires explicit security and browser compatibility validation.

## 4. Frontend information architecture

  ------------------------------------------------------------------------------------------------------------------------
  Screen                              Required behaviour
  ----------------------------------- ------------------------------------------------------------------------------------
  Overview                            Runtime connection, actual recent runs, saved workflows, actionable errors

  Create Workflow                     Natural-language objective, resource scope selection, generation status

  Workflow Studio                     Task graph, dependencies, clarification, preview, consent, execution, verification

  My Workflows                        Saved definitions and versions, run again, export, import, installation

  Explore                             Discover and inspect shared definitions; install with fresh permissions

  Execution History                   Run detail, pending approvals, logs, artifacts, report and rollback

  Settings                            Profile preferences, local resource bindings, language, runtime connectivity
  ------------------------------------------------------------------------------------------------------------------------

Use a consistent professional workflow-tool design. Unslop may refine typography, layout, accessibility and responsive behaviour without changing API contracts or replacing actual data. Every screen must support loading, empty, error, disconnected and success states. Hide or disable unavailable actions with a reason. Do not invent statistics, workflow runs, progress percentages or provider status.

## 5. End-to-end creator journey

### 5.1 Onboarding and environment setup

The user selects or creates a profile, sets preferred language (English/Hindi), output naming convention and default output folder. They explicitly select authorised resource roots. Preferences are not permission grants. Initial read-only discovery must itself be authorised; never scan the entire machine automatically.

### 5.2 Enter an objective

Example prompt:

> Find my Week 4 project report, README and required source files. Collect them into a submission directory, create a file manifest and a verified ZIP. Preserve the original files.

The frontend sends the goal and selected profile/context through the existing planning contract. Show real request status. Do not substitute a fixed template while claiming live dynamic planning.

### 5.3 Discover resources

The deterministic scanner builds an inventory within approved roots, using symbolic bindings and bounded reads. Resolve each required input as FOUND, MISSING or AMBIGUOUS. Exclude protected files without revealing their contents. A unique relocated filename may be resolved; uncertain alternatives require clarification.

### 5.4 Generate and adapt the workflow

The planner produces typed tasks, tool parameters, dependencies, required inputs, outputs, postconditions and permission requirements. Validate tool schemas and DAG integrity. Persist a portable definition separately from a machine-specific execution plan. Adapt output names and bindings to profile preferences. Do not silently expand the permission manifest.

Illustrative task graph (actual tasks must come from the generated plan):

  ------------------------------------------------------------------------------------------------
  Task                      Tool                    Dependency / result
  ------------------------- ----------------------- ----------------------------------------------
  Discover required files   search_files            Authorised inventory

  Create destination        create_single_folder    New submission directory

  Copy selected files       copy_file               Destination exists; repeat per approved file

  Write manifest            create_file             Copied inputs available

  Package directory         zip_folder              Manifest and required files ready

  Verify package            verify_archive          ZIP created; expected contents checked
  ------------------------------------------------------------------------------------------------

Display task purpose, tool, dependencies, risk, inputs, outputs and approval requirements. Actual task count may vary.

### 5.5 Clarification and collision handling

If the expected report is missing and alternatives exist, display candidates and ask the user to select one. If no valid candidate exists, request a new authorised binding or stop. Never fabricate a resource. If an output exists, propose a safe new name such as `_v2` and preview it; never silently overwrite. A changed plan invalidates old approval and requires fresh preview and consent.

### 5.6 Dry-run and exact consent

Preview ordered actions, resolved resources, planned destinations, expected outputs, risks, permission scopes, hard denials, missing consent and rollback availability. Dry-run must not mutate the filesystem. Obtain explicit grants scoped to the profile, workflow version, execution plan and authorised resources. Approve only the exact current plan hash. Reject stale, superseded, tampered or expired plans.

### 5.7 Controlled execution

Execute dependency-ready tasks through the guarded dispatcher only. Revalidate relevant permissions, paths and plan integrity at dispatch. Persist step states, results, timestamps and journal entries. Use idempotency keys to avoid duplicate starts. Never silently replan after approval. If external environment changes invalidate the plan, stop and request a fresh preview.

Show real step progress from run status; do not use timers to simulate completion. Cancellation stops further actions at safe boundaries; it does not imply automatic undo.

### 5.8 Human-in-the-loop (HITL)

For a permitted but approval-required action, such as moving an existing synthetic document, pause before mutation. Display source, destination, consequence and recovery availability. Bind approval to exact run, plan and action. Approve resumes the authorised action; reject blocks it. Expired or revoked approvals cannot be replayed. Persist pending approvals across restarts. Production deletion remains disabled; never use real personal data for destructive demonstrations.

### 5.9 Verify and report

Check actual expected outputs, file existence, checksums, archive integrity and required archive members. A valid ZIP alone is insufficient if required files are absent. Verify original-file preservation for the flagship use case using before/after checksums. Missing or corrupt outputs must prevent a success claim.

Show outcome, completed/failed/blocked tasks, artifacts, elapsed time, permissions, approval decisions, audit evidence and rollback availability. Provide deterministic English/Hindi summaries. Report outcomes: SUCCEEDED, PARTIALLY_SUCCEEDED, FAILED, BLOCKED, CANCELLED, ROLLED_BACK.

### 5.10 Save, rerun and recover

Save the reusable definition and version. Rerunning generates or validates a fresh environment-specific plan and consent. Rollback reverses supported journaled mutations in reverse order, checks for conflicts and preserves user-modified files. Interrupted mutations require reconciliation, not blind replay. Show rollback failures or partial recovery honestly.

## 6. Flagship demonstration: DevSubmit

Use synthetic workspaces only. Suggested fixture layout (adapt to actual generator):

``` text
Environment_A/
  Projects/Week4_Project/
    Week4_Report.md
    README.md
    src/main.py
    .env                  # synthetic protected file
  Submissions/
Environment_B/
  My_Projects/College_Project/
    README.md
    src/main.py
  Downloads/Week4_Report_Draft.md
  Submissions/
```

Profile A prefers English and snake_case. Profile B prefers Hindi and kebab-case. The same workflow should produce a verified submission package for both, with different bindings and output names. The recipient must confirm the draft report is appropriate before execution. Preserve originals; exclude protected files from all copies and archives. Demonstrate a separate blocked attempt to access a synthetic protected resource. Demonstrate an approval-required move using a separate synthetic file so that the flagship preservation promise remains true.

## 7. Build Once, Share Forever --- installation lifecycle

1.  Creator generates, approves, executes and verifies a workflow.
2.  Save an immutable workflow version and export a single internal `.ringflow` package.
3.  Package contains portable objective, symbolic input/output definitions, task graph, permission manifest, version metadata and integrity checksum. It contains no private documents, absolute paths, credentials, grants, execution logs or recovery snapshots.
4.  Recipient imports package. Validate schema, supported version/tools, integrity, size and archive safety; reject traversal, duplicate/unsafe entries and decompression abuse. A checksum proves integrity, not publisher authenticity.
5.  Install as a recipient-owned local definition with zero inherited grants. Import must not execute actions.
6.  Resolve local bindings and preferences, scan authorised resources, clarify uncertain inputs and generate a fresh plan.
7.  Show dry-run and obtain fresh consent. Execute, verify and report in recipient's preferred language.
8.  Demonstrate on a second machine or fresh isolated profile. Official Rings import/run demonstration is separately required unless organisers confirm an exemption.

## 8. Workflow library

Provide a small library of real reusable definitions: Smart Project Submission, Developer Release Packager, Downloads Organiser and Research Artifact Manager. Only publish workflows whose supported tools and execution have been validated. Show objective, version, required resources and permissions before installation. Keep drafts private and published versions immutable. Avoid fabricated ratings or usage counts. Cloud discovery is optional for the local demo if live Firebase is unavailable; single-file portability remains essential.

## 9. Frontend/backend integration contract

Use the current `docs/API_CONTRACTS.md` and exported OpenAPI specs as authoritative for request/response schemas. The following routes were reported implemented; confirm against the repository before wiring them.

  ----------------------------------------------------------------------------------------
  Operation                           Endpoint
  ----------------------------------- ----------------------------------------------------
  Dry-run                             POST /api/v1/plans/dry-run

  Consent                             POST /api/v1/plans/consent

  Plan approval                       POST /api/v1/plans/approve

  Start run                           POST /api/v1/runs

  Run status                          GET /api/v1/runs/{run_id}

  Pending approvals                   GET /api/v1/runs/{run_id}/approvals

  Approval decision                   POST /api/v1/runs/{run_id}/approvals/{approval_id}

  Cancel                              POST /api/v1/runs/{run_id}/cancel

  Rollback                            POST /api/v1/runs/{run_id}/rollback

  Logs                                GET /api/v1/runs/{run_id}/logs

  Artifacts                           GET /api/v1/runs/{run_id}/artifacts

  Verify                              POST /api/v1/runs/{run_id}/verify

  Report                              GET /api/v1/runs/{run_id}/report
  ----------------------------------------------------------------------------------------

Discover actual planning, profile, package and cloud routes from current contracts; do not invent endpoints. Use capability discovery to gate features. Poll actual run status with bounded intervals and stop on terminal states; recover run detail after refresh. Handle authentication failures, cross-profile isolation, stale-plan conflicts and runtime disconnects. Do not expose raw private paths in reports. Artifact metadata is not a file-download endpoint; only offer downloads if a safe supported endpoint exists.

## 10. Acceptance scenarios

  -----------------------------------------------------------------------------------------------------
  Scenario                            Required observable result
  ----------------------------------- -----------------------------------------------------------------
  Normal submission                   Real ZIP with required members, manifest and verified originals

  Relocated input                     Correct authorised candidate resolved

  Ambiguous input                     Clarification; no guessed mutation

  Missing input                       Pause or block; no false success

  Existing output                     New approved destination or explicit block

  Sensitive resource                  Denied before read/copy/archive

  Rejected HITL                       No rejected mutation

  Restart during approval             Pending approval recoverable

  Duplicate start                     No duplicate mutations

  Stale plan/revoked grant            Execution blocked

  Corrupt or missing output           Verification failure, not success

  Rollback conflict                   Modified user file preserved; conflict reported

  Package tampering                   Import rejected

  Fresh recipient                     No inherited grants; adapted plan and verified result

  Provider unavailable                Honest error or explicitly labelled deterministic mode

  Cloud mode                          No local execution endpoints
  -----------------------------------------------------------------------------------------------------

Run existing regression tests plus targeted end-to-end, concurrency, Windows path/reparse-point and crash-recovery tests. Test actual browser journeys at desktop, tablet and mobile sizes. Do not treat a passing mocked suite as proof of live provider or production readiness.

## 11. Five-minute judging demonstration

  -----------------------------------------------------------------------------------------------------------
  Time                                Demonstration
  ----------------------------------- -----------------------------------------------------------------------
  0:00--0:30                          Explain fixed-workflow limitations and RingCraft's objective

  0:30--1:15                          Enter live goal, scan and generate task graph

  1:15--2:00                          Review permissions and execute real synthetic operations

  2:00--2:30                          Verify ZIP, show audit trail and blocked unsafe action

  2:30--3:00                          Export single reusable package

  3:00--4:15                          Import on fresh profile/machine, clarify relocated report and consent

  4:15--4:45                          Verify recipient output and personalised report

  4:45--5:00                          Present measured impact and product vision
  -----------------------------------------------------------------------------------------------------------

Rehearse with actual timings; this schedule is a target, not a measured result. Keep a separate HITL/rollback demonstration ready if time permits. Do not disguise prerecorded or mocked runs as live execution.

## 12. Benchmarking

Measure identical manual and automated tasks on the same fixture and hardware. Include scanning, planning, clarification, approval and verification in end-to-end automated time. Record provider, environment, trial count, failures and timing boundaries. Time saving (%) = 100 × (manual time − automated time) / manual time. Measure cold import time, adaptation success, unsafe action blocking, required output correctness and rollback success. The aspirational targets (75% time savings, cold import under 30 seconds, all tested safety cases passing) are not achieved metrics until measured.

## 13. Implementation priorities and release gates

1.  Confirm Phase 13 portability and fresh-profile execution.
2.  Verify live LLM generation with unseen goals and securely configured providers.
3.  Resolve official Rings runtime integration or obtain explicit prototype exemption.
4.  Integrate frontend with actual backend contracts; apply Unslop without breaking behaviour.
5.  Complete adversarial and browser testing, benchmarks and repeatable Windows setup.
6.  Remediate previously exposed Firebase service-account key: revoke/rotate, remove tracked secret, coordinate history cleanup if necessary, and verify safe credential configuration before live cloud testing. Never distribute admin credentials.

Maintain `project.md` for actual implementation results. This `prototype.md` is a functional target, not proof of completed work. Do not create additional redundant documentation. Preserve existing security architecture, routes and real functionality. Do not commit or push without explicit instruction.

## 14. Definition of a successful prototype

A judge can watch a real user objective become a validated workflow, inspect the environment adaptation and permissions, observe real controlled execution, inspect verified artifacts, and see the same workflow installed and executed under a fresh user's environment without inherited access. The official Rings requirement must be satisfied or explicitly exempted. Every claimed result must be backed by actual evidence.

**RingCraft's product is reusable, adaptive and trustworthy workflow intelligence. DevSubmit is the demonstration of that product.**
