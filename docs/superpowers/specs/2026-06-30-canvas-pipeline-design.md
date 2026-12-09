---
comet_change: canvas-pipeline
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-30-canvas-pipeline
status: final
---

# Canvas-Pipeline 技术设计

## 1. 架构总览

```
┌──────────────────────────────────────────────────────────────────┐
│                      CANVAS-PIPELINE DATA FLOW                    │
└──────────────────────────────────────────────────────────────────┘

需求管理页                     RunsPage（?rid=xxx 详情视图）
┌──────────┐                ┌─────────────────────────┐
│ 需求列表  │  点击测试流水线  │  status: pending→running→done │
│ RZ-00001 │──────────────▶│  结果矩阵（用例×模型）      │
│ RZ-00002 │                │  summary（per_model + totals）│
└──────────┘                └─────────────────────────┘
     │                              │
     │ 1. 绑定 Pipeline (PUT)       │ 4. 轮询 status (1.5s)
     │ 2. POST /runs {requirement_id}│    GET /runs/:rid
     ▼                              ▼
┌──────────────────────────────────────────────────────┐
│                    BACKEND                            │
│  trigger_run()                                       │
│    ├─ requirement_id? → resolve pipeline_id          │
│    ├─ create_run(requirement_id=...)                 │
│    └─ asyncio.create_task(execute_run(...))          │
│  execute_run() → _summarize() → mark_done()          │
│    │                 │            │                   │
│    │                 │            └─ Project.progress = pass_rate │
│    │                 └─ totals.pass_rate 新增         │
│    └─ 逐格执行 (不变)                                  │
│  GET /api/projects/stats                             │
│    └─ pending_defects = 所有项目最新 Run fail+error   │
└──────────────────────────────────────────────────────┘
```

## 2. 数据模型变更

### 2.1 Requirement 新增 pipeline_id

```python
# backend/app/db/models.py
class Requirement(Base):
    # ...existing fields...
    pipeline_id: Mapped[int | None] = mapped_column(
        ForeignKey("pipelines.id", ondelete="SET NULL"), nullable=True
    )
```

### 2.2 PipelineRun 新增 requirement_id

```python
# backend/app/db/models.py
class PipelineRun(Base):
    # ...existing fields...
    requirement_id: Mapped[int | None] = mapped_column(
        ForeignKey("requirements.id", ondelete="SET NULL"), nullable=True
    )
```

### 2.3 Migration

```sql
ALTER TABLE requirements ADD COLUMN pipeline_id INTEGER
    REFERENCES pipelines(id) ON DELETE SET NULL;
ALTER TABLE pipeline_runs ADD COLUMN requirement_id INTEGER
    REFERENCES requirements(id) ON DELETE SET NULL;
```

### 2.4 删除语义

- Pipeline 被删 → Requirement.pipeline_id = NULL（自动解绑）
- Requirement 被删 → PipelineRun.requirement_id = NULL（Run 保留，可追溯）
- Pipeline 删除前检查 → 若被任何 Requirement 引用 → 409 Conflict

## 3. 后端变更

### 3.1 `_summarize()` — 新增 totals.pass_rate

文件: `backend/app/services/run_executor.py`

```python
def _summarize(results: list[RunResult]) -> dict:
    # ... existing logic unchanged ...
    totals["pass_rate"] = totals["pass"] / totals["total"] if totals["total"] else 0.0
    return {"per_model": per_model, "totals": totals}
```

`_empty_summary()` 的 totals 同步加上 `"pass_rate": 0.0`。

### 3.2 `mark_done()` — 同步更新 Project.progress

文件: `backend/app/services/run_repository.py`

```python
async def mark_done(db, run_id, summary):
    run = await db.get(PipelineRun, run_id)
    if run is None:
        return
    run.status = "done"
    run.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
    run.summary = summary

    # 同步更新 Project.progress
    pass_rate = summary.get("totals", {}).get("pass_rate", 0.0)
    project = await db.get(Project, run.project_id)
    if project is not None:
        project.progress = int(pass_rate * 100)

    await db.commit()
```

`pass_rate` 是 0.0–1.0 浮点数，`Project.progress` 是 0–100 整数。SQLite 单写锁保证无并发竞争。

### 3.3 `create_run()` — 接受 requirement_id

文件: `backend/app/services/run_repository.py`

```python
async def create_run(db, *, project_id, pipeline_id, suite_id,
                     model_config_ids, requirement_id=None) -> PipelineRun:
    run = PipelineRun(
        project_id=project_id,
        pipeline_id=pipeline_id,
        suite_id=suite_id,
        model_config_ids=list(model_config_ids),
        requirement_id=requirement_id,
        summary={},
    )
    # ...commit + refresh...
```

### 3.4 `trigger_run()` — 支持 requirement_id

文件: `backend/app/routers/runs.py`

两种路径:
1. **显式传入** `{requirement_id, pipeline_id}` — requirement_id 透传到 create_run
2. **仅传入** `{requirement_id}` — 从 Requirement 读取 pipeline_id，解析 graph 后触发

路径 2 校验:
- Requirement 不存在/属他项目 → 403 抗枚举
- pipeline_id 为 None → 400 "该需求未绑定流水线，请先绑定"
- pipeline_id 有效 → 走画布形态流程（validate + parse + create_run + execute）

`RunTriggerIn` Pydantic schema 新增可选字段 `requirement_id: int | None`。

### 3.5 新端点：Pipeline 绑定/解绑

文件: `backend/app/routers/requirements.py`

| 方法 | 路径 | 说明 |
|------|------|------|
| `PUT` | `/api/projects/{pid}/requirements/{rid}/pipeline` | 绑定/更换绑定，body: `{pipeline_id}` |
| `DELETE` | `/api/projects/{pid}/requirements/{rid}/pipeline` | 解绑，幂等返回 204 |

Body schema: `RequirementBindPipeline { pipeline_id: int }`

校验:
- Pipeline 必须属同一 project（跨项目 → 403 抗枚举）
- Pipeline 不存在 → 404

### 3.6 新端点：需求 Run 历史

文件: `backend/app/routers/requirements.py`

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/projects/{pid}/requirements/{rid}/runs` | 按时间倒序返回 PipelineRun 列表 |

返回字段: `id, status, summary, pipeline_name, started_at, finished_at`

### 3.7 pending_defects 真实数据

文件: `backend/app/routers/projects.py`

```python
# 替换 pending_defects=0
# 全局聚合：每个项目最新 Run 的 fail+error 格数之和
pending_total = 0
all_projects = await db.execute(select(Project.id))
pids = [row[0] for row in all_projects]
for pid in pids:
    latest_run = await db.scalar(
        select(PipelineRun.id)
        .where(PipelineRun.project_id == pid)
        .order_by(PipelineRun.id.desc())
        .limit(1)
    )
    if latest_run:
        count = await db.scalar(
            select(func.count())
            .select_from(RunResult)
            .where(RunResult.run_id == latest_run)
            .where(RunResult.status.in_(["fail", "error"]))
        )
        pending_total += (count or 0)
```

### 3.8 Pydantic Schema 变更

| Schema | 新增字段 | 类型 |
|--------|---------|------|
| `RequirementOut` | `pipeline_id` | `int \| None` |
| `RequirementOut` | `pipeline_name` | `str \| None` |
| `RunTriggerIn` | `requirement_id` | `int \| None` |
| `RunDetailOut` | `requirement_id` | `int \| None` |

`RequirementOut.from_model()` 需 JOIN Pipeline.name 填充 `pipeline_name`。

## 4. 前端变更

### 4.1 RequirementsPage — 按钮三态

文件: `frontend/src/pages/RequirementsPage.jsx`

```
需求行操作区:
  ┌──────────────────────────────────────────┐
  │ [编辑] [删除] [测试流水线]                │
  └──────────────────────────────────────────┘

  ① pipeline_id === null 且项目无 Pipeline
     → 按钮 disabled，tooltip "请先创建流水线"

  ② pipeline_id === null 且项目有 Pipeline
     → 按钮可用，点击弹出 Pipeline 选择器 Modal

  ③ pipeline_id 不为 null
     → 按钮可用，tooltip "运行测试流水线"
     → 点击 → POST /runs {requirement_id}
     → 成功 → navigate(`/runs?rid=${run_id}`)
```

### 4.2 Pipeline 选择器 Modal

- 调用 `GET /api/projects/{pid}/pipelines` 获取列表
- 每项展示: Pipeline 名称 + 节点摘要
- 选中后确认流程: `PUT bindPipeline` → `POST triggerRun` → navigate
- 失败时 toast 错误，不关闭 Modal

### 4.3 api.js 新增方法

```javascript
// requirementsApi 新增
bindPipeline: (pid, rid, pipelineId) =>
  request("PUT", `/projects/${pid}/requirements/${rid}/pipeline`,
    { body: { pipeline_id: pipelineId } }),
unbindPipeline: (pid, rid) =>
  request("DELETE", `/projects/${pid}/requirements/${rid}/pipeline`),
getRuns: (pid, rid) =>
  request("GET", `/projects/${pid}/requirements/${rid}/runs`),
```

`triggerRun` 的 body 支持 `{requirement_id}` 或 `{requirement_id, pipeline_id}`。

### 4.4 ProjectsPage — progress

`project.progress` 已在后端同步更新，前端直接展示，无需额外请求。

## 5. 边界条件

| 场景 | 行为 |
|------|------|
| Pipeline 被删 | Requirement.pipeline_id → NULL（SET NULL）；PipelineRun.pipeline_id → NULL（已有行为） |
| Pipeline 删除前 | 检查 Requirement 引用 → 409 "该流水线被 N 个需求绑定，请先解绑" |
| Requirement 被删 | PipelineRun.requirement_id → NULL（SET NULL），RunResult 不受影响 |
| Pipeline 属他项目 | 绑定拒绝 403；Run 触发 parse_graph → 403 |
| 未绑定触发 Run | 400 "该需求未绑定流水线，请先绑定" |
| 空 suite/config | execute_run 已有短路 → 空 summary，progress = 0 |
| 并发触发同一 Pipeline | SQLite serialized writes → 后完成的 Run 最终覆盖 progress |
| 更换绑定后再触发 | PUT 覆盖 pipeline_id；旧 Run 保留历史，requirement_id 不变 |

## 6. 测试策略

### 后端（pytest + httpx ASGITransport）

| # | 测试 | 覆盖 |
|---|------|------|
| 3.1 | Pipeline 绑定/解绑 | 正常绑定、更换、解绑；跨项目 403；Pipeline 不存在 404；幂等解绑 204 |
| 3.2 | 需求触发 Run | requirement_id 正确写入；未绑定 400；需求不存在/属他项目 403 |
| 3.3 | Run 历史端点 | 正常返回(时间倒序)；空结果 200 []；非成员 403 |
| 3.4 | pending_defects | 单项目准确；多项目聚合正确；无 Run 返回 0 |
| 3.5 | Project.progress | Run 完成 progress = int(pass_rate*100)；无 Run 时 0；多次更新取最新 |

### 前端

- 完整流程 E2E 手动验证 (task 5.1–5.3)
- `npm run build` 通过

## 7. Spec Patch

| Delta Spec | 变更 | 原因 |
|-----------|------|------|
| `specs/project-management/spec.md` | pending_defects 语义修正为全局聚合 | API 是全局端点，非 per-project |

对应 scenario 更新:

> pending_defects = 所有项目各自最新 Run 的 fail+error 格数之和（全局聚合）
