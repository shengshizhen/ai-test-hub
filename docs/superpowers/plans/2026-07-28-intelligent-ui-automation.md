# Intelligent UI Automation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the intelligent UI automation main path in `ai-test-hub` using complete copied UI automation skills plus FastAPI/React-native orchestration.

**Architecture:** Copy the five reference UI automation skills into `backend/app/modules/automation/skills/ui`, then adapt the backend to call those script assets through focused service modules. Generated PageObject and pytest code must import from `app.modules.automation.framework`, while React keeps the current `automation-*` layout and styles.

**Tech Stack:** FastAPI, SQLAlchemy async sessions, pytest, React, Vitest, Playwright pytest scripts generated as artifacts, workspace skills.

## Global Constraints

- Copy complete skill directories, not only `SKILL.md`.
- Preserve current React project styling as the primary visual language.
- Reference `D:\code\python\ai-test-platform` for missing UI behavior only.
- Do not copy Django ViewSets or Vue files directly into production code.
- Generated Python imports must use `app.modules.automation.framework`, not `apps.ui_automation.framework`.
- Keep this delivery synchronous; queue/self-healing/CI features are out of scope.
- Preserve existing uncommitted automation workbench work and avoid unrelated refactors.

---

## File Structure

- Copy complete directories from `D:\code\python\ai-test-platform\apps\ui_automation\skills\*` into `backend/app/modules/automation/skills/ui/*`.
- Create `backend/app/modules/automation/framework/artifacts.py`, `config.py`, `elements.py`, `mocking.py`, `runtime.py`, `compiler.py`, `__init__.py`.
- Create `backend/app/modules/automation/services/ui_artifacts.py`, `ui_skills.py`, `ui_execution.py`.
- Modify `backend/app/db/models.py` to add optional fields needed by the main loop.
- Modify `backend/app/modules/automation/ui_router.py` to add PageObject, compile, debug, run, plan, script, and run detail endpoints.
- Modify `backend/tests/test_automation_ui.py` and add focused service tests if needed.
- Modify `frontend/src/api.js` UI automation client.
- Modify `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx` and add `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`.
- Modify `frontend/src/index.css` only for missing compact evidence/detail styles.

## Task 1: Copy UI Skills Completely

**Files:**
- Create: `backend/app/modules/automation/skills/ui/web-page-extractor/**`
- Create: `backend/app/modules/automation/skills/ui/page-object-builder/**`
- Create: `backend/app/modules/automation/skills/ui/ui-test-case-planner/**`
- Create: `backend/app/modules/automation/skills/ui/ui-test-script-runner/**`
- Create: `backend/app/modules/automation/skills/ui/ui-test-report-generator/**`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Produces: skill directories discoverable by `discover_skills(backend/app/modules/automation/skills/ui)`.
- Consumes: module-local UI automation skill package root.

- [ ] **Step 1: Write the failing test**

Add a test that calls `discover_skills(backend/app/modules/automation/skills/ui)` and asserts the five UI skill names are present and each copied folder contains at least `SKILL.md` and `scripts`.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend; .\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py::test_ui_automation_skills_are_packaged_with_automation_module -q`

Expected: FAIL because the UI skills are not yet present under `backend/app/modules/automation/skills/ui`.

- [ ] **Step 3: Copy complete skill folders**

Copy all files and nested folders from:

```text
D:\code\python\ai-test-platform\apps\ui_automation\skills\web-page-extractor
D:\code\python\ai-test-platform\apps\ui_automation\skills\page-object-builder
D:\code\python\ai-test-platform\apps\ui_automation\skills\ui-test-case-planner
D:\code\python\ai-test-platform\apps\ui_automation\skills\ui-test-script-runner
D:\code\python\ai-test-platform\apps\ui_automation\skills\ui-test-report-generator
```

to:

```text
backend\app\modules\automation\skills\ui\web-page-extractor
backend\app\modules\automation\skills\ui\page-object-builder
backend\app\modules\automation\skills\ui\ui-test-case-planner
backend\app\modules\automation\skills\ui\ui-test-script-runner
backend\app\modules\automation\skills\ui\ui-test-report-generator
```

- [ ] **Step 4: Run test to verify it passes**

Run the same pytest command. Expected: PASS.

## Task 2: Add FastAPI-Native UI Framework

**Files:**
- Create: `backend/app/modules/automation/framework/__init__.py`
- Create: `backend/app/modules/automation/framework/artifacts.py`
- Create: `backend/app/modules/automation/framework/config.py`
- Create: `backend/app/modules/automation/framework/elements.py`
- Create: `backend/app/modules/automation/framework/mocking.py`
- Create: `backend/app/modules/automation/framework/runtime.py`
- Create: `backend/app/modules/automation/framework/compiler.py`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Produces: `RuntimeEnvironment.from_mapping(data)`, `UIElement.from_mapping(data)`, `PageObjectPlanCompiler.compile_file(plan_path, output_dir)`.
- Consumes: planner JSON with `engine`, `framework`, `compiler_target`, `case`, `page_objects`, `steps`, `variables`, `post_assertion`, `unresolved_requirements`.

- [ ] **Step 1: Write failing compiler import test**

Add a test that creates a minimal PageObject planner JSON and asserts compiled script text contains:

```python
from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
```

and does not contain:

```python
from apps.ui_automation.framework
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend; .\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py::test_ui_page_object_compiler_uses_current_project_imports -q`

Expected: FAIL because framework compiler does not exist.

- [ ] **Step 3: Add framework modules**

Port the reference framework files and update imports to current project paths. Keep Playwright imports inside runtime, not router code.

- [ ] **Step 4: Run test to verify it passes**

Run the same pytest command. Expected: PASS.

## Task 3: Add UI Skill Orchestration Services

**Files:**
- Create: `backend/app/modules/automation/services/ui_artifacts.py`
- Create: `backend/app/modules/automation/services/ui_skills.py`
- Create: `backend/app/modules/automation/services/ui_execution.py`
- Modify: `backend/app/modules/automation/services/__init__.py`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Produces:
  - `ui_artifacts.ui_root() -> Path`
  - `ui_skills.build_page_object_from_json(payload) -> dict`
  - `ui_skills.plan_ui_case(case_name, case_text, assertion_text) -> dict`
  - `ui_execution.compile_case_plan(plan_path) -> Path`
  - `ui_execution.run_script(script_path, plan_path, environment, variables, mock_data) -> dict`
- Consumes: copied skill script paths from `backend/app/modules/automation/skills/ui`.

- [ ] **Step 1: Write failing service tests**

Add tests for artifact roots, page object build output, planner output path, and compiler output path using small local JSON fixtures.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend; .\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -q`

Expected: failures for missing service functions.

- [ ] **Step 3: Implement services**

Use `subprocess.run` with `sys.executable`, structured JSON input/output, bounded timeouts, and clear exceptions. Use `workspace/ui_automation` as artifact root.

- [ ] **Step 4: Run tests to verify they pass**

Run the same pytest command. Expected: PASS for new service tests.

## Task 4: Expand Backend UI API

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/modules/automation/ui_router.py`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Adds API routes:
  - `POST /api/projects/{pid}/automation/ui/page-objects/build`
  - `POST /api/projects/{pid}/automation/ui/cases/{case_id}/compile`
  - `POST /api/projects/{pid}/automation/ui/cases/{case_id}/debug`
  - `GET /api/projects/{pid}/automation/ui/cases/{case_id}/plan`
  - `GET /api/projects/{pid}/automation/ui/cases/{case_id}/script`
  - `GET /api/projects/{pid}/automation/ui/runs/{run_id}`
- Keeps existing routes compatible.

- [ ] **Step 1: Write failing API tests**

Add endpoint tests for build/plan/compile/script/debug/plan-run/report behavior using monkeypatched services to avoid launching browsers in unit tests.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend; .\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -q`

Expected: 404 or missing field failures.

- [ ] **Step 3: Implement API routes and model fields**

Add optional metadata fields only as needed. Persist plan path, script path, latest result, run logs, and report content.

- [ ] **Step 4: Run tests to verify they pass**

Run the same pytest command. Expected: PASS.

## Task 5: Enhance React UI Automation Workbench

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Add: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Produces UI controls for PageObject build, plan preview, script preview, case debug, plan run, and evidence report viewing.
- Consumes expanded `automationApi.ui` methods.

- [ ] **Step 1: Write failing frontend tests**

Add tests for:

```text
UiCasePage shows buttons for plan, script, debug
UiPlanPage can call runPlan and display report drawer
UiReportPage renders summary metrics
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend; npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx`

Expected: FAIL because controls/API client methods are missing.

- [ ] **Step 3: Implement UI and API client**

Add the missing API client functions and enhance React pages using existing `PageShell`, `DataTable`, `Modal`, `Drawer`, and `automation-*` classes.

- [ ] **Step 4: Run tests to verify they pass**

Run the same Vitest command. Expected: PASS.

## Task 6: Full Verification

**Files:**
- No production files unless failures expose a defect.

**Interfaces:**
- Consumes all implemented backend and frontend code.
- Produces verification evidence.

- [ ] **Step 1: Run backend focused tests**

Run: `cd backend; .\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -q`

- [ ] **Step 2: Run frontend focused tests**

Run: `cd frontend; npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx`

- [ ] **Step 3: Run frontend build**

Run: `cd frontend; npm run build`

- [ ] **Step 4: Check git status**

Run: `git status --short`

Confirm only intelligent UI automation related files and copied UI skill folders changed.
