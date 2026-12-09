# Regression Backend Architecture Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Begin only after the stability plan passes.

**Goal:** Split oversized regression backend files into clear router, schema, repository, domain, runner-common, artifact, and observability boundaries without changing behavior.

**Architecture:** Freeze route and response contracts first. Move code in small domain slices, retaining compatibility imports and facades until all callers and tests use the new modules.

**Tech Stack:** FastAPI, Pydantic, SQLAlchemy AsyncSession, pathlib, pytest.

## Global Constraints

- Preserve every existing route, status value, response field, and stored record.
- Move code before changing code; new behavior requires a separate failing test.
- Keep compatibility imports while old tests or callers depend on them.
- Project-scoped queries must include `project_id` in SQL conditions.

---

### Task 1: Freeze Backend Contracts

**Files:**
- Create: `backend/tests/test_regression_contracts.py`
- Read: `backend/app/modules/regression/api_router.py`

- [ ] Assert all current route methods and paths.
- [ ] Assert representative response keys for every regression domain.
- [ ] Assert current status strings and Chinese display values.
- [ ] Run contract tests before moving code.

### Task 2: Extract Pydantic Schemas

**Files:**
- Create: `backend/app/modules/regression/schemas/__init__.py`
- Create: `backend/app/modules/regression/schemas/common.py`
- Create: `backend/app/modules/regression/schemas/environment.py`
- Create: `backend/app/modules/regression/schemas/regression_data.py`
- Create: `backend/app/modules/regression/schemas/import_record.py`
- Create: `backend/app/modules/regression/schemas/task.py`
- Create: `backend/app/modules/regression/schemas/report.py`
- Create: `backend/app/modules/regression/schemas/operation.py`
- Modify: `backend/app/modules/regression/api_router.py`
- Test: `backend/tests/test_regression_contracts.py`

- [ ] Move request models without changing defaults or validation.
- [ ] Re-export legacy schema names when necessary.
- [ ] Run contract and API tests.

### Task 3: Introduce Project-Scoped Repositories

**Files:**
- Create: `backend/app/modules/regression/repositories/__init__.py`
- Create: `backend/app/modules/regression/repositories/environment_repository.py`
- Create: `backend/app/modules/regression/repositories/data_repository.py`
- Create: `backend/app/modules/regression/repositories/task_repository.py`
- Create: `backend/app/modules/regression/repositories/report_repository.py`
- Create: `backend/app/modules/regression/repositories/operation_repository.py`
- Modify: existing regression services incrementally
- Test: `backend/tests/test_regression_contracts.py`

- [ ] Add cross-project repository tests.
- [ ] Implement all ID lookups with both ID and project ID.
- [ ] Move one service at a time from inline SQL to repositories.
- [ ] Run API and project-isolation tests after each move.

### Task 4: Split Routers by Domain

**Files:**
- Create: `backend/app/modules/regression/routers/__init__.py`
- Create: `backend/app/modules/regression/routers/overview.py`
- Create: `backend/app/modules/regression/routers/environments.py`
- Create: `backend/app/modules/regression/routers/regression_data.py`
- Create: `backend/app/modules/regression/routers/imports.py`
- Create: `backend/app/modules/regression/routers/tasks.py`
- Create: `backend/app/modules/regression/routers/reports.py`
- Create: `backend/app/modules/regression/routers/operations.py`
- Create: `backend/app/modules/regression/router.py`
- Modify: `backend/app/modules/regression/api_router.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_regression_contracts.py`

- [ ] Move endpoints domain by domain while keeping exact URLs and response codes.
- [ ] Keep `api_router.py` as a compatibility facade.
- [ ] Verify FastAPI does not register duplicate routes.
- [ ] Run route snapshot and regression API tests.

### Task 5: Define Domain Results and Errors

**Files:**
- Create: `backend/app/modules/regression/domain.py`
- Modify: `backend/app/modules/regression/enums.py`
- Modify: `backend/app/modules/regression/services/execution.py`
- Test: `backend/tests/test_regression_task.py`

**Interfaces:**
- Produces: `RegressionExecutionContext`, `RegressionExecutionResult`, `RegressionStepResult`, `RegressionAssertionResult`, and typed regression errors.

- [ ] Add serialization tests matching current stored JSON keys.
- [ ] Implement typed domain objects.
- [ ] Add stable error codes while preserving existing Chinese messages.
- [ ] Adapt worker and report services to normalized results.

### Task 6: Extract Common Runner Infrastructure

**Files:**
- Create: `backend/app/modules/regression/runners/common/http_client.py`
- Create: `backend/app/modules/regression/runners/common/websocket_client.py`
- Create: `backend/app/modules/regression/runners/common/polling.py`
- Create: `backend/app/modules/regression/runners/common/logging.py`
- Create: `backend/app/modules/regression/runners/common/result.py`
- Modify: existing runner files
- Test: `backend/tests/test_regression_task.py`

- [ ] Add tests for polling deadlines, redaction, result construction, and WebSocket timeout behavior.
- [ ] Move duplicated helpers without changing request payloads or step order.
- [ ] Run focused runner tests after each extraction.

### Task 7: Split Internal Upload Runner

**Files:**
- Create: `backend/app/modules/regression/runners/internal_upload/runner.py`
- Create: `backend/app/modules/regression/runners/internal_upload/upload_client.py`
- Create: `backend/app/modules/regression/runners/internal_upload/file_parser.py`
- Create: `backend/app/modules/regression/runners/internal_upload/websocket_session.py`
- Create: `backend/app/modules/regression/runners/internal_upload/response_collector.py`
- Create: `backend/app/modules/regression/runners/internal_upload/result_builder.py`
- Modify: `backend/app/modules/regression/runners/internal_upload_runner.py`
- Test: `backend/tests/test_regression_task.py`

- [ ] Characterize current remote call order and output structure.
- [ ] Move one responsibility at a time.
- [ ] Keep the old module as a facade.
- [ ] Verify upload, parsing, WebSocket, and result behavior remains identical.

### Task 8: Centralize Artifact Management

**Files:**
- Create: `backend/app/modules/regression/services/artifact_service.py`
- Modify: `backend/app/modules/regression/services/import_service.py`
- Modify: `backend/app/modules/regression/services/report_service.py`
- Modify: runner artifact writes
- Test: `backend/tests/test_regression_api.py`
- Test: `backend/tests/test_regression_report.py`

- [ ] Add Windows and Linux path normalization tests.
- [ ] Implement project-relative artifact paths with `pathlib.Path`.
- [ ] Move import, task JSON, logs, Markdown, and JSON writes behind the service.
- [ ] Preserve and resolve artifact paths stored by old versions.

### Task 9: Centralize Configuration and Observability

**Files:**
- Modify: `backend/app/config.py`
- Create: `backend/app/modules/regression/observability.py`
- Modify: worker and runner files
- Test: `backend/tests/test_regression_ops.py`

- [ ] Add tests proving new configuration defaults equal current constants.
- [ ] Add structured log context for project, task, item, worker, runner, attempt, duration, and error code.
- [ ] Add metrics for pending/running/expired tasks, retries, timeouts, durations, Worker status, and Skill failures.
- [ ] Preserve existing operations response fields.

### Task 10: Backend Architecture Verification Gate

- [ ] Run contract tests.
- [ ] Run all regression backend tests.
- [ ] Run adjacent automation tests.
- [ ] Compare registered routes before and after refactoring.
- [ ] Open existing environment, data, task, schedule, alert, and report records.
