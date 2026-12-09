# Test Report Progressive Loading Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (- [ ]) syntax for tracking.

**Goal:** Make API and intelligent UI report lists render from lightweight database summaries, then load and cache complete report details only after the user selects a report.

**Architecture:** Keep the existing report list routes but change them to projected summary queries. Add one project-scoped detail route for each report type. The shared React report list opens immediately from a summary row, fetches the full detail on demand, caches successful results by report ID, and ignores stale responses when the user switches reports.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, Pytest, React 18, React Router, Vitest, Testing Library.

## Global Constraints

- Optimize both API test reports and intelligent UI test reports.
- Do not change report generation, storage formats, historical report data, or media file endpoints.
- Do not add database tables or migrations.
- List routes must not read Markdown content, run logs, or UI artifact JSON files.
- Detail access must be filtered by both report ID and current project ID.
- Preserve existing report detail layout, tabs, media rendering, AI analysis, and delete behavior.
- Use TDD for every behavior change and preserve unrelated worktree changes.

---

## File Structure

- Modify backend/app/modules/automation/api_router.py: API report summary projection and full detail endpoint.
- Modify backend/tests/test_automation_api.py: API list/detail/security regression tests.
- Modify backend/app/modules/automation/ui_router.py: UI report summary projection and full detail endpoint.
- Modify backend/tests/test_automation_ui.py: UI list/detail/artifact-loading/security regression tests.
- Modify frontend/src/api.js: API and UI getReport client methods.
- Modify frontend/src/pages/workspace/AutomationWorkbenchPages.jsx: report-page detail loaders and shared lazy-loading cache.
- Modify frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx: list-first, loading, cache, race, retry, and delete regressions.

### Task 1: API Report Lightweight List and Detail Endpoint

**Files:**
- Modify: backend/app/modules/automation/api_router.py
- Test: backend/tests/test_automation_api.py

**Interfaces:**
- Produces: _api_report_summary_statement(project_id: int) -> Select
- Produces: _api_report_summary_row_out(row: Mapping) -> dict
- Produces: GET /api/projects/{pid}/automation/api/reports/{report_id}
- Preserves: report_out(report, run) -> complete API report dict

- [ ] **Step 1: Write failing list projection and response tests**

Add tests that create an API report with large content and run logs, call GET /automation/api/reports, and assert the row contains id, project_id, run_id, scenario_id, plan_id, title, summary, created_at but omits content and logs. Compile _api_report_summary_statement and assert its SQL does not contain automation_api_reports.content or automation_api_runs.logs.

- [ ] **Step 2: Run the tests and verify RED**

Run:

~~~powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_api.py -k "report_summary or lightweight_report_list" -q --basetemp temp\pytest-api-report-list-red -p no:cacheprovider
~~~

Expected: FAIL because the list still returns content/logs and the projection helper does not exist.

- [ ] **Step 3: Implement the projected API report list**

In api_router.py, select only AutomationApiReport.id, project_id, run_id, scenario_id, plan_id, title, summary, and created_at. Serialize mappings with _api_report_summary_row_out. Do not join AutomationApiRun in the list route.

- [ ] **Step 4: Run the focused list tests and verify GREEN**

Run the Step 2 command. Expected: PASS.

- [ ] **Step 5: Write failing API report detail and project-isolation tests**

Add a test that calls GET /automation/api/reports/{report_id}, asserts content and logs equal the stored values, then authenticates against another project and asserts 404.

- [ ] **Step 6: Run the detail tests and verify RED**

Run:

~~~powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_api.py -k "report_detail" -q --basetemp temp\pytest-api-report-detail-red -p no:cacheprovider
~~~

Expected: FAIL with 405 or 404 because the detail route does not exist.

- [ ] **Step 7: Implement the API report detail endpoint**

Query AutomationApiReport with both report_id and project.id. Return 404 when absent. Load AutomationApiRun by report.run_id and return report_out(report, run).

- [ ] **Step 8: Run API report tests and verify GREEN**

Run the Step 6 command, then:

~~~powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_api.py -q --basetemp temp\pytest-api-report-green -p no:cacheprovider
~~~

Expected: all test_automation_api.py tests pass.

- [ ] **Step 9: Commit the API backend unit**

~~~powershell
git add backend/app/modules/automation/api_router.py backend/tests/test_automation_api.py
git commit -m "perf(api-reports): split report list and detail loading"
~~~

### Task 2: UI Report Lightweight List and Detail Endpoint

**Files:**
- Modify: backend/app/modules/automation/ui_router.py
- Test: backend/tests/test_automation_ui.py

**Interfaces:**
- Produces: _ui_report_summary_statement(project_id: int) -> Select
- Produces: _ui_report_summary_row_out(row: Mapping) -> dict
- Produces: GET /api/projects/{pid}/automation/ui/reports/{report_id}
- Preserves: report_out(report) -> complete UI report dict loaded from the artifact JSON

- [ ] **Step 1: Write failing UI list tests**

Create a UI report with artifact_json_path. Monkeypatch _load_report_artifact to raise AssertionError if called. Call GET /automation/ui/reports and assert the list succeeds with summary fields only and omits content, test_plan, report, selected_case_ids, cases, logs, artifacts, and ai_analysis.

- [ ] **Step 2: Run the tests and verify RED**

Run:

~~~powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_ui.py -k "lightweight_report_list" -q --basetemp temp\pytest-ui-report-list-red -p no:cacheprovider
~~~

Expected: FAIL because list_reports calls report_out and therefore _load_report_artifact.

- [ ] **Step 3: Implement the projected UI report list**

Select only AutomationUiReport.id, project_id, run_id, plan_id, title, summary, and created_at. Return mappings through _ui_report_summary_row_out. The route must never call report_out or _load_report_artifact.

- [ ] **Step 4: Run the focused UI list test and verify GREEN**

Run the Step 2 command. Expected: PASS.

- [ ] **Step 5: Write failing UI report detail and isolation tests**

Write an artifact JSON containing cases, logs, artifacts, and ai_analysis. Call GET /automation/ui/reports/{report_id} and assert the complete structure is returned. Verify a different project receives 404.

- [ ] **Step 6: Run the detail tests and verify RED**

Run:

~~~powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_ui.py -k "report_detail" -q --basetemp temp\pytest-ui-report-detail-red -p no:cacheprovider
~~~

Expected: FAIL because the detail route does not exist.

- [ ] **Step 7: Implement the UI report detail endpoint**

Query AutomationUiReport with report_id and project.id, return 404 when absent, then return report_out(report). Keep artifact resolution and data shaping in the existing serializer.

- [ ] **Step 8: Run UI report tests and verify GREEN**

Run the Step 6 command, then:

~~~powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_ui.py -q --basetemp temp\pytest-ui-report-green -p no:cacheprovider
~~~

Expected: all test_automation_ui.py tests pass.

- [ ] **Step 9: Commit the UI backend unit**

~~~powershell
git add backend/app/modules/automation/ui_router.py backend/tests/test_automation_ui.py
git commit -m "perf(ui-reports): load report artifacts on demand"
~~~

### Task 3: Shared Frontend On-Demand Detail Loading

**Files:**
- Modify: frontend/src/api.js
- Modify: frontend/src/pages/workspace/AutomationWorkbenchPages.jsx
- Test: frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx

**Interfaces:**
- Consumes: GET API and UI report detail routes from Tasks 1 and 2
- Produces: automationApi.api.getReport(pid, reportId)
- Produces: automationApi.ui.getReport(pid, reportId)
- Produces: ReportListPage prop loadDetail(reportId) -> Promise<CompleteReport>

- [ ] **Step 1: Extend the frontend API mocks and write failing list-first tests**

Add getReport mocks for API and UI. Return summary-only rows from listReports. Render ApiReportPage and UiReportPage and assert titles appear while getReport has not been called and no detail drawer is open.

- [ ] **Step 2: Write failing immediate-drawer and detail-render tests**

Make getReport return a deferred promise. Click a report and assert the drawer opens immediately with “正在加载报告详情...”. Resolve the promise with the existing complete report fixture and assert the current ApiReportDetail or UiReportDetail content appears.

- [ ] **Step 3: Run focused tests and verify RED**

Run:

~~~powershell
Set-Location frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "report list loads before detail|loads report detail on demand"
~~~

Expected: FAIL because list rows are currently used as complete details and getReport does not exist.

- [ ] **Step 4: Add getReport API client methods**

In frontend/src/api.js add GET calls for /automation/api/reports/{reportId} and /automation/ui/reports/{reportId}.

- [ ] **Step 5: Implement ReportListPage lazy loading**

Pass loadDetail from ApiReportPage and UiReportPage. In ReportListPage keep selected summary, detailCache, detailLoadingId, detailError, and requestRef. openReport(row) must open immediately, use cached detail when present, otherwise await loadDetail(row.id), cache every successful response, and only update visible loading/error state when its request token is current.

- [ ] **Step 6: Render loading and error states without stale content**

While the selected report is loading, render only a compact “正在加载报告详情...” state. On failure, show “报告详情加载失败” with a retry button that calls openReport(selected, { force: true }). Do not render the summary row through ApiReportDetail or UiReportDetail.

- [ ] **Step 7: Run focused tests and verify GREEN**

Run the Step 3 command. Expected: PASS.

- [ ] **Step 8: Write failing cache, race, retry, and delete tests**

Verify: reopening a successfully loaded report calls getReport once; resolving report A after selecting report B never renders A in B’s drawer; a failed detail can be retried; deleting the selected report closes the drawer and reopening another report does not use the deleted cache entry.

- [ ] **Step 9: Run the new tests and verify RED**

Run:

~~~powershell
Set-Location frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "caches report detail|ignores stale report detail|retries report detail|clears deleted report cache"
~~~

Expected: at least one test fails until cache, request-token, retry, and delete cleanup are complete.

- [ ] **Step 10: Complete cache and lifecycle behavior**

Key ReportListPage by report type and project ID from ApiReportPage and UiReportPage so project changes reset selected state and cache. On successful delete, remove row.id from detailCache and clear selected state when it matches.

- [ ] **Step 11: Run all report frontend tests and verify GREEN**

~~~powershell
Set-Location frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
~~~

Expected: all AutomationWorkbenchPages tests pass.

- [ ] **Step 12: Commit the frontend unit**

~~~powershell
git add frontend/src/api.js frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx
git commit -m "perf(reports): load report details on demand"
~~~

### Task 4: Regression, Build, and Performance Verification

**Files:**
- Verify only; modify implementation or tests only if a regression is found.

**Interfaces:**
- Verifies all outputs from Tasks 1 through 3.

- [ ] **Step 1: Run backend report regression suites**

~~~powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests\test_automation_api.py backend\tests\test_automation_ui.py -q --basetemp temp\pytest-report-progressive-final -p no:cacheprovider
~~~

Expected: zero failures.

- [ ] **Step 2: Run frontend report regression suite**

~~~powershell
Set-Location frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
~~~

Expected: zero failures.

- [ ] **Step 3: Build the production frontend**

~~~powershell
Set-Location frontend
npm run build
~~~

Expected: Vite build exits 0.

- [ ] **Step 4: Verify list payload boundaries**

Using backend tests or an authenticated local request, confirm API and UI list rows contain no content, logs, cases, artifacts, or ai_analysis keys. Confirm no detail request occurs before a row is selected.

- [ ] **Step 5: Verify database and disk boundaries**

Compile both summary statements and assert large columns are absent. Monkeypatch UI artifact loading during the list test and confirm the route succeeds, proving list rendering performs no report JSON file reads.

- [ ] **Step 6: Check formatting and worktree scope**

~~~powershell
git diff --check -- backend/app/modules/automation/api_router.py backend/app/modules/automation/ui_router.py backend/tests/test_automation_api.py backend/tests/test_automation_ui.py frontend/src/api.js frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx
git status --short
~~~

Expected: no whitespace errors; unrelated pre-existing changes remain untouched.

- [ ] **Step 7: Commit any verification-only corrections**

Only when Step 1-6 required a correction:

~~~powershell
git add backend/app/modules/automation/api_router.py backend/app/modules/automation/ui_router.py backend/tests/test_automation_api.py backend/tests/test_automation_ui.py frontend/src/api.js frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx
git commit -m "test(reports): cover progressive detail loading"
~~~
