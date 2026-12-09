# Requirement Workflow Node Execution Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace five-stage requirement execution with one bound workflow whose nodes execute, produce editable reports, pass review, feed later nodes, and archive as one run.

**Architecture:** Reuse `PipelineRun` as the run aggregate and add `WorkflowNodeRun` records for node state and reports. A focused workflow-run service owns graph ordering, source validation, asynchronous Agent execution, approval, and archive transitions; the requirements router exposes the service and a dedicated React page renders persisted state.

**Tech Stack:** FastAPI, SQLAlchemy async, SQLite/MySQL compatibility migrations, pytest/httpx, React 18, React Router, existing CSS design tokens.

## Global Constraints

- A requirement binds exactly one workflow through `Requirement.pipeline_id`.
- The first node starts automatically with original requirement content.
- Later nodes start manually and accept a non-empty multi-selection of original content and passed prior reports.
- Passed reports and archived runs are immutable.
- The node rail stays on one horizontal line and scrolls; all reports render below it.
- Existing project buttons, forms, modal conventions, colors, spacing, and responsive CSS are reused.
- Existing `stage_pipeline_ids` data remains readable but is not written by the new execution entry.

---

### Task 1: Persist Workflow Run And Node State

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/services/run_repository.py`
- Modify: `backend/tests/test_db_schema.py`
- Create: `backend/tests/test_workflow_run_repository.py`

**Interfaces:**
- Produces: `WorkflowNodeRun` model and `create_workflow_run(db, project_id, requirement_id, pipeline_id, suite_id, graph_snapshot, nodes)` repository function.
- Produces: `get_workflow_run(db, run_id, project_id, requirement_id)` and ordered `list_workflow_nodes(db, run_id)`.
- Consumes: existing `PipelineRun`, placeholder suite, and async session patterns.

- [ ] **Step 1: Write failing schema tests**

Assert `pipeline_runs` contains `graph_snapshot`, `workflow_status`, `archived_at`, and `workflow_node_runs` contains identifiers, position, status, source JSON, report text, and timestamps with `(run_id,node_id)` unique semantics.

- [ ] **Step 2: Run schema tests and verify failure**

Run: `cd backend && .venv/bin/pytest -q tests/test_db_schema.py -k 'workflow'`

Expected: failure because columns/table do not exist.

- [ ] **Step 3: Add models and idempotent compatibility migration**

Add nullable/defaulted columns to `PipelineRun`, add a cascading `WorkflowNodeRun` relationship, and extend startup migrations for SQLite and MySQL using the existing inspection-and-ALTER pattern.

- [ ] **Step 4: Write failing repository tests**

Cover atomic aggregate creation, node ordering, project/requirement scoping, and cascade delete.

- [ ] **Step 5: Implement minimal repository functions**

Create the run and node rows in one transaction boundary, returning the refreshed aggregate without starting execution.

- [ ] **Step 6: Run focused tests**

Run: `cd backend && .venv/bin/pytest -q tests/test_db_schema.py tests/test_workflow_run_repository.py`

Expected: all pass.

### Task 2: Implement Node Execution State Machine

**Files:**
- Create: `backend/app/services/requirement_workflow_service.py`
- Create: `backend/tests/test_requirement_workflow_service.py`
- Modify: `backend/app/services/workflow_executor.py`

**Interfaces:**
- Consumes: repository functions from Task 1, `topological_sort`, `AgentCore`, requirement material extraction helpers.
- Produces: `create_run_and_start_first`, `execute_node`, `save_report`, `approve_node`, `archive_run`, and `serialize_workflow_run`.

- [ ] **Step 1: Write failing graph initialization tests**

Verify start/end exclusion, cycle rejection, stable topological position, first node `ready`, later nodes `locked`, and graph snapshot persistence.

- [ ] **Step 2: Implement graph initialization and first-node scheduling**

Create the aggregate, set original content in trigger context, and schedule only the first node after persistence.

- [ ] **Step 3: Write failing source validation tests**

Verify `original` plus any passed earlier node is valid, empty/current/later/unpassed/unknown sources are rejected, and selected input is concatenated in deterministic topology order with source headings.

- [ ] **Step 4: Implement source validation and node execution**

Use conditional `UPDATE ... WHERE status IN (...)` transitions to prevent duplicate execution. Invoke only the node's configured skill and persist `raw_output` plus initial `report_content`; preserve partial output and set `failed` on error.

- [ ] **Step 5: Write failing report lifecycle tests**

Cover review-only edits, approval locking, next-node unlock, last-node `ready_to_archive`, retry from failed, archive idempotence, and optional requirement completion.

- [ ] **Step 6: Implement report lifecycle and archive**

Apply state-conditional updates and commit each transition before returning serialized state.

- [ ] **Step 7: Run service tests**

Run: `cd backend && .venv/bin/pytest -q tests/test_requirement_workflow_service.py`

Expected: all pass.

### Task 3: Expose Requirement Workflow Run APIs

**Files:**
- Modify: `backend/app/routers/requirements.py`
- Create: `backend/tests/test_requirement_workflow_api.py`

**Interfaces:**
- Consumes: Task 2 service functions.
- Produces endpoints under `/api/projects/{pid}/requirements/{rid}/workflow-runs`.

- [ ] **Step 1: Write failing API contract tests**

Cover create without binding, create with invalid graph, successful creation, scoped detail, execute with sources, edit report, approve, archive with both completion choices, non-member rejection, and idempotent approve/archive.

- [ ] **Step 2: Add request/response schemas and endpoints**

Use explicit Pydantic payloads: `WorkflowNodeExecuteIn(source_refs: list[str])`, `WorkflowReportUpdateIn(content: str)`, and `WorkflowArchiveIn(complete_requirement: bool)`.

- [ ] **Step 3: Map service errors to actionable HTTP responses**

Return 400 for invalid graph/source/state, 403 for ownership failures, 404 only within an authorized project for absent run nodes, and 409 for concurrent state changes.

- [ ] **Step 4: Run API and regression tests**

Run: `cd backend && .venv/bin/pytest -q tests/test_requirement_workflow_api.py tests/test_requirements.py tests/test_requirement_pipeline.py`

Expected: all pass.

### Task 4: Replace Requirement Entry With Single Workflow Binding

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/pages/PipelineOrchestrationPage.jsx`
- Modify: `frontend/src/index.css`
- Create: `frontend/src/pages/RequirementsPage.workflow.test.jsx`

**Interfaces:**
- Consumes: existing `bindPipeline`, `listPipelines`; Task 3 create-run API.
- Produces: `requirementsApi.createWorkflowRun`, `getWorkflowRun`, `executeWorkflowNode`, `updateWorkflowReport`, `approveWorkflowNode`, `archiveWorkflowRun`.

- [ ] **Step 1: Write failing requirement-entry component tests**

Verify unbound execution opens a selector, selection binds then creates a run, bound execution skips the selector, and both navigate to `/projects/:pid/requirements/:rid/workflow-runs/:runId`.

- [ ] **Step 2: Add API client methods**

Use the existing `request` helper and JSON payload conventions for all Task 3 endpoints.

- [ ] **Step 3: Implement execution selector and direct-entry branches**

Replace `handleExecuteRequirement`; retain existing loading and toast behavior. Use the project's modal structure and avoid creating a second modal abstraction.

- [ ] **Step 4: Simplify orchestration association view**

Render one selected workflow and one available workflow table backed by `pipeline_id`; stop writing `stage_pipeline_ids` from this page while leaving report/history compatibility views intact.

- [ ] **Step 5: Run frontend tests and build**

Run: `cd frontend && npm test -- --run RequirementsPage.workflow.test.jsx` if the repository test runner is available; otherwise run the existing component test command documented by the repository.

Run: `cd frontend && npm run build`

Expected: tests pass and build exits 0.

### Task 5: Build The Persisted Workflow Execution Page

**Files:**
- Create: `frontend/src/pages/RequirementWorkflowRunPage.jsx`
- Create: `frontend/src/components/WorkflowNodeRail.jsx`
- Create: `frontend/src/components/DataSourceDialog.jsx`
- Create: `frontend/src/components/NodeReportList.jsx`
- Create: `frontend/src/components/EditableNodeReport.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/index.css`
- Create: `frontend/src/pages/RequirementWorkflowRunPage.test.jsx`

**Interfaces:**
- Consumes: Task 4 API methods and route parameters `pid`, `rid`, `runId`.
- Produces: full node execution, report review, and archive UI.

- [ ] **Step 1: Write failing page behavior tests**

Verify a one-line horizontally scrollable rail; first-node running/review state; next ready node start button; source dialog options and multi-select; every report rendered below the rail; review edit/save/pass; passed report read-only; archive disabled until ready; archive completion choice payload.

- [ ] **Step 2: Add route and page data lifecycle**

Fetch run detail on mount, poll while a node is `running`, stop polling in stable review/pass/archived states, and display retryable errors without discarding persisted reports.

- [ ] **Step 3: Implement node rail and source dialog**

Keep nodes in a stable-width flex row with `overflow-x:auto` and `flex-wrap:nowrap`. Put the start action inside only the `ready` node; use native checkboxes and require at least one selection.

- [ ] **Step 4: Implement selected-node report panel and review actions**

Make every rail node selectable and render only the selected node below the rail. Default to the first active node (`running`, `review`, `ready`, `failed`), otherwise the last passed node. Automatically select the newly unlocked node after approval. Only `review` reports use a textarea and save/pass buttons; `pass` and archived reports are read-only.

- [ ] **Step 5: Implement archive dialog**

Show the archive button only for `ready_to_archive`; ask whether to complete the requirement using a checkbox/radio choice and submit the explicit boolean.

- [ ] **Step 6: Match project UI and verify responsive behavior**

Reuse CSS variables and existing `.btn`, modal, form, and project-table patterns. At narrow widths stack report actions while preserving horizontal node scrolling; do not add nested cards.

- [ ] **Step 7: Run page tests and production build**

Run the repository frontend component test command for `RequirementWorkflowRunPage.test.jsx`.

Run: `cd frontend && npm run build`

Expected: tests pass and build exits 0.

### Task 6: Full Verification And Cleanup

**Files:**
- Modify only files required by failures found in this verification task.

**Interfaces:**
- Consumes: all previous tasks.
- Produces: verified feature with no stale simulated execution path in the new entry.

- [ ] **Step 1: Run complete backend suite**

Run: `cd backend && .venv/bin/pytest -q`

Expected: zero failures.

- [ ] **Step 2: Run frontend production build and available tests**

Run: `cd frontend && npm run build`

Expected: exit 0 with no compile errors.

- [ ] **Step 3: Inspect desktop and mobile execution pages**

Start the existing development server and verify: selector flow, automatic first node, source multi-select, report editing and pass, horizontal scrolling, archive both choices, and refresh recovery.

- [ ] **Step 4: Check diff scope and formatting**

Run: `git diff --check`

Expected: no whitespace errors; unrelated user changes remain untouched.
