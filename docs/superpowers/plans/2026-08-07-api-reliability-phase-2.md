# API Reliability Phase 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Add execution preflight, variable preview, request snapshots, and stable error classification to API testing without changing sequential execution.

**Architecture:** Reuse the existing template rendering and request normalization functions. Add a pure preview/preflight layer before HTTP execution, expose a project-scoped scenario preflight endpoint, reject blocking unresolved variables before requests, and persist redacted resolved request/variable snapshots inside existing run summary/log JSON fields to avoid schema migration.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, httpx, pytest.

## Global Constraints

- Preserve sequential variable-dependent execution.
- Do not retry writes or add background scheduling in this sub-phase.
- Do not add database columns; snapshots remain inside existing JSON fields.
- Never persist raw sensitive variable values or Authorization/Cookie headers.
- Existing callers and report formats remain backward compatible.

---

### Task 1: Pure preflight and preview helpers

**Files:**
- Modify: `backend/app/modules/automation/services/api_execution.py`
- Test: `backend/tests/test_automation_api.py`

**Interfaces:**
- `preview_interface_execution(interface, environment, variables) -> dict`
- `preflight_interfaces(interfaces, environment, variables) -> dict`

### Task 2: Scenario preflight endpoint and debug guard

**Files:**
- Modify: `backend/app/modules/automation/api_router.py`
- Test: `backend/tests/test_automation_api.py`

**Interfaces:**
- `POST /api/projects/{project_id}/automation/api/scenarios/{scenario_id}/preflight`
- `POST /api/projects/{project_id}/automation/api/scenarios/{scenario_id}/debug`

### Task 3: Redacted execution snapshots and error classification

**Files:**
- Modify: `backend/app/modules/automation/services/api_execution.py`
- Modify: `backend/app/modules/automation/api_router.py`
- Test: `backend/tests/test_automation_api.py`

**Interfaces:**
- Each interface result includes `error_type`, `retryable`, and redacted `request_snapshot`.
- Run summary includes `environment_id`, `variable_snapshot`, and `preflight` summary.

### Task 4: Verification

- Run focused phase-2 tests.
- Run `backend/tests/test_automation_api.py`.
- Run `git diff --check`.