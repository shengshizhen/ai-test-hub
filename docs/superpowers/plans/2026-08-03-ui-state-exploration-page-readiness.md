# UI State Exploration Page Readiness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent slow SPA pages from being captured as empty completed state explorations.

**Architecture:** Add a reusable readiness probe in `ui_auth.py` that polls for meaningful rendered DOM content. Reuse it after initial authenticated navigation and every state-exploration reload, then reject genuinely blank application roots with a clear error.

**Tech Stack:** Python 3.12, FastAPI, Playwright async API, pytest.

## Global Constraints

- Preserve encrypted Playwright storage-state behavior.
- Do not change frontend APIs or element-review persistence.
- Prefer condition polling over a fixed long sleep.
- Do not commit unrelated existing workspace changes.

---

### Task 1: Page readiness behavior

**Files:**
- Modify: `backend/app/modules/automation/services/ui_auth.py`
- Test: `backend/tests/test_automation_ui_auth.py`

**Interfaces:**
- Produces: `wait_for_page_ready(page, timeout_ms=20000, poll_interval_ms=250) -> dict`
- Consumed by: authenticated page opening and state exploration reloads.

- [ ] Add a failing test with a fake page that is blank for several probes and then returns rendered content.
- [ ] Add a failing test proving an application root that stays blank raises `UiAuthError`.
- [ ] Run the focused tests and verify both fail because the readiness helper does not exist.
- [ ] Implement the smallest polling helper and call it after authenticated navigation.
- [ ] Run the focused tests and verify they pass.

### Task 2: State exploration reload readiness

**Files:**
- Modify: `backend/app/modules/automation/services/ui_state_explorer.py`
- Test: `backend/tests/test_ui_state_exploration.py`

**Interfaces:**
- Consumes: `ui_auth.wait_for_page_ready(page)`.
- Produces: candidates captured only after SPA rendering completes.

- [ ] Add a failing service-level test proving readiness is invoked after every reload before locator interaction.
- [ ] Run the focused test and verify it fails on the current 250ms-only behavior.
- [ ] Replace the reload delay with the shared readiness helper.
- [ ] Run the state-exploration tests and verify they pass.

### Task 3: Regression and real-page verification

**Files:**
- Verify: `backend/tests/test_automation_ui_auth.py`
- Verify: `backend/tests/test_ui_state_exploration.py`

- [ ] Run both focused test files with pytest.
- [ ] Run the broader UI automation test file.
- [ ] Open the saved project-18 login state against the target `/botSetting` URL and confirm the readiness probe returns nonzero interactive elements.
- [ ] Inspect `git diff` and confirm only scoped files and documentation changed.
