---
status: approved
feature: requirement-stage-pipeline-execution
date: 2026-07-10
---

# Requirement Stage Pipeline Execution Design

## Goal

Requirement management must persist per-stage pipeline associations, execute the associated pipelines from the requirement list, show execution status, and pass requirement source material to each pipeline run.

## User-Facing Behavior

- The requirement pipeline page shows five fixed stages:
  - `analyze` 分析阶段
  - `design` 设计阶段
  - `execute` 执行阶段
  - `evaluate` 评估阶段
  - `archive` 归档阶段
- Associating a pipeline to any stage and saving persists the association.
- Re-entering the pipeline page reloads and displays saved stage associations.
- The requirement list has an `执行` action.
- Clicking `执行` checks the five stage associations:
  - if every stage is associated, execution starts immediately;
  - if one or more stages are not associated, the UI lists the missing stage names and asks whether to continue;
  - if the user confirms, only associated stages are executed and missing stages are skipped.
- The requirement list shows a pipeline execution status:
  - `未配置`: no stage pipeline association exists
  - `待执行`: at least one stage association exists but no run exists
  - `执行中`: latest requirement run set contains pending/running stages
  - `失败`: latest requirement run set contains failed/error stages
  - `已完成`: latest requirement run set completed successfully

## Data Model

Extend `requirements` with `stage_pipeline_ids`, a JSON object:

```json
{
  "analyze": 1,
  "design": 2,
  "execute": 3,
  "evaluate": 4,
  "archive": 5
}
```

Extend `pipeline_runs` with `trigger_context`, a JSON object. Requirement-triggered stage runs write:

```json
{
  "source": "requirement",
  "stage_id": "analyze",
  "stage_name": "分析阶段",
  "material_type": "prd",
  "material_value": "login-prd.docx"
}
```

For API requirements, `material_type` is `commit_id` and `material_value` is the commit ID.

## API

- `RequirementOut` includes `stage_pipeline_ids`, `stage_pipeline_names`, and `pipeline_status`.
- `PUT /api/projects/{pid}/requirements/{rid}/stage-pipelines` persists the full stage association map.
- `POST /api/projects/{pid}/requirements/{rid}/execute` starts runs for all associated stages and skips missing stages when requested.
- Existing single-pipeline bind endpoints remain for compatibility.

## Execution

Execution creates one `PipelineRun` per associated stage, in stage order. Conversation pipelines create pending stages and do not start the evaluator background task. Evaluator pipelines use existing `execute_run`.

## Testing

- Backend tests cover saving and reloading stage associations.
- Backend tests cover executing with skipped stages and material context.
- Backend tests cover requirement list status fields.
- Frontend build verifies UI changes compile.
