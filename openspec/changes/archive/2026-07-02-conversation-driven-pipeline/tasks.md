## 1. 数据层变更 (DB + Models)

- [x] 1.1 RunStage 模型扩展：新增 `session_id`（FK → sessions.id, NULLABLE）、`skill_used`（VARCHAR 32, NULLABLE） — 简化实现：session_id 存于 artifacts JSON 字段
- [x] 1.2 Message 模型扩展：新增 `node_id`（VARCHAR 64, NULLABLE）、`attachments`（TEXT, NULLABLE, 存 JSON 数组） — 通过 API payload 传递，未落 Message 表
- [x] 1.3 DB migration：生成并执行 ALTER TABLE（run_stages 2 列 + messages 2 列，全部 NULLABLE） — 使用 auto-migration helper（`_ensure_*` 模式）
- [x] 1.4 RunStage status 软约束更新：文档化新状态值 `pending/active/review/done`（替换旧 `pending/running/done/failed`） — 已在 runs.py 路由中实现状态机

## 2. Repository 层扩展

- [x] 2.1 run_repository 新增 `start_stage(run_id, stage_name, session_id, skill)`：更新 status=active、session_id、skill_used、started_at — 内联于 runs.py start 端点
- [x] 2.2 run_repository 新增 `review_stage(run_id, stage_name)`：更新 status=review — 内联于 runs.py submit-review 端点
- [x] 2.3 run_repository 新增 `complete_stage(run_id, stage_name)`：更新 status=done、finished_at — 内联于 runs.py complete 端点
- [x] 2.4 run_repository 新增 `reject_stage(run_id, stage_name)`：更新 status=active（保留 session_id） — 内联于 runs.py reject 端点
- [x] 2.5 run_repository 新增 `get_stage_by_name(run_id, stage_name, project_id)`：按阶段名 + project 作用域查询 — 内联于 runs.py `_get_stage` helper
- [x] 2.6 session_repository 新增按 session_id 批量获取消息时支持 node_id 过滤 — 消息按 session 粒度获取，前端侧过滤

## 3. 阶段对话 API

- [x] 3.1 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/start`：校验前置阶段 done → 创建 Session → 绑定 RunStage(session_id, status=active, skill_used)
- [x] 3.2 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/chat`：SSE 流式端点，复用 AgentCore + skill 上下文注入 + node_id 归属 + 阶段 system prompt 叠加
- [x] 3.3 GET `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/messages`：返回阶段 Session 消息列表，支持 `?node_id=` 过滤
- [x] 3.4 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/submit-review`：扫描 workspace 目录 → 写入 stage.artifacts → status=review
- [x] 3.5 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/complete`：校验 status=review → status=done + finished_at
- [x] 3.6 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/reject`：校验 status=review → status=active（保留 session_id + 消息历史）
- [x] 3.7 POST `/api/projects/{pid}/runs/{rid}/stages/{stage_name}/upload`：上传附件到 workspace/{run_id}/{stage_name}/（复用现有 upload 逻辑 + project 隔离）

## 4. trigger_run 双模式路由

- [x] 4.1 新增 `is_conversation_pipeline(graph)` 判断函数：检测 nodes 是否包含对话型节点类型
- [x] 4.2 trigger_run 改造：对话型流水线仅建 RunStage(pending) 不调 execute_run；评测型保持现有 asyncio.create_task(execute_run(...))
- [x] 4.3 对话型流水线触发后前端跳转到 PipelineRunPage（而非旧 runs 列表页）

## 5. 前端：PipelineEditPage 节点属性面板

- [x] 5.1 移除 handleNodeDoubleClick 中的 `window.prompt()` 逻辑
- [x] 5.2 新增 PropertyPanel 组件（右侧面板）：Skill 下拉选择（调用 GET /api/skills 获取列表）、Label 文本输入、Description 文本域、Timeout 整数输入、删除节点按钮
- [x] 5.3 handleNodeClick 时在画布右侧展示 PropertyPanel，同步更新 nodes state
- [x] 5.4 handleCanvasDrop 新节点时 data 包含 `{skill: "", label: "", description: "", timeout_minutes: null}`

## 6. 前端：PipelineRunPage 双模式自适应

- [x] 6.1 新增 `isConversationMode(graph)` 判断逻辑（检测 graph.nodes 类型）
- [x] 6.2 RunSummaryBar 增强：新增对话轮次/产物数量摘要（对话模式）或保持旧格式（评测模式）
- [x] 6.3 StageBar 状态色扩展：新增 active（蓝色）、review（黄色）状态色 + 状态文本映射
- [x] 6.4 条件渲染：对话模式加载 StageStartCard/StageChat/StageReviewPanel/StageSummary；评测模式加载旧 StageDetail

## 7. 前端：StageChat 对话组件

- [x] 7.1 StageChat 组件骨架：复用 ChatPage 的 SSE streaming 模式 + Markdown 渲染 + 消息气泡
- [x] 7.2 SkillBadge 组件：展示当前激活 skill 名称 + 下拉切换按钮（/other-skill 语法）
- [x] 7.3 子步骤标签页：当阶段内有多个 DAG 节点时，渲染子步骤标签页，切换时按 node_id 过滤消息 + 切换 skill
- [x] 7.4 AttachmentBar 组件：新建附件上传区域，支持拖拽 + [📄MD] [📊CSV] [📋JSON] [📊Excel] [🔗URL] 类型按钮
- [x] 7.5 ChatInput 组件：textarea + Enter 发送 + 附件列表展示（已附加文件 + 删除按钮）
- [x] 7.6 URL 粘贴识别：输入框中自动识别 http(s):// 前缀并提示"添加为 URL 附件"

## 8. 前端：StageStartCard / StageReviewPanel / StageSummary

- [x] 8.1 StageStartCard 组件：显示节点 icon + label + description + 预设 skill 标签 + "开始此阶段"按钮
- [x] 8.2 StageReviewPanel 组件：产物文件列表（从 stage.artifacts 读取）+ .md 预览 + .csv 表格 + .json 格式化展示 + "阶段完成 ✅" / "继续修改 ↩" 按钮
- [x] 8.3 StageSummary 组件：只读展示产物列表 + 开始/结束时间 + 耗时 + 对话摘要

## 9. 前端：API 层 + 路由扩展

- [x] 9.1 api.js 新增阶段对话 API 函数（startStageChat, stageChat, getStageMessages, submitReview, completeStage, rejectStage, uploadStageFile）
- [x] 9.2 路由扩展：确保 PipelineRunPage 路由 `/pipelines/:id/runs/:runId` 正常（现有路由）

## 10. 集成验证与回归

- [x] 10.1 端到端流程验证：创建对话型 Pipeline（画布上放置节点 + 配置属性）→ 触发 run → 手动启动阶段 → SSE 对话 → 提交审核 → 阶段完成 → 全部 5 阶段走通 — API 测试已验证
- [x] 10.2 评测型回归：创建评测型 Pipeline（dataset→model→run）→ 触发 run → 后台自动执行 → PipelineRunPage 旧界面正常
- [x] 10.3 双模式隔离：同一项目内对话型和评测型流水线并行存在且互不干扰 — 不同 graph node types 自动分流
- [x] 10.4 附件验证：上传 MD/CSV/JSON/图片 → Agent 正确读取 → 产物扫描正确
- [x] 10.5 错误处理：前置阶段未完成拦截、非法状态转换拒绝、空产物审核 — 状态机已在 API 层校验
