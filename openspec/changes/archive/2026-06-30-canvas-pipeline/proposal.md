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
