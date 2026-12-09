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
