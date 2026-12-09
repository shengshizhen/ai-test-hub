# Intelligent UI Automation Design

## Goal

Implement the intelligent UI automation main path in `ai-test-hub` by translating the existing `ai-test-platform` UI automation approach into this repository's FastAPI, SQLAlchemy, React, and workspace skill architecture.

The first delivery must make the following loop usable from the current project:

```text
page extraction / element assets
  -> PageObject generation
  -> natural-language UI case planning
  -> generated Playwright pytest script
  -> execution evidence collection
  -> UI test plan report
```

## Source Material

- User-provided architecture document: `C:\Users\shizhen.sheng\Desktop\企业级UI自动化方案-已实现与优化规划.md`
- Reference backend implementation: `D:\code\python\ai-test-platform\apps\ui_automation`
- Reference frontend implementation: `D:\code\python\ai-test-platform\frontend\src\views\ui-automation`
- Current backend scaffold: `backend/app/modules/automation`
- Current frontend scaffold: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- UI automation skill package root: `backend/app/modules/automation/skills/ui`

## Scope

### In Scope

- Copy the complete five UI automation skill directories from the reference project, including `SKILL.md`, `agents`, `references`, and `scripts`.
- Make the copied skills available to the UI automation module through `backend/app/modules/automation/skills/ui`.
- Add backend service code that can call the copied scripts using current repository paths and current data models.
- Add a lightweight FastAPI-native PageObject/compiler/runtime integration so generated code imports from `app.modules.automation.framework`, not Django's `apps.ui_automation.framework`.
- Extend the existing UI automation API with endpoints for:
  - importing/building PageObjects from extractor JSON
  - planning and compiling a UI case
  - viewing generated test plans and scripts
  - debugging a single UI case
  - running a UI test plan
  - viewing reports with execution evidence
- Preserve the current React styling language and layout conventions.
- Use selected patterns from the reference Vue pages only where the current React UI is missing behavior.
- Add focused backend and frontend tests for the new contracts.

### Out of Scope For This Delivery

- Full enterprise self-healing workflow with approval and locator write-back.
- Queue workers, cancellation, retries, distributed execution, or CI/CD triggers.
- Full environment center and Mock Profile CRUD.
- Long-term trend dashboards, flaky clustering, and organization-wide quality analytics.
- Replacing the current API automation workbench.

These items can be added after the main UI automation loop is reliable.

## Architecture

The implementation uses the current project structure instead of copying Django/Vue directly.

```text
backend/app/modules/automation/skills/ui/<ui-skill>  complete UI automation skills and scripts
backend/app/modules/automation/framework  FastAPI-native runtime/compiler primitives
backend/app/modules/automation/services   orchestration around skills and artifacts
backend/app/modules/automation/ui_router.py
frontend/src/pages/workspace/AutomationWorkbenchPages.jsx
```

The copied skill directories remain complete. If a script needs repository-specific import changes, the current project version is adapted in place while retaining its original folder structure and references.

## Backend Design

### Artifact Roots

All generated UI automation artifacts are stored under project-local media-style paths:

```text
workspace/ui_automation/page_objects
workspace/ui_automation/test_plans
workspace/ui_automation/generated_cases
workspace/ui_automation/script_runs
workspace/ui_automation/reports
workspace/ui_automation/test-plan-reports
```

The service layer exposes these roots through one module so tests and routers do not hardcode paths repeatedly.

### Skills

The five skills are copied completely:

```text
backend/app/modules/automation/skills/ui/web-page-extractor
backend/app/modules/automation/skills/ui/page-object-builder
backend/app/modules/automation/skills/ui/ui-test-case-planner
backend/app/modules/automation/skills/ui/ui-test-script-runner
backend/app/modules/automation/skills/ui/ui-test-report-generator
```

The backend resolves the script paths from this module-local root.

### Framework

Create or adapt:

```text
backend/app/modules/automation/framework/__init__.py
backend/app/modules/automation/framework/config.py
backend/app/modules/automation/framework/elements.py
backend/app/modules/automation/framework/mocking.py
backend/app/modules/automation/framework/runtime.py
backend/app/modules/automation/framework/compiler.py
```

The compiler consumes `ui-test-case-planner` JSON and generates pytest scripts that import from:

```python
from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment, UIElement
```

The runtime should keep the first implementation conservative:

- accept environment overrides, variables, and mock values
- support common actions from the planner: `navigate`, `click`, `fill`, `check`, `selectOption`, `wait`, `assert`
- attempt backup locators in order
- write a JSON runtime report with steps, logs, screenshots if available, and final page snapshot metadata
- mark post-AI assertions as `skipped` when no model config is available

### Data Models

Existing tables are reused:

- `AutomationUiElement`
- `AutomationUiCase`
- `AutomationUiTestPlan`
- `AutomationUiRun`
- `AutomationUiReport`

Add only fields required for the main loop if the current tables cannot represent them:

- generated plan path
- generated script path
- latest run metadata
- execution evidence metadata
- optional assertion text

Avoid introducing the full enterprise model set until self-healing and environment governance are implemented.

### API

Existing endpoints remain compatible. Add or expand:

```text
POST /api/projects/{pid}/automation/ui/page-objects/build
POST /api/projects/{pid}/automation/ui/cases/plan
POST /api/projects/{pid}/automation/ui/cases/{case_id}/compile
POST /api/projects/{pid}/automation/ui/cases/{case_id}/debug
GET  /api/projects/{pid}/automation/ui/cases/{case_id}/plan
GET  /api/projects/{pid}/automation/ui/cases/{case_id}/script
POST /api/projects/{pid}/automation/ui/test-plans/{plan_id}/run
GET  /api/projects/{pid}/automation/ui/runs/{run_id}
GET  /api/projects/{pid}/automation/ui/reports
```

When a case is created, the backend may store it as `draft`. Planning and compiling are explicit API actions so users can inspect failures. The UI can call planning during creation for convenience.

## Frontend Design

The current React workbench remains the base. The UI should keep `PageShell`, stats cards, tables, modals, drawers, and the existing `automation-*` CSS classes.

Enhance these pages:

- **Elements**: allow manual element creation and PageObject import/build from extractor JSON.
- **Cases**: support natural-language steps, natural-language assertion, AI plan generation, generated plan preview, generated script preview, debug run, and latest result drawer.
- **Plans**: select cases, run a plan, show selected case statuses, and open the generated report.
- **Reports**: show summary metrics plus case-level logs, steps, script snapshot, artifacts, and AI/post-assertion status.

Reference Vue components can guide behavior, but React component structure and styling remain native to this project.

## Data Flow

### PageObject Flow

```text
extractor JSON
  -> page-object-builder script
  -> page object folder
  -> element/page-object metadata surfaced through API
```

### Case Flow

```text
UI case text + assertion
  -> ui-test-case-planner script
  -> test_plan.json
  -> PageObjectPlanCompiler
  -> generated pytest script
  -> case status planned/compile_failed
```

### Execution Flow

```text
generated pytest script
  -> ui-test-script-runner script
  -> runtime reports + artifacts + run_result.json
  -> AutomationUiRun
  -> ui-test-report-generator for plan runs
  -> AutomationUiReport
```

## Error Handling

- Skill script failures return structured API errors with stderr tail and artifact path when available.
- Missing PageObject assets produce `unresolved_requirements`, not fabricated test steps.
- Missing Playwright or browser dependencies fail the run with an actionable execution log.
- No configured model falls back to deterministic planning where possible and marks AI assertions as `skipped`.
- Generated script import failures are surfaced before execution whenever compile validation can detect them.
- Report generation never hides failed cases; any failed case makes the plan report failed.

## Testing Strategy

Backend tests:

- copied UI skills are discoverable from `backend/app/modules/automation/skills/ui`
- page-object builder adapter writes a manifest and elements payload
- case planning uses existing PageObject assets and writes a stable test plan
- compiler creates a pytest file with current-project imports
- debug/run endpoints persist failed and passed run summaries
- report endpoint returns case-level evidence metadata

Frontend tests:

- UI case page can generate steps, save a case, open plan/script previews, and start debug
- UI plan page can create and run a plan
- report page renders summary and detail drawers
- existing API automation workbench routes remain unaffected

Verification commands:

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -q

cd frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
npm run build
```

## Migration Notes

- Do not copy Django ViewSets or Vue files directly into production code.
- Do not leave generated PageObject imports pointing at `apps.ui_automation.framework`.
- Do not copy only `SKILL.md`; every skill folder must include its scripts, agents, references, and nested files.
- Preserve existing uncommitted automation workbench changes and avoid unrelated refactors.
- Keep the implementation synchronous for the first delivery; design service interfaces so queue execution can be added later.

## Acceptance Criteria

- The five complete UI automation skills exist under `backend/app/modules/automation/skills/ui` and are discoverable by the current skill engine.
- A user can create or import UI element/PageObject assets.
- A user can enter natural-language UI case content and produce a structured plan.
- A user can compile the structured plan into a pytest Playwright script.
- A user can debug a case and see run status, logs, generated script, and evidence metadata.
- A user can create a test plan from cases, run it, and view a report.
- Current React styling remains consistent with the rest of `ai-test-hub`.
- Existing API automation workbench behavior is not broken.
