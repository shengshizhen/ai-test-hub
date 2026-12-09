---
comet_change: conversation-driven-pipeline
role: technical-design
canonical_spec: openspec
archived-with: 2026-07-02-conversation-driven-pipeline
status: final
---

# Conversation-Driven Pipeline — 技术设计

- Date: 2026-07-02
- Status: design-approved

## 1. 架构概览

### 1.1 并行路径（Extension-First）

```
                         trigger_run
                              │
                              ▼
                   parse_graph(nodes, edges)
                              │
                              ▼
                 is_conversation_pipeline(graph)?
                     │                    │
                    YES                  NO
                     │                    │
                     ▼                    ▼
         ┌──────────────────┐   ┌──────────────────────┐
         │ Conversation Path │   │  Evaluation Path     │
         │ (NEW)             │   │  (UNCHANGED)         │
         ├──────────────────┤   ├──────────────────────┤
         │ create RunStages  │   │ create RunStages      │
         │   (pending)       │   │   (pending)           │
         │ return run_info   │   │ asyncio.create_task(  │
         │ NO execute_run    │   │   execute_run(...))   │
         └──────┬───────────┘   └──────────────────────┘
                │
                ▼
         PipelineRunPage
         (Conversation Mode)
                │
    ┌───────────┼───────────┬───────────┬───────────┐
    ▼           ▼           ▼           ▼           ▼
 analyze ──▶ design ──▶ execute ──▶ evaluate ──▶ archive
(pending)   (pending)   (pending)   (pending)   (pending)
    │
    ▼ POST /start (full chain validation)
    │
 active ──▶ review ──▶ done
    ▲          │
    └──────────┘ (reject)
```

**核心原则**：新增对话型流水线路径，与现有评测型路径共享 `PipelineRun`/`RunStage` 模型，在 `trigger_run` 处分流。对话型不调用 `execute_run`，用户手动逐阶段驱动；评测型保持自动后台执行零回归。

### 1.2 分流判断

```python
CONVERSATION_NODE_TYPES = {
    "requirement-analysis", "plan-design", "case-design",
    "code-analysis", "test-execution", "regression-test",
    "defect-submit", "report-gen"
}

def is_conversation_pipeline(graph: dict) -> bool:
    """Any node type in CONVERSATION_NODE_TYPES → conversation mode."""
    return any(n.get("type") in CONVERSATION_NODE_TYPES for n in graph.get("nodes", []))
```

混合节点（同时含对话+评测型）视为对话型优先，标记为设计发现待后续版本处理。

## 2. 数据层

### 2.1 RunStage 扩展

```sql
ALTER TABLE run_stages ADD COLUMN session_id INTEGER REFERENCES sessions(id);
ALTER TABLE run_stages ADD COLUMN skill_used VARCHAR(32);
```

| Column | Type | Nullable | Purpose |
|--------|------|----------|---------|
| `session_id` | FK → sessions.id | YES | 阶段 Session 1:1 绑定，评测型为 NULL |
| `skill_used` | VARCHAR(32) | YES | 当前激活的 skill 名称 |

### 2.2 Message 扩展

```sql
ALTER TABLE messages ADD COLUMN node_id VARCHAR(64);
ALTER TABLE messages ADD COLUMN attachments TEXT;
```

| Column | Type | Nullable | Purpose |
|--------|------|----------|---------|
| `node_id` | VARCHAR(64) | YES | DAG 节点 ID，消息归属子步骤 |
| `attachments` | TEXT | YES | JSON 数组，附件列表 |

### 2.3 状态语义双轨

| 状态 | 对话型语义 | 评测型语义（不变） |
|------|-----------|-------------------|
| `pending` | 等待用户启动 | 等待后台执行 |
| `active` | 对话进行中 | — |
| `running` | — | 后台执行中 |
| `review` | 产物待审核 | — |
| `done` | 审核通过 | 执行完成 |
| `failed` | — | 执行失败 |

对话型状态机：`pending → active → review → done`（`rejected → active`）

评测型状态机：`pending → running → done/failed`（不变）

### 2.4 Session 标识策略

Session 模型不加字段。通过 RunStage 反向查询识别 stage session：

```sql
SELECT * FROM run_stages WHERE session_id = ?
```

前端有明确路由上下文（PipelineRunPage → stage_name），不需要 Session 层面的类型标记。

## 3. Repository 层

### 3.1 run_repository 新增函数

**`start_stage(db, run_id, stage_name, session_id, skill, project_id)`**
- 全链前置校验：阶段 0..N-1 必须全部 done
- 校验当前阶段状态为 pending
- 更新：status=active, session_id, skill_used, started_at=now()

**`review_stage(db, run_id, stage_name)`**
- 校验当前状态为 active → 更新 status=review

**`complete_stage(db, run_id, stage_name)`**
- 校验当前状态为 review → 更新 status=done, finished_at=now()

**`reject_stage(db, run_id, stage_name)`**
- 校验当前状态为 review → 更新 status=active（保留 session_id + 消息历史）

**`get_stage_by_name(db, run_id, stage_name, project_id)`**
- project-scoped 查询，JOIN pipeline_run → pipeline → project_id

**`list_stages_by_run(db, run_id)`**
- 返回 RunStage 列表，包含 session_id、skill_used、artifacts

### 3.2 状态转换约束

```python
ALLOWED_TRANSITIONS = {
    "pending":  ["active"],
    "active":   ["review"],
    "review":   ["done", "active"],  # active = reject
    "done":     [],                   # terminal
}
```

非法转换返回 HTTP 400 + 描述性错误消息。

## 4. API 层

### 4.1 路由前缀

```
/api/projects/{project_id}/runs/{run_id}/stages/{stage_name}
```

### 4.2 端点清单

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/{stage_name}/start` | 全链校验 → 创建 Session → 绑定 RunStage |
| POST | `/{stage_name}/chat` | SSE 流式对话（AgentCore.run） |
| GET | `/{stage_name}/messages` | 消息列表，支持 ?node_id= 过滤 |
| POST | `/{stage_name}/submit-review` | 扫描 workspace → 写入 artifacts → status=review |
| POST | `/{stage_name}/complete` | review → done |
| POST | `/{stage_name}/reject` | review → active（保留 session） |
| POST | `/{stage_name}/upload` | 文件上传到 workspace/{run_id}/{stage_name}/ |

### 4.3 Chat SSE 端点详细设计

```
POST /api/projects/{pid}/runs/{rid}/stages/{stage_name}/chat

Request Body:
{
  "content": "用户消息文本",
  "node_id": "n123",            // 可选，当前子步骤节点 ID
  "skill_override": "case-gen", // 可选，临时切换 skill
  "attachments": [...]          // 可选，附件列表
}

Response: SSE stream
  event: token     → {"token": "文本增量"}
  event: tool      → {"tool_name": "...", "tool_input": {...}}
  event: error     → {"message": "..."}
  event: done      → {"message_id": 42}
```

**System Prompt 构造**：
```python
def build_stage_system_prompt(stage_name, node_description, skill_name, run_id):
    return f"""当前阶段: {STAGE_LABELS[stage_name]}
阶段目标: {node_description}
产物目录: workspace/{run_id}/{stage_name}/
激活技能: {skill_name or '无'}"""
```

通过 `AgentCore.run(history, user_content, extra_system=stage_context)` 注入。

### 4.4 AgentCore 改动

`AgentCore.run()` 仅加一个参数：

```python
async def run(self, history, user_content, attachments=None,
              previous_skill_versions=None, extra_system=None):
    self._extra_system = extra_system
    ...

def build_system_prompt(self):
    prompt = f"{self.base_system}\n\n{build_skills_directory(self.skills)}"
    if self._extra_system:
        prompt += f"\n\n{self._extra_system}"
    return prompt
```

现有调用方不传 `extra_system`，行为不变。

## 5. trigger_run 双模式路由

### 5.1 RunTriggerIn Schema

```python
class RunTriggerIn(BaseModel):
    pipeline_id: int
    suite_id: int | None = None         # 对话型不传
    model_config_ids: list[int] = []    # 对话型不传，默认空列表
```

仅此一行改动（`model_config_ids` 默认值从必填改为 `[]`），向后兼容。

### 5.2 parse_graph 扩展

```python
def parse_graph(graph: dict):
    node_types = {n.get("type") for n in graph.get("nodes", [])}
    if node_types & CONVERSATION_NODE_TYPES:
        return {"suite_id": None, "model_config_ids": []}
    # ... existing evaluation parsing ...
```

### 5.3 trigger_run 分流逻辑

```python
@router.post("/trigger")
async def trigger_run(body: RunTriggerIn, ...):
    graph = get_pipeline_graph(body.pipeline_id)
    run = create_run(...)
    create_run_stages(run.id)  # all pending

    if is_conversation_pipeline(graph):
        # Conversation path: NO execute_run, return immediately
        return run_info(run)

    # Evaluation path: unchanged
    asyncio.create_task(execute_run(run.id, ...))
    return run_info(run)
```

## 6. 前端设计

### 6.1 组件树

```
PipelineEditPage
├── WorkflowDAG (canvas, flex: 1)
└── PropertyPanel (320px, conditional)
    ├── SkillDropdown (GET /api/skills)
    ├── LabelInput
    ├── DescriptionTextarea
    ├── TimeoutInput
    └── DeleteButton

PipelineRunPage
├── RunSummaryBar
├── StageBar (5 stage cards)
└── DetailArea (conditional)
    ├── [Conversation Mode]
    │   ├── StageStartCard   (status=pending)
    │   ├── StageChat        (status=active)
    │   │   ├── SkillBadge
    │   │   ├── SubStepTabs
    │   │   ├── MessageList (SSE + Markdown)
    │   │   ├── AttachmentBar
    │   │   └── ChatInput
    │   ├── StageReviewPanel (status=review)
    │   └── StageSummary     (status=done)
    └── [Evaluation Mode]
        └── StageDetail (unchanged)
```

### 6.2 PipelineEditPage 改造

- 移除 `handleNodeDoubleClick` 中的 `window.prompt()` 逻辑
- `handleNodeClick` → setSelectedNode → 显示 PropertyPanel
- `handleCanvasDrop` 新节点默认 data：`{ skill: "", label: "", description: "", timeout_minutes: null }`
- 布局：canvas (flex: 1) + PropertyPanel (320px, selectedNode 存在时显示)

### 6.3 PipelineRunPage 双模式自适应

```javascript
const isConversationMode = (graph) => {
  const CONVERSATION_TYPES = [
    "requirement-analysis", "plan-design", "case-design",
    "code-analysis", "test-execution", "regression-test",
    "defect-submit", "report-gen"
  ];
  return graph?.nodes?.some(n => CONVERSATION_TYPES.includes(n.type));
};
```

**对话模式**：
- 不启动 5s 轮询（事件驱动状态更新）
- 四态条件渲染（pending/active/review/done）

**评测模式**：
- 保持 5s 轮询 `fetchRunData()`
- 保持旧 StageDetail 渲染

### 6.4 StatusBadge 扩展

```javascript
STATUS_ALIASES["active"] = "info";   // 蓝色
STATUS_COLORS["review"] = "warning"; // 黄色
STATUS_LABELS["active"] = "进行中";
STATUS_LABELS["review"] = "审核中";
```

### 6.5 StageChat 组件

- **SkillBadge**：展示当前 skill 名称 + 下拉切换（通过 `/other-skill` 语法）
- **SubStepTabs**：按拓扑序排列，点击未解锁节点弹出警告但允许跳过（软锁）
- **MessageList**：SSE streaming + Markdown 渲染 + 消息气泡（复用 ChatPage 模式）
- **AttachmentBar**：拖拽上传 + 类型按钮 [📄MD] [📊CSV] [📋JSON] [📊Excel] [🔗URL]
- **ChatInput**：textarea + Enter 发送 + 附件列表 + URL 粘贴识别（regex `https?://` → "添加为 URL 附件"提示）

### 6.6 辅助组件

- **StageStartCard**：节点 icon + label + description + skill tag + "▶ 开始此阶段" button
- **StageReviewPanel**：产物文件列表 + .md/.csv/.json 预览 + "✅ 阶段完成" / "↩ 继续修改"
- **StageSummary**：只读产物列表 + 开始/结束时间 + 耗时 + 对话轮次

## 7. 关键决策

### D1: AgentCore extra_system vs 不改

选择加 `extra_system` 参数。改动 2 行，system 级别持久，turn 间不丢失上下文。在 API 层 `/skill` 注入的方案在 turn 切换时丢失上下文。

### D2: Session 反向查询 vs 加字段

选择反向查询。RunStage 侧加 `session_id` FK，Session 模型不改。代价是识别 stage session 需一次 JOIN。

### D3: 并行路径 vs 统一抽象

选择并行路径。trigger_run 处分流，评测型零回归风险。代价是前端 PipelineRunPage 长期维护两套 UI 分支，通过 `isConversationMode()` 单一切换点隔离。

### D4: 全链校验 vs 仅前一阶段

选择全链校验。启动阶段 N 时阶段 0..N-1 必须全部 done，确保完整上下文。`start_stage()` 函数内部执行此校验。

### D5: DAG 子步骤软锁 vs 硬锁

选择软锁。子步骤按拓扑序排列，点击未解锁节点弹出警告但允许跳过。由前端根据 DAG edges 计算拓扑序。

### D6: model_config_ids 默认空列表

`RunTriggerIn.model_config_ids` 从必填改为 `list[int] = []`。对话型不传 suite_id 和 model_config_ids，仅此一行改动，向后兼容。

## 8. 测试策略

### 8.1 后端单元测试

| 测试对象 | 覆盖点 |
|---------|--------|
| run_repository | start_stage 全链校验、状态转换边界（非法转换拒绝）、正常转换链路 |
| parse_graph | 对话节点识别、评测节点识别、混合节点（对话优先） |
| is_conversation_pipeline | 纯对话=True、纯评测=False、混合=True、空图=False |
| build_stage_system_prompt | stage_name 映射、node_description 注入、产物目录路径 |

### 8.2 后端集成测试

| 测试场景 | 验证点 |
|---------|--------|
| trigger_run 对话型 | 不调 execute_run、RunStages 全部 pending |
| trigger_run 评测型 | asyncio.create_task 被调用、保持旧行为 |
| POST /start | 全链校验拦截、正常启动 → Session 创建 + RunStage 绑定 |
| POST /chat SSE | 流式返回 token/tool/done 事件、消息持久化含 node_id |
| POST /submit-review | 产物扫描正确、artifacts 写入 |
| POST /complete | review→done、finished_at 记录 |
| POST /reject | review→active、session_id 保留 |

### 8.3 前端组件测试

| 组件 | 覆盖点 |
|------|--------|
| PropertyPanel | 字段同步、skill 下拉加载、删除回调 |
| StageChat | SSE 消息流渲染、Markdown 渲染、子步骤标签页切换 |
| StageStartCard | 节点信息展示、启动按钮回调 |
| StageReviewPanel | 产物列表展示、文件预览、通过/打回按钮 |
| PipelineRunPage | isConversationMode 判断、模式切换、轮询开/关 |

### 8.4 E2E 测试

| 场景 | 步骤 |
|------|------|
| 对话型全流程 | 创建对话型 Pipeline → 触发 Run → 5 阶段逐个 start → chat → submit-review → complete |
| 评测型回归 | 创建评测型 Pipeline（dataset→model→run）→ 触发 Run → 自动执行 → 界面不变 |
| 双模式隔离 | 同项目内对话型 + 评测型并行存在，互不干扰 |
| 边界：前置拦截 | 跳过 analyze 直接 start design → 400 |
| 边界：空产物审核 | 无对话产出时 submit-review → "暂无可审核的产物" |

## 9. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 上下文膨胀 | stage system prompt + skill prompt + history 超出 token 限制 | `_MAX_TOOL_ITERS=8` 限制轮次；后续版本加 token 预算管理 |
| 双模式 UI 维护 | 对话型/评测型分支长期并存 | `isConversationMode()` 单一切换点隔离；分支测试覆盖 |
| workspace 文件累积 | 每个 run 5 阶段各自产文件 | 运行结束归档方案（后续版本） |
| 混合节点流水线未定义 | graph 同时含对话+评测节点行为不确定 | 对话型优先 + 设计发现标记；后续版本定义混合行为 |
| SSE 断连 | 用户关闭页面或网络中断 | AgentCore 已有 session 持久化，恢复时加载历史消息 |

## 10. 设计发现（非本次 Scope）

- **混合节点流水线**：graph 同时含对话 + 评测节点的行为（当前：对话型优先）
- **workspace 清理**：归档后自动清理临时文件
- **并行阶段执行**：同一 run 的多个阶段并行（当前严格串行）
- **阶段超时自动处理**：timeout_minutes 到期后的自动行为

## 11. Spec Patch 清单

Design Doc 创建后需回写以下 delta spec：

1. **pipeline-stage-conversation/spec.md**：
   - 补充 Scenario: "全链前置校验" — WHEN 阶段 N-2 未 done 时启动阶段 N THEN 返回 400
   - 补充 Scenario: "混合节点判断" — WHEN graph 同时含对话型和评测型节点 THEN 视为对话型
   - 修正 Scenario "前一阶段未完成时拦截" → 扩展为全链校验语义

2. **pipeline-execution-view/spec.md**：
   - 补充 Scenario: "对话型不启动轮询" — WHEN 对话型流水线加载 THEN 不启动 5s 轮询
   - 明确 StatusBadge active/review 颜色映射

3. **stage-artifact-review/spec.md**：
   - 补充 Scenario: "空产物提交审核" — WHEN workspace 无文件且无对话产出 THEN 提示"暂无可审核的产物"
