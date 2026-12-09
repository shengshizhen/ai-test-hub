# Regression Task Result Drawer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the raw JSON-only regression task item drawer with a readable execution summary, request, response, and raw JSON tabbed view.

**Architecture:** Add a focused shared result-detail component that consumes a task item and reuses `summarizeResultData` for safe display. Keep the task API and persistence unchanged; only the detail presentation and tests change.

**Tech Stack:** React 18, Vitest, Testing Library, existing regression shared components and CSS.

## Global Constraints

- Preserve existing regression execution and persistence behavior.
- Continue displaying masked values exactly as returned by the backend.
- Keep the raw JSON available for troubleshooting.
- Do not add a new UI dependency.

---

### Task 1: Result Detail Component

**Files:**
- Create: `frontend/src/pages/workspace/regression/shared/RegressionItemResultDetail.jsx`
- Modify: `frontend/src/pages/workspace/regression/RegressionTaskPages.jsx`
- Test: `frontend/src/pages/workspace/regression/RegressionTaskPage.test.jsx`

**Interfaces:**
- Consumes: a regression task item with `status`, `api_type_display`, `duration_ms`, `error_message`, and `result_data`.
- Produces: `<RegressionItemResultDetail item={item} />` with four tabs: execution result, request, response, and raw JSON.

- [ ] Write a failing detail-drawer interaction test.
- [ ] Verify the test fails because tabs and summary are absent.
- [ ] Implement normalized question/request/response extraction.
- [ ] Implement summary cards, failure emphasis, tab navigation, collapsible JSON blocks, and copy action.
- [ ] Replace the raw `<pre>` detail renderer in the task page.
- [ ] Run the focused test and confirm it passes.

### Task 2: Result Drawer Styling and Validation

**Files:**
- Modify: `frontend/src/index.css`
- Test: `frontend/src/pages/workspace/regression/RegressionTaskPage.test.jsx`

**Interfaces:**
- Consumes: CSS classes emitted by `RegressionItemResultDetail`.
- Produces: compact summary layout, tab navigation, readable question cards, and scrollable JSON content within the existing compact drawer.

- [ ] Add responsive styles matching the current regression module.
- [ ] Run the regression task page tests.
- [ ] Run the frontend production build.
- [ ] Run `git diff --check` for all touched files.
