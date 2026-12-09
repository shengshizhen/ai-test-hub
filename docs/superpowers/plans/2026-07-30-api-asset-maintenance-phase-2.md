# API Asset Maintenance Phase 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a lightweight maintenance workflow with server pagination, batch actions, persistent history, and a denser task list.

**Architecture:** Extend the existing change-task endpoints without adding database columns. Persist audit events inside the existing analysis JSON and keep the legacy list response while exposing paged=true for the new frontend workspace.

**Tech Stack:** FastAPI, SQLAlchemy async, Pydantic, React, Vitest, Testing Library, CSS.

## Global Constraints

- Do not add priority, assignee, due date, or notes.
- Do not add maintenance summary cards below the tabs.
- Keep existing task records and legacy list clients compatible.
- Use open, processing, pending, resolved, and ignored status values.
- Truncate long task-table values to one line with a native tooltip.

---

### Task 1: Backend workflow contract

**Files:**
- Modify: `backend/tests/test_api_assets.py`
- Modify: `backend/app/routers/api_assets.py`

- [ ] Add failing tests for paged search/status filtering and five status values.
- [ ] Add failing tests for persisted history on status, reanalysis, AI repair generation, and repair application.
- [ ] Add failing tests for batch resolved, ignored, and reanalyze actions.
- [ ] Implement page and batch schemas plus history helpers.
- [ ] Implement compatible paged querying, status flow, batch endpoint, and active-task statistics.
- [ ] Run `backend/venv/Scripts/python.exe -m pytest backend/tests/test_api_assets.py -q`.

### Task 2: Frontend API and behavior

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/ApiAssetsPage.test.jsx`
- Modify: `frontend/src/pages/ApiAssetsPage.jsx`

- [ ] Add failing tests for paged task loading, batch actions, new statuses, and history rendering.
- [ ] Add paged and batch API client methods.
- [ ] Replace the client-only task filter with server-backed task page state.
- [ ] Add selection and batch toolbar; move status flow into the detail drawer.
- [ ] Render persisted history events.
- [ ] Run the focused Vitest file.

### Task 3: Dense visual treatment

**Files:**
- Modify: `frontend/src/index.css`
- Test: `frontend/src/pages/ApiAssetsPage.test.jsx`

- [ ] Remove the maintenance overview strip.
- [ ] Add fixed table tracks, ellipsis cells, compact filters, and a narrower sticky action column.
- [ ] Compact only the four API asset statistic cards.
- [ ] Run API asset and automation workbench tests.
- [ ] Run `npm run build`.
