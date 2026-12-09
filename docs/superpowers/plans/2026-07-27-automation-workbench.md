# Automation Workbench Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an independent API automation and UI automation workbench in AI Test Hub.

**Architecture:** Add a new FastAPI automation module with project-scoped routers, new SQLAlchemy tables, and services that do not reuse existing pipeline/test-suite/run tables. Add React pages under the existing Workbench navigation and reuse current API/auth/model configuration patterns.

**Tech Stack:** FastAPI, SQLAlchemy async, Pydantic, httpx, React, Vite.

## Global Constraints

- Backend data must be stored in new `automation_*` tables only.
- Routes must be project-scoped under `/api/projects/{pid}/automation/...`.
- AI helpers must reuse `ModelConfig` and `get_client()` from the current project.
- Frontend must fit existing `page`, `project-table-container`, `stats-row`, `btn`, and modal styles.
- Do not modify existing pipeline, run-history, or legacy test-suite behavior.
- Use TDD for backend behavior.

---

### Task 1: Backend API Automation

**Files:**
- Create: `backend/tests/test_automation_api.py`
- Create: `backend/app/modules/automation/api_router.py`
- Create: `backend/app/modules/automation/schemas.py`
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/main.py`

**Interfaces:**
- Produces CRUD endpoints for API scenarios, interfaces, environments, runs, and reports.
- Produces `POST /api/projects/{pid}/automation/api/scenarios/{scenario_id}/debug`.

- [ ] **Step 1: Write failing tests** for scenario/environment CRUD and debug execution.
- [ ] **Step 2: Run tests** with `.\venv\Scripts\python.exe -m pytest tests\test_automation_api.py -q` and confirm routes are missing.
- [ ] **Step 3: Add models and router** using only `automation_api_*` tables.
- [ ] **Step 4: Run tests** and confirm they pass.

### Task 2: Backend UI Automation

**Files:**
- Create: `backend/tests/test_automation_ui.py`
- Create: `backend/app/modules/automation/ui_router.py`
- Create: `backend/app/modules/automation/services/ui_planning.py`
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/main.py`

**Interfaces:**
- Produces CRUD endpoints for UI elements, UI cases, UI plans, UI runs, and UI reports.
- Produces `POST /api/projects/{pid}/automation/ui/cases/{case_id}/plan`.

- [ ] **Step 1: Write failing tests** for element/case/plan/report behavior.
- [ ] **Step 2: Run tests** and confirm routes are missing.
- [ ] **Step 3: Add models, router, and planning service** reusing current model configs when available.
- [ ] **Step 4: Run tests** and confirm they pass.

### Task 3: Frontend Workbench Pages

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/App.jsx`
- Create: `frontend/src/pages/workspace/api/ApiScenarioPage.jsx`
- Create: `frontend/src/pages/workspace/api/ApiTestingPage.jsx`
- Create: `frontend/src/pages/workspace/api/ApiEnvironmentPage.jsx`
- Create: `frontend/src/pages/workspace/api/ApiReportPage.jsx`
- Create: `frontend/src/pages/workspace/ui/UiElementPage.jsx`
- Create: `frontend/src/pages/workspace/ui/UiCasePage.jsx`
- Create: `frontend/src/pages/workspace/ui/UiPlanPage.jsx`
- Create: `frontend/src/pages/workspace/ui/UiReportPage.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes `automationApi` methods exported from `frontend/src/api.js`.
- Replaces placeholder Workbench routes with data-backed pages.

- [ ] **Step 1: Add API client methods** for all automation routes.
- [ ] **Step 2: Add management pages** with summary cards, forms, and tables.
- [ ] **Step 3: Wire routes** into `App.jsx`.
- [ ] **Step 4: Build frontend** with `npm run build`.

