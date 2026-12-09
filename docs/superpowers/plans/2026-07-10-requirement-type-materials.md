# Requirement Type Materials Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add type-specific source material collection for requirements.

**Architecture:** Extend the existing requirement model and JSON CRUD contract with `type`, `prd_filename`, and `commit_id`. Keep UI changes inside the existing requirement dialog and table, using client-side file selection to persist PRD filename metadata.

**Tech Stack:** FastAPI, Pydantic, async SQLAlchemy, SQLite schema drift helpers, React, Vite.

## Global Constraints

- Preserve the existing requirement CRUD routes and project membership authorization.
- Use `功能需求` and `接口需求` as the persisted requirement type values.
- Functional requirements require PRD document metadata.
- API requirements require commit ID text.
- Do not add binary file storage in this change.

---

### Task 1: Backend Contract And Schema

**Files:**
- Modify: `backend/tests/test_requirements.py`
- Modify: `backend/tests/test_db_schema.py`
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/services/requirement_repository.py`
- Modify: `backend/app/routers/requirements.py`

**Interfaces:**
- Produces: requirement JSON fields `type: str`, `prd_filename: str | None`, `commit_id: str | None`.
- Produces: repository functions accepting and updating the same fields.

- [ ] Write failing API tests for functional and API requirement creation.
- [ ] Write failing validation tests for missing PRD filename and missing commit ID.
- [ ] Write failing schema test for the new requirement columns.
- [ ] Run focused tests and confirm they fail because fields/validation are missing.
- [ ] Add model columns and SQLite drift helper columns.
- [ ] Add Pydantic fields and validation in `RequirementIn` / `RequirementUpdate`.
- [ ] Update repository create/update field handling.
- [ ] Run focused backend tests and confirm they pass.

### Task 2: Frontend Requirement UI

**Files:**
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/index.css` if responsive table sizing needs adjustment.

**Interfaces:**
- Consumes: backend requirement JSON fields `type`, `prd_filename`, `commit_id`.
- Produces: create/update payloads with type-specific material fields.

- [ ] Add dialog state for requirement type, PRD file, PRD filename, and commit ID.
- [ ] Reset state on create and populate it on edit.
- [ ] Add client-side validation matching backend requirements.
- [ ] Add type selector and conditional material input.
- [ ] Add type/material columns in the requirement list.
- [ ] Make the project list entry button text/title clearly say it enters requirements.
- [ ] Run frontend build and fix compile issues.

### Task 3: Verification

**Files:**
- Read: `docs/superpowers/specs/2026-07-10-requirement-type-materials-design.md`
- Read: local git diff

**Interfaces:**
- Consumes: implementation from Tasks 1 and 2.

- [ ] Run focused backend tests for requirements and schema.
- [ ] Run frontend build.
- [ ] Review diff for unrelated churn.
- [ ] Report exact verification commands and outcomes.
