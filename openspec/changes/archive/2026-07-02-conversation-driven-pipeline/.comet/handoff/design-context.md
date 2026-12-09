# Comet Design Handoff

- Change: conversation-driven-pipeline
- Phase: design
- Mode: compact
- Context hash: 4fee152ea54fb7eeba497618879429e0c5cd1c514483fbd7776d4b052b4db98b

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/conversation-driven-pipeline/proposal.md

- Source: openspec/changes/conversation-driven-pipeline/proposal.md
- Lines: 1-34
- SHA256: 4d93b7fa4994c7d60fa9a8cb7eb49b12f7be112298b8e16c352c0df74c87defe

```md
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
```

## openspec/changes/conversation-driven-pipeline/design.md

- Source: openspec/changes/conversation-driven-pipeline/design.md
- Lines: 1-173
- SHA256: 102fa7fe9a3105df185799cbdeef44ce0bc065d5c109bff624ea5b300990df4b

[TRUNCATED]

```md
## Context

当前 AItesthub 流水线系统由两部分组成：

1. **DAG 画布**（PipelineEditPage）：用户拖拽节点、连线，每个节点可绑定 skill、设置 label。节点类型包括 `requirement-analysis`、`plan-design`、`case-design`、`code-analysis`、`test-execution`、`regression-test`、`defect-submit`、`report-gen` 8 种对话型 + `dataset`、`model`、`rule`、`run` 4 种评测型。

2. **运行监控**（PipelineRunPage）：触发后创建 5 个固定阶段（analyze → design → execute → evaluate → archive），评测型通过 `execute_run` 后台自动执行 suite/case 并写 RunResult；对话型节点目前无对应执行逻辑。

3. **对话系统**（ChatPage + AgentCore + sessions API）：已有完整的 SSE 流式对话、skill 激活、附件上传（图片 + workspace 文件）、消息持久化能力。

本次变更将 RunStage 与 Session 桥接，让每个阶段成为一个独立的对话会话，把 AgentCore 的对话能力注入流水线执行链路。

## Goals / Non-Goals

**Goals:**
- RunStage ↔ Session 1:1 绑定，每个阶段成为独立对话
- 阶段状态机：pending → active → review → done（含 rejected → active 打回）
- DAG 同一阶段内多节点映射为 Message.node_id 子步骤
- 节点属性面板替代 prompt() 弹窗
- trigger_run 按节点类型自动路由（对话型 vs 评测型）
- submit-review 时扫描 workspace 目录写入 stage.artifacts

**Non-Goals:**
- 不改变五阶段固定模型
- 不删除旧 execute_run 和评测型流水线
- 不改变 DAG 画布核心交互（拖拽/连线/删除）
- 不支持阶段并行执行（v1 严格顺序）
- 不支持多用户协作

## Decisions

### D1: RunStage 状态机

```
pending ──[start]──▶ active ──[submit-review]──▶ review
                       ▲                          │
                       │                          ├──[complete]──▶ done
                       │                          │
                       └──[reject]────────────────┘
```

- `pending`：create_run_stages() 初始状态
- `active`：POST .../start 创建 Session 后；rejected 打回时也回到此状态
- `review`：POST .../submit-review 后，产物已冻结
- `done`：POST .../complete 后，不可逆

选择理由：比最初提议的 `pending → active → review → done` + 单独 `rejected` 更简洁——rejected 本质是回到 active 继续对话，不需要持久化中间态。打回操作记录在 `stage.log` 中即可。

### D2: 阶段内多 DAG 节点映射（子步骤方案）

同一阶段可能包含多个 DAG 节点（如 design 阶段有"方案设计"和"用例设计"两个节点）。每个节点有自己的 skill、label、description。

方案选择：**消息级 node_id 标记**

```
Message 表新增 node_id VARCHAR(64) NULLABLE
  → 每条消息可标记属于哪个 DAG 节点
  → NULL 表示阶段级消息（如系统消息、阶段启动通知）

前端标签页切换：
  GET /messages?node_id=n123 → 过滤该子步骤的消息
  POST /chat body: {content, node_id: "n123"} → 激活该节点的 skill

AgentCore 上下文注入：
  _build_user_turn 时，根据 node_id 查找对应 GraphNode.data.skill
  通过 /skill 激活语法注入当前节点的 skill
```

备选方案对比：

| 方案 | 优点 | 缺点 |
|------|------|------|
| **1 Session 1 Node**（阶段内多个 Session） | 数据模型简单 | 需要改 RunStage 1:N session_id，阶段审核需聚合多个 Session 产物 |
| **无 node_id，纯对话标记** | 无 DB 变更 | 消息无法精确归属，切换子步骤时上下文丢失 |
| **✅ node_id 标记**（选择） | 1 Session 1 阶段对齐；DB 变更最小；前后端均简单 | 同一 Session 内不同 node 消息混排时需过滤 |

### D3: 节点类型识别与双模式路由

trigger_run 中按 graph.nodes 自动判定执行模式：

```

Full source: openspec/changes/conversation-driven-pipeline/design.md

## openspec/changes/conversation-driven-pipeline/tasks.md

- Source: openspec/changes/conversation-driven-pipeline/tasks.md
- Lines: 1-73
- SHA256: 74d70dc6ae23c9d4ba253d3284185fc470241325a930764b4029115f68742d44

```md
## 1. 数据层变更 (DB + Models)

- [ ] 1.1 RunStage 模型扩展：新增 `session_id`（FK → sessions.id, NULLABLE）、`skill_used`（VARCHAR 32, NULLABLE）
- [ ] 1.2 Message 模型扩展：新增 `node_id`（VARCHAR 64, NULLABLE）、`attachments`（TEXT, NULLABLE, 存 JSON 数组）
- [ ] 1.3 DB migration：生成并执行 ALTER TABLE（run_stages 2 列 + messages 2 列，全部 NULLABLE）
- [ ] 1.4 RunStage status 软约束更新：文档化新状态值 `pending/active/review/done`（替换旧 `pending/running/done/failed`）

## 2. Repository 层扩展

- [ ] 2.1 run_repository 新增 `start_stage(run_id, stage_name, session_id, skill)`：更新 status=active、session_id、skill_used、started_at
- [ ] 2.2 run_repository 新增 `review_stage(run_id, stage_name)`：更新 status=review
- [ ] 2.3 run_repository 新增 `complete_stage(run_id, stage_name)`：更新 status=done、finished_at
- [ ] 2.4 run_repository 新增 `reject_stage(run_id, stage_name)`：更新 status=active（保留 session_id）
- [ ] 2.5 run_repository 新增 `get_stage_by_name(run_id, stage_name, project_id)`：按阶段名 + project 作用域查询
- [ ] 2.6 session_repository 新增按 session_id 批量获取消息时支持 node_id 过滤

## 3. 阶段对话 API

- [ ] 3.1 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/start`：校验前置阶段 done → 创建 Session → 绑定 RunStage(session_id, status=active, skill_used)
- [ ] 3.2 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/chat`：SSE 流式端点，复用 AgentCore + skill 上下文注入 + node_id 归属 + 阶段 system prompt 叠加
- [ ] 3.3 GET `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/messages`：返回阶段 Session 消息列表，支持 `?node_id=` 过滤
- [ ] 3.4 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/submit-review`：扫描 workspace 目录 → 写入 stage.artifacts → status=review
- [ ] 3.5 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/complete`：校验 status=review → status=done + finished_at
- [ ] 3.6 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/reject`：校验 status=review → status=active（保留 session_id + 消息历史）
- [ ] 3.7 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/upload`：上传附件到 workspace/{run_id}/{stage_name}/（复用现有 upload 逻辑 + project 隔离）

## 4. trigger_run 双模式路由

- [ ] 4.1 新增 `is_conversation_pipeline(graph)` 判断函数：检测 nodes 是否包含对话型节点类型
- [ ] 4.2 trigger_run 改造：对话型流水线仅建 RunStage(pending) 不调 execute_run；评测型保持现有 asyncio.create_task(execute_run(...))
- [ ] 4.3 对话型流水线触发后前端跳转到 PipelineRunPage（而非旧 runs 列表页）

## 5. 前端：PipelineEditPage 节点属性面板

- [ ] 5.1 移除 handleNodeDoubleClick 中的 `window.prompt()` 逻辑
- [ ] 5.2 新增 PropertyPanel 组件（右侧面板）：Skill 下拉选择（调用 GET /api/skills 获取列表）、Label 文本输入、Description 文本域、Timeout 整数输入、删除节点按钮
- [ ] 5.3 handleNodeClick 时在画布右侧展示 PropertyPanel，同步更新 nodes state
- [ ] 5.4 handleCanvasDrop 新节点时 data 包含 `{skill: "", label: "", description: "", timeout_minutes: null}`

## 6. 前端：PipelineRunPage 双模式自适应

- [ ] 6.1 新增 `isConversationMode(graph)` 判断逻辑（检测 graph.nodes 类型）
- [ ] 6.2 RunSummaryBar 增强：新增对话轮次/产物数量摘要（对话模式）或保持旧格式（评测模式）
- [ ] 6.3 StageBar 状态色扩展：新增 active（蓝色）、review（黄色）状态色 + 状态文本映射
- [ ] 6.4 条件渲染：对话模式加载 StageStartCard/StageChat/StageReviewPanel/StageSummary；评测模式加载旧 StageDetail

## 7. 前端：StageChat 对话组件

- [ ] 7.1 StageChat 组件骨架：复用 ChatPage 的 SSE streaming 模式 + Markdown 渲染 + 消息气泡
- [ ] 7.2 SkillBadge 组件：展示当前激活 skill 名称 + 下拉切换按钮（/other-skill 语法）
- [ ] 7.3 子步骤标签页：当阶段内有多个 DAG 节点时，渲染子步骤标签页，切换时按 node_id 过滤消息 + 切换 skill
- [ ] 7.4 AttachmentBar 组件：新建附件上传区域，支持拖拽 + [📄MD] [📊CSV] [📋JSON] [📊Excel] [🔗URL] 类型按钮
- [ ] 7.5 ChatInput 组件：textarea + Enter 发送 + 附件列表展示（已附加文件 + 删除按钮）
- [ ] 7.6 URL 粘贴识别：输入框中自动识别 http(s):// 前缀并提示"添加为 URL 附件"

## 8. 前端：StageStartCard / StageReviewPanel / StageSummary

- [ ] 8.1 StageStartCard 组件：显示节点 icon + label + description + 预设 skill 标签 + "开始此阶段"按钮
- [ ] 8.2 StageReviewPanel 组件：产物文件列表（从 stage.artifacts 读取）+ .md 预览 + .csv 表格 + .json 格式化展示 + "阶段完成 ✅" / "继续修改 ↩" 按钮
- [ ] 8.3 StageSummary 组件：只读展示产物列表 + 开始/结束时间 + 耗时 + 对话摘要

## 9. 前端：API 层 + 路由扩展

- [ ] 9.1 api.js 新增阶段对话 API 函数（startStageChat, stageChat, getStageMessages, submitReview, completeStage, rejectStage, uploadStageFile）
- [ ] 9.2 路由扩展：确保 PipelineRunPage 路由 `/pipelines/:id/runs/:runId` 正常（现有路由）

## 10. 集成验证与回归

- [ ] 10.1 端到端流程验证：创建对话型 Pipeline（画布上放置节点 + 配置属性）→ 触发 run → 手动启动阶段 → SSE 对话 → 提交审核 → 阶段完成 → 全部 5 阶段走通
- [ ] 10.2 评测型回归：创建评测型 Pipeline（dataset→model→run）→ 触发 run → 后台自动执行 → PipelineRunPage 旧界面正常
- [ ] 10.3 双模式隔离：同一项目内对话型和评测型流水线并行存在且互不干扰
- [ ] 10.4 附件验证：上传 MD/CSV/JSON/图片 → Agent 正确读取 → 产物扫描正确
- [ ] 10.5 错误处理：前置阶段未完成拦截、非法状态转换拒绝、空产物审核
```

## openspec/changes/conversation-driven-pipeline/specs/pipeline-canvas/spec.md

- Source: openspec/changes/conversation-driven-pipeline/specs/pipeline-canvas/spec.md
- Lines: 1-41
- SHA256: 0990b89ba179932b31eddd946b1cb0519b2b2bcbebee5b12f658ac8998e0d95b

```md
# pipeline-canvas Specification (Delta)

## MODIFIED Requirements

### Requirement: 节点编辑操作
编辑模式下，系统 SHALL 支持以下节点操作：单击选中（紫色边框 + 发光）、~~双击编辑 Skill 绑定（弹出 prompt 输入框）~~ **单击选中后通过右侧属性面板编辑节点属性**、拖拽移动（mousedown/mousemove/mouseup）、删除（悬停显示红色 × 按钮，点击后删除节点及相关连线）。属性面板 SHALL 提供：Skill 下拉选择（从系统已发现 skill 列表中选取）、节点标签（label，文本输入）、阶段提示（description，文本域，用于阶段对话的上下文描述）、超时时间（timeout_minutes，整数输入，单位分钟）。

#### Scenario: 选中节点
- **WHEN** 用户单击画布上的节点
- **THEN** 节点显示紫色边框 + `box-shadow` 发光效果，右侧显示属性面板

#### Scenario: 编辑 Skill 绑定
- **WHEN** 用户在属性面板的 Skill 下拉框中选择一个 skill
- **THEN** 节点 `data.skill` 更新为所选 skill 名称，下拉列表数据来源于 `GET /api/skills`

#### Scenario: 编辑节点描述
- **WHEN** 用户在属性面板的"阶段提示"文本域中输入描述
- **THEN** 节点 `data.description` 更新为用户输入的内容

#### Scenario: 编辑超时时间
- **WHEN** 用户在属性面板的"超时"输入框中输入 30
- **THEN** 节点 `data.timeout_minutes` 更新为 30

#### Scenario: 删除节点
- **WHEN** 用户点击节点悬停时显示的红色删除按钮或属性面板中的"删除节点"按钮
- **THEN** 节点及其所有关联连线被移除，属性面板关闭

### Requirement: 画布持久的 Pipeline CRUD
系统 SHALL 将画布图（含节点 x/y 坐标、节点类型、节点 data（含 skill/label/description/timeout_minutes）、有向连线）通过 API 持久化为 Pipeline 资源；后端 SHALL 接受 12 种 NodeType（4 种旧类型 + 8 种新阶段类型）以确保向后兼容；Pipeline 资源 SHALL 支持 `pipeline_type` 字段用于流程模板分类（分析流程/设计流程/执行流程/评估流程/归档流程）。

#### Scenario: 保存画布
- **WHEN** 成员在编辑页点击"保存"按钮
- **THEN** 系统将当前 nodes（含 x/y 坐标和 data 含 skill/label/description/timeout_minutes）和 edges 持久化到后端，跳转到详情页

#### Scenario: 加载已有画布
- **WHEN** 成员打开已有 Pipeline 的编辑页
- **THEN** 画布还原全部节点位置、连线、和完整 data 字段（skill/label/description/timeout_minutes）以及 pipeline_type

#### Scenario: 图格式向后兼容
- **WHEN** 加载旧格式图数据（节点使用 `position: {x, y}` 而非顶层 `x`/`y`，边使用 `[source, target]` 数组而非 `{source, target}` 对象，或 data 不含 description/timeout_minutes 字段）
- **THEN** WorkflowDAG 自动标准化为新格式并正确渲染，缺失字段以空值/NULL 填充
```

## openspec/changes/conversation-driven-pipeline/specs/pipeline-execution-view/spec.md

- Source: openspec/changes/conversation-driven-pipeline/specs/pipeline-execution-view/spec.md
- Lines: 1-59
- SHA256: d440b7735cfc9f0eeaad2ca6d5f3dc3d208e0d53ffcda63d6ab3041fd4975d7f

```md
# pipeline-execution-view Specification (Delta)

## ADDED Requirements

### Requirement: 对话型 Pipeline 执行视图
当流水线的 graph.nodes 包含对话型节点（requirement-analysis/plan-design/case-design/code-analysis/test-execution/regression-test/defect-submit/report-gen）时，PipelineRunPage SHALL 以对话驱动界面渲染：阶段卡片展示扩展状态（pending/active/review/done），下方详情区 SHALL 按阶段状态条件渲染 StageStartCard（pending）、StageChat（active）、StageReviewPanel（review）或 StageSummary（done）。对话型流水线 SHALL NOT 启动后台 execute_run。

#### Scenario: 对话型流水线触发后阶段全部 pending
- **WHEN** 用户触发一条包含对话型节点的流水线
- **THEN** PipelineRunPage 展示 5 个 pending 阶段卡片，选中阶段显示 StageStartCard + "开始此阶段"按钮

#### Scenario: 阶段 active 时展示对话界面
- **WHEN** 用户启动阶段后 RunStage 状态变为 active
- **THEN** 详情区渲染 StageChat 组件（消息列表 + 输入框 + 附件栏 + 子步骤标签页）

#### Scenario: 阶段 review 时展示审核面板
- **WHEN** 用户提交审核后 RunStage 状态变为 review
- **THEN** 详情区渲染 StageReviewPanel（产物预览 + 通过/打回按钮）

#### Scenario: 阶段 done 时展示摘要
- **WHEN** RunStage 状态为 done
- **THEN** 详情区渲染 StageSummary（产物列表 + 耗时 + 对话摘要，只读）

### Requirement: 评测型 Pipeline 执行视图兼容
当流水线的 graph.nodes 仅包含评测型节点（dataset/model/rule/run）时，PipelineRunPage SHALL 保持现有行为：阶段卡片展示旧状态（pending/running/done/failed）、5 秒轮询阶段数据、详情区展示 log + artifacts、后台自动执行 execute_run。

#### Scenario: 评测型流水线保持旧界面
- **WHEN** 用户触发一条仅含评测型节点的流水线
- **THEN** PipelineRunPage 展示旧界面（被动监控），后台 execute_run 自动执行

#### Scenario: 对话型不启动轮询
- **WHEN** PipelineRunPage 检测到对话型流水线（isConversationMode 返回 true）
- **THEN** 系统不启动 5s 轮询（setInterval），状态更新由用户操作事件驱动（start/chat/submit-review/complete/reject 等 API 调用后局部刷新）

#### Scenario: 新旧模式选择逻辑
- **WHEN** PipelineRunPage 加载 run 数据
- **THEN** 系统根据 pipeline.graph.nodes 类型自动选择渲染模式（对话型 vs 评测型）

## MODIFIED Requirements

### Requirement: 水平阶段进度条
系统 SHALL 以水平阶段进度条展示 5 个阶段，每个阶段渲染为 130px 宽的阶段卡片（`pipeline-exec-bar`），卡片之间以 24px 宽的彩色连接线相连；每个阶段卡片 SHALL 包含阶段图标（来自 STAGE_META 映射）、阶段名称、状态圆点图标。对话型流水线的卡片 SHALL 额外展示扩展状态：pending（灰色）、active（蓝色）、review（黄色）、done（绿色）。评测型流水线的卡片保持旧状态色：pending（灰色）、running（蓝色）、done（绿色）、failed（红色）。

#### Scenario: 对话型阶段卡片颜色
- **WHEN** 对话型流水线阶段状态为 active
- **THEN** 卡片显示蓝色背景 + 蓝色边框，状态圆点 🔵
- **WHEN** 对话型流水线阶段状态为 review
- **THEN** 卡片显示黄色/琥珀色背景 + 黄色边框，状态圆点 🟡
- **WHEN** 对话型流水线阶段状态为 done
- **THEN** 卡片显示绿色背景 + 绿色边框，状态圆点 🟢
- **WHEN** 对话型流水线阶段状态为 pending
- **THEN** 卡片显示灰色背景 + 灰色边框，状态圆点 ⚪

### Requirement: 阶段详情区
选中阶段后，详情区（`.pipeline-exec-detail`）SHALL 按流水线模式和阶段状态条件渲染：对话型流水线 SHALL 按状态渲染 StageStartCard/StageChat/StageReviewPanel/StageSummary；评测型流水线 SHALL 保持现有行为展示阶段名称 + 图标 + 状态文字、开始/结束时间、耗时、产物列表、日志输出。

#### Scenario: 对话型 active 阶段展示聊天界面
- **WHEN** 对话型流水线的选中阶段状态为 active
- **THEN** 详情区展示 StageChat 聊天界面，而非旧 log+artifacts 展示
```

## openspec/changes/conversation-driven-pipeline/specs/pipeline-stage-conversation/spec.md

- Source: openspec/changes/conversation-driven-pipeline/specs/pipeline-stage-conversation/spec.md
- Lines: 1-105
- SHA256: e76f2030e51e46d1bb0ae3aac6cab7fa8acda417e05109111c49e13357fcd0f3

[TRUNCATED]

```md
# pipeline-stage-conversation Specification

## Purpose
定义流水线阶段对话驱动的核心能力：RunStage ↔ Session 1:1 绑定、阶段生命周期状态机、对话 API（start/chat/messages/submit-review/complete/reject）、DAG 多节点子步骤映射、以及阶段间关卡流转。

## ADDED Requirements

### Requirement: 阶段手动启动与 Session 绑定
系统 SHALL 支持用户手动启动流水线阶段：当 RunStage 状态为 pending 时，用户 SHALL 可调用 `POST /api/projects/{pid}/runs/{rid}/stages/{stage_name}/start` 创建新 Session 并将其 id 绑定到 RunStage.session_id；成功启动后 RunStage 状态 MUST 变为 active、started_at 设为当前时间、skill_used 设为当前激活的 skill 名称。

#### Scenario: 成功启动阶段
- **WHEN** 用户在 PipelineRunPage 中点击 pending 阶段的"开始此阶段"按钮
- **THEN** 系统创建 Session、更新 RunStage(session_id, status=active, started_at)，前端进入 StageChat 对话界面

#### Scenario: 全链前置校验拦截
- **WHEN** 用户尝试启动阶段 N 但存在任一前序阶段（0..N-1）status 未为 done
- **THEN** 系统返回 400 错误，提示"请先完成阶段 X"（X 为第一个未 done 的前序阶段名称）

#### Scenario: 已完成阶段不可重启
- **WHEN** 用户尝试启动 status=done 的阶段
- **THEN** 系统返回 400 错误，提示"该阶段已完成"

#### Scenario: 混合节点流水线判断
- **WHEN** pipeline.graph 同时包含对话型节点（如 plan-design）和评测型节点（如 model）
- **THEN** `is_conversation_pipeline()` 返回 True，流水线按对话型模式运行（对话型优先策略）

### Requirement: 阶段对话 SSE 流
系统 SHALL 提供 `POST /api/projects/{pid}/runs/{rid}/stages/{stage_name}/chat` 端点，复用 AgentCore 流式返回 SSE 事件（token/tool/error/done）；对话消息 SHALL 持久化到对应 Session 的 Message 表；用户可通过 body.node_id 指定当前子步骤的 DAG 节点归属；可通过 body.skill_override 临时切换 skill。

#### Scenario: 阶段对话流式返回
- **WHEN** 用户在 StageChat 输入框中发送消息
- **THEN** 系统流式返回 AI 回复（SSE token 事件），完成后持久化 assistant Message

#### Scenario: 节点子步骤归属
- **WHEN** 用户在当前子步骤为 n123 的标签页中发送消息
- **THEN** 消息的 Message.node_id 记录为 n123，切换标签页时按 node_id 过滤消息列表

#### Scenario: Skill 覆盖
- **WHEN** 用户在对话中以 `/other-skill 参数` 切换 skill
- **THEN** 当前 turn 使用 other-skill 而非节点预设 skill，后续 turn 恢复节点预设

### Requirement: 阶段状态流转
系统 SHALL 支持以下阶段状态流转 API：
- `POST .../submit-review`：active → review，阶段产物冻结
- `POST .../complete`：review → done，finished_at 设为当前时间，解锁下一阶段
- `POST .../reject`：review → active，保留历史消息允许继续对话

所有状态变更 MUST 校验当前状态合法性（如只能从 review 执行 complete 或 reject）。

#### Scenario: 提交审核
- **WHEN** 用户在 active 阶段点击"提交审核"
- **THEN** RunStage 状态变为 review，前端切换到 StageReviewPanel 展示产物列表

#### Scenario: 审核通过完成阶段
- **WHEN** 用户在 review 阶段点击"阶段完成"
- **THEN** RunStage 状态变为 done，finished_at 记录当前时间，下一阶段 pending 解锁

#### Scenario: 审核打回继续修改
- **WHEN** 用户在 review 阶段点击"继续修改"
- **THEN** RunStage 状态变回 active，历史消息保留，用户可继续对话

#### Scenario: 非法状态转换被拒
- **WHEN** 用户尝试从 pending 直接 complete
- **THEN** 系统返回 400 错误，提示当前状态不允许此操作

#### Scenario: 跳过 review 直接完成被拒
- **WHEN** 用户尝试从 active 直接 complete（跳过 review）
- **THEN** 系统返回 400 错误，提示"请先提交审核"

### Requirement: DAG 多节点子步骤
同一阶段存在多个 DAG 节点时，系统 SHALL 将其映射为阶段 Session 内的子步骤；前端 SHALL 以标签页形式展示各子步骤，切换标签页时过滤 Message.node_id；子步骤执行顺序 SHALL 按 DAG 拓扑序排列（存在边 A→B 时 A 在前）。

#### Scenario: 单节点阶段
- **WHEN** 阶段内仅有 1 个 DAG 节点
- **THEN** 不显示子步骤标签页，对话直接使用该节点的 skill 上下文

#### Scenario: 多节点阶段子步骤切换
- **WHEN** 阶段内有 3 个 DAG 节点，用户从子步骤 A 切换到子步骤 B
- **THEN** 消息列表过滤为仅显示 node_id=NULL 或 node_id=B 的消息，skill 上下文切换为 B 的预设

```

Full source: openspec/changes/conversation-driven-pipeline/specs/pipeline-stage-conversation/spec.md

## openspec/changes/conversation-driven-pipeline/specs/skill-execution/spec.md

- Source: openspec/changes/conversation-driven-pipeline/specs/skill-execution/spec.md
- Lines: 1-25
- SHA256: 2cc60e1a4d14c39c1908486a16e0187a3779ebcf89060326d8cfd2b15edf8552

```md
# skill-execution Specification (Delta)

## ADDED Requirements

### Requirement: 阶段对话 Skill 上下文注入
当阶段对话启动时，系统 SHALL 根据当前子步骤的 DAG 节点 data.skill 自动激活对应 skill；系统 SHALL 在 AgentCore 的 user turn 中注入阶段上下文（当前阶段名称、阶段目标、激活 skill）；用户 SHALL 可通过 `/other-skill args` 语法手动切换到其他 skill，切换仅影响当前 turn 后续行为，不改变节点预设。

#### Scenario: 节点预设 Skill 自动激活
- **WHEN** 用户在 design 阶段启动对话，当前子步骤节点预设 skill 为 plan-design
- **THEN** AgentCore 首条 user 消息注入 plan-design skill 上下文 + 阶段目标描述

#### Scenario: 手动切换 Skill
- **WHEN** 用户在对话中发送 `/case-gen 根据方案生成测试用例`
- **THEN** 当前 turn 使用 case-gen skill 的 system prompt 和工具调度，后续 turn 恢复节点预设 skill

#### Scenario: 无预设 Skill 的节点
- **WHEN** 当前子步骤节点 data.skill 为空
- **THEN** 对话以普通模式运行（无 skill 上下文），仅携带阶段目标描述作为 system prompt 补充

### Requirement: 阶段对话 System Prompt 叠加
系统 SHALL 在阶段对话的 system prompt 中叠加阶段级上下文信息，包含：当前阶段名称与标签、阶段目标（来自节点 data.description 或默认描述）、预设 skill 名称、产物输出目录约束（workspace/{run_id}/{stage_name}/）。

#### Scenario: System Prompt 包含阶段上下文
- **WHEN** analyze 阶段节点 description 为"请上传 PRD 或描述需求"
- **THEN** AgentCore 的 system prompt 追加"当前阶段: 分析阶段\n阶段目标: 请上传 PRD 或描述需求\n产物目录: workspace/{run_id}/analyze/"
```

## openspec/changes/conversation-driven-pipeline/specs/stage-artifact-review/spec.md

- Source: openspec/changes/conversation-driven-pipeline/specs/stage-artifact-review/spec.md
- Lines: 1-59
- SHA256: 4c1fafad7e331d1e26d5a8c273083b4644fbc70964ee7b82e43190477f930d36

```md
# stage-artifact-review Specification

## Purpose
定义阶段产物审核能力：submit-review 时自动扫描 workspace 目录收集产物清单、产物展示与预览（Markdown/CSV/JSON）、用户审核确认（阶段完成/打回修改）。

## ADDED Requirements

### Requirement: Submit-review 产物扫描
系统 SHALL 在 `POST .../submit-review` 被调用时，扫描 `workspace/{run_id}/{stage_name}/` 目录下所有文件（递归），生成产物清单写入 `RunStage.artifacts`；产物清单 SHALL 包含每个文件的相对路径、文件名、大小（bytes）、MIME 类型；目录为空时 artifacts SHALL 包含 `{"files": [], "summary": "无产物"}`。

#### Scenario: 扫描含产物的阶段目录
- **WHEN** analyze 阶段 Agent 写入了 report.md 和 cases.csv
- **THEN** submit-review 后 stage.artifacts.files 包含两个文件条目，含 rel/name/size/mime

#### Scenario: 扫描空目录
- **WHEN** 阶段 workspace 目录为空（Agent 未写入任何文件）
- **THEN** stage.artifacts = {"files": [], "summary": "无产物"}

#### Scenario: 空产物提交审核
- **WHEN** 阶段 workspace 目录为空且对话中无有效产出
- **THEN** submit-review 返回 artifacts = {"files": [], "summary": "暂无可审核的产物"}，前端 StageReviewPanel 显示"暂无可审核的产物，请返回继续对话"提示

#### Scenario: 递归扫描子目录
- **WHEN** Agent 在 workspace/{rid}/{stage}/sub/report.md 写入文件
- **THEN** 产物清单包含 `sub/report.md`，保留相对路径

### Requirement: 产物预览展示
前端 StageReviewPanel SHALL 根据产物文件类型提供差异化预览：
- `.md` 文件：Markdown 渲染预览
- `.csv` 文件：表格预览（前 100 行）
- `.json` 文件：格式化代码块展示
- 其他类型：文件名 + 大小 + 下载链接

#### Scenario: Markdown 产物预览
- **WHEN** 产物列表包含 report.md
- **THEN** 点击该文件后展示渲染后的 Markdown 内容

#### Scenario: CSV 产物表格预览
- **WHEN** 产物列表包含 cases.csv（≤100 行）
- **THEN** 以 HTML 表格形式展示 CSV 内容

#### Scenario: 不支持预览的文件类型
- **WHEN** 产物列表包含 result.xlsx
- **THEN** 显示文件名、文件大小和下载链接

### Requirement: 审核操作（通过/打回）
StageReviewPanel SHALL 提供两个操作按钮：
- "阶段完成"：调用 `POST .../complete`，阶段状态变为 done
- "继续修改"：调用 `POST .../reject`，阶段状态变回 active，回到 StageChat 继续对话

打回 MUST 保留原有 Session 和消息历史，不得删除。

#### Scenario: 审核通过
- **WHEN** 用户确认产物无误后点击"阶段完成"
- **THEN** RunStage 状态变为 done，下一阶段 pending 解锁

#### Scenario: 审核打回
- **WHEN** 用户对产物不满意点击"继续修改"
- **THEN** RunStage 状态变回 active，StageChat 界面恢复，历史消息完整保留
```

