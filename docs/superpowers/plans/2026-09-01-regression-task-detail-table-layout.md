# Regression Task Detail Table Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep the regression task-detail "智能体 / 数据" and "对话流" columns equally sized at 100px and prevent the following short fields from wrapping.

**Architecture:** `RegressionTaskDetailPage` owns the execution-item column metadata, while the shared `RegressionTable` applies each column width to the generated header and cells. A page-specific table class scopes `white-space: nowrap` to this table so existing tables retain their current layout. The flexible error-message column continues to use `automation-ellipsis`.

**Tech Stack:** React 18, Vitest, Testing Library, Vite, CSS.

## Global Constraints

- Set both leading name columns to exactly `100px`.
- Preserve error-message truncation and tooltip behavior.
- Scope the no-wrap rule to the regression task-detail table only.
- Do not change API contracts, debug behavior, or the shared `RegressionTable` component.

---

### Task 1: Lock the task-detail table layout

**Files:**
- Modify: `frontend/src/pages/workspace/regression/RegressionTaskPage.test.jsx`
- Modify: `frontend/src/pages/workspace/regression/RegressionTaskPages.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes: `RegressionTaskDetailPage` task-items response and `RegressionTable` column `width` metadata.
- Produces: Inline `100px` widths for `agent` and `workflow_name`, fixed widths for subsequent short fields, and `.regression-task-item-table` scoped no-wrap styling.

- [ ] **Step 1: Write the failing test**

Add a task-detail rendering assertion after the table is available:

```jsx
expect(table.getByRole("columnheader", { name: "智能体 / 数据" })).toHaveStyle({ width: "100px" });
expect(table.getByRole("columnheader", { name: "对话流" })).toHaveStyle({ width: "100px" });
expect(table.getByRole("columnheader", { name: "验证方式" })).toHaveStyle({ width: "104px" });
expect(table.getByRole("columnheader", { name: "调试状态" })).toHaveStyle({ width: "100px" });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- --run src/pages/workspace/regression/RegressionTaskPage.test.jsx`

Expected: FAIL because the current name columns are `120px` and short following columns have no width.

- [ ] **Step 3: Implement the minimal layout change**

Update `itemColumns` in `RegressionTaskPages.jsx` so `agent` and `workflow_name` use `width: "100px"`; assign fixed widths to the interface type, verification method, status, debug status, duration, and actions columns. Pass `tableClassName="regression-task-item-table"` to this detail `DataTable`. Add this CSS rule:

```css
.regression-task-item-table th,
.regression-task-item-table td {
  white-space: nowrap;
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test -- --run src/pages/workspace/regression/RegressionTaskPage.test.jsx`

Expected: PASS with no test failures.

- [ ] **Step 5: Run build verification**

Run: `npm run build`

Expected: Vite build exits with code `0`.
