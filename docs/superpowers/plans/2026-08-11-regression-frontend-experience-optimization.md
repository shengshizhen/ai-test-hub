# Regression Frontend Experience Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Begin only after backend compatibility tests pass.

**Goal:** Split regression frontend pages, centralize API and polling behavior, and improve usability without changing routes, menu labels, or primary workflows.

**Architecture:** Characterize current interactions first, extract shared components and hooks, then migrate overview, environment, data, task, report, and operations pages one at a time.

**Tech Stack:** React, React Router, Vitest, Testing Library, existing project CSS.

## Global Constraints

- Preserve current route URLs and menu labels.
- Preserve existing primary actions and Chinese statuses.
- Do not change unrelated global components when a regression-specific wrapper is sufficient.
- Project switching must never display data from the previous project.
- Existing data must not require re-entry.

---

### Task 1: Add Frontend Compatibility Tests

**Files:**
- Create: `frontend/src/pages/workspace/regression/RegressionRoutes.test.jsx`
- Create: `frontend/src/api/regression.test.js`
- Modify: `frontend/src/App.test.jsx` only if route coverage is missing
- Modify: `frontend/src/components/Sidebar.test.jsx` only if menu coverage is missing

- [ ] Test all regression routes under project protection.
- [ ] Test current menu labels and paths.
- [ ] Test representative API URLs, methods, and parameters.
- [ ] Run focused tests and preserve the baseline.

### Task 2: Extract Shared Presentation Components

**Files:**
- Create: `frontend/src/pages/workspace/regression/shared/RegressionStatus.jsx`
- Create: `frontend/src/pages/workspace/regression/shared/RegressionTable.jsx`
- Create: `frontend/src/pages/workspace/regression/shared/RegressionFilters.jsx`
- Create: `frontend/src/pages/workspace/regression/shared/RegressionEmptyState.jsx`
- Create: `frontend/src/pages/workspace/regression/shared/RegressionErrorBoundary.jsx`
- Modify: `frontend/src/pages/workspace/regression/RegressionPages.jsx`

- [ ] Add tests for status display, loading, empty state, fixed operation columns, and truncated text tooltips.
- [ ] Move current helpers without changing observable HTML unnecessarily.
- [ ] Replace `window.confirm()` with the existing project confirmation pattern or a regression wrapper.
- [ ] Run focused page tests.

### Task 3: Normalize the Regression API Client

**Files:**
- Modify: `frontend/src/api/regression.js`
- Test: `frontend/src/api/regression.test.js`

**Interfaces:**
- Preserves: `regressionApi.overview`, `environments`, `data`, `imports`, `tasks`, `reports`, and `operations` callers.

- [ ] Add shared query serialization and error normalization tests.
- [ ] Add upload, download, and AbortSignal tests.
- [ ] Refactor internal helpers while keeping generated URLs unchanged.
- [ ] Run API tests.

### Task 4: Add Shared List and Polling Hooks

**Files:**
- Create: `frontend/src/pages/workspace/regression/hooks/useRegressionList.js`
- Create: `frontend/src/pages/workspace/regression/hooks/useRegressionPolling.js`
- Create: `frontend/src/pages/workspace/regression/hooks/useRegressionMutation.js`
- Create: `frontend/src/pages/workspace/regression/hooks/useRegressionTaskProgress.js`
- Test: matching `*.test.js` files

- [ ] Test cancellation on unmount and project switch.
- [ ] Test that polling requests never overlap.
- [ ] Test active-tab and hidden-tab intervals.
- [ ] Test polling stops when no task is active.
- [ ] Test stale responses cannot replace current-project state.
- [ ] Implement minimal hooks and run tests.

### Task 5: Split the Overview Page

**Files:**
- Create: `frontend/src/pages/workspace/regression/overview/RegressionOverviewPage.jsx`
- Create: `frontend/src/pages/workspace/regression/overview/RegressionTrendPanel.jsx`
- Modify: `frontend/src/pages/workspace/regression/RegressionPages.jsx`
- Test: `frontend/src/pages/workspace/regression/overview/RegressionOverviewPage.test.jsx`

- [ ] Preserve current statistics and quick entries.
- [ ] Add loading, empty, and error states.
- [ ] Keep compatibility exports used by current routes.

### Task 6: Split the Environment Page

**Files:**
- Create: `frontend/src/pages/workspace/regression/environments/RegressionEnvironmentPage.jsx`
- Create: `frontend/src/pages/workspace/regression/environments/EnvironmentModal.jsx`
- Create: `frontend/src/pages/workspace/regression/environments/EnvironmentReferenceDrawer.jsx`
- Test: environment component tests

- [ ] Test create, edit, connection check, references, delete protection, and project switching.
- [ ] Keep credentials masked; empty credentials mean unchanged.
- [ ] Add explicit credential clearing only if supported by the existing API contract.
- [ ] Disable repeated actions while requests are pending.

### Task 7: Split the Regression Data Page

**Files:**
- Create: `frontend/src/pages/workspace/regression/data/RegressionDataPage.jsx`
- Create: `frontend/src/pages/workspace/regression/data/RegressionDataDrawer.jsx`
- Create: `frontend/src/pages/workspace/regression/data/DebugResultDrawer.jsx`
- Create: `frontend/src/pages/workspace/regression/data/ImportDrawer.jsx`
- Create: `frontend/src/pages/workspace/regression/data/ImportHistoryDrawer.jsx`
- Test: data component tests

- [ ] Test Agent and Workflow dynamic fields.
- [ ] Test query and upload dynamic fields.
- [ ] Test question add, remove, and ordering.
- [ ] Test debug locking and reopening the latest result.
- [ ] Test Excel import and import history.
- [ ] Preserve current CRUD, clone, enable, disable, and batch actions.

### Task 8: Refactor Task Pages and Polling

**Files:**
- Create: `frontend/src/pages/workspace/regression/tasks/RegressionTaskPage.jsx`
- Create: `frontend/src/pages/workspace/regression/tasks/RegressionTaskDetailPage.jsx`
- Create: `frontend/src/pages/workspace/regression/tasks/CreateTaskDrawer.jsx`
- Create: `frontend/src/pages/workspace/regression/tasks/TaskItemDrawer.jsx`
- Create: `frontend/src/pages/workspace/regression/tasks/TaskLogsPanel.jsx`
- Modify: `frontend/src/pages/workspace/regression/RegressionTaskPages.jsx`
- Test: task page tests

- [ ] Test execution, cancellation, retry, deletion, progress, and report navigation.
- [ ] Disable execute and retry while running or cancelling.
- [ ] Use the shared polling hooks.
- [ ] Keep logs and AI analysis collapsed by default.
- [ ] Preserve task detail URLs and breadcrumbs.

### Task 9: Refactor Reports and Operations

**Files:**
- Create: `frontend/src/pages/workspace/regression/reports/RegressionReportPage.jsx`
- Create: `frontend/src/pages/workspace/regression/reports/RegressionReportDrawer.jsx`
- Create: `frontend/src/pages/workspace/regression/operations/RegressionOperationsPage.jsx`
- Modify: current report and operations files as compatibility exports
- Test: report and operations page tests

- [ ] Test report filtering, Markdown rendering, download, deletion, and task navigation.
- [ ] Separate summary, item results, failure analysis, logs, and Markdown into tabs.
- [ ] Preserve Worker, schedule, alert, and operations actions.

### Task 10: Visual and Accessibility Consistency

**Files:**
- Modify: `frontend/src/index.css`
- Modify: regression components only
- Test: focused component tests

- [ ] Match existing workbench horizontal spacing and card usage.
- [ ] Keep status text horizontal with minimum widths.
- [ ] Fix operation columns and truncate long fields with full-value hover text.
- [ ] Standardize button text sizes and drawer widths.
- [ ] Add accessible labels for icon actions and asynchronous status updates.

### Task 11: Frontend Verification Gate

- [ ] Run all regression frontend tests.
- [ ] Run existing App, Sidebar, and Automation Workbench tests.
- [ ] Run `npm run build`.
- [ ] Verify all regression routes in the browser.
- [ ] Switch projects during active requests and confirm no stale data appears.
- [ ] Verify environment, data, task, report, schedule, alert, and operations flows.

### Task 12: Full-System Acceptance

- [ ] Run all regression backend tests.
- [ ] Run adjacent automation backend tests.
- [ ] Run the complete frontend test suite and build.
- [ ] Execute a configured Agent query task.
- [ ] Execute a configured Workflow query task.
- [ ] Verify cancellation, service restart recovery, retry history, report generation, and AI fallback.
