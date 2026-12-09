# API Request Parameter Model Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Normalize API addresses and provide first-class Path, Query, Header, and six-mode Body editing and execution.

**Architecture:** Add a focused request-schema normalization service used by asset CRUD, HAR import, migration, and automation binding. Keep `request_schema` as the versioned source of truth, adapt the executor to the canonical schema, and replace raw JSON request editing with compact tabbed editors while preserving response JSON editing.

**Tech Stack:** FastAPI, Pydantic, SQLAlchemy async, httpx, React, Vitest, Testing Library.

## Global Constraints

- `path` and `url` must not contain Query after normalization.
- Canonical request schemas use `schema_version: 2` and ordered parameter arrays.
- Body types are exactly `none`, `json`, `form-data`, `x-www-form-urlencoded`, `raw`, and `binary`.
- Existing assets, versions, HAR imports, variableization, maintenance analysis, and automation execution remain compatible.
- Manual edits stay scoped to automation and API asset files; unrelated dirty-worktree changes remain untouched.

---

### Task 1: Canonical request schema service

**Files:**
- Create: `backend/app/modules/automation/services/api_request_schema.py`
- Test: `backend/tests/test_api_request_schema.py`

**Interfaces:**
- Produces: `normalize_api_request(method, path, url, request_schema) -> NormalizedApiRequest`
- Produces: `normalize_request_schema(method, path, request_schema) -> dict`
- Produces: `split_request_address(path, url) -> tuple[str, str, list[dict]]`
- Produces: `path_parameter_names(path) -> list[str]`

- [ ] Write tests proving URL Query extraction, duplicate Query preservation, header dictionary conversion, Path parameter synchronization, and legacy Body conversion.
- [ ] Run `backend\venv\Scripts\python.exe -m pytest backend\tests\test_api_request_schema.py -q` and verify failures are caused by the missing module.
- [ ] Implement immutable normalization helpers with `schema_version=2` output and validation errors for unsupported Body types.
- [ ] Re-run the focused test and verify all cases pass.

### Task 2: Asset CRUD and HAR normalization

**Files:**
- Modify: `backend/app/routers/api_assets.py`
- Modify: `backend/tests/test_api_assets.py`

**Interfaces:**
- Consumes: `normalize_api_request(...)`
- Produces: normalized `ApiAsset.path`, `ApiAsset.url`, and `ApiAsset.request_schema` before uniqueness checks and version creation.

- [ ] Add API tests creating and updating assets with Query embedded in the address and importing JSON/form HAR bodies.
- [ ] Run the focused API tests and verify they fail against current behavior.
- [ ] Normalize create, patch, HAR extraction, and asset version snapshots through the new service.
- [ ] Ensure API output always returns canonical request schemas.
- [ ] Re-run `backend\venv\Scripts\python.exe -m pytest backend\tests\test_api_assets.py -q`.

### Task 3: Automation binding and HTTP execution

**Files:**
- Modify: `backend/app/modules/automation/api_router.py`
- Modify: `backend/app/modules/automation/services/api_execution.py`
- Modify: `backend/tests/test_automation_api.py`

**Interfaces:**
- Consumes: canonical request schema.
- Produces: runtime request parts `url`, ordered `params`, headers, and body-specific httpx kwargs.

- [ ] Add tests for Path replacement, duplicate Query values, Query execution when legacy URLs contain `?`, JSON, urlencoded, raw, and form-data request construction.
- [ ] Run focused tests and verify expected failures.
- [ ] Normalize asset-to-interface binding and replace the current `"?" in url` branch.
- [ ] Add a request-kwargs builder mapping Body types to `json`, `data`, `files`, or `content`.
- [ ] Keep legacy interface rows executable by normalizing them at runtime.
- [ ] Re-run focused automation tests.

### Task 4: Idempotent historical migration

**Files:**
- Modify: `backend/app/db/session.py`
- Test: `backend/tests/test_api_request_schema.py`

**Interfaces:**
- Consumes: canonical normalizer.
- Produces: startup migration for `api_assets`, `api_asset_versions`, and `automation_api_interfaces`.

- [ ] Add migration tests proving repeated normalization does not duplicate Query parameters.
- [ ] Run tests and verify failure before migration implementation.
- [ ] Add an idempotent startup migration that updates JSON/address values only when canonical output differs.
- [ ] Mark ambiguous legacy bodies with `migration_review_required: true`.
- [ ] Re-run migration and schema tests.

### Task 5: Tabbed asset request editor and detail view

**Files:**
- Modify: `frontend/src/pages/ApiAssetsPage.jsx`
- Modify: `frontend/src/index.css`
- Modify: `frontend/src/pages/ApiAssetsPage.test.jsx`

**Interfaces:**
- Consumes: canonical `request_schema`.
- Produces: `RequestSchemaEditor`, `ParameterTable`, and read-only request tabs inside the existing page module.

- [ ] Add UI tests for automatic URL Query splitting, Path parameter generation, request Tabs, Body type switching, and canonical submit payloads.
- [ ] Run `npm test -- --run src/pages/ApiAssetsPage.test.jsx` and verify failures.
- [ ] Replace raw request JSON editing with Path, Query, Header, and Body Tabs.
- [ ] Implement compact parameter rows, single-line ellipsis, Tooltip, JSON validation, and six Body editors.
- [ ] Add the same Tabs to the detail drawer with a final request preview.
- [ ] Preserve response schema JSON editing and existing maintenance/batch workflows.
- [ ] Re-run focused frontend tests.

### Task 6: Regression verification

**Files:**
- Verify only.

**Interfaces:**
- Validates all previous tasks.

- [ ] Run `backend\venv\Scripts\python.exe -m pytest backend\tests\test_api_request_schema.py backend\tests\test_api_assets.py backend\tests\test_automation_api.py -q`.
- [ ] Run `npm test -- --run src/pages/ApiAssetsPage.test.jsx src/pages/workspace/AutomationWorkbenchPages.test.jsx` from `frontend`.
- [ ] Run `npm run build` from `frontend`.
- [ ] Review `git diff --check` and `git status --short`; do not revert unrelated changes.