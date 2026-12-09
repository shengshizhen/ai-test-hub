# Comet Design Handoff

- Change: canvas-pipeline
- Phase: design
- Mode: compact
- Context hash: 9cb9eb5b16d17b60dd74d406101deb1b6828cc49ce539fcaf63f19f56a6abd45

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/canvas-pipeline/proposal.md

- Source: openspec/changes/canvas-pipeline/proposal.md
- Lines: 1-28
- SHA256: 9121fe91f202139fa6cd93c1adcc0eeb7f44997b41693ca8948aa31720aaf393

```md
## Why

requirement-management 补齐了需求 CRUD 和「测试流水线」按钮占位，但需求与评测流水线之间仍是断头路——需求无法触发 Run，Run 结果无法回写项目进度。本次 change 连接 Requirement 到 Pipeline/Run 评测闭环，让「需求→流水线→用例执行→结果回写」全链路打通。

## What Changes

- **Requirement↔Pipeline 1:1 绑定**：Requirement 新增 `pipeline_id` FK（可空），成员可从需求选择项目内 Pipeline 绑定；PipelineRun 新增 `requirement_id` FK（可空），反向追溯需求触发的 Run
- **前端「测试流水线」按钮激活**：需求行操作栏按钮从 disabled 占位变为可用，点击后若已绑定 Pipeline 则直接触发 Run；若未绑定则弹出 Pipeline 选择器；若项目无 Pipeline 则提示创建
- **Project.progress 自动计算**：项目进度取该项目**最近一次 Run 的 pass_rate**（不再固定为 0），Run 完成后自动更新
- **pending_defects 真实数据**：项目统计中的 pending_defects 改为该项目所有 fail + error 格数
- **需求的 Run 历史**：新增 API 端点查看某需求关联的所有 Run 历史及通过率

## Capabilities

### New Capabilities
- `requirement-pipeline`: Requirement 1:1 绑定 Pipeline，从需求触发 Run，Run 结果回写项目统计（progress + pending_defects）

### Modified Capabilities
- `test-evaluation`: PipelineRun 新增可选 `requirement_id` 字段；新增需求关联 Run 历史查询端点
- `project-management`: Project.progress 自动取最近 Run pass_rate；pending_defects 统计真实 fail+error 格数
- `pipeline-canvas`: 扩充 run 触发语义——支持从 requirement 触发（无需经过画布校验），Run 关联到 requirement

## Impact

- **后端**：`backend/app/db/models.py`（Requirement 新增 pipeline_id、PipelineRun 新增 requirement_id）、`backend/app/routers/requirements.py`（新增绑定/解绑/触发端点）、`backend/app/routers/runs.py`（修改触发逻辑支持 requirement_id）、`backend/app/routers/projects.py`（progress/pending_defects 真实计算）、`backend/app/services/` 相关 service
- **前端**：`frontend/src/pages/RequirementsPage.jsx`（「测试流水线」按钮激活 + Pipeline 选择器弹窗）、`frontend/src/pages/ProjectsPage.jsx`（progress 动态展示）、`frontend/src/api.js`（新增绑定/触发/查询方法）
- **数据库**：`requirements` 表新增 `pipeline_id` 列；`pipeline_runs` 表新增 `requirement_id` 列（均为可空 FK）
- **依赖**：无外部新依赖；依赖已归档的 requirement-management（Requirement 模型、requirements router、前端 RequirementsPage）
```

## openspec/changes/canvas-pipeline/design.md

- Source: openspec/changes/canvas-pipeline/design.md
- Lines: 1-60
- SHA256: 2622eda91581c399cd52969c13fc29e5691fbd41f843a74db2329f0568b57bbf

```md
## Context

requirement-management 已提供了 Requirement CRUD、前端需求管理页、以及「测试流水线」占位按钮（disabled）。pipeline-canvas + test-evaluation 已提供了 Pipeline/Run/RunResult 的完整执行链路。当前两者之间没有任何数据关联——Requirement 无法绑定 Pipeline，Run 不知自己因哪个需求而触发。Project.progress 始终为 0，pending_defects 硬编码为 0。

本 change 在两者之间建立桥梁，实现完整的「需求→流水线→用例执行→结果回写」闭环。

## Goals / Non-Goals

**Goals:**
- Requirement 1:1 绑定 Pipeline（`pipeline_id` FK）
- 从需求触发 Run（复用现有 Pipeline graph 解析 + 横评执行）
- PipelineRun 反向关联 Requirement（`requirement_id` FK）
- Project.progress 自动取最近一次 Run 的 pass_rate
- pending_defects 统计项目内所有 fail + error 格数
- 「测试流水线」按钮激活（含 Pipeline 选择器弹窗）
- 需求 Run 历史查询端点

**Non-Goals:**
- 不复活前端画布编辑器（保持 baseline-wip-intake 移除状态）
- 不自动驱动 Requirement.status（保持手动控制）
- 不新增 matcher 类型或 provider
- 不做需求导入/导出
- 不新增 Pipeline 创建前端界面（已有后端 API，前端创建留后续）

## Decisions

### 1. 数据关联：双向 FK 设计

| 模型 | 新增字段 | 说明 |
|------|---------|------|
| Requirement | `pipeline_id` FK → pipelines.id, nullable, SET NULL on delete | 1:1 绑定，Pipeline 删除时自动解绑 |
| PipelineRun | `requirement_id` FK → requirements.id, nullable, SET NULL on delete | 反向追溯，Requirement 删除时 Run 保留 |

**Rationale**: 双向 FK 允许两种查询路径——从需求查其 Run 历史（requirement_id 索引），以及从 Run 反查需求（pipeline_id 已在 Run 中）。`SET NULL` 确保 Pipeline/Requirement 删除不会级联删除 Run 记录。

### 2. Project.progress 计算时机

Run 完成后（status → done）由执行器在更新 `summary` 时同步更新 `Project.progress`。直接写入（不通过定时任务或查询聚合），保证 project.progress 与最近一次 Run 的 summary.pass_rate 一致。

**Rationale**: 同步更新简单可靠；SQLite 单写锁保证无并发竞争，无需缓存失效策略。

### 3. pending_defects 计算方式

每次请求 Project stats 时实时聚合查询：`SELECT COUNT(*) FROM run_results WHERE status IN ('fail', 'error') AND project_id = ? GROUP BY case_name, model_label`。不做缓存。

**Rationale**: pending_defects 查询频次低（仅在项目列表页加载时），实时查询保证准确性；后续如性能需要可加缓存。

### 4. 前端 Pipeline 选择器

复用现有项目内 Pipeline 列表 API（`GET /api/projects/{pid}/pipelines`），在需求行弹出 Modal 展示 Pipeline 列表（名称 + 节点摘要），选择后调用绑定 API 再触发 Run。

**Rationale**: 不新建专用选择器组件；Pipeline 列表 API 已存在且已过滤项目范围。

## Risks / Trade-offs

| Risk | Mitigation |
|------|-----------|
| Pipeline 删除后 Requirement 失去绑定，用户无感知 | Pipeline 删除前检查是否被 Requirement 引用，给出提示 |
| progress 仅取最近一次 Run 若最新 Run 仅部分用例，pass_rate 不代表全局质量 | 当前 Run 粒度下合理；后续可扩展为加权聚合 |
| pending_defects 实时聚合在大项目上可能慢 | 初期数据量小，暂不优化；后续可加索引或缓存 |
```

## openspec/changes/canvas-pipeline/tasks.md

- Source: openspec/changes/canvas-pipeline/tasks.md
- Lines: 1-36
- SHA256: 4db451f6d91c6fc593f0461fdfacf7a3d5915b48b37859b41ba82317d9f49a2b

```md
## 1. 数据模型增强

- [ ] 1.1 Requirement 新增 `pipeline_id` FK（nullable, ForeignKey("pipelines.id", ondelete="SET NULL")），更新 models.py
- [ ] 1.2 PipelineRun 新增 `requirement_id` FK（nullable, ForeignKey("requirements.id", ondelete="SET NULL")），更新 models.py
- [ ] 1.3 更新 Requirement Pydantic schema（RequirementOut 新增 pipeline_id 和 pipeline_name；新增 RequirementBindPipeline schema）
- [ ] 1.4 创建数据库迁移（ALTER TABLE requirements ADD COLUMN pipeline_id; ALTER TABLE pipeline_runs ADD COLUMN requirement_id）

## 2. 后端 API

- [ ] 2.1 新增 Requirement Pipeline 绑定/解绑端点：`PUT /api/projects/{pid}/requirements/{rid}/pipeline`（绑定），`DELETE /api/projects/{pid}/requirements/{rid}/pipeline`（解绑）
- [ ] 2.2 新增需求 Run 历史端点：`GET /api/projects/{pid}/requirements/{rid}/runs`（返回该需求关联的所有 PipelineRun，按时间倒序）
- [ ] 2.3 修改 Run 触发端点（`POST /api/projects/{pid}/runs`）支持可选 `requirement_id`：传入时从 Requirement 的 pipeline_id 获取 graph 并启动 Run
- [ ] 2.4 修改 Project stats 端点：`pending_defects` 改为真实查询（该项目 fail+error 格数）；`total_testcases` 保持现有语义
- [ ] 2.5 Run 完成后自动更新 Project.progress（在 run 执行器 summary 写入时同步更新）

## 3. 后端测试

- [ ] 3.1 测试 Requirement-Pipeline 绑定/解绑/更换绑定（含跨项目拒绝、Pipeline 不存在等边界）
- [ ] 3.2 测试从需求触发 Run（含 requirement_id 正确写入、未绑定 Pipeline 时报错）
- [ ] 3.3 测试需求 Run 历史端点（含空结果、排序、非成员 403）
- [ ] 3.4 测试 pending_defects 真实统计准确性
- [ ] 3.5 测试 Project.progress 自动更新（Run 完成前后 progress 变化）

## 4. 前端实现

- [ ] 4.1 RequirementsPage：「测试流水线」按钮从 disabled 改为可用；未绑定时弹出 Pipeline 选择器 Modal；已绑定直接触发 Run
- [ ] 4.2 Pipeline 选择器 Modal：调用 `GET /api/projects/{pid}/pipelines` 展示列表，选择后调用绑定 API + 触发 Run
- [ ] 4.3 项目无 Pipeline 时展示空状态提示，提供创建 Pipeline 引导
- [ ] 4.4 ProjectsPage：progress 进度条绑定真实数据（已由后端自动更新，前端直接展示 `project.progress`）
- [ ] 4.5 api.js 新增方法：`bindPipeline`、`unbindPipeline`、`getRequirementRuns`，修改 `triggerRun` 支持 `requirement_id`

## 5. 端到端验证

- [ ] 5.1 完整流程验证：需求绑定 Pipeline → 触发 Run → Run 完成 → progress 更新 → pending_defects 正确 → Run 历史可查
- [ ] 5.2 边界验证：未绑定触发、无 Pipeline 项目、跨项目操作 403
- [ ] 5.3 后端全量测试通过 + 前端 npm run build 通过
```

## openspec/changes/canvas-pipeline/specs/pipeline-canvas/spec.md

- Source: openspec/changes/canvas-pipeline/specs/pipeline-canvas/spec.md
- Lines: 1-17
- SHA256: a727bfe1677ddb7399ae09d741716116710f1e26a221fc86cadf650f1d4f49a7

```md
## MODIFIED Requirements

### Requirement: 从画布触发横评 run

<Run can now also be triggered from a Requirement, carrying requirement_id.>

#### Scenario: 从需求触发 Run 关联 Pipeline 与 Requirement
- **WHEN** 成员从 Requirement 页面触发 Run（非从画布界面）
- **THEN** Run 同时关联到该 Requirement 的绑定 Pipeline（pipeline_id）和 Requirement 自身（requirement_id）

### Requirement: 运行前结构校验

<Validation is bypassed when Run is triggered from a Requirement with a bound Pipeline — the Pipeline's pre-existing graph is already valid.>

#### Scenario: 从需求触发的 Run 免重复校验
- **WHEN** Run 从已绑定 Pipeline 的需求触发
- **THEN** 系统使用 Pipeline 已持久化的 graph，不重复运行结构校验（Pipeline 保存时已校验通过）
```

## openspec/changes/canvas-pipeline/specs/project-management/spec.md

- Source: openspec/changes/canvas-pipeline/specs/project-management/spec.md
- Lines: 1-21
- SHA256: bfe5541710304db2915f4724d1ecb4f0294b6a8e69aa613b70705a6a321eb972

```md
## MODIFIED Requirements

### Requirement: 项目容器与生命周期

<system SHALL now compute `progress` field automatically.>

#### Scenario: progress 自动取最近 Run 通过率
- **WHEN** 项目内任意 Run 完成后
- **THEN** 系统更新 Project.progress 为该 Run 的 pass_rate（0-100 整数）；若有多个 Run，取最近一次完成的

#### Scenario: 无 Run 时 progress 为 0
- **WHEN** 项目尚未执行过任何 Run
- **THEN** Project.progress = 0

### Requirement: 项目统计看板

<The pending_defects field in ProjectStatsOut SHALL reflect real data.>

#### Scenario: pending_defects 统计真实失败格数
- **WHEN** 请求全局项目统计
- **THEN** pending_defects = 所有项目各自最新 Run 的 fail + error 格数之和（全局聚合；项目无 Run 则该 project 贡献 0）
```

## openspec/changes/canvas-pipeline/specs/requirement-pipeline/spec.md

- Source: openspec/changes/canvas-pipeline/specs/requirement-pipeline/spec.md
- Lines: 1-49
- SHA256: b23eaf2def79adc328a2d1bac934f0a015ef9bb10d2508195e81f86c6a83c140

```md
## ADDED Requirements

### Requirement: Requirement 与 Pipeline 1:1 绑定

系统 SHALL 允许项目成员将 Requirement 绑定到一个项目内 Pipeline（1:1）；绑定 SHALL 持久化在 Requirement 的 `pipeline_id` 字段；成员 SHALL 可更换绑定（重新选择 Pipeline）或解除绑定（设为空）；绑定操作 SHALL 校验 Pipeline 属于同一项目。

#### Scenario: 绑定 Requirement 到 Pipeline
- **WHEN** 项目成员将 Requirement 绑定到同一项目内的某个 Pipeline
- **THEN** Requirement.pipeline_id 更新为该 Pipeline ID，后续可从该需求触发 Run

#### Scenario: 更换绑定
- **WHEN** 已绑定的 Requirement 重新选择另一个 Pipeline 绑定
- **THEN** pipeline_id 更新为新 Pipeline ID

#### Scenario: 解除绑定
- **WHEN** 成员解除 Requirement 的 Pipeline 绑定
- **THEN** pipeline_id 置为空，该需求不再关联任何 Pipeline

#### Scenario: 跨项目绑定被拒
- **WHEN** 成员尝试将 Requirement 绑定到其他项目的 Pipeline
- **THEN** 系统拒绝（403 / 不泄露 Pipeline 存在性）

### Requirement: 从 Requirement 触发 Run

系统 SHALL 允许项目成员从已绑定 Pipeline 的 Requirement 触发横评 Run；触发时系统 SHALL 解析 Pipeline 的 graph 获取 dataset/model/rule 节点并执行横评 Run（复用 test-evaluation 执行逻辑）；触发的 Run SHALL 关联到该 Requirement（`requirement_id`）和 Pipeline（`pipeline_id`）；若 Requirement 未绑定 Pipeline SHALL 提示先选择 Pipeline。

#### Scenario: 从已绑定需求触发 Run
- **WHEN** 成员在已绑定 Pipeline 的 Requirement 上点击「测试流水线」→ 确认触发
- **THEN** 系统解析 Pipeline graph，启动横评 Run，返回 run 标识，Run 关联到该 Requirement

#### Scenario: 未绑定需求触发时选择 Pipeline
- **WHEN** 成员在未绑定 Pipeline 的 Requirement 上点击「测试流水线」
- **THEN** 系统弹出该项目 Pipeline 列表供选择；选择后绑定并触发 Run

#### Scenario: 项目无 Pipeline 时提示
- **WHEN** 成员在未绑定的 Requirement 上点击「测试流水线」且项目无 Pipeline
- **THEN** 系统提示「暂无流水线，请先创建」并提供创建入口

### Requirement: 需求 Run 历史

系统 SHALL 提供 API 查询某 Requirement 关联的所有 Run 历史（按时间倒序），每个 Run 包含状态、通过率、触发时间、关联 Pipeline 名称；前端需求详情可查看关联 Run 列表。

#### Scenario: 查看需求 Run 历史
- **WHEN** 成员请求某 Requirement 的 Run 历史
- **THEN** 系统返回该 Requirement 关联的所有 Run（含 status/pass_rate/created_at/pipeline_name）

#### Scenario: 非成员被拒
- **WHEN** 非项目成员请求需求的 Run 历史
- **THEN** 系统返回 403
```

## openspec/changes/canvas-pipeline/specs/test-evaluation/spec.md

- Source: openspec/changes/canvas-pipeline/specs/test-evaluation/spec.md
- Lines: 1-25
- SHA256: 3e275f8f4bfa9966247892eb2bd24f8f5c9dcbb9e9f17b28e706597399c39581

```md
## MODIFIED Requirements

### Requirement: 横评 run 执行

<insert after="一次 run SHALL 对一个用例集与一组受测模型...">
Run SHALL 可选关联一个 Requirement（通过 `requirement_id` 字段）；若从 Requirement 触发，requirement_id SHALL 指向该 Requirement。
</insert>

#### Scenario: 需求触发的 Run 关联 Requirement
- **WHEN** 成员从 Requirement 触发横评 Run
- **THEN** Run 的 requirement_id 指向该 Requirement，pipeline_id 指向绑定的 Pipeline

## ADDED Requirements

### Requirement: 需求关联 Run 历史端点

系统 SHALL 提供 `GET /api/projects/{pid}/requirements/{rid}/runs` 端点，返回该需求关联的所有 PipelineRun（按时间倒序），每个 Run 包含 id、status、summary（含 pass_rate）、pipeline_name、created_at。

#### Scenario: 查询需求关联 Run 列表
- **WHEN** 项目成员请求某 Requirement 的 Run 列表
- **THEN** 系统按时间倒序返回所有 requirement_id 匹配的 PipelineRun

#### Scenario: 空结果
- **WHEN** Requirement 尚未触发过任何 Run
- **THEN** 系统返回空列表 200
```

