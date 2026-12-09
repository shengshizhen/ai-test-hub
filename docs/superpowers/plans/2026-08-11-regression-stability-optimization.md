# Regression Stability Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Complete tasks in order and preserve all current external behavior.

**Goal:** Make regression task creation, execution, cancellation, recovery, database persistence, retries, and report fallback reliable.

**Architecture:** Add characterization tests first, then introduce centralized task transitions, lease handling, cancellation, retry classification, and transaction helpers around the existing models and routes.

**Tech Stack:** FastAPI, SQLAlchemy AsyncSession, asyncio, pytest.

## Global Constraints

- Existing records and response fields remain readable.
- Existing URLs and persisted status strings remain unchanged.
- Network calls must not hold long database transactions.
- Any failed flush or commit must be followed by rollback before further ORM access.
- Do not touch unrelated modules.

---

### Task 1: Capture the Current Behavior Baseline

**Files:**
- Modify: `backend/tests/test_regression_api.py`
- Modify: `backend/tests/test_regression_task.py`
- Modify: `backend/tests/test_regression_report.py`
- Modify: `backend/tests/test_regression_ops.py`

**Interfaces:**
- Produces: route, response, status, task action, schedule, report, and operations compatibility tests.

- [ ] Run all existing regression backend tests and record pre-existing failures.
- [ ] Add assertions for current route paths and HTTP methods.
- [ ] Add representative response-shape assertions for environment, data, task, item, report, schedule, alert, and operations endpoints.
- [ ] Run the focused compatibility tests and verify they pass before implementation.

### Task 2: Centralize Task State and Aggregation

**Files:**
- Create: `backend/app/modules/regression/services/task_state_service.py`
- Modify: `backend/app/modules/regression/services/task_service.py`
- Modify: `backend/app/modules/regression/workers/regression_worker.py`
- Test: `backend/tests/test_regression_task.py`

**Interfaces:**
- Produces: `transition_task_status`, `aggregate_task_counts`, and `apply_task_aggregate`.

- [ ] Add failing tests for allowed and rejected state transitions.
- [ ] Add failing tests for pending/running/passed/failed/skipped/cancelled count aggregation.
- [ ] Implement transition rules using existing status strings.
- [ ] Replace direct counter mutation with aggregation helpers.
- [ ] Verify serialization output remains unchanged.
- [ ] Run `test_regression_task.py`.

### Task 3: Make Task Creation Atomic

**Files:**
- Modify: `backend/app/modules/regression/services/task_service.py`
- Test: `backend/tests/test_regression_task.py`

**Interfaces:**
- Produces: all-or-nothing task, snapshot, item, execution number, and count creation.

- [ ] Add a failing test that raises during item generation after the task is flushed.
- [ ] Assert no orphan task remains after rollback.
- [ ] Commit only after all items and counters are prepared.
- [ ] Preserve `execution_no`, `source_task_id`, and retry history behavior.
- [ ] Run task creation and retry tests.

### Task 4: Harden Worker Lease and Recovery

**Files:**
- Modify: `backend/app/modules/regression/workers/task_lease.py`
- Modify: `backend/app/modules/regression/workers/regression_worker.py`
- Modify: `backend/app/modules/regression/workers/standalone.py`
- Test: `backend/tests/test_regression_task.py`
- Test: `backend/tests/test_regression_ops.py`

**Interfaces:**
- Produces: atomic claim, owner-only heartbeat, release, and expired-task recovery.

- [ ] Add a failing test for two workers claiming the same task.
- [ ] Add a failing test that a non-owner cannot renew a lease.
- [ ] Add a failing test for expired running task recovery.
- [ ] Use conditional database updates to acquire leases.
- [ ] Prevent a stale worker from finalizing a task after losing its lease.
- [ ] Run worker and operations tests.

### Task 5: Isolate Database Sessions Around Network Work

**Files:**
- Modify: `backend/app/modules/regression/workers/regression_worker.py`
- Modify: `backend/app/modules/regression/services/execution.py`
- Test: `backend/tests/test_regression_task.py`

**Interfaces:**
- Produces: primitive execution snapshots and fresh-session result persistence.

- [ ] Add a failing test for `OperationalError` during result persistence.
- [ ] Add a failing test proving rollback occurs before ORM attributes are accessed again.
- [ ] Copy required primitive IDs and snapshot data before network execution.
- [ ] End the transaction before HTTP or WebSocket work.
- [ ] Persist final state with a fresh session and bounded database retry.
- [ ] Run database failure tests.

### Task 6: Normalize Cooperative Cancellation

**Files:**
- Create: `backend/app/modules/regression/runners/cancellation.py`
- Modify: `backend/app/modules/regression/services/task_service.py`
- Modify: `backend/app/modules/regression/services/execution.py`
- Modify: `backend/app/modules/regression/runners/ws_query_runner.py`
- Modify: `backend/app/modules/regression/runners/ws_workflow_query_runner.py`
- Modify: `backend/app/modules/regression/runners/offline_upload_runner.py`
- Modify: `backend/app/modules/regression/runners/internal_upload_runner.py`
- Test: `backend/tests/test_regression_task.py`

**Interfaces:**
- Produces: `CancellationChecker.raise_if_cancelled` and `RegressionCancelledError`.

- [ ] Test cancellation before an item, between questions, during polling, and before retry.
- [ ] Add cancellation checkpoints without changing the existing cancel endpoint.
- [ ] Mark unstarted items cancelled and finish the task as cancelled.
- [ ] Ensure late remote results cannot overwrite cancelled state.
- [ ] Run cancellation tests.

### Task 7: Centralize Timeout and Retry Decisions

**Files:**
- Create: `backend/app/modules/regression/runners/retry.py`
- Modify: `backend/app/modules/regression/runners/constants.py`
- Modify: `backend/app/modules/regression/services/execution.py`
- Modify: regression runner entry points
- Test: `backend/tests/test_regression_task.py`

**Interfaces:**
- Produces: `is_retryable_error`, `RetryPolicy`, and `run_with_retry`.

- [ ] Add parameterized tests for network, HTTP 502/503/504, WebSocket, database, authentication, validation, business, and assertion failures.
- [ ] Preserve current default timeouts unless a failing test demonstrates a bug.
- [ ] Move hard-coded retry decisions behind common helpers.
- [ ] Record attempt number and retry reason in item results.
- [ ] Run retry and timeout tests.

### Task 8: Protect Raw Results from Skill Failures

**Files:**
- Modify: `backend/app/modules/regression/services/execution.py`
- Modify: `backend/app/modules/regression/services/report_service.py`
- Test: `backend/tests/test_regression_task.py`
- Test: `backend/tests/test_regression_report.py`

**Interfaces:**
- Produces: committed raw results before AI work and deterministic Markdown fallback reports.

- [ ] Add tests where failure analysis and report generation separately raise exceptions.
- [ ] Commit task and item results before invoking Skills.
- [ ] Run Skill work in a separate exception and session boundary.
- [ ] Generate fallback Markdown from saved structured results.
- [ ] Verify task status never changes because a Skill fails.
- [ ] Run report tests.

### Task 9: Stability Verification Gate

- [ ] Run all regression backend tests.
- [ ] Run adjacent automation API and UI backend tests.
- [ ] Execute one configured text query task.
- [ ] Verify cancel, retry, report fallback, and expired lease recovery.
- [ ] Compare route and response compatibility assertions with the baseline.
