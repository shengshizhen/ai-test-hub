# API Execution Phase 4 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add cancellation, concurrency protection, project run capacity, and background sequential test-plan execution to API automation.

**Architecture:** Continue using `AutomationApiRun` as the durable task record. Scenario and plan workers check the persisted run status at execution boundaries, while project-scoped queries prevent duplicate active runs and cap active tasks without adding database columns.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, React, pytest, Vitest.

## Global Constraints

- Preserve synchronous debug and test-plan APIs when `async_execute=false`.
- Background scenario execution checks cancellation before every interface.
- Background plan execution checks cancellation before every scenario.
- At most 5 API automation runs may be queued or running per project.
- Do not add database columns or migrations.

---

### Task 1: Cancellation and duplicate-run protection

- Add project-scoped `POST /runs/{run_id}/cancel`.
- Reject duplicate active runs for the same scenario or plan with HTTP 409.
- Stop background workers at the next interface or scenario boundary.

### Task 2: Project capacity protection

- Count queued/running API automation runs per project.
- Reject the sixth active run with HTTP 429 and a structured error payload.

### Task 3: Background test-plan queue

- Start plan runs with `async_execute=true` as queued records.
- Execute scenarios sequentially and persist `scenario_completed`, `current_scenario`, and `progress` after each scenario.
- Generate the existing report only after the plan completes.

### Task 4: Frontend execution controls

- Add generic run polling and cancellation API clients.
- Show cancel actions for active scenario and plan runs.
- Keep plan rows in running state while background polling is active.

### Task 5: Verification

- Run backend automation API tests.
- Run frontend workbench tests.
- Run frontend production build and `git diff --check`.