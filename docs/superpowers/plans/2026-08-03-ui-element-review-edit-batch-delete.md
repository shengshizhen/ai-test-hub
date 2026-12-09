# UI Element Review Edit and Batch Delete Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add name editing and transactional batch deletion to the Smart UI pending-review drawer, and support Playwright selector type in the element editor.

**Architecture:** Reuse the existing element PATCH endpoint for name-only review edits. Add one project-scoped batch-delete endpoint for pending/rejected elements so deletion and artifact synchronization happen atomically. Extend the existing React page and API client without changing review-state rules.

**Tech Stack:** React, Vitest, FastAPI, Pydantic, SQLAlchemy async, Pytest.

## Global Constraints

- Review-drawer editing changes only the element name.
- Batch deletion only affects current-project elements with `pending_review` or `rejected` status.
- Batch deletion refreshes review tabs, accepted elements, and synchronized artifact files.
- Playwright selector type is stored as the literal value `playwright`.
- Existing accept, ignore, single edit, and single delete behavior remains unchanged.
- Do not commit, reset, or overwrite unrelated working-tree changes.

---

### Task 1: Batch Delete API

**Files:**
- Modify: `backend/app/modules/automation/ui_router.py`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Consumes: `POST /api/projects/{pid}/automation/ui/element-reviews/batch-delete` with `{ "element_ids": [1, 2] }`.
- Produces: `{ "deleted_count": int, "element_ids": list[int] }`.

- [ ] **Step 1: Write a failing API test**

Create pending, rejected, accepted, and other-project elements. Call the endpoint with every ID and assert only the current-project pending/rejected records are deleted, accepted and other-project records remain, and the response contains the two deleted IDs.

- [ ] **Step 2: Run the test and verify RED**

```powershell
Set-Location backend
.\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -k batch_delete_review_elements -q -p no:cacheprovider --basetemp ..\temp\pytest-ui-review-delete-red
```

Expected: `404` because the endpoint does not exist.

- [ ] **Step 3: Implement request model and endpoint**

Add `ElementBatchDeleteIn` with a non-empty `element_ids: list[int]`. Query by project, IDs, and review status. Capture affected import IDs, delete results, flush, call `sync_project_elements_file`, call `sync_import_files` for each import ID, commit, and return actual deleted IDs.

- [ ] **Step 4: Run the test and verify GREEN**

Run the same focused Pytest command and expect PASS.

---

### Task 2: Review Drawer Name Editing and Batch Delete UI

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Test: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Consumes: existing `updateElement(pid, elementId, { name })`.
- Produces: `batchDeleteElements(pid, elementIds)` API helper.

- [ ] **Step 1: Write failing UI tests**

Add one test that opens the review drawer, clicks “编辑”, changes the name, saves, and expects `updateElement(1, id, { name: "新名称" })` plus a review-list refresh. Add another test that selects rows, clicks “批量删除”, confirms, and expects the batch-delete helper with selected IDs and cleared selection.

- [ ] **Step 2: Run focused frontend tests and verify RED**

```powershell
Set-Location frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
```

Expected: missing edit button and missing batch-delete helper assertions fail.

- [ ] **Step 3: Implement the API helper**

Add:

```javascript
batchDeleteElements: (pid, elementIds) => request("POST", `/projects/${pid}/automation/ui/element-reviews/batch-delete`, { body: { element_ids: elementIds } }),
```

- [ ] **Step 4: Implement name-only edit modal**

Add `reviewEditing`, `reviewEditName`, and `reviewEditBusy` state. The review action column includes “编辑”. Saving validates a non-empty trimmed name, calls `updateElement` with only `{ name }`, closes the modal, and refreshes both review tabs without altering review status.

- [ ] **Step 5: Implement batch-delete toolbar action**

Add a danger button beside batch accept. Disable it without selected IDs or while busy. Confirm with the existing browser confirmation pattern, call the batch endpoint, clear selected IDs, refresh accepted/latest/history lists, and display the deleted count.

- [ ] **Step 6: Run focused frontend tests and verify GREEN**

Run the same Vitest command and expect PASS.

---

### Task 3: Playwright Selector Type

**Files:**
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Test: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Produces: selector option `{ value: "playwright", label: "Playwright 定位器" }` in the shared element create/edit modal.

- [ ] **Step 1: Extend the failing form test**

Open the element editor and assert the selector-type select contains an option with value `playwright`; select it and assert the create/update payload preserves `selector_type: "playwright"`.

- [ ] **Step 2: Run the test and verify RED**

Run the focused Vitest file and expect the option lookup to fail.

- [ ] **Step 3: Add the Playwright option**

Add `<option value="playwright">Playwright 定位器</option>` after the text selector option.

- [ ] **Step 4: Run the test and verify GREEN**

Run the focused Vitest file and expect PASS.

---

### Task 4: Final Verification

**Files:**
- Verify all files changed in Tasks 1-3.

- [ ] **Step 1: Run focused backend tests**

```powershell
Set-Location backend
.\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -k "batch_delete_review_elements or element" -q -p no:cacheprovider --basetemp ..\temp\pytest-ui-review-final
```

- [ ] **Step 2: Run frontend page tests**

```powershell
Set-Location frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
```

- [ ] **Step 3: Run build and syntax checks**

```powershell
npm run build
Set-Location ..\backend
.\venv\Scripts\python.exe -m py_compile app\modules\automation\ui_router.py
```

- [ ] **Step 4: Check focused diff**

```powershell
git diff --check -- backend/app/modules/automation/ui_router.py backend/tests/test_automation_ui.py frontend/src/api.js frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx
```