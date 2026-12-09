# TeamCycle Requirement Primary Document Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow each TeamCycle shadow requirement to upload and replace one local primary document used by workflow execution.

**Architecture:** Reuse the existing `Requirement.prd_filename` column and material upload endpoint. Separate external business-field immutability from local material mutation, then extend workflow material construction to combine the TeamCycle snapshot with readable document content.

**Tech Stack:** FastAPI, SQLAlchemy, React, Vitest, pytest

## Global Constraints

- TeamCycle business fields remain read-only.
- One primary document per requirement; successful uploads replace the prior file.
- Reuse existing supported document formats and isolated workspace paths.
- TeamCycle synchronization must preserve `prd_filename`.

---

### Task 1: Backend upload and replacement

**Files:**
- Modify: `backend/app/routers/requirements.py`
- Modify: `backend/tests/test_requirements.py`

- [ ] Add a failing API test that uploads a document to a TeamCycle requirement.
- [ ] Add replacement assertions for database path and old-file cleanup.
- [ ] Allow the material endpoint to mutate only `prd_filename` on external requirements.
- [ ] Validate the supported document extension before writing.
- [ ] Write the new file before committing the new path; remove the old file only after commit.
- [ ] Run requirement API tests.

### Task 2: Workflow input

**Files:**
- Modify: `backend/app/services/requirement_workflow_service.py`
- Modify: `backend/tests/test_requirement_workflow_service.py`

- [ ] Add a failing test for TeamCycle snapshot plus uploaded document content.
- [ ] Preserve snapshot-only behavior when no document exists.
- [ ] Reuse existing document reader and return an explicit error on unreadable material.
- [ ] Run workflow service tests.

### Task 3: Frontend upload and replacement controls

**Files:**
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/pages/RequirementsPage.test.jsx`
- Modify: `frontend/src/index.css`

- [ ] Add a failing page test for TeamCycle “上传文档” and “替换文档”.
- [ ] Render the primary-document filename column.
- [ ] Invoke `requirementsApi.uploadMaterial` and refresh the successful current page.
- [ ] Disable only the active upload action while uploading.
- [ ] Run focused frontend tests.

### Task 4: Verification and review

- [ ] Run backend full tests.
- [ ] Run frontend full tests and production build.
- [ ] Run `git diff --check`.
- [ ] Request final code review and resolve Critical/Important findings.
- [ ] Commit the implementation on the current branch.
