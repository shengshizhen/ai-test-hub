## Why

当前流水线阶段执行是"黑盒"——后台自动跑完 suite/case，用户只能被动看日志和结果。实际测试工作中，每个阶段（分析需求 → 设计方案 → 执行测试 → 评估结果 → 归档报告）都需要人来把关、调整和确认。将阶段执行改为对话驱动后，用户在每阶段都能与 AI 深度交互：上传 PRD、讨论方案、调整用例、审核产物，真正实现"人控 AI 辅助"的测试流水线。

## What Changes

- **BREAKING**：PipelineRunPage 从被动日志查看器重构为对话交互界面（旧评测型流水线保持原样，不 breaking）
- **新增**：RunStage 增加 `session_id`、`skill_used` 字段，状态扩展为 `pending → active → review → done`（含 `rejected → active` 打回路径）
- **新增**：阶段对话 API 组（start / chat / messages / submit-review / complete / reject / upload），复用 AgentCore SSE 流
- **新增**：Message 表增加 `node_id`（DAG 节点子步骤归属）和 `attachments`（JSON 附件列表）字段
- **新增**：StageChat、StageReviewPanel、StageStartCard、AttachmentBar 等前端对话组件
- **修改**：PipelineEditPage 节点属性交互从 `prompt()` 升级为属性面板（skill 下拉选 + label + description + timeout）
- **修改**：trigger_run 按 graph.nodes 类型自动路由——对话型节点走新对话模式，评测型节点走旧 execute_run
- **保留**：旧 execute_run 完整保留，`dataset/model/rule/run` 类型节点继续自动执行

## Capabilities

### New Capabilities

- `pipeline-stage-conversation`: 流水线阶段对话——1 阶段 1 Session，DAG 多节点映射为子步骤，支持手动启动、对话交互、产物审核、关卡流转
- `stage-artifact-review`: 阶段产物审核——submit-review 时扫描 workspace 目录生成产物清单，用户在 StageReviewPanel 中预览确认，支持打回修改闭环

### Modified Capabilities

- `pipeline-canvas`: GraphNode.data 扩展 `description` 和 `timeout_minutes` 字段；节点属性编辑从 prompt() 升级为属性面板
- `pipeline-execution-view`: PipelineRunPage 按 pipeline node type 自适应渲染——对话型展示 StageChat，评测型保持现有被动监控
- `skill-execution`: 阶段对话中 skill 激活机制——节点预设 skill，用户通过 `/other-skill` 切换，前端 SkillBadge 展示当前 skill 并支持下拉切换

## Impact

- **DB**：RunStage 表新增 2 列（session_id FK, skill_used VARCHAR）；Message 表新增 2 列（node_id VARCHAR, attachments TEXT/JSON）
- **后端**：新增 `routers/runs.py` 阶段对话子路由（~7 端点）；`run_repository.py` 新增 stage ↔ session 绑定 CRUD；`AgentCore` 复用不变
- **前端**：PipelineRunPage 全面重构（~800+ 行 → 多组件拆分）；PipelineEditPage 属性面板替换 `prompt()` 弹窗；新增 5+ 组件
- **不涉及**：Pipeline/graph 存储结构不变；session CRUD 路由不变；ChatPage 独立保留不受影响
