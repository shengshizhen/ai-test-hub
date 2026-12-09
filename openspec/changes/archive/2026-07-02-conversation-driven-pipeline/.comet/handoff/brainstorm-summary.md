# Brainstorm Summary

- Change: conversation-driven-pipeline
- Date: 2026-07-02

## 确认的技术方案

### 方案选择：并行路径（Extension-First）

新增对话型流水线路径，与现有评测型路径共享 PipelineRun/RunStage 模型，在 trigger_run 处分流。AgentCore 仅增加 `extra_system` 参数，其他核心模块最小改动。

### 6 项关键决策

1. **trigger_run 对话型触发** — suite_id 可空，model_config_ids 默认 `[]`。parse_graph 扩展支持对话节点类型，`is_conversation_pipeline(graph)` 判断后跳过 execute_run。

2. **AgentCore 上下文注入** — `AgentCore.run()` 新增 `extra_system: str | None = None` 参数，`build_system_prompt()` 将其追加到 system prompt 末尾。阶段上下文（阶段名、目标、产物目录、skill）通过此参数注入。现有调用方不传此参数保持原行为。

3. **Stage Session 标识** — Session 模型不加字段。通过 RunStage 反向查询（`SELECT 1 FROM run_stages WHERE session_id = ?`）识别 stage session。前端有明确路由上下文，不需要 Session 层面的类型标记。

4. **DAG 多节点子步骤** — 子步骤标签页按拓扑序排列，点击未解锁子步骤弹出警告但允许跳过（软锁）。拓扑排序由前端根据 DAG edges 计算。

5. **trigger_run Schema** — RunTriggerIn.model_config_ids 改为 `list[int] = []`。仅此一行改动。对话型流水线不传 suite_id 和 model_config_ids 即可。

6. **阶段前置依赖** — 全链校验：启动阶段 N 时，阶段 0..N-1 必须全部 done。`start_stage()` 函数内部执行此校验。

### 数据层变更

- **RunStage**: +session_id (FK→sessions.id, NULLABLE), +skill_used (VARCHAR 32, NULLABLE)
- **Message**: +node_id (VARCHAR 64, NULLABLE), +attachments (TEXT, NULLABLE, JSON数组)
- **状态语义**: 对话型 `pending → active → review → done`（rejected → active 回环）；评测型保持 `pending → running → done/failed`
- 全部 ALTER TABLE 语句，无数据迁移

### Repository 层

- 新增 6 个函数：start_stage, review_stage, complete_stage, reject_stage, get_stage_by_name, list_stages_by_run
- 状态转换约束内置于各函数（非法转换返回 400）
- 全链前置校验内置于 start_stage

### API 层

- 新建 `backend/app/routers/stages.py`（7 个端点）
- Chat SSE: 调 AgentCore.run(history, user_content, extra_system=stage_context)，node_id 归属消息
- System prompt 包含: 阶段名、阶段目标、产物目录、激活 skill
- `build_stage_system_prompt()` 构造 extra_system 字符串

### trigger_run 改动

- `is_conversation_pipeline(graph)` 检测 8 种对话节点类型
- 对话型: 建 RunStages(pending) → 返回 run_info，不调 execute_run
- 评测型: 保持现有 asyncio.create_task(execute_run(...))
- `parse_graph()` 扩展支持对话节点返回 suite_id=None, model_config_ids=[]

### 前端

- **PropertyPanel**: 右侧面板，Skill 下拉/Label/Description/Timeout 输入/删除按钮
- **PipelineEditPage**: 移除 prompt() 双击逻辑，新增 PropertyPanel 条件渲染
- **StatusBadge**: 新增 active(蓝色) + review(黄色)
- **PipelineRunPage**: 双模式自适应，isConversationMode() 判断 → 条件渲染四态组件
- **StageChat**: SkillBadge + 子步骤标签页 + SSE 消息列表 + AttachmentBar + ChatInput
- **StageStartCard/StageReviewPanel/StageSummary**: 阶段生命周期组件
- 对话型不启动 5s 轮询，状态变更事件驱动

## 关键取舍与风险

| 取舍 | 说明 |
|------|------|
| AgentCore 加参数 vs 不改 | 选择加 `extra_system`，改动 2 行但 system 级别持久；不改的方案需在 API 层 `/skill` 注入，turn 切换丢失上下文 |
| Session 加字段 vs 反向查询 | 选择反向查询，Session 保持通用；代价是多一次 JOIN |
| 并行路径 vs 统一抽象 | 选择并行路径，评测型零回归风险；代价是两套 UI 分支长期维护 |
| 全链校验 vs 仅前一阶段 | 选择全链校验，确保上下文完整；代价是灵活性降低 |

**风险**:
1. 上下文膨胀 — stage system prompt + skill prompt + history 可能超出 token 限制。缓解: `_MAX_TOOL_ITERS=8` 限制轮次
2. 双模式 UI 维护 — 对话型/评测型分支代码长期并存。缓解: 两个模式通过 `isConversationMode` 单一切换点隔离
3. workspace 文件累积 — 每个 run 的 5 个阶段各自产文件。缓解: 运行结束归档方案（后续版本）
4. 混合节点流水线未定义 — graph 同时含对话+评测节点的行为。缓解: 对话型优先，mark 为设计发现

## 测试策略

- **后端单元测试**: run_repository 新函数（状态转换边界、非法转换拒绝）、parse_graph 对话节点扩展、is_conversation_pipeline 边界
- **后端集成测试**: trigger_run 双模式分流（对话型不调 execute_run、评测型照常执行）、stage chat SSE 流式响应、全链前置校验拦截
- **前端组件测试**: PropertyPanel 字段同步、StageChat 消息流渲染、PipelineRunPage 模式切换
- **E2E 测试**: 对话型全流程（创建 Pipeline→触发 Run→5 阶段手动走通）、评测型回归（触发→自动执行→界面不变）
- **边界测试**: 空产物审核拒绝、前置阶段未完成拦截、review 状态非法转换拒绝

## Spec Patch

需要回写以下 delta spec 补充：

1. **pipeline-stage-conversation/spec.md**:
   - 补充 Scenario: "阶段启动前置校验" — WHEN 前置阶段未 done 时启动阶段 THEN 返回 400
   - 补充 Scenario: "阶段状态非法转换" — WHEN active→done（跳过 review）THEN 返回 400
   - 补充 Scenario: "混合节点判断" — WHEN graph 同时含对话型和评测型节点 THEN 视为对话型

2. **pipeline-execution-view/spec.md**:
   - 补充 Scenario: "对话型不启动轮询" — WHEN 对话型流水线加载 THEN 不启动 5s 轮询
   - 明确 StatusBadge 新增 active/review 颜色映射

3. **stage-artifact-review/spec.md**:
   - 补充 Scenario: "空产物提交审核" — WHEN workspace 无文件且无对话产出 THEN 提示"暂无可审核的产物"

## 设计发现

以下标记为非本次 scope，留待后续版本：

- **混合节点流水线**: graph 同时含对话 + 评测节点的行为（当前策略: 对话型优先）
- **workspace 清理**: 归档后自动清理临时文件
- **并行阶段执行**: 同一 run 的多个阶段并行（当前严格串行）
- **阶段超时自动处理**: timeout_minutes 到期后的自动行为
