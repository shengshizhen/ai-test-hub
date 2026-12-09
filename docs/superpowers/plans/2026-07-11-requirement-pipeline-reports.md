# Requirement Pipeline Reports Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add read-only latest and historical five-stage reports for requirements.

**Architecture:** Aggregate requirement runs by execution batch in the backend. Reuse `PipelineOrchestrationPage` with query-driven read-only report/history modes and add list actions.

**Tech Stack:** FastAPI, SQLAlchemy, Pydantic, React, React Router, Vite.

## Global Constraints

- Report and history modes never mutate pipeline associations.
- All five requirement stages are always visible.
- Latest report uses the newest overall execution batch.

### Task 1: Batch Report API

**Files:**
- Modify: `backend/tests/test_requirement_pipeline.py`
- Modify: `backend/app/routers/requirements.py`

**Interfaces:**
- Produces: `GET /requirements/{rid}/run-batches`

- [ ] Add a failing integration test that executes two associated stages and asserts one batch with stage reports.
- [ ] Run the focused test and confirm the endpoint is missing.
- [ ] Add response schemas and batch aggregation, including `RunResult` rows.
- [ ] Run requirement pipeline tests.

### Task 2: Read-Only Report And History Modes

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/PipelineOrchestrationPage.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes: `requirementsApi.listRunBatches(pid, rid)`

- [ ] Read `mode` from the URL and load run batches in report/history modes.
- [ ] Render five read-only stage tabs with latest batch reports.
- [ ] Add a history batch selector and keep the same five-stage report layout.
- [ ] Ensure association and execution controls render only in edit mode.

### Task 3: Requirement List Actions And Verification

**Files:**
- Modify: `frontend/src/pages/RequirementsPage.jsx`

**Interfaces:**
- Navigates to report and history query modes.

- [ ] Add 查看报告 and 查看历史 actions.
- [ ] Run backend focused tests.
- [ ] Run `npm run build` and `git diff --check`.

