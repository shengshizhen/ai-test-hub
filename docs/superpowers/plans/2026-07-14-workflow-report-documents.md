# Workflow Report Documents Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add readable workflow-report rendering and persistent node document associations.

**Architecture:** The backend owns safe workspace paths and document metadata. The React report panel renders Markdown and consumes document list, preview, upload, and download endpoints.

**Tech Stack:** FastAPI, SQLAlchemy, workspace path validation, React 18, react-markdown, Vitest.

## Global Constraints

- Use readable directory names plus stable IDs below `workspace/projects`.
- Preserve read access for existing material and report records.
- Do not add a frontend dependency; use the installed `react-markdown` package.
- Only project members can list, preview, upload, or download node documents.

---

### Task 1: Persist Node Documents

**Files:** `backend/app/db/models.py`, `backend/app/db/session.py`, `backend/app/services/requirement_workflow_service.py`, backend schema/service tests.

- [ ] Write failing schema and service tests for a node document and deterministic project/date/requirement/run/node paths.
- [ ] Add `WorkflowNodeDocument`, migration support, safe display-name path helpers, report-file upsert, and source-document association.
- [ ] Run focused backend schema and service tests.

### Task 2: Expose Document APIs

**Files:** `backend/app/routers/requirements.py`, `backend/tests/test_requirement_workflow_api.py`.

- [ ] Write failing API tests for list, upload, text preview, and safe download.
- [ ] Add project-scoped node document endpoints and call report persistence after acceptance/save.
- [ ] Run workflow API tests.

### Task 3: Render Reports And Document Panel

**Files:** `frontend/src/components/MarkdownReport.jsx`, `frontend/src/components/NodeDocuments.jsx`, `frontend/src/components/NodeReportPanel.jsx`, `frontend/src/pages/RequirementWorkflowRunPage.jsx`, `frontend/src/api.js`, `frontend/src/index.css`, frontend tests.

- [ ] Write failing render/unit tests for Markdown report display and document grouping.
- [ ] Add read-only Markdown renderer, document preview/download/upload interactions, and refresh after report changes.
- [ ] Run frontend tests and production build.

### Task 4: Compatibility Verification

**Files:** Only failed-test targets.

- [ ] Verify legacy report serialization without a document row.
- [ ] Run focused backend suites, frontend tests/build, and `git diff --check`.
