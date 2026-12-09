# API Detail and Execution Performance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make API asset/scenario details render progressively and remove per-step asset lookups from scenario execution.

**Architecture:** Add backward-compatible lightweight response modes and single-entity detail loading, then update the React pages to fetch heavy data only when needed. Refactor scenario execution to preload all bound assets once and persist timing metadata without changing sequential variable-dependent execution.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, pytest, React, Vitest/Testing Library.

## Global Constraints

- Preserve current UI styles and drawer widths.
- Preserve sequential scenario execution and extracted-variable precedence.
- Do not add a database migration or external cache.
- Keep existing full response structures available through explicit API options.
- Do not revert unrelated dirty-worktree changes.

---

### Task 1: Lightweight Scenario Detail APIs

**Files:**
- Modify: `backend/app/modules/automation/api_router.py`
- Modify: `backend/tests/test_automation_api.py`

**Interfaces:**
- Produces: `interface_summary_out(interface, asset) -> dict`
- Produces: `GET /scenarios/{scenario_id}/interfaces?summary=true`
- Produces: `GET /interfaces/{interface_id}` returning full `interface_out`
- Produces: `GET /scenarios/{scenario_id}/runs?include_logs=false`

- [ ] **Step 1: Write failing API tests**

Add tests that create a scenario/interface/run and assert:

```python
summary_rows = await client.get(
    f"/api/projects/{pid}/automation/api/scenarios/{scenario_id}/interfaces?summary=true"
)
assert "debug_result" not in summary_rows.json()[0]
assert "body" not in summary_rows.json()[0]

full_row = await client.get(
    f"/api/projects/{pid}/automation/api/interfaces/{interface_id}"
)
assert full_row.json()["body"] == {"type": "json", "content": {"id": 1}}

run_rows = await client.get(
    f"/api/projects/{pid}/automation/api/scenarios/{scenario_id}/runs?include_logs=false"
)
assert "logs" not in run_rows.json()[0]
```

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_api.py -q -k "summary or interface_detail" --basetemp temp\pytest-api-detail-red -p no:cacheprovider
```

Expected: failures because summary/detail options do not exist.

- [ ] **Step 3: Implement lightweight serializers and endpoints**

Add `interface_summary_out`, a `summary: bool = False` query parameter to `list_interfaces`, a full single-interface GET endpoint, and an `include_logs: bool = True` query parameter to `list_scenario_runs`. When logs are excluded, return run metadata, summary, timestamps, and report metadata only.

- [ ] **Step 4: Run targeted tests and verify GREEN**

Run the same pytest command and expect all selected tests to pass.

### Task 2: Bulk-Prepared Scenario Execution

**Files:**
- Modify: `backend/app/modules/automation/api_router.py`
- Modify: `backend/tests/test_automation_api.py`

**Interfaces:**
- Produces: `_effective_interface_from_asset(interface, asset) -> SimpleNamespace`
- Produces: `_prepare_execution_assets(db, project_id, module, interfaces) -> dict[int, ApiAsset]`
- Adds run summary keys: `prepare_ms`, `request_ms`, `persist_ms`, `total_ms`

- [ ] **Step 1: Write failing execution preparation tests**

Use monkeypatch/fake async helpers to assert that a list of already-bound interfaces is handled by one `_asset_map_for_interfaces` call and zero `_ensure_interface_asset_bound` calls. Add a debug-flow assertion that timing keys exist and extracted-variable order remains unchanged.

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_api.py -q -k "bulk_asset or timing or assignment_and_debug" --basetemp temp\pytest-api-execution-red -p no:cacheprovider
```

Expected: failures because bulk preparation/timing metadata are absent.

- [ ] **Step 3: Implement bulk preparation and timing**

Refactor effective-interface construction into a pure helper accepting an already-loaded asset. Prepare the asset map once; bind only unbound interfaces and refresh the map once if needed. In `debug_scenario`, record monotonic preparation, request, persistence, and total durations while preserving the current sequential loop and one final commit.

- [ ] **Step 4: Run targeted tests and verify GREEN**

Run the same pytest command and expect all selected tests to pass.

### Task 3: Lazy API Asset Detail Drawer

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/ApiAssetsPage.jsx`
- Modify: `frontend/src/pages/ApiAssetsPage.test.jsx` if present; otherwise create focused coverage in the existing page test file.

**Interfaces:**
- Consumes: existing `api.getApiAsset` and `api.listApiAssetVersions`
- Produces: independent `assetDetailLoading`, `versionsLoading`, and lazy version loading state

- [ ] **Step 1: Write failing frontend tests**

Test that clicking an asset opens the drawer immediately, does not call `listApiAssetVersions`, fetches current detail in the background, and calls `listApiAssetVersions` only after the version section/tab is activated. Test that a stale first detail response cannot overwrite a newer selected asset.

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
Set-Location frontend
npm test -- --run src/pages/ApiAssetsPage.test.jsx
```

Expected: failures because versions currently load on open and request race protection is absent.

- [ ] **Step 3: Implement progressive drawer state**

Open with the list row immediately, fetch full detail independently, introduce an explicit details/version tab or collapsible lazy version section matching existing styles, and guard async updates with a selection request token. Show local loading/empty states without blocking the drawer.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run the same Vitest command and expect all tests to pass.

### Task 4: Progressive Scenario Interface Detail

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Consumes: summary interface list, full single-interface detail, run summaries
- Produces: `getInterface(pid, interfaceId)`, options for `listInterfaces` and `listScenarioRuns`

- [ ] **Step 1: Write failing frontend tests**

Assert the page requests `listInterfaces(..., {summary: true})` and `listScenarioRuns(..., {includeLogs: false})`; rows render before runs resolve; opening assignment first shows local loading and then populates the full interface response.

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
Set-Location frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
```

Expected: failures because current calls request full lists and `openAssign` uses summary row data directly.

- [ ] **Step 3: Implement API options and on-demand interface detail**

Update `frontend/src/api.js` query construction. Keep progressive page requests independent. Change `openAssign` to open the drawer from the summary row, fetch full interface data, ignore stale responses, and display a local loading/retry state. Refresh summary rows after edits without blocking already-visible metadata.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run the same Vitest command and expect all tests to pass.

### Task 5: Regression and Real Performance Verification

**Files:**
- Verify only; modify implementation/tests only if a discovered regression is directly caused by this change.

**Interfaces:**
- Consumes: all outputs from Tasks 1-4.

- [ ] **Step 1: Run backend automation/API asset tests**

```powershell
backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_api.py backend\tests\test_api_assets.py -q --basetemp temp\pytest-api-performance-final -p no:cacheprovider
```

Expected: zero failures.

- [ ] **Step 2: Run frontend tests and build**

```powershell
Set-Location frontend
npm test -- --run src/pages/ApiAssetsPage.test.jsx src/pages/workspace/AutomationWorkbenchPages.test.jsx
npm run build
```

Expected: zero test failures and successful production build.

- [ ] **Step 3: Run the real PRE scenario**

Execute project 18, environment 3, scenario 6 through the existing debug business function. Record run ID and compare `request_ms`, `prepare_ms`, `persist_ms`, and `total_ms` with the previous approximately 81-second run.

- [ ] **Step 4: Inspect final diff**

```powershell
git diff --check
git status --short
```

Expected: no whitespace errors; unrelated dirty files remain untouched.