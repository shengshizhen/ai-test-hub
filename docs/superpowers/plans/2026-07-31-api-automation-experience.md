# API Automation Experience Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Improve API automation detail density, scenario loading speed, table readability, report diagnosis, and batch operation consistency.

**Architecture:** Keep existing single-item routes and list responses compatible, then add narrow batch and lazy-detail contracts only where the current UI needs them. Frontend changes stay inside the existing API asset page and automation workspace page, using the current `DataTable`, `Drawer`, `TooltipText`, and toast patterns.

**Tech Stack:** FastAPI, SQLAlchemy async, Pydantic, React, React Router, Vitest, Testing Library, CSS.

## Global Constraints

- Do not add database columns solely for the UI changes.
- Keep existing single-resource endpoints and legacy list response shapes compatible.
- Preserve current enable/disable meanings and all existing execution/report data.
- Do not add unrelated dashboard cards, assignee workflow, priority, or additional maintenance states.
- Long path, body, assertion, and error cells must stay single-line and expose their complete values on hover.
- Scenario navigation must not wait for slow statistics or variable-preview requests.
- Batch operations must return aggregate and per-item results, with partial failures visible to the user.

---

### Task 1: Backend Lazy Detail and Batch Contracts

**Files:**
- Modify: `backend/app/modules/automation/api_router.py`
- Modify: `backend/tests/test_automation_api.py`
- Modify: `frontend/src/api.js`

**Interfaces:**
- Consumes: existing `automationApi.api.listScenarios`, `getScenario`, `listInterfaces`, `listScenarioRuns`, `variableizeScenario`, `variableizeInterface`, `listTestPlans`, `patchTestPlan`, and `deleteTestPlan`.
- Produces: `automationApi.api.batchScenarios(pid, data)`, `automationApi.api.batchTestPlans(pid, data)`, and backend response shape `{ succeeded_ids: number[], failed: { id: number, code: string, message: string }[] }`.

- [ ] **Step 1: Add failing backend tests for scenario and plan batches**

Add tests to `backend/tests/test_automation_api.py` after the existing API scenario variableization tests:

```python
@pytest.mark.asyncio
async def test_api_scenario_batch_enable_disable_delete_partial_failure(client):
    pid = await create_project(client)
    first = (await client.post(f"/api/projects/{pid}/automation/api/scenarios", json={"name": "checkout", "module": "pay"})).json()
    second = (await client.post(f"/api/projects/{pid}/automation/api/scenarios", json={"name": "refund", "module": "pay"})).json()

    response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/batch",
        json={"ids": [first["id"], second["id"], 999999], "action": "disable"},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["succeeded_ids"] == [first["id"], second["id"]]
    assert payload["failed"] == [{"id": 999999, "code": "not_found", "message": "Resource no longer exists."}]

    rows = (await client.get(f"/api/projects/{pid}/automation/api/scenarios")).json()
    assert {row["id"]: row["status"] for row in rows}[first["id"]] == "offline"
    assert {row["id"]: row["status"] for row in rows}[second["id"]] == "offline"

    delete_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/batch",
        json={"ids": [first["id"]], "action": "delete"},
    )
    assert delete_response.status_code == 200, delete_response.text
    assert delete_response.json()["succeeded_ids"] == [first["id"]]
    remaining = (await client.get(f"/api/projects/{pid}/automation/api/scenarios")).json()
    assert first["id"] not in {row["id"] for row in remaining}


@pytest.mark.asyncio
async def test_api_test_plan_batch_enable_disable_delete(client):
    pid = await create_project(client)
    scenario = (await client.post(f"/api/projects/{pid}/automation/api/scenarios", json={"name": "checkout", "module": "pay"})).json()
    first = (await client.post(f"/api/projects/{pid}/automation/api/test-plans", json={"name": "smoke", "scenario_ids": [scenario["id"]]})).json()
    second = (await client.post(f"/api/projects/{pid}/automation/api/test-plans", json={"name": "regression", "scenario_ids": [scenario["id"]]})).json()

    response = await client.post(
        f"/api/projects/{pid}/automation/api/test-plans/batch",
        json={"ids": [first["id"], second["id"], 999999], "action": "disable"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["succeeded_ids"] == [first["id"], second["id"]]
    assert response.json()["failed"][0]["code"] == "not_found"
    rows = (await client.get(f"/api/projects/{pid}/automation/api/test-plans")).json()
    assert {row["id"]: row["status"] for row in rows}[first["id"]] == "offline"
    assert {row["id"]: row["status"] for row in rows}[second["id"]] == "offline"
```

- [ ] **Step 2: Run the backend tests to verify they fail**

Run: `cd backend; .\venv\Scripts\python.exe -m pytest tests\test_automation_api.py::test_api_scenario_batch_enable_disable_delete_partial_failure tests\test_automation_api.py::test_api_test_plan_batch_enable_disable_delete -q`

Expected: FAIL with 404 for `/automation/api/scenarios/batch` and `/automation/api/test-plans/batch`.

- [ ] **Step 3: Implement common batch schemas and helpers**

Add these near the existing request models in `backend/app/modules/automation/api_router.py`:

```python
class AutomationBatchIn(BaseModel):
    ids: list[int] = Field(default_factory=list, min_length=1)
    action: Literal["enable", "disable", "delete", "variableize", "add_to_plan"]
    target_plan_id: int | None = None


class AutomationBatchFailure(BaseModel):
    id: int
    code: str
    message: str


class AutomationBatchOut(BaseModel):
    succeeded_ids: list[int] = Field(default_factory=list)
    failed: list[AutomationBatchFailure] = Field(default_factory=list)
```

Add helper functions below `_get_test_plan`:

```python
def _batch_missing(ids: list[int], found_ids: set[int]) -> list[AutomationBatchFailure]:
    return [
        AutomationBatchFailure(id=item_id, code="not_found", message="Resource no longer exists.")
        for item_id in ids
        if item_id not in found_ids
    ]


def _batch_status(action: str) -> str:
    if action == "enable":
        return "pending"
    if action == "disable":
        return "offline"
    raise HTTPException(422, "Unsupported batch status action")
```

Ensure `Literal` is imported from `typing` if it is not already present.

- [ ] **Step 4: Add scenario and test-plan batch endpoints**

Add these routes before the parameterized `/{id}` routes so they are not shadowed:

```python
@router.post("/scenarios/batch", response_model=AutomationBatchOut)
async def batch_scenarios(
    payload: AutomationBatchIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    rows = (
        await db.execute(
            select(AutomationApiScenario).where(
                AutomationApiScenario.project_id == project.id,
                AutomationApiScenario.id.in_(payload.ids),
            )
        )
    ).scalars().all()
    row_map = {row.id: row for row in rows}
    failed = _batch_missing(payload.ids, set(row_map))
    succeeded_ids: list[int] = []
    if payload.action in {"enable", "disable"}:
        next_status = _batch_status(payload.action)
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            row.status = next_status
            succeeded_ids.append(item_id)
    elif payload.action == "delete":
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            await db.delete(row)
            succeeded_ids.append(item_id)
    else:
        raise HTTPException(422, "Unsupported scenario batch action")
    await db.commit()
    return AutomationBatchOut(succeeded_ids=succeeded_ids, failed=failed)


@router.post("/test-plans/batch", response_model=AutomationBatchOut)
async def batch_test_plans(
    payload: AutomationBatchIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    rows = (
        await db.execute(
            select(AutomationApiTestPlan).where(
                AutomationApiTestPlan.project_id == project.id,
                AutomationApiTestPlan.id.in_(payload.ids),
            )
        )
    ).scalars().all()
    row_map = {row.id: row for row in rows}
    failed = _batch_missing(payload.ids, set(row_map))
    succeeded_ids: list[int] = []
    if payload.action in {"enable", "disable"}:
        next_status = "pending" if payload.action == "enable" else "offline"
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            row.status = next_status
            succeeded_ids.append(item_id)
    elif payload.action == "delete":
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            await db.delete(row)
            succeeded_ids.append(item_id)
    else:
        raise HTTPException(422, "Unsupported test plan batch action")
    await db.commit()
    return AutomationBatchOut(succeeded_ids=succeeded_ids, failed=failed)
```

- [ ] **Step 5: Add frontend API client methods**

Modify `frontend/src/api.js` inside `automationApi.api`:

```javascript
batchScenarios: (pid, data) => request("POST", `/projects/${pid}/automation/api/scenarios/batch`, { body: data }),
batchTestPlans: (pid, data) => request("POST", `/projects/${pid}/automation/api/test-plans/batch`, { body: data }),
```

- [ ] **Step 6: Run focused backend tests**

Run: `cd backend; .\venv\Scripts\python.exe -m pytest tests\test_automation_api.py::test_api_scenario_batch_enable_disable_delete_partial_failure tests\test_automation_api.py::test_api_test_plan_batch_enable_disable_delete -q`

Expected: PASS.

- [ ] **Step 7: Commit task 1**

```bash
git add backend/app/modules/automation/api_router.py backend/tests/test_automation_api.py frontend/src/api.js
git commit -m "feat: add automation api batch contracts"
```

### Task 2: API Asset Detail Tabs and Table Truncation

**Files:**
- Modify: `frontend/src/pages/ApiAssetsPage.jsx`
- Modify: `frontend/src/pages/ApiAssetsPage.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes: existing `AssetDetailDrawer({ asset, versions, scenarios, tasks, onClose, onEdit })` props and `TooltipText`.
- Produces: `AssetDetailDrawer` with request tabs `params`, `headers`, `body`, `assertions`, and `extractors`; all long table cells use one-line tooltip behavior.

- [ ] **Step 1: Add failing frontend tests for asset detail tabs**

Add this test to `frontend/src/pages/ApiAssetsPage.test.jsx`:

```javascript
it("splits API asset detail into request tabs and keeps long cells truncated", async () => {
  render(<ApiAssetsPage />);

  await screen.findByText("Get user");
  fireEvent.click(screen.getByRole("button", { name: "Get user" }));

  expect(screen.getByRole("tab", { name: "请求参数" })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tab", { name: "Header" })).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: "Body" })).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: "断言" })).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: "提取器" })).toBeInTheDocument();

  fireEvent.click(screen.getByRole("tab", { name: "Body" }));
  expect(screen.getByText(/application\/json/).closest(".api-detail-tab-panel")).toBeInTheDocument();

  const pathCell = screen.getByTitle("/v1/users/{id}?include=profile");
  expect(pathCell).toHaveClass("automation-ellipsis");
});
```

Adjust fixture path/body values in the same test file so one asset has `/v1/users/{id}?include=profile` and a JSON body containing `application/json`.

- [ ] **Step 2: Run the frontend test to verify it fails**

Run: `cd frontend; npm test -- --run src/pages/ApiAssetsPage.test.jsx -t "splits API asset detail"`

Expected: FAIL because `AssetDetailDrawer` renders one long detail section instead of request tabs.

- [ ] **Step 3: Add tab state and tab panel rendering**

Modify `AssetDetailDrawer` in `frontend/src/pages/ApiAssetsPage.jsx`:

```javascript
function AssetDetailDrawer({ asset, versions, scenarios, tasks, onClose, onEdit }) {
  const [activeRequestTab, setActiveRequestTab] = useState("params");

  useEffect(() => {
    setActiveRequestTab("params");
  }, [asset?.id]);

  const requestTabs = [
    { key: "params", label: "请求参数", value: asset?.request_params },
    { key: "headers", label: "Header", value: asset?.headers },
    { key: "body", label: "Body", value: asset?.body },
    { key: "assertions", label: "断言", value: asset?.assertions },
    { key: "extractors", label: "提取器", value: asset?.extractors || asset?.parameter_extractors },
  ];
```

Replace the existing repeated request-field block with:

```jsx
<section className="api-detail-section">
  <div className="api-detail-heading">
    <strong>请求配置</strong>
    <p>按区域查看请求、断言和变量提取配置</p>
  </div>
  <div className="api-detail-request-tabs" role="tablist" aria-label="接口请求配置">
    {requestTabs.map((tab) => (
      <button
        key={tab.key}
        type="button"
        role="tab"
        aria-selected={activeRequestTab === tab.key}
        className={activeRequestTab === tab.key ? "active" : ""}
        onClick={() => setActiveRequestTab(tab.key)}
      >
        {tab.label}
      </button>
    ))}
  </div>
  {requestTabs.map((tab) => (
    activeRequestTab === tab.key && (
      <div key={tab.key} className="api-detail-tab-panel" role="tabpanel">
        <pre>{prettyJson(tab.value)}</pre>
      </div>
    )
  ))}
</section>
```

- [ ] **Step 4: Normalize long-cell rendering in the asset table**

Ensure the asset table uses `TooltipText` for path, body-like summaries, assertion summaries, and error/task text. The path column should render like:

```jsx
<td><TooltipText value={asset.path} /></td>
```

Any row action column keeps `automation-sticky-actions-cell`.

- [ ] **Step 5: Add CSS for compact detail tabs**

Add to `frontend/src/index.css` near the existing API asset detail styles:

```css
.api-detail-request-tabs {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  border-bottom: 1px solid #e2e8f0;
  margin-top: 10px;
}

.api-detail-request-tabs button {
  border: 0;
  background: transparent;
  padding: 9px 10px;
  color: #64748b;
  font-weight: 600;
  cursor: pointer;
}

.api-detail-request-tabs button.active {
  color: #2563eb;
  box-shadow: inset 0 -2px 0 #2563eb;
}

.api-detail-tab-panel {
  min-height: 120px;
  padding-top: 12px;
}

.api-detail-tab-panel pre {
  max-height: 360px;
  overflow: auto;
}
```

- [ ] **Step 6: Run focused frontend tests**

Run: `cd frontend; npm test -- --run src/pages/ApiAssetsPage.test.jsx`

Expected: PASS.

- [ ] **Step 7: Commit task 2**

```bash
git add frontend/src/pages/ApiAssetsPage.jsx frontend/src/pages/ApiAssetsPage.test.jsx frontend/src/index.css
git commit -m "feat: compact api asset details"
```

### Task 3: Scenario Detail Progressive Loading

**Files:**
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Consumes: `automationApi.api.getScenario`, `listInterfaces`, `listScenarioRuns`, and `listEnvironments`.
- Produces: `ApiScenarioDetailPage` renders scenario metadata as soon as `getScenario` resolves and independently fills interfaces, runs, and environments.

- [ ] **Step 1: Add failing test for progressive scenario loading**

Add this test under the existing `ApiScenarioDetailPage` describe block in `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`:

```javascript
it("renders scenario metadata before interfaces and runs finish loading", async () => {
  let resolveInterfaces;
  let resolveRuns;
  automationApi.api.getScenario.mockResolvedValueOnce({
    id: 3,
    name: "checkout flow",
    module: "pay",
    status: "pending_debug",
    interface_count: 2,
    latest_run_summary: null,
  });
  automationApi.api.listInterfaces.mockReturnValueOnce(new Promise((resolve) => { resolveInterfaces = resolve; }));
  automationApi.api.listScenarioRuns.mockReturnValueOnce(new Promise((resolve) => { resolveRuns = resolve; }));
  automationApi.api.listEnvironments.mockResolvedValueOnce([]);

  render(
    <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
      <Routes>
        <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
      </Routes>
    </MemoryRouter>
  );

  expect(await screen.findByText("checkout flow")).toBeInTheDocument();
  expect(screen.getByText("接口列表加载中...")).toBeInTheDocument();

  resolveInterfaces([]);
  resolveRuns([]);
  await waitFor(() => expect(screen.queryByText("接口列表加载中...")).not.toBeInTheDocument());
});
```

- [ ] **Step 2: Run the frontend test to verify it fails**

Run: `cd frontend; npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "renders scenario metadata before interfaces"`

Expected: FAIL because current `refresh()` waits for `getScenario`, `listInterfaces`, and `listEnvironments` together before rendering the page.

- [ ] **Step 3: Split loading state in `ApiScenarioDetailPage`**

Replace the single `loading` flow with separate states:

```javascript
const [scenarioLoading, setScenarioLoading] = useState(false);
const [interfacesLoading, setInterfacesLoading] = useState(false);
const [environmentsLoading, setEnvironmentsLoading] = useState(false);
const [runsLoading, setRunsLoading] = useState(false);
```

Update `refresh` to ignore stale responses:

```javascript
const refresh = useCallback(() => {
  if (!projectId || !scenarioId) return;
  let cancelled = false;
  setScenario(null);
  setInterfaces([]);
  setRuns([]);
  setEnvironments([]);
  setScenarioLoading(true);
  setInterfacesLoading(true);
  setEnvironmentsLoading(true);
  setRunsLoading(true);

  automationApi.api.getScenario(projectId, scenarioId)
    .then((detail) => { if (!cancelled) setScenario(detail); })
    .catch((error) => { if (!cancelled) toast.show(error instanceof ApiError ? error.message : "加载失败"); })
    .finally(() => { if (!cancelled) setScenarioLoading(false); });

  automationApi.api.listInterfaces(projectId, scenarioId)
    .then((rows) => { if (!cancelled) setInterfaces(rows); })
    .catch((error) => { if (!cancelled) toast.show(error instanceof ApiError ? error.message : "加载失败"); })
    .finally(() => { if (!cancelled) setInterfacesLoading(false); });

  automationApi.api.listEnvironments(projectId)
    .then((rows) => { if (!cancelled) setEnvironments(rows); })
    .catch((error) => { if (!cancelled) toast.show(error instanceof ApiError ? error.message : "加载失败"); })
    .finally(() => { if (!cancelled) setEnvironmentsLoading(false); });

  automationApi.api.listScenarioRuns(projectId, scenarioId)
    .then((runRows) => { if (!cancelled) setRuns(runRows); })
    .catch((error) => { if (!cancelled) toast.show(error instanceof ApiError ? error.message : "加载失败"); })
    .finally(() => { if (!cancelled) setRunsLoading(false); });

  return () => { cancelled = true; };
}, [projectId, scenarioId, toast]);
```

Use the returned cleanup from the effect:

```javascript
useEffect(() => refresh(), [refresh]);
```

- [ ] **Step 4: Render placeholders for slow sections**

Change the empty state guards:

```jsx
if (scenarioLoading && !scenario) return <div className="page automation-page">加载中...</div>;
if (!scenario) return <div className="page automation-page">场景不存在</div>;
```

Pass `interfacesLoading` to the interface table and set its empty/loading copy:

```jsx
<DataTable
  loading={interfacesLoading}
  empty="暂无接口"
  rows={interfaces}
  columns={[
    { key: "name", title: "接口名称", width: "160px", ellipsis: true, tooltip: (row) => row.name || "", render: (row) => <button className="automation-link" type="button" onClick={() => setAssignInterface(row)}>{row.name}</button> },
    { key: "method", title: "方法", width: "78px", render: (row) => <span className={`method ${String(row.method || "").toLowerCase()}`}>{row.method}</span> },
    { key: "path", title: "路径", width: "260px", ellipsis: true, tooltip: (row) => row.path || row.path_with_query || row.url || "", render: (row) => <code className="mono">{row.path || row.path_with_query || row.url || "-"}</code> },
    { key: "body", title: "Body", width: "220px", ellipsis: true, tooltip: (row) => reportPreview(row.body || row.request_body || "", 1200), render: (row) => reportPreview(row.body || row.request_body || "", 80) || "-" },
    { key: "assertions", title: "断言", width: "220px", ellipsis: true, tooltip: (row) => reportAssertionSummary(row.assertions), render: (row) => reportAssertionSummary(row.assertions) },
    { key: "actions", title: "操作", width: "300px", className: "automation-actions-cell automation-sticky-actions-cell", render: (row) => (
      <div className="automation-row-actions">
        <button className="automation-action primary" type="button" onClick={() => setAssignInterface(row)}>编辑</button>
        <button className="automation-action" type="button" onClick={() => previewVariableization(row)}>变量化</button>
        <button className="automation-action danger" type="button" onClick={() => deleteInterface(row)}>删除</button>
      </div>
    ) },
  ]}
/>
```

Ensure the loading row text in `DataTable` is exactly `加载中...` or make the test assert the existing encoded copy after fixing encoding in the touched component.

- [ ] **Step 5: Run focused frontend tests**

Run: `cd frontend; npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "ApiScenarioDetailPage"`

Expected: PASS.

- [ ] **Step 6: Commit task 3**

```bash
git add frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx
git commit -m "perf: load api scenario details progressively"
```

### Task 4: API Report Diagnostic Tabs

**Files:**
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes: `ApiReportDetail({ report })`, `reportScenarios(report)`, `reportInterfaceRows(scenario)`, `reportAssertionSummary(assertions)`, `reportPreview(value, limit)`, and `MarkdownReport`.
- Produces: `ApiReportDetail` tabs `summary`, `failures`, `steps`, and `raw`, with failed interface rows listed first in the failure analysis tab.

- [ ] **Step 1: Add failing report tab test**

Add this test near the API report tests in `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`:

```javascript
it("shows API report summary, failure analysis, step details, and raw data tabs", async () => {
  automationApi.api.listReports.mockResolvedValueOnce([
    {
      id: 91,
      title: "Smoke Report",
      created_at: "2026-07-31T09:00:00Z",
      summary: { scenario_total: 1, scenario_passed: 0, interface_total: 2, interface_passed: 1, interface_failed: 1 },
      logs: [{
        scenario_id: 7,
        scenario_name: "checkout",
        status: "FAILED",
        interfaces: [
          { interface_id: 1, name: "create order", method: "POST", path: "/orders", passed: false, error: "status code expected 200 got 500", assertions: [{ passed: false, message: "expected 200" }] },
          { interface_id: 2, name: "query order", method: "GET", path: "/orders/1", passed: true, assertions: [{ passed: true, message: "ok" }] },
        ],
      }],
      content: "# raw markdown",
    },
  ]);

  render(<ApiReportPage />);

  fireEvent.click(await screen.findByRole("button", { name: "Smoke Report" }));
  expect(screen.getByRole("tab", { name: "摘要" })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tab", { name: "失败分析" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("tab", { name: "失败分析" }));
  expect(screen.getByText("create order")).toBeInTheDocument();
  expect(screen.getByText(/expected 200 got 500/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("tab", { name: "原始数据" }));
  expect(screen.getByText(/raw markdown/)).toBeInTheDocument();
});
```

- [ ] **Step 2: Run the frontend test to verify it fails**

Run: `cd frontend; npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "shows API report summary"`

Expected: FAIL because the current tabs are scenario results, interface logs, and Markdown report.

- [ ] **Step 3: Add failure row helper**

Add this helper above `ApiReportDetail`:

```javascript
function apiReportFailureRows(scenarios) {
  return scenarios.flatMap((scenario) =>
    reportInterfaceRows(scenario)
      .filter((item) => !item.passed || item.error || String(item.status || "").toUpperCase() === "FAILED")
      .map((item) => ({
        key: `${scenario.scenario_id || scenario.scenario_name}-${item.interface_id || item.name}`,
        scenario,
        item,
        reason: item.error || reportAssertionSummary(item.assertions) || "执行失败",
      }))
  );
}
```

- [ ] **Step 4: Rebuild `ApiReportDetail` tab layout**

Change the default tab:

```javascript
const [activeTab, setActiveTab] = useState("summary");
const failureRows = apiReportFailureRows(scenarios);
```

Replace the current report tabs with:

```jsx
<div className="automation-report-tabs" role="tablist" aria-label="报告详情菜单">
  <button role="tab" aria-selected={activeTab === "summary"} className={activeTab === "summary" ? "active" : ""} type="button" onClick={() => setActiveTab("summary")}>摘要</button>
  {failureRows.length > 0 && <button role="tab" aria-selected={activeTab === "failures"} className={activeTab === "failures" ? "active" : ""} type="button" onClick={() => setActiveTab("failures")}>失败分析</button>}
  <button role="tab" aria-selected={activeTab === "steps"} className={activeTab === "steps" ? "active" : ""} type="button" onClick={() => setActiveTab("steps")}>步骤明细</button>
  <button role="tab" aria-selected={activeTab === "raw"} className={activeTab === "raw" ? "active" : ""} type="button" onClick={() => setActiveTab("raw")}>原始数据</button>
</div>
```

Render the four panels:

```jsx
{activeTab === "summary" && (
  <section className="automation-report-summary-panel">
    <div className="automation-report-stat-grid">
      <div><span>场景</span><strong>{scenarioPassed}/{scenarioTotal}</strong></div>
      <div><span>接口</span><strong>{interfacePassed}/{interfaceTotal}</strong></div>
      <div><span>失败</span><strong>{interfaceFailed}</strong></div>
      <div><span>状态</span><strong>{apiReportStatusText(summary)}</strong></div>
    </div>
  </section>
)}

{activeTab === "failures" && (
  <section className="automation-report-failure-list">
    {failureRows.map(({ key, scenario, item, reason }) => (
      <article key={key} className="automation-report-failure-card">
        <strong>{item.name || item.interface_name || "-"}</strong>
        <span>{scenario.scenario_name || "-"} · {item.method || "-"} {item.path || "-"}</span>
        <p title={reason}>{reason}</p>
      </article>
    ))}
  </section>
)}

{activeTab === "steps" && (
  <section className="automation-report-log-list">
    {scenarios.map((scenario) => {
      const rows = reportInterfaceRows(scenario);
      return (
        <div key={scenario.scenario_id || scenario.scenario_name} className="automation-report-log-group">
          <div className="automation-report-log-title">{scenario.scenario_name || "-"}</div>
          {rows.map((item, index) => {
            const assertionRows = Array.isArray(item.assertions) ? item.assertions : [];
            const extractedVariables = reportVariableEntries(item.extracted_variables);
            const responsePreview = reportPreview(item.response_body || item.error);
            return (
              <div key={item.interface_id || `${scenario.scenario_id}-${index}`} className={`automation-log-item ${item.passed ? "pass" : "fail"}`}>
                <div className="automation-report-log-head">
                  <strong>{item.name || "-"}</strong>
                  <span className={`automation-report-result ${item.passed ? "passed" : "failed"}`}>{item.passed ? "通过" : "失败"}</span>
                </div>
                <div className="automation-report-request-line">
                  <span>{item.method || "-"}</span>
                  <span title={item.path || item.url || "-"}>{item.path || item.url || "-"}</span>
                </div>
                <div className="automation-report-log-meta">
                  <span>断言：{reportAssertionSummary(assertionRows)}</span>
                  <span>响应：{responsePreview || "-"}</span>
                </div>
                {extractedVariables.length > 0 && (
                  <div className="automation-report-variable-line">
                    <em>提取变量</em>
                    {extractedVariables.map(([key, value]) => (
                      <code key={key} title={`${key}: ${reportPreview(value, 120)}`}>{key}={reportPreview(value, 36)}</code>
                    ))}
                  </div>
                )}
                {item.response_body && (
                  <details className="automation-report-snippet">
                    <summary>响应体</summary>
                    <pre>{reportPreview(item.response_body, 2000)}</pre>
                  </details>
                )}
                {item.error && (
                  <details className="automation-report-snippet danger">
                    <summary>错误信息</summary>
                    <pre>{item.error}</pre>
                  </details>
                )}
                {item.ai_error_analysis && (
                  <details className="automation-report-snippet danger">
                    <summary>AI 失败分析</summary>
                    <MarkdownReport content={item.ai_error_analysis} />
                  </details>
                )}
              </div>
            );
          })}
        </div>
      );
    })}
  </section>
)}

{activeTab === "raw" && (
  <section className="automation-report-markdown">
    {report.content ? <MarkdownReport content={report.content} /> : <pre>{JSON.stringify(report, null, 2)}</pre>}
  </section>
)}
```

- [ ] **Step 5: Add compact failure CSS**

Add to `frontend/src/index.css` near report styles:

```css
.automation-report-summary-panel,
.automation-report-failure-list {
  display: grid;
  gap: 10px;
}

.automation-report-failure-card {
  display: grid;
  gap: 5px;
  padding: 12px;
  border: 1px solid #fecaca;
  border-radius: 8px;
  background: #fff7f7;
}

.automation-report-failure-card strong,
.automation-report-failure-card span,
.automation-report-failure-card p {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.automation-report-failure-card p {
  margin: 0;
  color: #991b1b;
}
```

- [ ] **Step 6: Run focused report tests**

Run: `cd frontend; npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "API report"`

Expected: PASS.

- [ ] **Step 7: Commit task 4**

```bash
git add frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx frontend/src/index.css
git commit -m "feat: emphasize api report failures"
```

### Task 5: Batch Toolbars for Scenarios and Test Plans

**Files:**
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes: `automationApi.api.batchScenarios(pid, data)`, `automationApi.api.batchTestPlans(pid, data)`, `automationApi.api.variableizeScenario(pid, scenarioId, data)`, and `automationApi.api.updateTestPlan(pid, planId, data)`.
- Produces: checkbox toolbar behavior in `ApiScenarioPage` and `ApiTestingPage`, with aggregate toast text and partial failure details.

- [ ] **Step 1: Add failing scenario batch toolbar test**

Add to `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx` near scenario page tests:

```javascript
it("batch disables selected API scenarios", async () => {
  automationApi.api.listScenarios.mockResolvedValueOnce([
    { id: 3, name: "checkout", module: "pay", status: "pending_debug", interface_count: 2 },
  ]);
  automationApi.api.batchScenarios.mockResolvedValueOnce({ succeeded_ids: [3], failed: [] });

  render(<ApiScenarioPage />);

  fireEvent.click(await screen.findByLabelText("选择 checkout"));
  fireEvent.click(screen.getByRole("button", { name: "批量禁用" }));

  await waitFor(() => expect(automationApi.api.batchScenarios).toHaveBeenCalledWith(1, { ids: [3], action: "disable" }));
});
```

- [ ] **Step 2: Add failing test-plan batch toolbar test**

Add near `ApiTestingPage test plans`:

```javascript
it("batch deletes selected API test plans", async () => {
  automationApi.api.listTestPlans.mockResolvedValueOnce([
    { id: 8, name: "smoke", status: "pending", scenario_ids: [], scenarios: [] },
  ]);
  automationApi.api.listScenarios.mockResolvedValueOnce([]);
  automationApi.api.batchTestPlans.mockResolvedValueOnce({ succeeded_ids: [8], failed: [] });
  vi.spyOn(window, "confirm").mockReturnValueOnce(true);

  render(<ApiTestingPage />);

  fireEvent.click(await screen.findByLabelText("选择 smoke"));
  fireEvent.click(screen.getByRole("button", { name: "批量删除" }));

  await waitFor(() => expect(automationApi.api.batchTestPlans).toHaveBeenCalledWith(1, { ids: [8], action: "delete" }));
});
```

- [ ] **Step 3: Run the frontend tests to verify they fail**

Run: `cd frontend; npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "batch"`

Expected: FAIL because API scenario and API test-plan tables do not expose batch action toolbars yet.

- [ ] **Step 4: Add shared batch result toast helper**

Add above `ApiScenarioPage`:

```javascript
function batchResultMessage(result, noun) {
  const succeeded = result?.succeeded_ids?.length || 0;
  const failed = result?.failed?.length || 0;
  return failed > 0
    ? `已处理 ${succeeded} 个${noun}，${failed} 个失败`
    : `已处理 ${succeeded} 个${noun}`;
}
```

- [ ] **Step 5: Add scenario selection and toolbar**

Inside `ApiScenarioPage`, add:

```javascript
const [selectedScenarioIds, setSelectedScenarioIds] = useState([]);

async function batchScenarioAction(action) {
  if (!selectedScenarioIds.length) return toast.show("请先选择场景");
  if (action === "delete" && !window.confirm(`确认删除 ${selectedScenarioIds.length} 个场景？`)) return;
  try {
    const result = await automationApi.api.batchScenarios(projectId, { ids: selectedScenarioIds, action });
    toast.show(batchResultMessage(result, "场景"), { type: result.failed?.length ? "warning" : "success" });
    setSelectedScenarioIds([]);
    await scenarios.refresh({ keepCurrent: true });
  } catch (error) {
    toast.show(error instanceof ApiError ? error.message : "批量操作失败");
  }
}
```

Add a toolbar above the scenario table:

```jsx
{selectedScenarioIds.length > 0 && (
  <div className="automation-batch-toolbar">
    <span>已选择 {selectedScenarioIds.length} 个场景</span>
    <button className="btn btn-sm" type="button" onClick={() => batchScenarioAction("enable")}>批量启用</button>
    <button className="btn btn-sm" type="button" onClick={() => batchScenarioAction("disable")}>批量禁用</button>
    <button className="btn btn-sm btn-danger" type="button" onClick={() => batchScenarioAction("delete")}>批量删除</button>
  </div>
)}
```

Add the selection column:

```jsx
{
  key: "selected",
  title: "选择",
  width: 70,
  render: (row) => (
    <input
      type="checkbox"
      aria-label={`选择 ${row.name}`}
      checked={selectedScenarioIds.includes(row.id)}
      onChange={(event) => setSelectedScenarioIds((current) =>
        event.target.checked ? [...new Set([...current, row.id])] : current.filter((id) => id !== row.id)
      )}
    />
  ),
}
```

- [ ] **Step 6: Add test-plan selection and toolbar**

Inside `ApiTestingPage`, add:

```javascript
const [selectedPlanIds, setSelectedPlanIds] = useState([]);

async function batchPlanAction(action) {
  if (!selectedPlanIds.length) return toast.show("请先选择测试计划");
  if (action === "delete" && !window.confirm(`确认删除 ${selectedPlanIds.length} 个测试计划？`)) return;
  try {
    const result = await automationApi.api.batchTestPlans(projectId, { ids: selectedPlanIds, action });
    toast.show(batchResultMessage(result, "测试计划"), { type: result.failed?.length ? "warning" : "success" });
    setSelectedPlanIds([]);
    await plans.refresh({ keepCurrent: true });
  } catch (error) {
    toast.show(error instanceof ApiError ? error.message : "批量操作失败");
  }
}
```

Add toolbar buttons for enable, disable, and delete, then add a checkbox selection column with `checked={selectedPlanIds.includes(row.id)}` and the same `onChange` toggle pattern used for scenarios, but backed by `selectedPlanIds`.

- [ ] **Step 7: Add shared toolbar CSS**

Add to `frontend/src/index.css` near automation table styles:

```css
.automation-batch-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 42px;
  padding: 8px 12px;
  border: 1px solid #e2e8f0;
  border-bottom: 0;
  background: #f8fafc;
}

.automation-batch-toolbar span {
  margin-right: auto;
  color: #475569;
  font-size: 13px;
}
```

- [ ] **Step 8: Run focused batch frontend tests**

Run: `cd frontend; npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "batch"`

Expected: PASS.

- [ ] **Step 9: Commit task 5**

```bash
git add frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx frontend/src/index.css
git commit -m "feat: add api automation batch toolbars"
```

### Task 6: Final Verification

**Files:**
- Verify: `backend/tests/test_api_assets.py`
- Verify: `backend/tests/test_automation_api.py`
- Verify: `frontend/src/pages/ApiAssetsPage.test.jsx`
- Verify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Consumes: all previous task outputs.
- Produces: final confidence that API asset maintenance, API automation workspace, and report details still work.

- [ ] **Step 1: Run backend API tests**

Run: `cd backend; .\venv\Scripts\python.exe -m pytest tests\test_api_assets.py tests\test_automation_api.py -q`

Expected: PASS.

- [ ] **Step 2: Run frontend focused tests**

Run: `cd frontend; npm test -- --run src/pages/ApiAssetsPage.test.jsx src/pages/workspace/AutomationWorkbenchPages.test.jsx`

Expected: PASS.

- [ ] **Step 3: Run frontend production build**

Run: `cd frontend; npm run build`

Expected: PASS and Vite emits the production bundle.

- [ ] **Step 4: Inspect git diff**

Run: `git status --short`

Expected: only the files touched by these tasks, plus pre-existing unrelated worktree changes if they were present before execution.

- [ ] **Step 5: Commit final verification if needed**

If verification caused only intentional test snapshot or formatting changes:

```bash
git add frontend/src/pages/ApiAssetsPage.jsx frontend/src/pages/ApiAssetsPage.test.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx frontend/src/index.css frontend/src/api.js backend/app/modules/automation/api_router.py backend/tests/test_automation_api.py
git commit -m "test: verify api automation experience"
```
