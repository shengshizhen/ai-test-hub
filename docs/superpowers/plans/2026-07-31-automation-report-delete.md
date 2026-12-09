# Automation Report Deletion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add project-scoped deletion for API testing and intelligent UI testing reports while preserving all execution history.

**Architecture:** Add one DELETE route to each existing automation router and expose matching frontend API methods. Reuse the shared report list page for confirmation, deletion, refresh, and detail drawer cleanup.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, React, Vitest, Testing Library.

## Global Constraints

- Delete report records and report-specific artifact files only.
- Preserve test plans, runs, logs, scenario results, and interface results.
- Enforce project ownership on every delete route.
- Do not modify project management, requirement workflows, or pipeline orchestration.
- Do not create commits unless the user explicitly requests one.

---

### Task 1: API Testing Report Delete Endpoint

**Files:**
- Modify: `backend/app/modules/automation/api_router.py`
- Test: `backend/tests/test_automation_api.py`

**Interfaces:**
- Produces: `DELETE /api/projects/{project_id}/automation/api/reports/{report_id}` returning HTTP 204.
- Preserves: the linked `AutomationApiRun` and its persisted execution data.

- [ ] **Step 1: Write failing API deletion tests**
  - Create a report through the existing scenario or plan execution flow.
  - Delete it and assert HTTP 204.
  - Assert the report disappears from `GET /reports`.
  - Query or fetch the run and assert it still exists.
  - Assert a report from another project cannot be deleted.

- [ ] **Step 2: Run the focused backend test and verify RED**
  - Run: `backend\venv\Scripts\python.exe -m pytest backend/tests/test_automation_api.py -k delete_report --basetemp=temp/pytest-api-report-delete-red -q`
  - Expected: route returns 404/405 before implementation.

- [ ] **Step 3: Implement the minimal API report delete route**
  - Load the project using the router's existing project guard.
  - Query `AutomationApiReport` by report ID and project ID.
  - Remove report-specific artifact paths when present and safely contained in the automation artifact root.
  - Delete and commit the report without deleting its run.

- [ ] **Step 4: Run the focused backend test and verify GREEN**

### Task 2: Intelligent UI Report Delete Endpoint

**Files:**
- Modify: `backend/app/modules/automation/ui_router.py`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Produces: `DELETE /api/projects/{project_id}/automation/ui/reports/{report_id}` returning HTTP 204.
- Preserves: the linked `AutomationUiRun` and UI run artifacts not owned exclusively by the report.

- [ ] **Step 1: Write failing UI report deletion tests**
  - Create a UI report through the existing debug or plan execution path.
  - Delete it and assert HTTP 204.
  - Assert the report list no longer contains it.
  - Assert the linked run remains available.
  - Assert cross-project deletion returns 404.

- [ ] **Step 2: Run the focused backend test and verify RED**
  - Run: `backend\venv\Scripts\python.exe -m pytest backend/tests/test_automation_ui.py -k delete_report --basetemp=temp/pytest-ui-report-delete-red -q`

- [ ] **Step 3: Implement the minimal UI report delete route**
  - Reuse project access helpers and project-scoped queries.
  - Remove only report-specific persisted files referenced by the report record.
  - Delete and commit the report record.

- [ ] **Step 4: Run the focused backend test and verify GREEN**

### Task 3: Shared Frontend Delete Interaction

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Test: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Produces: `automationApi.api.deleteReport(pid, reportId)`.
- Produces: `automationApi.ui.deleteReport(pid, reportId)`.
- Extends: `ReportListPage({ onDelete })`.

- [ ] **Step 1: Write failing frontend tests**
  - Render API reports and UI reports.
  - Confirm delete invokes the correct module API.
  - Confirm cancellation sends no request.
  - Confirm successful deletion refreshes the report list and closes selected detail.

- [ ] **Step 2: Run the focused frontend test and verify RED**
  - Run: `npm.cmd test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "deletes.*report"`

- [ ] **Step 3: Implement API methods and shared report actions**
  - Add both DELETE methods in `frontend/src/api.js`.
  - Pass refresh-capable delete callbacks from `ApiReportPage` and `UiReportPage`.
  - Add an operation column with view and delete actions.
  - Use the approved confirmation copy and toast messages.
  - Clear selected report state when the selected report is deleted.

- [ ] **Step 4: Run the focused frontend test and verify GREEN**

### Task 4: Regression Verification

**Files:**
- Verify only; no planned source changes.

- [ ] **Step 1: Run focused backend suites**
  - `backend\venv\Scripts\python.exe -m pytest backend/tests/test_automation_api.py backend/tests/test_automation_ui.py --basetemp=temp/pytest-automation-report-delete-final -q`

- [ ] **Step 2: Run frontend report and pagination tests**
  - `npm.cmd test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx src/pages/ApiAssetsPage.test.jsx`

- [ ] **Step 3: Build frontend**
  - `npm.cmd run build`

- [ ] **Step 4: Review scoped diff and report unrelated failures separately**
