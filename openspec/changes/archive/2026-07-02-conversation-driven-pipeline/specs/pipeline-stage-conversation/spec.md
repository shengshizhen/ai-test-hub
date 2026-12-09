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

#### Scenario: 子步骤拓扑排序
- **WHEN** 阶段内节点 A→B 存在有向边
- **THEN** 子步骤标签页中 A 排在 B 前面，B 在 A 完成前标记为"待解锁"

### Requirement: 阶段消息历史
系统 SHALL 提供 `GET /api/projects/{pid}/runs/{rid}/stages/{stage_name}/messages` 端点返回阶段 Session 的所有消息；可选查询参数 `node_id` 用于过滤特定子步骤的消息；消息 SHALL 包含 id、role、content、node_id、attachments、created_at。

#### Scenario: 加载阶段消息历史
- **WHEN** 用户进入 active 阶段的 StageChat
- **THEN** 系统加载并展示该阶段 Session 的全部历史消息

#### Scenario: 按子步骤过滤
- **WHEN** 用户请求 `GET .../messages?node_id=n456`
- **THEN** 系统仅返回 node_id=n456 或 node_id=NULL 的消息

### Requirement: 阶段附件上传
系统 SHALL 提供 `POST /api/projects/{pid}/runs/{rid}/stages/{stage_name}/upload` 端点支持上传附件到阶段 workspace 目录；附件 SHALL 存储在 `workspace/{run_id}/{stage_name}/` 子目录下；上传成功后 SHALL 返回文件相对路径和类型（image/document）。

#### Scenario: 上传 Markdown 文档
- **WHEN** 用户上传 requirement.md 到 analyze 阶段
- **THEN** 文件存入 `workspace/{run_id}/analyze/requirement.md`，返回文件路径供对话引用

#### Scenario: 上传 CSV 数据文件
- **WHEN** 用户上传 test-data.csv 到 execute 阶段
- **THEN** 文件存入 `workspace/{run_id}/execute/test-data.csv`，Agent 可通过 read 工具读取
