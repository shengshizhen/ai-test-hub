# UI Run History and Script-Bound Test Plans Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Persistently expose UI case run history, restrict test-plan selection to debug-passed cases, and execute the exact saved script version without regenerating it through AI.

**Architecture:** Reuse `automation_ui_runs` and `automation_ui_reports` for history. Add immutable case-script bindings to `automation_ui_test_plans` as JSON snapshots containing case order, script version, path, hash, and successful debug run. Plan execution validates those bindings and passes the bound script directly to the runner; it never calls the planner or compiler. Frontend adds a case-history drawer and replaces the plan modal with a filtered selection drawer.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, MySQL/SQLite idempotent migrations, React, Vitest/Testing Library.

## Global Constraints

- Keep all data project-scoped.
- Only cases whose latest real debug result passed and whose reviewed script exists may be selected.
- Plan execution must not call AI planning, PageObject generation, or script compilation.
- AI post-assertion and failure analysis remain allowed after script execution.
- Existing direct case debugging behavior remains unchanged.

---

### Task 1: Persist Script Bindings

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/tests/test_automation_ui.py`

- [ ] Add failing migration/model tests for `case_bindings` JSON on `AutomationUiTestPlan`.
- [ ] Add `case_bindings` with an empty-list default and idempotent SQLite/MySQL migration.
- [ ] Run focused backend tests.

### Task 2: Add Eligibility and Run History APIs

**Files:**
- Modify: `backend/app/modules/automation/ui_router.py`
- Modify: `backend/tests/test_automation_ui.py`

- [ ] Add failing tests for eligible-case filtering and `GET /cases/{case_id}/runs`.
- [ ] Return only passed, reviewed cases with an existing script from the eligibility endpoint.
- [ ] Return paged newest-first direct debug runs with report detail.
- [ ] Run focused backend tests.

### Task 3: Execute Bound Scripts Without AI Regeneration

**Files:**
- Modify: `backend/app/modules/automation/ui_router.py`
- Modify: `backend/tests/test_automation_ui.py`

- [ ] Add failing tests that plan creation snapshots script metadata and plan execution never calls planner/compiler.
- [ ] Validate script path, version, hash, review status, and debug run when creating/updating plans.
- [ ] Execute bindings in stored order and block stale/missing scripts with a 409 preflight error.
- [ ] Preserve AI assertion and failure analysis after execution.
- [ ] Run focused backend tests.

### Task 4: Add Case Execution History Drawer

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/index.css`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

- [ ] Add failing UI tests for clickable latest result and persistent history entry.
- [ ] Add latest-result and latest-run-time columns.
- [ ] Add history drawer with run selector and overview, logs, artifacts, analysis, and report sections.
- [ ] Keep the immediate post-debug drawer on the newly created run.
- [ ] Run focused frontend tests.

### Task 5: Replace Plan Modal With Eligible-Case Drawer

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/index.css`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

- [ ] Add failing UI tests that only eligible cases appear and selected cases can be reordered.
- [ ] Implement a medium-width drawer with name, environment, search, filters, selectable cases, selected ordering, and fixed footer.
- [ ] Show script version and latest passed-debug time for each candidate.
- [ ] Run focused frontend tests and production build.

### Task 6: End-to-End Verification

- [ ] Run focused backend automation tests with a workspace-local pytest temp directory.
- [ ] Run focused frontend tests.
- [ ] Run the frontend production build.
- [ ] Verify no plan execution path calls `plan_ui_case`, `build_page_object`, or `compile_case_plan` when bindings exist.
- [ ] Review `git diff --check` and report unrelated pre-existing failures separately.
