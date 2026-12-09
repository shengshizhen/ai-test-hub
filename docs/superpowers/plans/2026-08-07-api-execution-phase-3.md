# API Execution Phase 3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add retry-aware background scenario debugging, live progress polling, and failed-run rerun support while preserving the existing synchronous API contract.

**Architecture:** Reuse `AutomationApiRun.summary` and `logs` as durable task state, so no schema migration is required. The synchronous debug path remains the default for compatibility; the UI requests background execution, polls a project-scoped run detail endpoint, and can start a new run from the failed interfaces of an earlier run.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, httpx, React, Vitest, pytest.

## Global Constraints

- Retry only results with `retryable=true`; maximum retry count is 3.
- Preserve sequential interface execution and extracted-variable dependencies.
- Never persist unredacted authorization, cookie, token, password, or secret values in snapshots.
- Store task progress inside existing run JSON fields; do not add database columns.
- Keep existing synchronous debug callers backward compatible.

---

### Task 1: Retry-aware interface execution

**Files:**
- Modify: `backend/app/modules/automation/services/api_execution.py`
- Modify: `backend/app/modules/automation/api_router.py`
- Test: `backend/tests/test_automation_api.py`

**Interfaces:**
- `execute_interface_with_retry(..., max_retries=0, retry_delay_ms=0) -> dict`
- Result fields: `attempt_count`, `retry_count`, `attempts`.

### Task 2: Durable background run and progress endpoint

**Files:**
- Modify: `backend/app/modules/automation/api_router.py`
- Test: `backend/tests/test_automation_api.py`

**Interfaces:**
- Extend `DebugIn` with `async_execute`, `retry_count`, `rerun_run_id`, `failed_only`.
- `GET /scenarios/{scenario_id}/runs/{run_id}`.
- Run summary fields: `stage`, `completed`, `total`, `progress`, `current_interface`.

### Task 3: Failed-run rerun and frontend polling

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/index.css`
- Test: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- `getScenarioRun(pid, scenarioId, runId)`.
- `debugScenario(..., { async_execute: true, retry_count })`.
- Failed-run rerun sends `rerun_run_id` and `failed_only=true`.

### Task 4: Verification

- Run focused retry/background tests.
- Run `backend/tests/test_automation_api.py`.
- Run `AutomationWorkbenchPages.test.jsx`.
- Run frontend production build and `git diff --check`.