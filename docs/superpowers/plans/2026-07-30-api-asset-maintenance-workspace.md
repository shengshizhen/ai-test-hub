# API Asset Maintenance Workspace Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move API asset maintenance tasks into a dedicated tab with filters, a task table, and a detail drawer while reusing existing maintenance APIs.

**Architecture:** Keep `ApiAssetsPage` as the data owner and add focused maintenance workspace/detail components in the same module. Phase one remains frontend-only: task risk and summary values are derived from the existing `analysis` payload, and all task actions call the existing status, reanalysis, AI repair, and apply endpoints.

**Tech Stack:** React, Vitest, Testing Library, existing CSS design system.

## Global Constraints

- Preserve the current API asset visual style.
- Do not add database migrations in phase one.
- Reuse existing maintenance task APIs.
- Default the task list to open tasks.
- Keep resolved and ignored tasks available through filtering.

---

### Task 1: Maintenance Workspace Tests

**Files:**
- Modify: `frontend/src/pages/ApiAssetsPage.test.jsx`

- [ ] Add a failing test for the API list and maintenance task tabs.
- [ ] Add task fixtures covering open and resolved states.
- [ ] Assert default open filtering, task table columns, and task count badge.
- [ ] Assert the detail drawer exposes change, impact, repair, and history tabs.
- [ ] Run the focused test and verify expected failures.

### Task 2: Task Workspace Components

**Files:**
- Modify: `frontend/src/pages/ApiAssetsPage.jsx`

- [ ] Add task risk and change-type derivation helpers.
- [ ] Add tab state and task filter state.
- [ ] Render the API asset table only on the asset tab.
- [ ] Render a searchable/filterable maintenance task table on the task tab.
- [ ] Make the open-task statistic switch directly to the task tab.

### Task 3: Task Detail Drawer

**Files:**
- Modify: `frontend/src/pages/ApiAssetsPage.jsx`

- [ ] Add the maintenance task detail drawer.
- [ ] Render change diff, impact lists, repair suggestions, and processing history.
- [ ] Reuse existing AI repair, resolve, ignore, and reanalyze handlers.
- [ ] Keep selected task data synchronized after actions.

### Task 4: Styling and Verification

**Files:**
- Modify: `frontend/src/index.css`
- Test: `frontend/src/pages/ApiAssetsPage.test.jsx`

- [ ] Add restrained tabs, filters, table, status badges, and drawer styles.
- [ ] Run the focused frontend tests.
- [ ] Run the existing automation workbench tests.
- [ ] Run `npm run build`.
