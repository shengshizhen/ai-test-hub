# Intelligent UI Case And Plan CRUD Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix Intelligent UI case/test-plan 500s and add persisted UI case priority/natural-language fields with the requested list and drawer UX.

**Architecture:** Backend owns schema, migration, CRUD, and project-scoped response data. Frontend consumes those APIs and keeps the UI case list/search/form inside the existing automation page style.

**Tech Stack:** FastAPI, SQLAlchemy async, SQLite/MySQL startup migrations, React, Vitest.

## Global Constraints

- Preserve existing Intelligent UI routes and compatibility with `description` as legacy natural-language input.
- Save only case metadata for the new drawer; do not add AI parsing or plan generation to save.
- Use existing automation page/table/drawer styles.

---

### Task 1: Backend UI Case Fields And CRUD

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/modules/automation/ui_router.py`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Produces `AutomationUiCase.priority: str` default `P0`.
- Produces `AutomationUiCase.natural_language: str` default empty text.
- Produces UI case endpoints: list/create/get/patch/delete.

- [ ] Write failing API test for `priority`, `natural_language`, detail, update, delete.
- [ ] Add model columns and startup migration.
- [ ] Update Pydantic schemas and `case_out`.
- [ ] Add CRUD routes and verify tests.

### Task 2: Backend UI Test Plan CRUD

**Files:**
- Modify: `backend/modules/automation/ui_router.py`
- Modify: `frontend/src/api.js`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Produces UI plan endpoints: get/update/delete.

- [ ] Write failing API test for plan get/update/delete.
- [ ] Add backend route handlers.
- [ ] Add frontend API client methods.
- [ ] Verify tests.

### Task 3: Frontend UI Case List And Drawer

**Files:**
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Consumes case fields: `name`, `project_name`, `natural_language`, `assertion_text`, `priority`, `status`, `created_at`.
- Produces create/update/delete calls using `automationApi.ui`.

- [ ] Write failing Vitest coverage for list columns, card-contained search, drawer save, action buttons.
- [ ] Replace UI case modal with drawer.
- [ ] Add search over case name/project/natural language only.
- [ ] Add edit/delete/detail/script/debug action handlers.
- [ ] Verify frontend tests/build.
