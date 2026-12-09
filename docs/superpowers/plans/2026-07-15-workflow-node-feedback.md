# Workflow Node Feedback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show useful node states before report adoption, make copying reliable, distinguish regeneration turns, and expose persisted Skill execution timestamps.

**Architecture:** Persist workflow execution lifecycle events as system messages attached to the node, serialize them through the existing message API, and render them as a compact timeline in the drawer. Keep report state rendering and clipboard fallback in focused frontend components while preserving existing assistant candidates and legacy runs.

**Tech Stack:** FastAPI, SQLAlchemy, React, Vitest, Testing Library.

## Global Constraints

- Preserve historical workflow runs and legacy assistant messages.
- Display timestamps in the browser's local timezone to second precision.
- Never invent missing lifecycle timestamps for historical runs.
- Preserve Markdown/GFM report rendering.

---

### Task 1: Persist Skill lifecycle events and regeneration marker

**Files:**
- Modify: `backend/app/services/requirement_workflow_service.py`
- Test: `backend/tests/test_requirement_workflow_api.py`

**Interfaces:**
- Produces: message API entries with `role: "system"`, `event_type`, and `created_at`.
- Produces: a persisted user turn with content `重新生成当前报告` before regeneration starts.

- [ ] Write API tests asserting the regeneration marker and three ordered lifecycle events.
- [ ] Run the tests and confirm they fail because lifecycle entries are absent.
- [ ] Add lifecycle messages at request, executor start, and result return boundaries.
- [ ] Run workflow API tests and confirm they pass.

### Task 2: Render node states and lifecycle timeline

**Files:**
- Modify: `frontend/src/components/EditableNodeReport.jsx`
- Modify: `frontend/src/components/NodeChatDrawer.jsx`
- Modify: `frontend/src/index.css`
- Test: `frontend/src/components/EditableNodeReport.test.jsx`
- Test: `frontend/src/components/NodeChatDrawer.test.jsx`

**Interfaces:**
- Consumes: node `status`, `raw_output`, `report_content`.
- Consumes: system messages with `event_type` and `created_at`.

- [ ] Write failing tests for generating, review-without-adoption, failed, and lifecycle timeline states.
- [ ] Render explicit report-area state content without treating every empty report as missing.
- [ ] Render lifecycle messages as a compact local-time timeline separate from chat bubbles.
- [ ] Run focused component tests and confirm they pass.

### Task 3: Reliable copy with browser fallback

**Files:**
- Modify: `frontend/src/components/NodeChatDrawer.jsx`
- Test: `frontend/src/components/NodeChatDrawer.test.jsx`

**Interfaces:**
- Produces: `copyText(text: string): Promise<boolean>` behavior through the drawer action.

- [ ] Write a failing test where Clipboard API is unavailable and legacy copy succeeds.
- [ ] Implement Clipboard API first and `document.execCommand("copy")` fallback.
- [ ] Verify success and failure notifications.

### Task 4: Full verification

**Files:**
- Verify all changed backend and frontend files.

- [ ] Run targeted backend tests.
- [ ] Run all frontend tests.
- [ ] Run the frontend production build.
- [ ] Run `git diff --check` and inspect the final diff.
