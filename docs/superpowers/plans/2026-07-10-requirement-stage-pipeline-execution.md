# Requirement Stage Pipeline Execution Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Persist per-stage requirement pipeline associations and execute associated stages from the requirement list.

**Architecture:** Store stage associations on `Requirement.stage_pipeline_ids` and per-run execution metadata on `PipelineRun.trigger_context`. Add requirement-scoped endpoints for saving associations and executing associated stages, while keeping legacy single-pipeline binding endpoints.

**Tech Stack:** FastAPI, Pydantic, async SQLAlchemy, SQLite/MySQL schema drift helpers, React, Vite.

## Global Constraints

- Stage ids are exactly `analyze`, `design`, `execute`, `evaluate`, `archive`.
- Missing stage associations can be skipped only after explicit user confirmation.
- Requirement material passed to runs is `prd_filename` for functional requirements and `commit_id` for API requirements.
- Existing single `pipeline_id` requirement binding remains backward compatible.

---

### Task 1: Backend Stage Associations

**Files:**
- Modify: `backend/tests/test_requirement_pipeline.py`
- Modify: `backend/tests/test_db_schema.py`
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/routers/requirements.py`

**Interfaces:**
- Produces: `RequirementOut.stage_pipeline_ids: dict[str, int]`
- Produces: `RequirementOut.stage_pipeline_names: dict[str, str]`
- Produces: `PUT /requirements/{rid}/stage-pipelines`

- [ ] Add failing tests for saving stage associations and reading them back.
- [ ] Add schema test for `requirements.stage_pipeline_ids`.
- [ ] Implement model column and SQLite/MySQL drift helpers.
- [ ] Implement request/response schemas and endpoint validation.
- [ ] Run focused tests.

### Task 2: Backend Requirement Execution

**Files:**
- Modify: `backend/tests/test_requirement_pipeline.py`
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/services/run_repository.py`
- Modify: `backend/app/routers/requirements.py`
- Modify: `backend/app/routers/runs.py` if shared trigger context serialization is needed.

**Interfaces:**
- Produces: `PipelineRun.trigger_context: dict`
- Produces: `POST /requirements/{rid}/execute`
- Produces: `RequirementOut.pipeline_status: str`

- [ ] Add failing tests for execution with missing stages skipped.
- [ ] Add failing tests for PRD/commit ID material in run trigger context.
- [ ] Add schema test for `pipeline_runs.trigger_context`.
- [ ] Implement model column and drift helpers.
- [ ] Extend `run_repository.create_run` to accept `trigger_context`.
- [ ] Implement requirement execution endpoint.
- [ ] Implement pipeline status calculation for requirement output.
- [ ] Run focused tests.

### Task 3: Frontend UI

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/PipelineOrchestrationPage.jsx`
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/components/StatusBadge.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes: `RequirementOut.stage_pipeline_ids`, `stage_pipeline_names`, `pipeline_status`
- Calls: `requirementsApi.saveStagePipelines(pid, rid, map)`
- Calls: `requirementsApi.execute(pid, rid, {skip_missing})`

- [ ] Load saved stage associations into the orchestration page.
- [ ] Save associations through the backend endpoint.
- [ ] Replace old list action with `编排` and `执行`.
- [ ] On execute, confirm when stages are missing and skip them if confirmed.
- [ ] Show pipeline status in the requirement list.
- [ ] Run frontend build.

### Task 4: Verification

**Files:**
- Read: local git diff

**Interfaces:**
- Consumes: Tasks 1-3.

- [ ] Run requirement pipeline tests.
- [ ] Run db schema/session tests.
- [ ] Run frontend build.
- [ ] Run `git diff --check`.
