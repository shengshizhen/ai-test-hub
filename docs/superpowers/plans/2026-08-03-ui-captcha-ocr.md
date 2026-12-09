# Controlled UI Captcha OCR Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Add controlled ddddocr-based image captcha filling to natural-language UI login cases without weakening production safeguards.

**Architecture:** A dedicated captcha service owns policy and OCR. The planner emits a structured captcha step, the compiler renders one readable runtime call, and AutomationRuntime uses PageObject locator fallback plus the existing AI script-healing pipeline.

**Tech Stack:** Python 3.12, Playwright sync runtime, ddddocr, pytest.

## Global Constraints

- OCR is disabled unless `UI_CAPTCHA_OCR_ENABLED=true`.
- Host and environment allowlists are mandatory.
- Maximum attempts are capped at 2.
- Do not automate SMS, MFA or slider challenges.
- Generated scripts must remain simple and readable.

---

### Task 1: Captcha policy and OCR service

**Files:**
- Create: `backend/app/modules/automation/services/ui_captcha.py`
- Test: `backend/tests/test_ui_captcha.py`

- [x] Write failing tests for disabled policy, environment rejection, host rejection, OCR sanitation and retry cap.
- [x] Run the focused tests and confirm they fail because the service does not exist.
- [x] Implement policy loading and lazy ddddocr recognition.
- [x] Run the focused tests and confirm they pass.

### Task 2: Runtime and compiler integration

**Files:**
- Modify: `backend/app/modules/automation/framework/config.py`
- Modify: `backend/app/modules/automation/framework/runtime.py`
- Modify: `backend/app/modules/automation/framework/compiler.py`
- Test: `backend/tests/test_automation_ui.py`

- [x] Write failing tests for captcha environment mapping, runtime filling and compiled script readability.
- [x] Run tests and verify the new behavior is absent.
- [x] Add `captcha_mode`, `captcha_max_attempts` and `solve_captcha()`.
- [x] Compile `captcha` steps into one runtime call.
- [x] Run focused tests and confirm they pass.

### Task 3: Natural-language planning and healing guard

**Files:**
- Modify: `backend/app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py`
- Modify: `backend/app/modules/automation/services/ui_self_healing.py`
- Test: `backend/tests/test_automation_ui.py`

- [x] Write a failing planner test with username, password, captcha image, captcha input and login button elements.
- [x] Verify the planner currently produces no captcha step.
- [x] Generate ordered fill, captcha and click steps when natural language requests captcha login.
- [x] Update the healing prompt to preserve captcha policy validation and the simple runtime call.
- [x] Run planner, compiler and healing tests.

### Task 4: Verification

- [x] Run `test_ui_captcha.py` and focused automation UI tests.
- [x] Run Python compilation checks for all changed modules.
- [x] Verify state exploration still launches authenticated pages headlessly.
- [x] Review scoped diffs and document deployment environment variables.