# API Test Plan Report Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign the interface test-plan report detail view so it surfaces summary metrics, scenario outcomes, interface logs, AI failure analysis, and Markdown output in a way that matches the actual report payload.

**Architecture:** Keep the current report list page and detail drawer, but replace the detail rendering with a report-specific layout driven by `report.summary`, `report.logs`, and `report.content`. Reuse `MarkdownReport` for the formal Markdown tab, and keep AI analysis collapsible so failures stay readable without overwhelming the page.

**Tech Stack:** React, existing `MarkdownReport`, existing `Drawer`, existing report API payloads, CSS in `frontend/src/index.css`.

## Global Constraints

- Preserve the existing API contract and report payload structure.
- Keep the current project visual style; do not introduce a separate design system.
- Existing historical reports must still render, even when only `content` exists.
- Structured data should take priority over Markdown for navigation and debugging.

---

### Task 1: Confirm report data shape

**Files:**
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx:1660-1808`
- Modify: `backend/app/modules/automation/api_router.py:794-860, 1243-1260`
- Modify: `backend/app/modules/automation/services/api_reports.py:1-140`

**Interfaces:**
- Consumes: `report.summary`, `report.logs`, `report.content`, `scenario_report_payload(...)`
- Produces: UI state and helpers that interpret scenario rows and interface rows consistently

- [ ] **Step 1: Add/keep report parsing helpers**

```jsx
function reportScenarios(report) {
  return Array.isArray(report?.logs) ? report.logs : [];
}

function reportInterfaceRows(scenario) {
  return Array.isArray(scenario?.interfaces) ? scenario.interfaces : [];
}
```

- [ ] **Step 2: Verify the report payload already includes scenario totals, interface rows, and AI failure analysis**

Run: `rg -n "scenario_report_payload|ai_error_analysis|logs" backend/app/modules/automation/api_router.py backend/app/modules/automation/services/api_reports.py`
Expected: Report payload exposes scenario rows, interface rows, and Markdown content.

- [ ] **Step 3: Keep backward compatibility for legacy reports**

```python
# no schema change required
```

- [ ] **Step 4: Verify report list and detail still load old records**

Run: `pytest backend/tests/test_*.py -q`
Expected: Existing report tests continue to pass.

### Task 2: Rebuild report detail layout

**Files:**
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx:1660-1808`
- Modify: `frontend/src/index.css:5205-5483`

**Interfaces:**
- Consumes: `report`, `MarkdownReport`, existing tab state
- Produces: a report detail view with header, stats, AI analysis, and tabs

- [ ] **Step 1: Render a header and summary strip**

```jsx
<section className="automation-report-hero">
  <div>
    <h2>{report.title}</h2>
    <p>测试计划 · {formatTime(report.created_at)}</p>
  </div>
  <span className={`automation-report-status ${statusClass}`}>{apiReportStatusText(summary)}</span>
</section>
```

- [ ] **Step 2: Add a collapsible AI failure analysis block**

```jsx
{aiAnalyses.length > 0 && (
  <section className="automation-report-ai">
    <button type="button" onClick={() => setAiOpen(!aiOpen)}>
      <span>AI错误分析汇总</span>
      <b>{aiAnalyses.length}条</b>
      <span>{aiOpen ? "⌃" : "⌄"}</span>
    </button>
    {aiOpen && <div className="automation-report-ai-body">...</div>}
  </section>
)}
```

- [ ] **Step 3: Switch report body to tabs**

```jsx
<div className="automation-report-tabs" role="tablist" aria-label="报告详情菜单">
  <button className={activeTab === "scenarios" ? "active" : ""}>场景结果</button>
  <button className={activeTab === "logs" ? "active" : ""}>完整日志</button>
  {hasMarkdownReport && <button className={activeTab === "markdown" ? "active" : ""}>Markdown报告</button>}
</div>
```

- [ ] **Step 4: Keep legacy Markdown-only reports readable**

```jsx
{scenarios.length === 0 ? (
  <div className="automation-report-fallback">
    {report.content ? <MarkdownReport content={report.content} /> : <div className="automation-empty-row">暂无报告内容</div>}
  </div>
) : (...tabs...)}
```

- [ ] **Step 5: Style rows for compact debugging**

```css
.automation-report-scene-row,
.automation-report-log-group,
.automation-report-log-head,
.automation-report-request-line {
  display: flex;
  gap: 12px;
}
```

- [ ] **Step 6: Run UI build smoke test**

Run: `npm run build`
Expected: Vite build succeeds.

### Task 3: Verify report data against real output

**Files:**
- Test: `backend/tests/test_api_assets.py` (existing report tests if needed)
- Test: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Consumes: generated reports with scenarios, interface rows, and Markdown content
- Produces: confidence that the drawer renders passing, failing, and Markdown-only reports

- [ ] **Step 1: Add a UI test for mixed scenario results**

```jsx
expect(screen.getByRole("tab", { name: "场景结果" })).toBeInTheDocument();
expect(screen.getByRole("tab", { name: "完整日志" })).toBeInTheDocument();
```

- [ ] **Step 2: Add a UI test for AI analysis visibility**

```jsx
expect(screen.getByText("AI错误分析汇总")).toBeInTheDocument();
```

- [ ] **Step 3: Re-run the targeted tests**

Run: `npm test -- --run frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`
Expected: report detail assertions pass.

---
