# UI Element Upload History Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add project-scoped UI element upload history with safe source/result previews and explicit failure for empty extraction.

**Architecture:** Extend the existing UI automation import resource with read-only list and artifact-content endpoints. Reuse the existing element page, drawer, table and Markdown renderer; return HTML as escaped JSON text instead of executable content.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, React, Vitest, Testing Library.

## Global Constraints

- Preserve current project isolation and permission checks.
- Do not expose server filesystem paths as browser URLs.
- Do not execute uploaded HTML in the frontend.
- Keep existing successful import behavior unchanged.

---

### Task 1: Import History Backend

**Files:**
- Modify: `backend/app/modules/automation/ui_router.py`
- Modify: `backend/app/modules/automation/services/ui_imports.py`
- Test: `backend/tests/test_automation_ui.py`

- [ ] Write failing API tests for listing records and reading source/results.
- [ ] Write a failing test for zero-element imports becoming failed.
- [ ] Add project-scoped list and artifact-content endpoints.
- [ ] Mark empty extraction failed while retaining artifacts.
- [ ] Run targeted backend tests.

### Task 2: Upload History Frontend

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/index.css`
- Test: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

- [ ] Write a failing UI test for the upload history entry and drawer.
- [ ] Add API client methods for history and artifact previews.
- [ ] Add the gray upload-history action and records drawer.
- [ ] Add safe source and formatted result preview dialogs.
- [ ] Refresh history after import polling completes.
- [ ] Run targeted frontend tests and build.
