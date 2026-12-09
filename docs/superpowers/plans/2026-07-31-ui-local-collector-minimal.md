# UI Local Collector Minimal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Add a project-scoped Chrome/Edge extension collector that uploads the current authenticated tab DOM and screenshot for server-side UI element parsing.

**Architecture:** The platform issues a one-time collector token and stores only its SHA-256 digest. A Manifest V3 browser extension sends heartbeat and multipart capture requests using that token. Capture requests create normal UI page-import tasks and reuse the existing Skill and visual-fusion processing pipeline.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, React, Vitest, Chrome Extension Manifest V3, WebExtension APIs.

## Global Constraints

- Collector data and results must be scoped to the currently selected project.
- Never collect or upload passwords, cookies, local storage, session storage, authorization headers, or MFA secrets.
- Reuse the current UI import, Skill parsing, visual fusion, upload history, and element persistence pipeline.
- Keep project management and workflow orchestration untouched.
- The minimal collector captures full DOM HTML and the visible viewport screenshot only.

---

### Task 1: Collector Persistence and Token Authentication

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/modules/automation/ui_router.py`
- Test: `backend/tests/test_ui_local_collector.py`

**Interfaces:**
- Produces project-member CRUD and token rotation endpoints.
- Produces token-authenticated heartbeat with 90-second online computation.

- [x] Write failing CRUD, project isolation, heartbeat, and invalid-token tests.
- [x] Add collector model and page-import collector foreign key.
- [x] Add token generation, hashing, comparison, serializers, and endpoints.
- [x] Run targeted backend tests.

### Task 2: Local Capture Upload and Existing Import Reuse

**Files:**
- Modify: `backend/app/modules/automation/ui_router.py`
- Modify: `backend/app/modules/automation/services/ui_imports.py`
- Test: `backend/tests/test_ui_local_collector.py`

**Interfaces:**
- Produces multipart collector capture endpoint.
- Creates imports with `capture_mode=local_collector` and `collector_id`.

- [x] Write failing valid-upload, invalid-file, and parsing-reuse tests.
- [x] Save uploaded DOM and screenshot through existing helpers.
- [x] Invoke existing import processor and update collector last-capture time.
- [x] Run targeted backend tests.

### Task 3: Browser Extension Collector

**Files:**
- Create: `tools/ui-local-collector-extension/manifest.json`
- Create: `tools/ui-local-collector-extension/service-worker.js`
- Create: `tools/ui-local-collector-extension/popup.html`
- Create: `tools/ui-local-collector-extension/popup.css`
- Create: `tools/ui-local-collector-extension/popup.js`
- Create: `tools/ui-local-collector-extension/README.md`

**Interfaces:**
- Saves server URL, project ID, collector ID, token, and default page name locally.
- Sends 30-second heartbeat and captures the active tab on explicit user action.

- [x] Add Manifest V3 permissions and extension metadata.
- [x] Implement configuration persistence and heartbeat alarm.
- [x] Implement active-tab DOM and screenshot capture.
- [x] Implement multipart upload and user-visible success/failure status.
- [x] Document Chrome and Edge loading steps.

### Task 4: Collector Management Frontend

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/index.css`
- Test: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Adds local collector management drawer to element management.
- Shows one-time token dialog after creation or rotation.

- [x] Write failing collector list/create/rotate/delete UI tests.
- [x] Add collector API methods.
- [x] Add management drawer, status badges, timestamps, and actions.
- [x] Add one-time configuration display and copy guidance.
- [x] Run targeted frontend tests.

### Task 5: Verification

- [x] Run collector backend tests.
- [x] Run UI authentication, visual fusion, state exploration, and import regressions.
- [x] Run workspace frontend tests.
- [x] Run frontend production build.
- [x] Validate extension JSON and JavaScript syntax.
- [x] Run git diff check and summarize manual installation steps.
