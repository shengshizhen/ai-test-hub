# Canvas-Pipeline Tasks

> Change: canvas-pipeline — Requirement-to-Pipeline bridge

## Task 1: Data Model, Migration, and Pydantic Schemas
- [x] Add pipeline_id FK to Requirement model
- [x] Add requirement_id FK to PipelineRun model
- [x] Add migration functions in session.py (_ensure_requirements_pipeline_id, _ensure_pipeline_runs_requirement_id)
- [x] Update RequirementOut schema (pipeline_id, pipeline_name, async from_model)
- [x] Add RequirementBindPipeline schema
- [x] Update RunTriggerIn (requirement_id + validator)
- [x] Update RunDetailOut (requirement_id in from_model)
- [x] Verify models load
- [x] Commit: fbc04ed

## Task 2: _summarize() pass_rate
- [x] Add pass_rate to _summarize totals and per-model buckets
- [x] Add pass_rate to _empty_summary
- [x] Commit: b3347d9

## Task 3: create_run() + mark_done() requirement_id + progress sync
- [x] Add requirement_id param to create_run()
- [x] Sync Project.progress in mark_done()
- [x] Commit: e79f972

## Task 4: Bind/Unbind + Run History Endpoints
- [x] Update list/get/create/update requirements to use async from_model
- [x] Add bind endpoint (PUT /requirements/{rid}/pipeline)
- [x] Add unbind endpoint (DELETE /requirements/{rid}/pipeline, 204 idempotent)
- [x] Add run history endpoint (GET /requirements/{rid}/runs)
- [x] Add RequirementRunOut schema
- [x] Commit: fa5afda

## Task 5: trigger_run() requirement_id Resolution
- [x] Add requirement_id resolution logic (requirement_id only, or requirement_id + pipeline_id)
- [x] 400 if unbounded, 403 cross-project
- [x] Pass requirement_id to create_run()
- [x] Commit: c5c969f

## Task 6: pending_defects Real Query + Pipeline Delete Guard
- [x] Replace pending_defects=0 with real aggregation
- [x] Add Pipeline delete 409 guard (check Requirement references)
- [x] Commit: d9cbc4c

## Task 7: Backend Integration Tests
- [x] 3.1 Bind/unbind tests (success, rebind, cross-project 404, nonexistent 404, cross-project rid 403)
- [x] 3.2 Requirement-triggered Run tests (success, unbind 400, cross-project 403, explicit pipeline_id)
- [x] 3.3 Run history tests (sorted desc, empty list, non-member 403)
- [x] 3.4 pending_defects tests (no runs, aggregated across projects)
- [x] 3.5 Project.progress tests (run complete sync, Pipeline delete 409, ok after unbind)
- [x] Full suite regression check
- [x] Commit: e9ff41e

## Task 8: Frontend api.js — New API Methods
- [x] Add listPipelines to api.js
- [x] Add bindPipeline to requirementsApi
- [x] Add unbindPipeline to requirementsApi
- [x] Add getRuns to requirementsApi
- [x] Commit: 3bc2dc9

## Task 9: Frontend RequirementsPage — Button Activation + Pipeline Selector Modal
- [x] Add pipeline modal state variables
- [x] Add fetchPipelines function
- [x] Add handleTestPipeline (3 states: no pipeline, unbound, bound)
- [x] Add triggerRunForReq function
- [x] Add handlePipelineSelect (bind + trigger flow)
- [x] Replace disabled button with active button
- [x] Add Pipeline Selector Modal JSX
- [x] Frontend build verification
- [x] Commit: 5e08104

## Task 10: End-to-End Verification
- [x] Run full backend test suite (427 passed, 0 failed)
- [x] Run frontend build (SUCCESS)
- [x] Verify commit chain (9 commits present and in order)
- [x] Commit final verification
