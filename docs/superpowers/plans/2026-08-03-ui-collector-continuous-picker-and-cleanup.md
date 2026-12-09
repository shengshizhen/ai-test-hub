# UI Collector Continuous Picker and Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the browser collector continuously select elements, guarantee collector locators outrank parsed locators, and permanently remove all current Smart UI data and runtime artifacts.

**Architecture:** Keep browser interaction state inside the content picker and stop tearing it down after a successful upload. Centralize locator candidate normalization and ranking in a focused backend service where runtime-verified `local_picker` evidence always wins; imported candidates remain fallbacks. Perform data cleanup as a one-time transactional operation followed by filesystem cleanup and explicit verification.

**Tech Stack:** Chrome Extension Manifest V3, JavaScript, Node built-in test runner, Python 3.12, FastAPI, SQLAlchemy async, Pytest, PowerShell.

## Global Constraints

- Collector-provided runtime locator is the primary locator whenever present.
- Parsed and AI-enriched locators are fallbacks and may not overwrite the collector locator.
- AI may enrich semantics but may not invent the persisted primary selector.
- Picker exits only through Escape or an explicit stop action.
- Delete all Smart UI records and runtime artifacts without backup.
- Preserve database schema, UI Skills, automation framework code, and API-testing data.
- Do not commit, reset, clean, or overwrite unrelated working-tree changes.

---

### Task 1: Continuous Picker Session

**Files:**
- Modify: `tools/ui-local-collector-extension/content-picker.js`
- Create: `tools/ui-local-collector-extension/tests/content-picker.test.mjs`

**Interfaces:**
- Consumes: `chrome.runtime.sendMessage({ type: "collector-picked-element", payload })`
- Produces: a picker session that remains active after success or failure and shuts down only on Escape/explicit stop.

- [ ] **Step 1: Write the failing picker test**

+Use Node's built-in `node:test` and `vm` modules with fake `window`, `document`, and `chrome.runtime`. Dispatch two click events after two successful message responses and assert both messages are sent while `window.__aiTestHubPickerActive` remains `true`.
+
+Add assertions that a second click during an unresolved upload is ignored and that Escape removes listeners and sets the active flag to `false`.

- [ ] **Step 2: Run the test and verify RED**

Run:

```powershell
node --test tools/ui-local-collector-extension/tests/content-picker.test.mjs
```

Expected: the second post-success click is not handled because current code calls `shutdown()`.

- [ ] **Step 3: Implement continuous session behavior**

Add session state near picker initialization:

```javascript
let saving = false;
let savedCount = 0;
```

Update `onClick()` to return immediately while `saving`, set `saving = true` before upload, increment `savedCount` on success, keep listeners active, restore the overlay, and display:

```javascript
`已保存 ${response.element.name}，本次共 ${savedCount} 个；可继续选择，按 Esc 退出`
```

Reset `saving` in `finally`. Do not call `shutdown()` on either upload success or upload failure.

- [ ] **Step 4: Run the picker test and verify GREEN**

Run:

```powershell
node --test tools/ui-local-collector-extension/tests/content-picker.test.mjs
```

Expected: all continuous selection, duplicate-click lock, failure recovery, and Escape shutdown tests pass.

- [ ] **Step 5: Preserve user changes without committing**

Run:

```powershell
git diff -- tools/ui-local-collector-extension/content-picker.js tools/ui-local-collector-extension/tests/content-picker.test.mjs
```

Expected: only continuous-picker behavior and its focused test are shown.

---

### Task 2: Collector-First Locator Ranking

**Files:**
- Create: `backend/app/modules/automation/services/ui_locator_ranking.py`
- Modify: `backend/app/modules/automation/ui_router.py`
- Modify: `backend/app/modules/automation/services/ui_imports.py`
- Test: `backend/tests/test_ui_locator_ranking.py`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Produces: `normalize_locator_candidates(candidates: list[dict], *, primary_value: str = "", primary_strategy: str = "", source_kind: str = "imported") -> list[dict]`
- Produces: `select_primary_locator(candidates: list[dict], *, source_kind: str) -> dict[str, Any]`
- Consumes: collector payload `locator_candidates`, imported extractor `locatorCandidates`, runtime validation metadata.

- [ ] **Step 1: Write failing ranking tests**

Create tests with collector and imported candidates for the same element. Assert:

```python
assert ranked[0]["source"] == "local_picker"
assert ranked[0]["runtime_verified"] is True
assert selected["value"] == "page.getByRole('button', { name: '保存', exact: true })"
```

Also assert imported `xpath=/html/...` and multi-level `.nth(...)` candidates rank below semantic or stable-attribute candidates, and duplicates are removed without losing fallback order.

- [ ] **Step 2: Run focused tests and verify RED**

Run:

```powershell
Set-Location backend
.\venv\Scripts\python.exe -m pytest tests\test_ui_locator_ranking.py -q
```

Expected: import or function-not-found failure.

- [ ] **Step 3: Implement normalized candidate schema**

Every normalized candidate contains:

```python
{
    "strategy": str,
    "value": str,
    "source": str,
    "score": int,
    "runtime_verified": bool,
    "unique": bool | None,
    "visible": bool | None,
}
```

Ranking rules:

```python
SOURCE_BONUS = {"local_picker": 1000, "runtime": 900, "imported": 0, "ai": -100}
STRATEGY_SCORE = {"role": 100, "label": 96, "placeholder": 94, "testid": 92, "name": 84, "text": 80, "css": 60, "xpath": 30}
```

Apply penalties for dynamic IDs, selectors longer than 120 characters, absolute XPath, and repeated `.nth(...)`. Runtime-verified local-picker candidates cannot be displaced by parsed candidates.

- [ ] **Step 4: Integrate collector persistence**

In the picked-element endpoint, normalize uploaded candidates with `source_kind="local_picker"`, mark collector candidates `runtime_verified=True`, select the first ranked candidate, persist it as `selector`/`selector_type`, and save the full ranked list in `confidence_details["locator_candidates"]`.

Do not change review status behavior: newly collected elements remain `pending_review`.

- [ ] **Step 5: Integrate import fallback candidates**

In `ui_imports.py`, normalize extractor candidates with `source_kind="imported"`. Persist the selected parsed locator only when no collector locator exists for the matched element. If matching logic finds a `local_picker` element, merge imported candidates into its fallback list without overwriting `selector` or `selector_type`.

- [ ] **Step 6: Run locator and UI regression tests**

Run:

```powershell
Set-Location backend
.\venv\Scripts\python.exe -m pytest tests\test_ui_locator_ranking.py tests\test_automation_ui.py -q
```

Expected: collector-first tests and existing Smart UI tests pass.

---

### Task 3: Transactional Smart UI Database Cleanup

**Files:**
- No persistent source file required; execute through the configured SQLAlchemy application session.

**Interfaces:**
- Consumes: `app.db.session.engine` and configured production/local database URL.
- Produces: zero rows in every `automation_ui_*` table while leaving table definitions intact.

- [ ] **Step 1: Capture pre-delete counts**

Run a read-only Python command through `backend/venv/Scripts/python.exe` that imports the configured engine and queries counts for:

```text
automation_ui_reports
automation_ui_script_healings
automation_ui_runs
automation_ui_test_plans
automation_ui_cases
automation_ui_elements
automation_ui_page_states
automation_ui_state_explorations
automation_ui_page_imports
automation_ui_auth_profiles
automation_ui_local_collectors
```

Expected: print database dialect and one count per table without printing credentials.

- [ ] **Step 2: Delete records in one transaction**

Use `async with engine.begin()` and issue `DELETE` statements in the dependency order listed above. If any statement fails, the transaction must roll back and filesystem deletion must not begin.

- [ ] **Step 3: Verify post-delete counts**

Run the count command again.

Expected: every listed table reports `0`.

---

### Task 4: Smart UI Runtime Artifact Cleanup

**Files:**
- Delete runtime data under: `backend/app/modules/automation/ui_automation/`
- Preserve source file: `backend/app/modules/automation/ui_automation/auth/captcha_state.py`

**Interfaces:**
- Consumes: verified database cleanup from Task 3.
- Produces: no Smart UI imports, elements, page sources, state explorations, generated page objects, cases, runs, scripts, artifacts, reports, or temporary JSON files.

- [ ] **Step 1: Resolve and validate cleanup paths**

Resolve every direct child of `backend/app/modules/automation/ui_automation` to an absolute path and assert it starts with the resolved Smart UI runtime root. Build the preserve list from tracked Python source files, currently including `auth/captcha_state.py`.

- [ ] **Step 2: Remove runtime directories and files**

Use native PowerShell `Remove-Item -LiteralPath` for validated children only. Remove runtime directories such as `element-imports`, `page-sources`, `state-explorations`, `projects`, `elements`, `script_runs`, `artifacts`, and `reports`, plus root temporary JSON files. Do not pass computed paths to another shell.

- [ ] **Step 3: Verify filesystem result**

List all remaining files under the runtime root.

Expected: only preserved source/package files remain; no project, import, run, report, screenshot, video, generated script, or temporary data remains.

- [ ] **Step 4: Verify protected modules**

Run:

```powershell
Test-Path backend/app/modules/automation/skills/ui
Test-Path backend/app/modules/automation/framework
```

Expected: both commands return `True`.

---

### Task 5: Final Verification

**Files:**
- Verify all files changed by Tasks 1-4.

**Interfaces:**
- Consumes: completed picker, ranking, database cleanup, and artifact cleanup.
- Produces: evidence that requested behavior works and unrelated modules remain intact.

- [ ] **Step 1: Run focused backend tests**

```powershell
Set-Location backend
.\venv\Scripts\python.exe -m pytest tests\test_ui_locator_ranking.py tests\test_automation_ui.py -q
```

Expected: PASS.

- [ ] **Step 2: Run extension tests**

```powershell
Set-Location ..
node --test tools/ui-local-collector-extension/tests/content-picker.test.mjs
```

Expected: PASS.

- [ ] **Step 3: Recheck all database counts and runtime paths**

Expected: all Smart UI table counts are zero and runtime artifacts are absent.

- [ ] **Step 4: Inspect focused Git status**

```powershell
git status --short
git diff -- tools/ui-local-collector-extension backend/app/modules/automation/services/ui_locator_ranking.py backend/app/modules/automation/ui_router.py backend/app/modules/automation/services/ui_imports.py backend/tests/test_ui_locator_ranking.py docs/superpowers
```

Expected: requested source/test/doc changes and intentional Smart UI runtime-data deletions are visible; unrelated pre-existing modifications remain untouched.