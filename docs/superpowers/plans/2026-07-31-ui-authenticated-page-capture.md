# UI Authenticated Page Capture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]) syntax for tracking.

**Goal:** Add project-scoped authentication profiles and URL-based Playwright page capture that reuses the existing UI element extraction pipeline while preserving HTML upload imports.

**Architecture:** Authentication profiles store metadata in MySQL and encrypted Playwright storage state on disk. A process-local login-session manager opens a visible browser for manual login, saves the encrypted state, and URL capture decrypts it into a temporary file before Playwright navigation. Captured HTML and screenshots are persisted as a normal page import so existing extraction, AI enrichment, upload history, and element storage remain unchanged.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, Playwright Python, Fernet encryption, React, Vitest.

## Global Constraints

- All authentication profiles are scoped by the currently selected project.
- Never store account passwords, raw cookies, or raw tokens in database columns or application logs.
- Preserve the existing HTML upload import behavior and existing automation workspace layout.
- Use the current project encryption key through `app.services.crypto`.
- Manual login is supported for local/headed deployments; server-inaccessible intranet sites remain a later local-agent phase.
- Do not modify project management or workflow orchestration modules.

---

### Task 1: Authentication Profile Persistence and API

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/modules/automation/ui_router.py`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Produces CRUD endpoints under `/api/projects/{project_id}/automation/ui/auth-profiles`.
- Produces serialized profile fields without exposing encrypted state content.

- [ ] Write failing project-scoping and CRUD API tests.
- [ ] Add `AutomationUiAuthProfile` model with project, environment, URLs, selector, encrypted state, status, and timestamps.
- [ ] Add request schemas, output serializer, lookup helper, CRUD routes, and uniqueness validation.
- [ ] Run targeted backend tests.

### Task 2: Manual Login Session Management

**Files:**
- Create: `backend/app/modules/automation/services/ui_auth.py`
- Modify: `backend/app/modules/automation/ui_router.py`
- Test: `backend/tests/test_automation_ui.py`
- Test: `backend/tests/test_ui_auth_helpers.py`

**Interfaces:**
- Produces `start_login_session(profile)`, `save_login_session(session_id)`, `cancel_login_session(session_id)`, and `verify_auth_profile(profile)`.
- Login sessions are process-local and expire automatically.

- [ ] Write failing service tests using a fake Playwright adapter.
- [ ] Implement safe profile state paths and Fernet-encrypted state files.
- [ ] Implement visible browser start/save/cancel lifecycle.
- [ ] Add start, save, cancel, and verify endpoints.
- [ ] Run targeted authentication tests.

### Task 3: URL Capture into Existing Import Pipeline

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/modules/automation/services/ui_imports.py`
- Modify: `backend/app/modules/automation/ui_router.py`
- Test: `backend/tests/test_automation_ui.py`
- Test: `backend/tests/test_db_session.py`

**Interfaces:**
- Produces `POST /elements/imports/url`.
- Captures runtime HTML and screenshot, then calls the existing `process_ui_element_import` path.

- [ ] Write failing URL-capture endpoint and schema-migration tests.
- [ ] Add capture mode, auth profile, and screenshot columns to page imports.
- [ ] Implement authenticated Playwright capture with login-expiry detection.
- [ ] Persist source HTML, screenshot, and capture metadata.
- [ ] Reuse existing extraction and element synchronization.
- [ ] Run targeted import tests.

### Task 4: Frontend Authentication and Import Modes

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/index.css`
- Test: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Adds HTML upload and URL online capture modes to the element import dialog.
- Adds project-scoped authentication-profile management drawer.

- [ ] Write failing frontend tests for mode switching and auth actions.
- [ ] Add auth-profile and URL-import API methods.
- [ ] Add login-profile drawer and create/edit/delete/verify actions.
- [ ] Add URL mode fields and profile selection to import dialog.
- [ ] Preserve existing upload-history behavior.
- [ ] Run targeted frontend tests.

### Task 5: Verification and Documentation

**Files:**
- Modify: `backend/app/modules/automation/ui_automation/auth/captcha_state.py` if compatibility helpers are needed.
- Modify: `docs/superpowers/plans/2026-07-31-ui-authenticated-page-capture.md` checklist only.

- [ ] Run authentication helper tests.
- [ ] Run complete UI automation backend tests.
- [ ] Run frontend workspace tests.
- [ ] Run frontend production build.
- [ ] Review git diff for unrelated changes and report remaining phase-two work.
