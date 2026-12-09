# TeamCycle Requirement Pagination Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fetch TeamCycle requirements through `requirement_list_page` with a fixed page size of 10 and render reusable, styled pagination without breaking local requirements or workflow operations.

**Architecture:** The TeamCycle client returns a typed page object, the requirements router normalizes both TeamCycle and legacy-local sources into one pagination envelope, and the sync service upserts only records returned on the requested page. A stateless React `Pagination` component owns page-window rendering while `RequirementsPage` owns request state, stale-response protection, and current-page filtering.

**Tech Stack:** FastAPI, Pydantic, httpx, async SQLAlchemy, React 18, Vitest, Testing Library, pytest.

## Global Constraints

- TeamCycle tool ID is exactly `requirement_list_page`.
- Every TeamCycle request includes external `projectId`, `pageSize: 10`, and one-based `page`.
- Public `page_size` is fixed at 10; no user-selectable page size.
- TeamCycle response shape is `{tool_id, result: {records, total}}`.
- Pagination sync never hides or deletes shadow requirements from other pages.
- Search and status filters affect only the currently loaded 10 TeamCycle records.
- Existing local requirement CRUD/material behavior and all workflow operations remain available.
- Pagination failures preserve the last successful page snapshot and expose retry.
- Use strict TDD: every production behavior starts with an assertion-failing test.

---

### Task 1: Paginated TeamCycle Client and Shadow Sync

**Files:**
- Modify: `backend/app/services/teamcycle_client.py`
- Modify: `backend/app/services/teamcycle_sync.py`
- Test: `backend/tests/test_teamcycle_client.py`
- Test: `backend/tests/test_teamcycle_sync.py`

**Interfaces:**
- Produces: `TeamCycleRequirementPage(records: list[dict], total: int)`
- Produces: `TeamCycleClient.list_requirements(project_id: int, page: int, page_size: int = 10) -> TeamCycleRequirementPage`
- Preserves: `sync_requirements(db, project, rows)` local-ID upsert semantics, without missing-row visibility updates.

- [ ] **Step 1: Write assertion-failing client tests**

Add tests proving:

```python
page = await client.list_requirements(68, page=2)
assert request_json == {
    "toolId": "requirement_list_page",
    "arguments": {"payload": {"projectId": 68, "pageSize": 10, "page": 2}},
}
assert page.total == 708
assert page.records[0]["id"] == 26629
```

Also assert page `0`, non-object `result`, non-list `records`, negative/non-integer `total`, and wrong `tool_id` fail with the existing safe gateway error.

- [ ] **Step 2: Run RED**

Run: `cd backend && .venv/bin/pytest tests/test_teamcycle_client.py -q`

Expected: tests collect and fail because the client still calls `requirement_list` and expects a list result.

- [ ] **Step 3: Implement the page contract**

Add:

```python
@dataclass(frozen=True)
class TeamCycleRequirementPage:
    records: list[dict]
    total: int
```

Keep `_run_tool` for list-valued tools and add a focused `_run_requirement_page` validator. Reject `page < 1` and any `page_size != 10` before HTTP I/O.

- [ ] **Step 4: Write assertion-failing sync tests**

Seed page-one and page-two shadows. Synchronize only page one again and assert page-two rows remain visible and retain pipeline/run foreign keys. Assert `customCols.负责人` maps to manager, with `createPersionName` fallback.

- [ ] **Step 5: Run RED**

Run: `cd backend && .venv/bin/pytest tests/test_teamcycle_sync.py -q`

Expected: cross-page visibility assertion fails against current full-snapshot hide behavior.

- [ ] **Step 6: Implement page-safe sync**

Normalize/upsert only supplied rows, set returned rows visible, and remove the requirement-wide missing-ID visibility update. Preserve project synchronization behavior.

- [ ] **Step 7: Run GREEN and commit**

Run:

```bash
cd backend
.venv/bin/pytest tests/test_teamcycle_client.py tests/test_teamcycle_sync.py -q
```

Expected: all selected tests pass.

Commit:

```bash
git add backend/app/services/teamcycle_client.py backend/app/services/teamcycle_sync.py backend/tests/test_teamcycle_client.py backend/tests/test_teamcycle_sync.py
git commit -m "feat: paginate TeamCycle requirement client"
```

### Task 2: Paginated Requirements API

**Files:**
- Modify: `backend/app/routers/requirements.py`
- Modify: `backend/app/services/requirement_repository.py`
- Test: `backend/tests/test_requirements.py`
- Test: `backend/tests/test_requirement_workflow_api.py`

**Interfaces:**
- Consumes: `TeamCycleRequirementPage` from Task 1.
- Produces: `RequirementPageOut(records, total, page, page_size, total_pages)`.
- Preserves: each record's local `id` for workflow routes.

- [ ] **Step 1: Write assertion-failing TeamCycle router tests**

Override the TeamCycle client and request:

```python
response = await client.get("/api/projects/7/requirements?page=2&page_size=10")
assert response.json() == {
    "records": [...],
    "total": 708,
    "page": 2,
    "page_size": 10,
    "total_pages": 71,
}
assert fake.calls == [(68, 2, 10)]
```

Assert `page=0` and `page_size=20` return 422, an empty over-range page preserves total, and the returned record uses local shadow `id`.

- [ ] **Step 2: Run RED**

Run: `cd backend && .venv/bin/pytest tests/test_requirements.py -q`

Expected: response is still a bare list and fake client signature does not receive page arguments.

- [ ] **Step 3: Implement pagination schemas and TeamCycle route**

Add:

```python
class RequirementPageOut(BaseModel):
    records: list[RequirementOut]
    total: int
    page: int
    page_size: Literal[10]
    total_pages: int
```

Use `Query(1, ge=1)` and `Query(10)`, explicitly reject non-10 page size through validation. Calculate `total_pages = ceil(total / 10)` with `0` for an empty result.

- [ ] **Step 4: Write assertion-failing local compatibility tests**

Create 12 local requirements and assert page one has 10, page two has 2, total is 12, and local create/edit/material/workflow tests continue using response `records`.

- [ ] **Step 5: Implement repository pagination**

Add:

```python
async def list_requirements_page(
    db, project_id, *, page, page_size, status=None, search=None
) -> tuple[list[Requirement], int]:
```

Apply the same filters to count and records queries; use deterministic `Requirement.id.desc()` ordering, `offset=(page-1)*page_size`, and `limit=page_size`.

- [ ] **Step 6: Update workflow/API tests and run GREEN**

Update test fixtures/fakes to return `TeamCycleRequirementPage` and consume `response["records"]` without weakening existing assertions.

Run:

```bash
cd backend
.venv/bin/pytest tests/test_requirements.py tests/test_requirement_workflow_api.py tests/test_teamcycle_client.py tests/test_teamcycle_sync.py -q
```

Expected: all selected tests pass.

- [ ] **Step 7: Commit**

```bash
git add backend/app/routers/requirements.py backend/app/services/requirement_repository.py backend/tests/test_requirements.py backend/tests/test_requirement_workflow_api.py
git commit -m "feat: return paginated requirements"
```

### Task 3: Reusable Pagination and Requirements Page Integration

**Files:**
- Create: `frontend/src/components/Pagination.jsx`
- Create: `frontend/src/components/Pagination.test.jsx`
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/pages/RequirementsPage.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Produces: `Pagination({page,total,pageSize,onPageChange,disabled})`.
- Consumes: `requirementsApi.list(pid, {page, pageSize}) -> RequirementPageOut`.

- [ ] **Step 1: Establish an assertion-failing module RED**

Use a dynamic import inside the test so collection succeeds:

```javascript
it("provides the shared Pagination component", async () => {
  await expect(import("./Pagination.jsx")).resolves.toHaveProperty("default");
});
```

Run it once and confirm the assertion fails because the module is absent. Then add the minimal `Pagination.jsx` export returning `null`, rerun this single test GREEN, and proceed to the behavior RED below.

- [ ] **Step 2: Write assertion-failing Pagination behavior tests**

Cover:

```jsx
render(<Pagination page={1} total={708} pageSize={10} onPageChange={onChange} />);
expect(screen.getByText("共 708 条")).toBeInTheDocument();
expect(screen.getByRole("button", {name: "上一页"})).toBeDisabled();
expect(screen.getByRole("button", {name: "1"})).toHaveAttribute("aria-current", "page");
```

Also cover last page, empty/single page, disabled state, page-window ellipses, previous/next, and exact page callback values.

- [ ] **Step 3: Run Pagination behavior RED**

Run: `cd frontend && npm test -- --run src/components/Pagination.test.jsx`

Expected: the suite collects and business assertions fail because the minimal component renders no pagination UI.

- [ ] **Step 4: Implement the stateless component and styles**

Render semantic navigation with `aria-label="需求分页"`, existing button classes, bounded page-window calculation, ellipses as noninteractive text, and no controls for `totalPages <= 1`.

- [ ] **Step 5: Write assertion-failing page integration tests**

Assert:

- initial API call uses `{page: 1, pageSize: 10}`;
- clicking page 2 requests page 2 and shows its records;
- project, search, and status changes reset page to 1;
- filters affect only current records and do not change `total`;
- stale page-one response cannot overwrite page two;
- failure preserves page-two snapshot and retry requests page two;
- an over-range response redirects to the last valid page;
- local CRUD and all workflow buttons still operate on `records`.

- [ ] **Step 6: Run page RED**

Run: `cd frontend && npm test -- --run src/pages/RequirementsPage.test.jsx`

Expected: assertions fail because API data is treated as a bare array and no pagination control exists.

- [ ] **Step 7: Update API and page state**

Build query parameters:

```javascript
list: (pid, {page = 1, pageSize = 10} = {}) =>
  request("GET", `/projects/${pid}/requirements?page=${page}&page_size=${pageSize}`)
```

Store `{pid, page, rows, total, totalPages}` as the successful snapshot. Keep the existing request-generation guard. Apply search/status with `useMemo` only to `rows`. Reset page synchronously on project/filter changes and disable pagination during active requests.

- [ ] **Step 8: Run frontend GREEN and build**

Run:

```bash
cd frontend
npm test -- --run src/components/Pagination.test.jsx src/pages/RequirementsPage.test.jsx src/App.test.jsx
npm run build
```

Expected: all selected tests and production build pass.

- [ ] **Step 9: Commit**

```bash
git add frontend/src/components/Pagination.jsx frontend/src/components/Pagination.test.jsx frontend/src/api.js frontend/src/pages/RequirementsPage.jsx frontend/src/pages/RequirementsPage.test.jsx frontend/src/index.css
git commit -m "feat: add requirement pagination UI"
```

### Task 4: Full Verification

**Files:**
- Create: `docs/superpowers/reports/2026-07-24-teamcycle-requirement-pagination-verify.md`

**Interfaces:**
- Verifies Tasks 1–3 and the six acceptance criteria.

- [ ] **Step 1: Run full backend**

Run: `cd backend && .venv/bin/pytest -q`

Expected: all tests pass.

- [ ] **Step 2: Run full frontend and build**

Run:

```bash
cd frontend
npm test -- --run
npm run build
```

Expected: all tests pass and Vite build succeeds.

- [ ] **Step 3: Run hygiene scans**

Run:

```bash
rg -n "11bc5c4ff29844eaad6b5249ac619688" backend frontend docs README.md
rg -n "PLACEHOLDER|implement later|fill in" docs/superpowers/plans/2026-07-24-teamcycle-requirement-pagination.md
git diff --check
```

Expected: no token match, no incomplete implementation text beyond the scan command itself, and no whitespace errors.

- [ ] **Step 4: Write verification report and commit**

Record exact commands, exit codes, test counts, build result, mocked-versus-live TeamCycle limitation, and acceptance mapping.

```bash
git add docs/superpowers/reports/2026-07-24-teamcycle-requirement-pagination-verify.md
git commit -m "docs: verify TeamCycle requirement pagination"
```
