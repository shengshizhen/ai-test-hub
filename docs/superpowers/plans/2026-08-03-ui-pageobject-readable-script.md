# UI PageObject Readable Script Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Generate readable PageObject-only UI scripts and prevent invalid selector-based self-healing patches.

**Architecture:** Normalize legacy accepted element semantics before PageObject generation, compile plans exclusively through PageObject elements/methods, and validate self-healing output before replacing scripts.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy, Playwright, pytest.

## Global Constraints
- Only accepted elements enter PageObjects.
- No hard-coded selector arguments in generated or healed test scripts.
- Missing page capabilities block execution.
- Do not commit changes.

### Task 1: Legacy Element Semantics
- [ ] Add failing tests for placeholder/password/image/checkbox locator inference.
- [ ] Implement normalized PageObject payload generation.
- [ ] Verify tests.

### Task 2: Readable Login Plan
- [ ] Add failing planner test for account/password/captcha/agreement/login ordering.
- [ ] Generate PageObject element steps and captcha runtime step.
- [ ] Verify compiler output contains no selector keyword.

### Task 3: Self-Healing Boundary
- [ ] Add failing validation test for selector-based healed scripts.
- [ ] Reject invalid healed scripts and strengthen the prompt.
- [ ] Verify self-healing tests.

### Task 4: Target Case Regeneration
- [ ] Rebuild project 18 PageObjects from accepted elements.
- [ ] Regenerate case 3 plan and script.
- [ ] Execute the case and inspect evidence.
- [ ] Fix newly exposed failures or report missing reviewed page capabilities.