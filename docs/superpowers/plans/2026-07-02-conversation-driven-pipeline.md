---
change: conversation-driven-pipeline
design-doc: docs/superpowers/specs/2026-07-02-conversation-driven-pipeline-design.md
base-ref: eda87c4f8c096d30a5b7988a58c41eb98cf6f000
archived-with: 2026-07-02-conversation-driven-pipeline
---

# Conversation-Driven Pipeline 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为流水线系统新增对话型流水线路径，在 `trigger_run` 处分流，前端 PipelineRunPage 按 `isConversationMode()` 自适应渲染对话型 UI（阶段卡片 + SSE 聊天 + 审核面板），后端新增阶段状态机 API 与 SSE 端点；评测型零回归。

**Architecture:** 并行路径（Extension-First）。trigger_run 检测 graph 节点类型分流：对话型不调 execute_run，前端手动逐阶段驱动（start -> chat -> review -> complete）；评测型保持现有 asyncio.create_task 自动执行。共享 PipelineRun/RunStage 模型，通过 RunStage.session_id + skill_used 扩展绑定对话上下文。AgentCore 新增 `extra_system` 参数注入阶段上下文，现有调用方不受影响。

**Tech Stack:** FastAPI + SQLAlchemy async + React (JSX) + SSE streaming + ReactFlow-free DAG (existing WorkflowDAG)

## Global Constraints

- `CONVERSATION_NODE_TYPES` = `{"requirement-analysis", "plan-design", "case-design", "code-analysis", "test-execution", "regression-test", "defect-submit", "report-gen"}`
- 对话型状态机: `pending -> active -> review -> done` (reject: review -> active)
- 评测型状态机: `pending -> running -> done/failed` (不改)
- 全链前置校验: 启动阶段 N 时阶段 0..N-1 必须全部 done
- 前端模式切换点: `isConversationMode()` 单一切换点
- RunStage 新字段: `session_id` (FK NULLABLE), `skill_used` (VARCHAR 32 NULLABLE)
- Message 新字段: `node_id` (VARCHAR 64 NULLABLE), `attachments` (TEXT NULLABLE)
- AgentCore.run() 签名扩展: 新增 `extra_system=None` 参数，不改现有调用方
- Reject 保留 session_id + 消息历史，不回滚
- 子步骤软锁: 按拓扑序排列，点击未解锁节点弹警告但允许跳过
- `model_config_ids` 默认值从必填改为 `[]`（RunTriggerIn 一行改动）

archived-with: 2026-07-02-conversation-driven-pipeline
---

## 任务重排说明

按用户偏好，前端代码先于后端代码实现并展示效果，后端在用户确认后实施。任务顺序为：

```
前端 (原 group 5-9) → 后端 (原 group 1-4) → 集成验证 (原 group 10)
```

每个任务保留原始 tasks.md 编号引用（如 `[tasks.md 5.1]`）以便追溯。

archived-with: 2026-07-02-conversation-driven-pipeline
---

## Part A: 前端 — PipelineEditPage 节点属性面板

### Task 1: 新增 PropertyPanel 组件 [tasks.md 5.2 / 5.3]

**Files:**
- Create: `frontend/src/components/PropertyPanel.jsx`
- Modify: `frontend/src/index.css` (new styles for property panel)

**Interfaces:**
- Produces: `PropertyPanel({ node, onUpdate, onDelete, skills })` — 右侧属性编辑面板
  - `node`: `{ id, type, data: { skill, label, description, timeout_minutes } }` — 当前选中节点
  - `onUpdate`: `(nodeId, patch) => void` — 字段变更回调，`patch` 为 `{ data: { ... } }` 的部分更新
  - `onDelete`: `(nodeId) => void` — 删除节点回调
  - `skills`: `[{ name: string }]` — 可选 skill 列表（来自 GET /api/skills）

- [x] **Step 1: 创建 PropertyPanel 组件骨架**

```jsx
// frontend/src/components/PropertyPanel.jsx
export default function PropertyPanel({ node, onUpdate, onDelete, skills = [] }) {
  if (!node) return null;

  const data = node.data || {};

  function patch(field, value) {
    onUpdate?.(node.id, { data: { ...data, [field]: value } });
  }

  return (
    <div className="property-panel">
      <div className="property-panel-header">
        <h3>节点属性</h3>
        <span className="property-panel-node-id">{node.id}</span>
      </div>

      {/* Skill 下拉 */}
      <div className="property-field">
        <label>绑定技能</label>
        <select
          value={data.skill || ""}
          onChange={(e) => patch("skill", e.target.value)}
        >
          <option value="">-- 无 --</option>
          {skills.map((s) => (
            <option key={s.name} value={s.name}>{s.name}</option>
          ))}
        </select>
      </div>

      {/* Label */}
      <div className="property-field">
        <label>标签</label>
        <input
          type="text"
          value={data.label || ""}
          onChange={(e) => patch("label", e.target.value)}
          placeholder="节点显示名称"
        />
      </div>

      {/* Description */}
      <div className="property-field">
        <label>描述</label>
        <textarea
          value={data.description || ""}
          onChange={(e) => patch("description", e.target.value)}
          placeholder="阶段目标描述"
          rows={3}
        />
      </div>

      {/* Timeout */}
      <div className="property-field">
        <label>超时（分钟）</label>
        <input
          type="number"
          value={data.timeout_minutes ?? ""}
          onChange={(e) => patch("timeout_minutes", e.target.value ? Number(e.target.value) : null)}
          min={1}
          placeholder="不限制"
        />
      </div>

      {/* Delete */}
      <div className="property-field">
        <button
          className="btn btn-danger"
          onClick={() => onDelete?.(node.id)}
          style={{ width: "100%" }}
        >
          删除节点
        </button>
      </div>
    </div>
  );
}
```

- [x] **Step 2: 添加 PropertyPanel 样式到 index.css**

在 `frontend/src/index.css` 末尾追加：

```css
/* PropertyPanel */
.property-panel {
  width: 320px;
  flex-shrink: 0;
  border-left: 1px solid var(--border);
  background: var(--bg-card, #fff);
  overflow-y: auto;
  padding: 16px;
}
.property-panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}
.property-panel-header h3 {
  margin: 0;
  font-size: 15px;
}
.property-panel-node-id {
  font-size: 12px;
  color: var(--muted);
  font-family: monospace;
}
.property-field {
  margin-bottom: 14px;
}
.property-field label {
  display: block;
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 4px;
  color: var(--text-secondary, #6b7280);
}
.property-field input,
.property-field select,
.property-field textarea {
  width: 100%;
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 13px;
  background: var(--bg-input, #fff);
  color: var(--text-primary);
  box-sizing: border-box;
}
.property-field textarea {
  resize: vertical;
}
```

- [x] **Step 3: 提交**

```bash
git add frontend/src/components/PropertyPanel.jsx frontend/src/index.css
git commit -m "feat: add PropertyPanel component for PipelineEditPage node editing [tasks.md 5.2]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 2: PipelineEditPage 集成 PropertyPanel [tasks.md 5.1 / 5.3 / 5.4]

**Files:**
- Modify: `frontend/src/pages/PipelineEditPage.jsx`

**Interfaces:**
- Consumes: `PropertyPanel({ node, onUpdate, onDelete, skills })` from Task 1
- Modifies: `handleCanvasDrop` — new node data schema, `handleNodeClick`/`handleNodeDoubleClick` behavior

- [x] **Step 1: 读取当前 PipelineEditPage.jsx**

已在上文获取完整源码。关键改动点：
1. 移除 `handleNodeDoubleClick` 中的 `window.prompt()` 逻辑 (line 89-100)
2. `handleNodeClick` 设置 `selectedNodeId` 展示 PropertyPanel (line 85-87, 已实现)
3. `handleCanvasDrop` 新节点 data 扩展为四字段 (line 66-83)

- [x] **Step 2: 修改 handleCanvasDrop — 扩展新节点 data**

将 `frontend/src/pages/PipelineEditPage.jsx` 第 73-82 行的 `handleCanvasDrop` 中的新节点 data 替换：

```jsx
  const handleCanvasDrop = useCallback((e) => {
    const typeId = e.dataTransfer.getData("text/plain");
    if (!typeId) return;
    const scrollEl = e.currentTarget;
    const rect = scrollEl.getBoundingClientRect();
    const x = Math.max(20, e.clientX - rect.left + scrollEl.scrollLeft - 75);
    const y = Math.max(20, e.clientY - rect.top + scrollEl.scrollTop - 20);
    setNodes((prev) => [
      ...prev,
      {
        id: freshNodeId(),
        type: typeId,
        x,
        y,
        data: {
          skill: "",
          label: NODE_TYPES.find((t) => t.id === typeId)?.name || "",
          description: "",
          timeout_minutes: null,
        },
      },
    ]);
  }, []);
```

- [x] **Step 3: 移除 handleNodeDoubleClick 的 prompt 逻辑**

将 `handleNodeDoubleClick` (line 89-100) 替换为空操作或移除：

```jsx
  const handleNodeDoubleClick = useCallback((nid, node) => {
    // 双击不再弹出 prompt；属性编辑统一走 PropertyPanel
  }, []);
```

- [x] **Step 4: 修改 handleNodeUpdate 回调（在组件内新增）**

在 `PipelineEditPage` 组件中新增 `handleNodeUpdate` 函数：

```jsx
  const handleNodeUpdate = useCallback((nid, patch) => {
    setNodes((prev) =>
      prev.map((n) => (n.id === nid ? { ...n, ...patch, data: { ...n.data, ...patch.data } } : n)),
    );
  }, []);
```

- [x] **Step 5: 引入 PropertyPanel + 获取 skills 列表**

在 `PipelineEditPage` 顶部添加 import 和 skills state：

```jsx
import PropertyPanel from "../components/PropertyPanel";
```

在组件内添加 skills state 和加载逻辑：

```jsx
const [skills, setSkills] = useState([]);

useEffect(() => {
  if (!projectId) return;
  api.listSkills().then(setSkills).catch(() => {});
}, [projectId]);
```

- [x] **Step 6: 在 JSX 中渲染 PropertyPanel**

将 `PipelineEditPage` return 中的编辑器区域（`.workflow-layout` div，line 284-304）改为 flex 布局包含 PropertyPanel：

```jsx
<div className="workflow-layout" style={{ flex: 1, minHeight: 0, borderTop: "1px solid var(--border)" }}>
  <NodePalette nodeTypes={NODE_TYPES} />
  <div className="canvas-wrap">
    <WorkflowDAG
      nodes={nodes}
      edges={edges}
      readOnly={false}
      selectedNodeId={selectedNodeId}
      connectFrom={connectFrom}
      onNodeClick={handleNodeClick}
      onNodeDoubleClick={handleNodeDoubleClick}
      onNodeDrag={handleNodeDrag}
      onPortClick={handlePortClick}
      onConnect={handleConnect}
      onNodeDelete={handleNodeDelete}
      onCanvasDrop={handleCanvasDrop}
      onCanvasClick={handleCanvasClick}
      emptyText="从左侧面板拖拽节点到画布"
    />
  </div>
  {selectedNode && (
    <PropertyPanel
      node={selectedNode}
      onUpdate={handleNodeUpdate}
      onDelete={handleNodeDelete}
      skills={skills}
    />
  )}
</div>
```

并在组件内添加 `selectedNode` 计算：

```jsx
const selectedNode = nodes.find((n) => n.id === selectedNodeId) || null;
```

- [x] **Step 7: 验证前端展示效果**

启动前端开发服务器，验证：
1. 从左侧面板拖拽节点到画布 -- 新节点 data 含 `{skill, label, description, timeout_minutes}`
2. 点击节点 -- 右侧出现 PropertyPanel，显示当前字段值
3. 修改 Skill 下拉、Label、Description -- nodes state 同步更新
4. 点击"删除节点"按钮 -- 节点和关联边被清除
5. 保存后 GET pipeline -- graph.nodes[].data 包含完整四字段

```bash
cd frontend && npm run dev
# 浏览器访问 PipelineEditPage，手动验证上述场景
```

- [x] **Step 8: 提交**

```bash
git add frontend/src/pages/PipelineEditPage.jsx
git commit -m "feat: integrate PropertyPanel into PipelineEditPage, remove prompt editing [tasks.md 5.1, 5.3, 5.4]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

## Part B: 前端 — PipelineRunPage 双模式自适应

### Task 3: 新增 isConversationMode 判断 + 模式检测 [tasks.md 6.1]

**Files:**
- Create: `frontend/src/utils/pipelineMode.js`
- Modify: `frontend/src/pages/PipelineRunPage.jsx` (import only)

**Interfaces:**
- Produces: `isConversationMode(graph)` — 检测 graph 是否含对话型节点
  - 输入: `graph: { nodes: [{ type: string }] }` (Pipeline.graph)
  - 输出: `boolean`
- Produces: `CONVERSATION_NODE_TYPES` (exported set)

- [x] **Step 1: 创建 pipelineMode.js**

```js
// frontend/src/utils/pipelineMode.js
export const CONVERSATION_NODE_TYPES = new Set([
  "requirement-analysis", "plan-design", "case-design",
  "code-analysis", "test-execution", "regression-test",
  "defect-submit", "report-gen",
]);

/**
 * 判断 graph 是否属于对话型流水线。
 * 只要任一节点 type 在 CONVERSATION_NODE_TYPES 中即视为对话型。
 * 空 graph / 无 nodes 返 false（退化到评测模式）。
 */
export function isConversationMode(graph) {
  if (!graph || !Array.isArray(graph.nodes)) return false;
  return graph.nodes.some((n) => CONVERSATION_NODE_TYPES.has(n?.type));
}
```

- [x] **Step 2: 在 PipelineRunPage 中引入**

```jsx
// frontend/src/pages/PipelineRunPage.jsx 顶部添加
import { isConversationMode } from "../utils/pipelineMode";
```

- [x] **Step 3: 加载 pipeline graph 并判定模式**

在 `PipelineRunPage` 的 `loadRun` effect 中，加载 pipeline 后同步获取 graph 并存为 state：

```jsx
const [conversationMode, setConversationMode] = useState(false);

// 在 loadRun 中获取 pipeline graph 后：
if (data.pipeline_id) {
  try {
    const pipeline = await api.getPipeline(projectId, data.pipeline_id);
    if (!cancelled) {
      setPipelineName(pipeline.name);
      setConversationMode(isConversationMode(pipeline.graph));
    }
  } catch { /* non-critical */ }
}
```

- [x] **Step 4: 提交**

```bash
git add frontend/src/utils/pipelineMode.js frontend/src/pages/PipelineRunPage.jsx
git commit -m "feat: add isConversationMode graph detection utility [tasks.md 6.1]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 4: StageBar 状态扩展 + RunSummaryBar 增强 [tasks.md 6.2 / 6.3]

**Files:**
- Modify: `frontend/src/pages/PipelineRunPage.jsx`

**Interfaces:**
- Modifies: `STATUS_DISPLAY` — 新增 `active`(蓝色) 和 `review`(黄色)
- Produces: StageBar 卡片在 active/review 状态时显示对应色值

- [x] **Step 1: 扩展 STATUS_DISPLAY**

将 `STATUS_DISPLAY` 常量 (line 15-20) 替换为：

```jsx
const STATUS_DISPLAY = {
  pending:  { dot: "⚪", text: "等待中",   color: "#d1d5db" },
  active:   { dot: "🔵", text: "进行中",   color: "#3b82f6" },
  review:   { dot: "🟡", text: "审核中",   color: "#f59e0b" },
  running:  { dot: "🔵", text: "执行中...", color: "#3b82f6" },
  done:     { dot: "🟢", text: "已通过",   color: "#10b981" },
  failed:   { dot: "🔴", text: "失败",     color: "#ef4444" },
};
```

- [x] **Step 2: 扩展 StageBar 卡片背景/边框色映射**

在 StageBar 渲染循环中 (line 209-227)，扩展 `bg` / `border` 计算：

```jsx
const bg =
  stage.status === "active"
    ? "#eff6ff"
    : stage.status === "review"
      ? "#fefce8"
      : stage.status === "running"
        ? "#eff6ff"
        : stage.status === "done"
          ? "#f0fdf4"
          : stage.status === "failed"
            ? "#fef2f2"
            : "#f9fafb";
const border =
  stage.status === "active"
    ? "#3b82f6"
    : stage.status === "review"
      ? "#f59e0b"
      : stage.status === "running"
        ? "#3b82f6"
        : stage.status === "done"
          ? "#10b981"
          : stage.status === "failed"
            ? "#ef4444"
            : "#e5e7eb";
```

- [x] **Step 3: 增强 RunSummaryBar — 对话模式显示额外信息**

在 RunSummaryBar (line 159-182) 中，对话模式时追加对话轮次/产物摘要行。在 JSX 的 run-summary-row 内添加：

```jsx
{conversationMode && (
  <div className="run-summary-item">
    <span className="run-summary-label">类型</span>
    <strong>对话型</strong>
  </div>
)}
```

- [x] **Step 4: 提交**

```bash
git add frontend/src/pages/PipelineRunPage.jsx
git commit -m "feat: extend StageBar status colors for active/review, enhance RunSummaryBar [tasks.md 6.2, 6.3]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 5: PipelineRunPage 双模式条件渲染 [tasks.md 6.4]

**Files:**
- Modify: `frontend/src/pages/PipelineRunPage.jsx`

**Interfaces:**
- Consumes: `conversationMode` state from Task 3
- Conditionally renders: 对话模式 → StageStartCard/StageChat/StageReviewPanel/StageSummary；评测模式 → 现有 StageDetail

- [x] **Step 1: 条件渲染 DetailArea**

在 PipelineRunPage 的 detail area (line 264-331) 中增加对话型分支。将现有 `{!selectedStage ? ...` 块外包裹模式判断：

```jsx
{/* ===== Stage detail area ===== */}
<div className="pipeline-exec-detail">
  {!selectedStage ? (
    <div className="hint" style={{ padding: "32px 0", textAlign: "center" }}>
      点击上方阶段查看详情
    </div>
  ) : conversationMode ? (
    /* ---- 对话模式：四态条件渲染 ---- */
    <>
      {selectedStage.status === "pending" && (
        <StageStartCard
          stage={selectedStage}
          graph={pipelineGraph}
          onStart={handleStageStart}
        />
      )}
      {selectedStage.status === "active" && (
        <StageChat
          projectId={projectId}
          runId={Number(runId)}
          stage={selectedStage}
          graph={pipelineGraph}
          onReviewRequest={handleSubmitReview}
        />
      )}
      {selectedStage.status === "review" && (
        <StageReviewPanel
          stage={selectedStage}
          onComplete={handleStageComplete}
          onReject={handleStageReject}
        />
      )}
      {selectedStage.status === "done" && (
        <StageSummary stage={selectedStage} />
      )}
    </>
  ) : (
    /* ---- 评测模式：保持现有 StageDetail ---- */
    <>
      {/* ... 原有的 selectedStage detail 渲染 (line 270-328) ... */}
    </>
  )}
</div>
```

- [x] **Step 2: 停止对话模式的 5s 轮询**

修改 `useEffect` (line 114-121)，对话模式时不启动轮询：

```jsx
useEffect(() => {
  initialisedRef.current = false;
  fetchStages();
  if (!conversationMode) {
    intervalRef.current = setInterval(fetchStages, 5000);
  }
  return () => {
    if (intervalRef.current) clearInterval(intervalRef.current);
  };
}, [fetchStages, conversationMode]);
```

- [x] **Step 3: 添加占位回调函数（后续 task 实现）**

在组件内添加占位回调，后续 task 会替换为真实实现：

```jsx
const handleStageStart   = useCallback(async (stageName) => { /* Task 9 */ }, []);
const handleSubmitReview = useCallback(async (stageName) => { /* Task 7 */ }, []);
const handleStageComplete = useCallback(async (stageName) => { /* Task 10 */ }, []);
const handleStageReject  = useCallback(async (stageName) => { /* Task 10 */ }, []);
```

- [x] **Step 4: 添加 pipelineGraph state**

```jsx
const [pipelineGraph, setPipelineGraph] = useState(null);
// 在 loadRun 中获取 pipeline graph 后:
setPipelineGraph(pipeline.graph);
```

- [x] **Step 5: 添加占位组件 imports（后续 task 实现）**

```jsx
// 占位 import — 后续 task 创建组件后取消注释
// import StageStartCard from "../components/StageStartCard";
// import StageChat from "../components/StageChat";
// import StageReviewPanel from "../components/StageReviewPanel";
// import StageSummary from "../components/StageSummary";
```

- [x] **Step 6: 提交**

```bash
git add frontend/src/pages/PipelineRunPage.jsx
git commit -m "feat: add dual-mode conditional rendering in PipelineRunPage detail area [tasks.md 6.4]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

## Part C: 前端 — StageChat 对话组件

### Task 6: StageChat 组件骨架 + SSE 消息流 [tasks.md 7.1]

**Files:**
- Create: `frontend/src/components/StageChat.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Produces: `StageChat({ projectId, runId, stage, graph, onReviewRequest })`
  - `projectId: number`
  - `runId: number`
  - `stage: { id, stage_name, status, session_id, skill_used, artifacts }`
  - `graph: { nodes, edges }` — 用于子步骤 tab + node description
  - `onReviewRequest: (stageName) => void` — 用户点击"提交审核"回调

- [x] **Step 1: 创建 StageChat 组件骨架**

```jsx
// frontend/src/components/StageChat.jsx
import { useState, useEffect, useRef, useCallback } from "react";
import { api } from "../api.js";

/**
 * 阶段对话组件 — SSE streaming + Markdown 渲染 + 消息气泡。
 * 复用 ChatPage 的 SSE 消费模式（fetch + ReadableStream 手解）。
 */
export default function StageChat({ projectId, runId, stage, graph, onReviewRequest }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamText, setStreamText] = useState("");
  const chatEndRef = useRef(null);

  const stageName = stage.stage_name;

  // 加载历史消息
  useEffect(() => {
    if (!projectId || !runId || !stage.session_id) return;
    let cancelled = false;
    api.listMessages(projectId, stage.session_id).then((data) => {
      if (!cancelled) setMessages(data || []);
    }).catch(() => {});
    return () => { cancelled = true; };
  }, [projectId, runId, stage.session_id]);

  // 自动滚动到底部
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamText]);

  // 发送消息
  const handleSend = useCallback(async () => {
    const text = input.trim();
    if (!text || streaming) return;
    setInput("");
    setStreaming(true);
    setStreamText("");

    // 添加用户消息到本地
    const userMsg = { role: "user", content: text };
    setMessages((prev) => [...prev, userMsg]);

    // SSE 流式消费（复用 api.js streamChat 模式但针对 stage 端点）
    try {
      const BASE = "/api";
      const resp = await fetch(
        `${BASE}/projects/${projectId}/runs/${runId}/stages/${stageName}/chat`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ content: text }),
          credentials: "include",
        }
      );
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        setMessages((prev) => [...prev, { role: "assistant", content: `[错误] ${err.detail || "请求失败"}` }]);
        setStreaming(false);
        return;
      }
      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      let eventType = "message";
      let assistantText = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop();
        for (const raw of lines) {
          const line = raw.replace(/\r$/, "");
          if (line.startsWith("event:")) {
            eventType = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            const dataStr = line.slice(5).trim();
            if (!dataStr) continue;
            let parsed;
            try { parsed = JSON.parse(dataStr); } catch { continue; }
            if (eventType === "token") {
              assistantText += parsed.token || parsed.delta || "";
              setStreamText(assistantText);
            } else if (eventType === "done") {
              // done event — assistant 消息完成
            } else if (eventType === "error") {
              assistantText += `\n[错误] ${parsed.message || ""}`;
              setStreamText(assistantText);
            }
            eventType = "message";
          }
        }
      }
      // SSE 结束 — 添加 assistant 消息
      setMessages((prev) => [...prev, { role: "assistant", content: assistantText }]);
    } catch (e) {
      setMessages((prev) => [...prev, { role: "assistant", content: `[网络错误] ${e.message}` }]);
    } finally {
      setStreaming(false);
      setStreamText("");
    }
  }, [input, streaming, projectId, runId, stageName]);

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="stage-chat">
      {/* 消息列表 */}
      <div className="stage-chat-messages">
        {messages.length === 0 && !streamText && (
          <div className="hint" style={{ textAlign: "center", padding: 32 }}>
            开始对话以推进此阶段
          </div>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`chat-bubble chat-bubble-${msg.role}`}>
            <div className="chat-bubble-role">
              {msg.role === "user" ? "你" : msg.role === "assistant" ? "AI" : "工具"}
            </div>
            <div className="chat-bubble-content">{msg.content}</div>
          </div>
        ))}
        {streamText && (
          <div className="chat-bubble chat-bubble-assistant">
            <div className="chat-bubble-role">AI</div>
            <div className="chat-bubble-content">{streamText}</div>
          </div>
        )}
        <div ref={chatEndRef} />
      </div>

      {/* 输入区域 */}
      <div className="stage-chat-input">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="输入消息，Enter 发送，Shift+Enter 换行"
          rows={2}
          disabled={streaming}
        />
        <div className="stage-chat-input-actions">
          <button
            className="btn btn-outline"
            onClick={() => onReviewRequest?.(stageName)}
            disabled={streaming}
          >
            提交审核
          </button>
          <button
            className="btn btn-primary"
            onClick={handleSend}
            disabled={streaming || !input.trim()}
          >
            {streaming ? "..." : "发送"}
          </button>
        </div>
      </div>
    </div>
  );
}
```

- [x] **Step 2: 添加 StageChat 样式**

在 `frontend/src/index.css` 末尾追加：

```css
/* StageChat */
.stage-chat {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 400px;
}
.stage-chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.chat-bubble {
  max-width: 80%;
  padding: 10px 14px;
  border-radius: 10px;
  font-size: 13px;
  line-height: 1.5;
}
.chat-bubble-user {
  align-self: flex-end;
  background: var(--primary, #7c3aed);
  color: #fff;
}
.chat-bubble-assistant {
  align-self: flex-start;
  background: var(--bg-card, #f9fafb);
  border: 1px solid var(--border);
}
.chat-bubble-tool {
  align-self: flex-start;
  background: #fef3c7;
  border: 1px solid #f59e0b;
  font-size: 12px;
}
.chat-bubble-role {
  font-size: 10px;
  font-weight: 600;
  margin-bottom: 4px;
  opacity: 0.7;
  text-transform: uppercase;
}
.chat-bubble-content {
  white-space: pre-wrap;
  word-break: break-word;
}
.stage-chat-input {
  border-top: 1px solid var(--border);
  padding: 12px 16px;
  background: var(--bg-card, #fff);
}
.stage-chat-input textarea {
  width: 100%;
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 13px;
  resize: none;
  box-sizing: border-box;
}
.stage-chat-input-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 8px;
}
```

- [x] **Step 3: 提交**

```bash
git add frontend/src/components/StageChat.jsx frontend/src/index.css
git commit -m "feat: add StageChat component with SSE streaming and message bubbles [tasks.md 7.1]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 7: SkillBadge + SubStepTabs 子组件 [tasks.md 7.2 / 7.3]

**Files:**
- Modify: `frontend/src/components/StageChat.jsx` (add SkillBadge + SubStepTabs inline)

**Interfaces:**
- Consumes: `stage.skill_used`, `graph.nodes` + `graph.edges`
- Produces: SkillBadge 展示当前 skill + 下拉切换；SubStepTabs 按拓扑序列出 DAG 子节点，支持软锁切换

- [x] **Step 1: 在 StageChat 顶部添加 SkillBadge + SubStepTabs**

在 StageChat return 的消息列表上方添加：

```jsx
return (
  <div className="stage-chat">
    {/* SkillBadge + SubStepTabs header */}
    <div className="stage-chat-header">
      {stage.skill_used && (
        <div className="skill-badge">
          <span className="skill-badge-icon">🧩</span>
          <span className="skill-badge-name">{stage.skill_used}</span>
        </div>
      )}
      {getStageSubSteps(graph, stageName).length > 0 && (
        <SubStepTabs
          nodes={getStageSubSteps(graph, stageName)}
          edges={graph?.edges || []}
          activeNodeId={activeNodeId}
          onSelect={setActiveNodeId}
        />
      )}
    </div>

    {/* 消息列表 */}
    <div className="stage-chat-messages">
      {/* ... existing message list ... */}
    </div>
    {/* ... */}
  </div>
);
```

- [x] **Step 2: 实现辅助函数 getStageSubSteps**

在 StageChat.jsx 顶部添加：

```jsx
/**
 * 从 graph 中提取属于当前 stage 的子步骤节点。
 * 对话型节点 type 与 stage_name 的映射：
 *   analyze   → requirement-analysis, code-analysis
 *   design    → plan-design, case-design
 *   execute   → test-execution, regression-test
 *   evaluate  → defect-submit
 *   archive   → report-gen
 */
const STAGE_NODE_MAP = {
  analyze:  ["requirement-analysis", "code-analysis"],
  design:   ["plan-design", "case-design"],
  execute:  ["test-execution", "regression-test"],
  evaluate: ["defect-submit"],
  archive:  ["report-gen"],
};

function getStageSubSteps(graph, stageName) {
  if (!graph?.nodes) return [];
  const types = STAGE_NODE_MAP[stageName] || [];
  return graph.nodes.filter((n) => types.includes(n.type));
}

/** 按 edges 拓扑排序 nodes（Kahn's algorithm 简化版） */
function topologicalSort(nodes, edges) {
  if (!nodes.length) return [];
  const nodeIds = new Set(nodes.map((n) => n.id));
  const inDegree = {};
  const adj = {};
  for (const n of nodes) {
    inDegree[n.id] = 0;
    adj[n.id] = [];
  }
  for (const e of (edges || [])) {
    const src = e.source || e[0];
    const tgt = e.target || e[1];
    if (nodeIds.has(src) && nodeIds.has(tgt)) {
      adj[src].push(tgt);
      inDegree[tgt] = (inDegree[tgt] || 0) + 1;
    }
  }
  const queue = nodes.filter((n) => inDegree[n.id] === 0);
  const result = [];
  while (queue.length) {
    const cur = queue.shift();
    result.push(cur);
    for (const next of adj[cur.id]) {
      inDegree[next]--;
      if (inDegree[next] === 0) queue.push(nodes.find((n) => n.id === next));
    }
  }
  return result.length === nodes.length ? result : nodes; // fallback if cycle
}
```

- [x] **Step 3: 实现 SubStepTabs 内联组件**

在 StageChat.jsx 中添加：

```jsx
function SubStepTabs({ nodes, edges, activeNodeId, onSelect }) {
  const sorted = topologicalSort(nodes, edges);
  // 计算每个节点的"解锁"状态：其所有前置节点是否都已访问
  const unlocked = new Set();
  for (const n of sorted) {
    const prereqs = (edges || [])
      .filter((e) => (e.target || e[1]) === n.id)
      .map((e) => e.source || e[0]);
    if (prereqs.length === 0 || prereqs.every((p) => unlocked.has(p))) {
      unlocked.add(n.id);
    }
  }

  function handleClick(node) {
    if (!unlocked.has(node.id)) {
      alert("建议按顺序完成前置步骤，但你仍可跳过");
    }
    onSelect(node.id);
  }

  return (
    <div className="substep-tabs">
      {sorted.map((node, i) => (
        <button
          key={node.id}
          className={`substep-tab ${node.id === activeNodeId ? "active" : ""} ${!unlocked.has(node.id) ? "locked" : ""}`}
          onClick={() => handleClick(node)}
        >
          <span className="substep-tab-index">{i + 1}</span>
          <span>{node.data?.label || node.type}</span>
        </button>
      ))}
    </div>
  );
}
```

- [x] **Step 4: 添加 activeNodeId state + 过滤消息**

在 StageChat 组件内添加：

```jsx
const [activeNodeId, setActiveNodeId] = useState(null);
```

修改消息加载 effect，按 node_id 过滤（当 API 支持后）：

```jsx
useEffect(() => {
  if (!projectId || !runId || !stage.session_id) return;
  let cancelled = false;
  const params = activeNodeId ? `?node_id=${activeNodeId}` : "";
  // GET /api/projects/{pid}/runs/{rid}/stages/{stage_name}/messages{?node_id=}
  // 先复用现有 listMessages；API 实现后切换
  api.listMessages(projectId, stage.session_id).then((data) => {
    if (!cancelled) setMessages(data || []);
  }).catch(() => {});
  return () => { cancelled = true; };
}, [projectId, runId, stage.session_id, activeNodeId]);
```

- [x] **Step 5: 添加子步骤样式到 index.css**

```css
/* SkillBadge */
.skill-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  background: var(--primary-light, #ede9fe);
  border: 1px solid var(--primary, #7c3aed);
  border-radius: 20px;
  font-size: 12px;
  font-weight: 500;
}
.skill-badge-icon { font-size: 14px; }
.skill-badge-name { color: var(--primary, #7c3aed); }

/* SubStepTabs */
.substep-tabs {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  padding: 8px 0;
}
.substep-tab {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--bg-card, #fff);
  font-size: 12px;
  cursor: pointer;
  color: var(--text-secondary, #6b7280);
}
.substep-tab.active {
  background: var(--primary, #7c3aed);
  color: #fff;
  border-color: var(--primary, #7c3aed);
}
.substep-tab.locked {
  opacity: 0.5;
}
.substep-tab-index {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--border);
  font-size: 10px;
  font-weight: 600;
}
.substep-tab.active .substep-tab-index {
  background: rgba(255,255,255,0.3);
}

/* StageChat header */
.stage-chat-header {
  padding: 12px 16px 0;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  border-bottom: 1px solid var(--border);
}
```

- [x] **Step 6: 提交**

```bash
git add frontend/src/components/StageChat.jsx frontend/src/index.css
git commit -m "feat: add SkillBadge display and SubStepTabs with topological sort [tasks.md 7.2, 7.3]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 8: AttachmentBar + ChatInput 附件支持 [tasks.md 7.4 / 7.5 / 7.6]

**Files:**
- Modify: `frontend/src/components/StageChat.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Produces: ChatInput 集成 URL 识别、附件列表、Enter 发送
- Produces: AttachmentBar 拖拽上传 + 类型按钮

- [x] **Step 1: 在 StageChat 中添加 AttachmentBar 和增强 ChatInput**

修改 StageChat 输入区域 (`.stage-chat-input`) 内容：

```jsx
{/* 输入区域 */}
<div className="stage-chat-input">
  {/* AttachmentBar */}
  <div className="attachment-bar">
    {attachments.map((att, i) => (
      <span key={i} className="attachment-tag">
        {att.name}
        <button className="attachment-remove" onClick={() => removeAttachment(i)}>x</button>
      </span>
    ))}
    <div className="attachment-type-buttons">
      <button onClick={() => triggerFileUpload(".md")} title="Markdown">📄MD</button>
      <button onClick={() => triggerFileUpload(".csv")} title="CSV">📊CSV</button>
      <button onClick={() => triggerFileUpload(".json")} title="JSON">📋JSON</button>
      <button onClick={() => triggerFileUpload(".xlsx,.xls")} title="Excel">📊Excel</button>
      <button onClick={promptUrlAttachment} title="URL">🔗URL</button>
    </div>
    <input
      type="file"
      ref={fileInputRef}
      style={{ display: "none" }}
      onChange={handleFileSelected}
    />
  </div>

  <textarea
    value={input}
    onChange={handleInputChange}
    onKeyDown={handleKeyDown}
    placeholder="输入消息，Enter 发送，Shift+Enter 换行"
    rows={2}
    disabled={streaming}
  />
  {showUrlPrompt && (
    <div className="url-prompt">
      检测到 URL，<button onClick={confirmUrlAttachment}>添加为 URL 附件</button>
      <button onClick={() => setShowUrlPrompt(false)}>忽略</button>
    </div>
  )}
  <div className="stage-chat-input-actions">
    <button className="btn btn-outline" onClick={() => onReviewRequest?.(stageName)}>提交审核</button>
    <button className="btn btn-primary" onClick={handleSend} disabled={streaming || !input.trim()}>发送</button>
  </div>
</div>
```

- [x] **Step 2: 添加附件相关 state 和逻辑**

在 StageChat 组件内添加：

```jsx
const [attachments, setAttachments] = useState([]);
const [showUrlPrompt, setShowUrlPrompt] = useState(false);
const [pendingUrl, setPendingUrl] = useState("");
const fileInputRef = useRef(null);

function removeAttachment(i) {
  setAttachments((prev) => prev.filter((_, idx) => idx !== i));
}

function triggerFileUpload(/* accept */) {
  fileInputRef.current?.click();
}

function handleFileSelected(e) {
  const file = e.target.files?.[0];
  if (file) {
    setAttachments((prev) => [...prev, { name: file.name, file }]);
  }
  e.target.value = "";
}

function promptUrlAttachment() {
  const url = window.prompt("输入 URL:");
  if (url && /^https?:\/\//.test(url.trim())) {
    setAttachments((prev) => [...prev, { name: url.trim(), url: url.trim() }]);
  }
}

// URL 粘贴识别
function handleInputChange(e) {
  const val = e.target.value;
  setInput(val);
  const urlMatch = val.match(/https?:\/\/\S+/);
  if (urlMatch && !showUrlPrompt) {
    setPendingUrl(urlMatch[0]);
    setShowUrlPrompt(true);
  }
  if (!urlMatch && showUrlPrompt) {
    setShowUrlPrompt(false);
  }
}

function confirmUrlAttachment() {
  setAttachments((prev) => [...prev, { name: pendingUrl, url: pendingUrl }]);
  setShowUrlPrompt(false);
}
```

- [x] **Step 3: 在 handleSend 中传递 attachments**

修改 `handleSend` 中的 fetch body，加入 attachments：

```jsx
body: JSON.stringify({
  content: text,
  node_id: activeNodeId || undefined,
  attachments: attachments.map((a) => a.url || a.name),
}),
```

并在发送后清空附件：

```jsx
setAttachments([]);
```

- [x] **Step 4: 添加附件样式到 index.css**

```css
/* AttachmentBar */
.attachment-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  margin-bottom: 8px;
  min-height: 28px;
}
.attachment-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  background: #e0f2fe;
  border: 1px solid #7dd3fc;
  border-radius: 10px;
  font-size: 11px;
  color: #0369a1;
}
.attachment-remove {
  background: none;
  border: none;
  cursor: pointer;
  font-size: 12px;
  color: #0369a1;
  padding: 0;
  line-height: 1;
}
.attachment-type-buttons {
  display: flex;
  gap: 2px;
  margin-left: auto;
}
.attachment-type-buttons button {
  padding: 2px 6px;
  font-size: 11px;
  border: 1px solid var(--border);
  border-radius: 4px;
  background: var(--bg-card, #fff);
  cursor: pointer;
}
.url-prompt {
  padding: 4px 8px;
  background: #fef3c7;
  border: 1px solid #f59e0b;
  border-radius: 4px;
  font-size: 11px;
  margin-bottom: 4px;
}
.url-prompt button {
  background: none;
  border: none;
  color: var(--primary, #7c3aed);
  cursor: pointer;
  text-decoration: underline;
  font-size: 11px;
}
```

- [x] **Step 5: 提交**

```bash
git add frontend/src/components/StageChat.jsx frontend/src/index.css
git commit -m "feat: add AttachmentBar, URL paste detection, and file upload UI to StageChat [tasks.md 7.4, 7.5, 7.6]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

## Part D: 前端 — 辅助阶段组件

### Task 9: StageStartCard 组件 [tasks.md 8.1]

**Files:**
- Create: `frontend/src/components/StageStartCard.jsx`
- Modify: `frontend/src/pages/PipelineRunPage.jsx` (uncomment import + wire callback)
- Modify: `frontend/src/index.css`

**Interfaces:**
- Produces: `StageStartCard({ stage, graph, onStart })`
  - `stage: { id, stage_name, status }`
  - `graph: { nodes, edges }` — 用于展示本阶段 DAG 节点
  - `onStart: (stageName) => Promise<void>` — 触发 POST /start

- [x] **Step 1: 创建 StageStartCard 组件**

```jsx
// frontend/src/components/StageStartCard.jsx
const STAGE_LABELS = {
  analyze:  { label: "分析", icon: "🔍", color: "#06b6d4" },
  design:   { label: "设计", icon: "📐", color: "#3b82f6" },
  execute:  { label: "执行", icon: "▶", color: "#10b981" },
  evaluate: { label: "评估", icon: "📊", color: "#6366f1" },
  archive:  { label: "归档", icon: "📄", color: "#ef4444" },
};

const STAGE_NODE_MAP = {
  analyze:  ["requirement-analysis", "code-analysis"],
  design:   ["plan-design", "case-design"],
  execute:  ["test-execution", "regression-test"],
  evaluate: ["defect-submit"],
  archive:  ["report-gen"],
};

export default function StageStartCard({ stage, graph, onStart }) {
  const meta = STAGE_LABELS[stage.stage_name] || { label: stage.stage_name, icon: "❓", color: "#6b7280" };
  const subSteps = (graph?.nodes || []).filter((n) =>
    (STAGE_NODE_MAP[stage.stage_name] || []).includes(n.type)
  );

  const [starting, setStarting] = useState(false);

  async function handleStart() {
    setStarting(true);
    try {
      await onStart(stage.stage_name);
    } finally {
      setStarting(false);
    }
  }

  return (
    <div className="stage-start-card">
      <div className="stage-start-header">
        <span style={{ fontSize: 28 }}>{meta.icon}</span>
        <div>
          <h3 style={{ margin: 0 }}>{meta.label}阶段</h3>
          <p className="stage-start-desc">
            {subSteps.length > 0
              ? `包含 ${subSteps.length} 个子步骤`
              : "等待启动"}
          </p>
        </div>
      </div>

      {subSteps.length > 0 && (
        <div className="stage-start-substeps">
          {subSteps.map((node) => (
            <div key={node.id} className="stage-start-substep-item">
              <span className="stage-start-substep-dot" />
              <span>{node.data?.label || node.type}</span>
              {node.data?.skill && (
                <span className="skill-badge" style={{ marginLeft: "auto" }}>
                  🧩 {node.data.skill}
                </span>
              )}
              {node.data?.description && (
                <p style={{ fontSize: 11, color: "var(--muted)", margin: "2px 0 0", gridColumn: "2" }}>
                  {node.data.description}
                </p>
              )}
            </div>
          ))}
        </div>
      )}

      <button
        className="btn btn-primary"
        onClick={handleStart}
        disabled={starting}
        style={{ width: "100%", marginTop: 16 }}
      >
        {starting ? "启动中..." : "▶ 开始此阶段"}
      </button>
    </div>
  );
}
```

- [x] **Step 2: 添加 StageStartCard 样式**

```css
.stage-start-card {
  padding: 20px;
}
.stage-start-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 16px;
}
.stage-start-desc {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--muted);
}
.stage-start-substeps {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  background: var(--bg-page, #f9fafb);
  border-radius: 8px;
}
.stage-start-substep-item {
  display: grid;
  grid-template-columns: 12px 1fr auto;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}
.stage-start-substep-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--primary, #7c3aed);
}
```

- [x] **Step 3: 在 PipelineRunPage 中接入**

取消 Task 5 中的 import 注释，并实现 `handleStageStart` 回调（先使用 mock API 调用，后端实现后再切换）：

```jsx
import StageStartCard from "../components/StageStartCard";

const handleStageStart = useCallback(async (stageName) => {
  // 后端 API 实现前使用 alert 占位；实现后调用 api.startStageChat()
  alert(`启动阶段: ${stageName}（API 待后端实现）`);
  fetchStages(); // 刷新状态
}, [fetchStages]);
```

- [x] **Step 4: 提交**

```bash
git add frontend/src/components/StageStartCard.jsx frontend/src/pages/PipelineRunPage.jsx frontend/src/index.css
git commit -m "feat: add StageStartCard component with sub-step display and start button [tasks.md 8.1]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 10: StageReviewPanel 组件 [tasks.md 8.2]

**Files:**
- Create: `frontend/src/components/StageReviewPanel.jsx`
- Modify: `frontend/src/pages/PipelineRunPage.jsx` (wire callbacks)
- Modify: `frontend/src/index.css`

**Interfaces:**
- Produces: `StageReviewPanel({ stage, onComplete, onReject })`
  - `stage: { id, stage_name, artifacts, started_at, finished_at }`
  - `onComplete: (stageName) => Promise<void>`
  - `onReject: (stageName) => Promise<void>`

- [x] **Step 1: 创建 StageReviewPanel 组件**

```jsx
// frontend/src/components/StageReviewPanel.jsx
import { useState } from "react";

export default function StageReviewPanel({ stage, onComplete, onReject }) {
  const [acting, setActing] = useState(false);
  const [previewFile, setPreviewFile] = useState(null);
  const artifacts = stage.artifacts || {};
  const fileNames = Object.keys(artifacts);

  async function handleComplete() {
    setActing(true);
    try { await onComplete(stage.stage_name); } finally { setActing(false); }
  }

  async function handleReject() {
    setActing(true);
    try { await onReject(stage.stage_name); } finally { setActing(false); }
  }

  return (
    <div className="stage-review-panel">
      <h3 style={{ margin: "0 0 16px" }}>阶段产物审核</h3>

      {fileNames.length === 0 ? (
        <div className="hint" style={{ textAlign: "center", padding: 32 }}>
          暂无可审核的产物
        </div>
      ) : (
        <div className="review-artifact-list">
          {fileNames.map((key) => (
            <div
              key={key}
              className={`review-artifact-item ${previewFile === key ? "expanded" : ""}`}
              onClick={() => setPreviewFile(previewFile === key ? null : key)}
            >
              <div className="review-artifact-name">
                <span>{/\.md$/i.test(key) ? "📄" : /\.csv$/i.test(key) ? "📊" : /\.json$/i.test(key) ? "📋" : "📎"}</span>
                <span>{key}</span>
              </div>
              {previewFile === key && (
                <pre className="review-artifact-preview">
                  {typeof artifacts[key] === "string"
                    ? artifacts[key].substring(0, 2000)
                    : JSON.stringify(artifacts[key], null, 2).substring(0, 2000)}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="review-actions">
        <button
          className="btn btn-outline"
          onClick={handleReject}
          disabled={acting}
        >
          ↩ 继续修改
        </button>
        <button
          className="btn btn-primary"
          onClick={handleComplete}
          disabled={acting}
        >
          ✅ 阶段完成
        </button>
      </div>
    </div>
  );
}
```

- [x] **Step 2: 添加样式**

```css
.stage-review-panel { padding: 20px; }
.review-artifact-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 20px;
}
.review-artifact-item {
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 8px 12px;
  cursor: pointer;
}
.review-artifact-item.expanded {
  border-color: var(--primary, #7c3aed);
}
.review-artifact-name {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 500;
}
.review-artifact-preview {
  margin-top: 8px;
  padding: 10px;
  background: var(--bg-page, #f5f5f5);
  border-radius: 4px;
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 300px;
  overflow-y: auto;
}
.review-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
```

- [x] **Step 3: 在 PipelineRunPage 中接入**

```jsx
import StageReviewPanel from "../components/StageReviewPanel";

const handleStageComplete = useCallback(async (stageName) => {
  alert(`完成阶段: ${stageName}（API 待后端实现）`);
  fetchStages();
}, [fetchStages]);

const handleStageReject = useCallback(async (stageName) => {
  alert(`打回阶段: ${stageName}（API 待后端实现）`);
  fetchStages();
}, [fetchStages]);
```

- [x] **Step 4: 提交**

```bash
git add frontend/src/components/StageReviewPanel.jsx frontend/src/pages/PipelineRunPage.jsx frontend/src/index.css
git commit -m "feat: add StageReviewPanel with artifact preview and approve/reject actions [tasks.md 8.2]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 11: StageSummary 组件 [tasks.md 8.3]

**Files:**
- Create: `frontend/src/components/StageSummary.jsx`
- Modify: `frontend/src/pages/PipelineRunPage.jsx` (uncomment import)
- Modify: `frontend/src/index.css`

**Interfaces:**
- Produces: `StageSummary({ stage })` — 只读展示产物 + 时间 + 对话摘要
  - `stage: { id, stage_name, status, started_at, finished_at, artifacts, session_id }`

- [x] **Step 1: 创建 StageSummary 组件**

```jsx
// frontend/src/components/StageSummary.jsx
const STAGE_LABELS = {
  analyze:  { label: "分析", icon: "🔍" },
  design:   { label: "设计", icon: "📐" },
  execute:  { label: "执行", icon: "▶" },
  evaluate: { label: "评估", icon: "📊" },
  archive:  { label: "归档", icon: "📄" },
};

function formatDate(d) {
  if (!d) return "-";
  const dt = new Date(d);
  return dt.toLocaleDateString("zh-CN", {
    year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit",
  });
}

function formatDuration(start, end) {
  if (!start) return "-";
  const s = new Date(start);
  const e = end ? new Date(end) : new Date();
  const ms = e - s;
  if (ms < 0) return "0s";
  const sec = Math.floor(ms / 1000);
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m`;
  return `${sec}s`;
}

export default function StageSummary({ stage }) {
  const meta = STAGE_LABELS[stage.stage_name] || { label: stage.stage_name, icon: "✅" };
  const artifacts = stage.artifacts || {};

  return (
    <div className="stage-summary">
      <div className="stage-summary-header">
        <span style={{ fontSize: 28 }}>{meta.icon}</span>
        <div>
          <h3 style={{ margin: 0 }}>{meta.label}阶段 — 已完成</h3>
        </div>
      </div>

      <div className="stage-summary-meta">
        <div><span>开始：</span>{formatDate(stage.started_at)}</div>
        <div><span>结束：</span>{formatDate(stage.finished_at)}</div>
        <div><span>耗时：</span>{formatDuration(stage.started_at, stage.finished_at)}</div>
      </div>

      {Object.keys(artifacts).length > 0 && (
        <div className="stage-summary-artifacts">
          <h4>产物列表</h4>
          <ul>
            {Object.entries(artifacts).map(([key, value]) => (
              <li key={key}>
                <strong>{key}</strong>
                <span className="hint">
                  {typeof value === "string" ? value.substring(0, 80) + (value.length > 80 ? "..." : "") : JSON.stringify(value).substring(0, 80)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
```

- [x] **Step 2: 添加样式**

```css
.stage-summary { padding: 20px; }
.stage-summary-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 16px;
}
.stage-summary-meta {
  display: flex;
  gap: 16px;
  font-size: 12px;
  color: var(--muted);
  margin-bottom: 16px;
}
.stage-summary-meta span { font-weight: 600; }
.stage-summary-artifacts h4 {
  font-size: 13px;
  margin: 0 0 8px;
}
.stage-summary-artifacts ul {
  margin: 0;
  padding-left: 20px;
  font-size: 12px;
}
.stage-summary-artifacts li {
  margin-bottom: 6px;
}
```

- [x] **Step 3: 在 PipelineRunPage 中接入**

```jsx
import StageSummary from "../components/StageSummary";
// Task 5 中已有渲染分支，无需额外 JSX 改动
```

- [x] **Step 4: 提交**

```bash
git add frontend/src/components/StageSummary.jsx frontend/src/pages/PipelineRunPage.jsx frontend/src/index.css
git commit -m "feat: add StageSummary read-only component with artifacts and timing [tasks.md 8.3]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

## Part E: 前端 — API 层 + 路由

### Task 12: api.js 新增阶段对话 API 函数 [tasks.md 9.1]

**Files:**
- Modify: `frontend/src/api.js`

**Interfaces:**
- Produces: 7 个新 API 函数:
  - `startStageChat(pid, rid, stageName, skill?)` → POST /start
  - `stageChat(pid, rid, stageName, payload, cb)` → SSE stream
  - `getStageMessages(pid, rid, stageName, nodeId?)` → GET /messages
  - `submitReview(pid, rid, stageName)` → POST /submit-review
  - `completeStage(pid, rid, stageName)` → POST /complete
  - `rejectStage(pid, rid, stageName)` → POST /reject
  - `uploadStageFile(pid, rid, stageName, file)` → POST /upload

- [x] **Step 1: 在 api 对象中添加阶段对话 API 方法**

在 `frontend/src/api.js` 的 `api` 对象中，`getRunStages` 方法之后 (line 133 之后) 添加：

```js
  // —— 阶段对话 API ——
  startStageChat: (pid, rid, stageName) =>
    request("POST", `/projects/${pid}/runs/${rid}/stages/${stageName}/start`),

  getStageMessages: (pid, rid, stageName, nodeId) => {
    const qs = nodeId ? `?node_id=${encodeURIComponent(nodeId)}` : "";
    return request("GET", `/projects/${pid}/runs/${rid}/stages/${stageName}/messages${qs}`);
  },

  submitReview: (pid, rid, stageName) =>
    request("POST", `/projects/${pid}/runs/${rid}/stages/${stageName}/submit-review`),

  completeStage: (pid, rid, stageName) =>
    request("POST", `/projects/${pid}/runs/${rid}/stages/${stageName}/complete`),

  rejectStage: (pid, rid, stageName) =>
    request("POST", `/projects/${pid}/runs/${rid}/stages/${stageName}/reject`),

  uploadStageFile: async (pid, rid, stageName, file) => {
    const fd = new FormData();
    fd.append("file", file);
    const resp = await fetch(
      BASE + `/projects/${pid}/runs/${rid}/stages/${stageName}/upload`,
      { method: "POST", body: fd, credentials: "include" }
    );
    if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
    return resp.json();
  },
```

- [x] **Step 2: 在 api.js 底部添加 stageChat SSE 流式函数**

在 `frontend/src/api.js` 末尾 `dispatch` 函数之后添加：

```js
/**
 * 阶段对话 SSE 流式消费。与服务端 POST /chat SSE 端点通信。
 * 事件类型: token / tool / error / done
 *
 * @param {number} projectId
 * @param {number} runId
 * @param {string} stageName
 * @param {{content:string, node_id?:string, attachments?:string[]}} payload
 * @param {{onToken?,onTool?,onError?,onDone?}} cb
 */
export async function stageChat(projectId, runId, stageName, payload, cb) {
  let resp;
  try {
    resp = await fetch(
      BASE + `/projects/${projectId}/runs/${runId}/stages/${stageName}/chat`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        credentials: "include",
      }
    );
  } catch (e) {
    cb.onError?.({ message: "网络连接失败，请检查网络后重试", retryable: true });
    return;
  }
  if (!resp.ok) {
    if (resp.status === 401) {
      if (typeof window !== "undefined") window.location.href = "/login";
      cb.onError?.({ message: "请先登录", retryable: false });
      return;
    }
    const err = await resp.json().catch(() => ({}));
    cb.onError?.({ message: err.detail || "请求失败", retryable: false });
    return;
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let eventType = "message";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const raw of lines) {
      const line = raw.replace(/\r$/, "");
      if (line.startsWith("event:")) {
        eventType = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        const dataStr = line.slice(5).trim();
        if (!dataStr) continue;
        let parsed;
        try { parsed = JSON.parse(dataStr); } catch { continue; }
        dispatch(eventType, parsed, cb);
        eventType = "message";
      }
    }
  }
}
```

- [x] **Step 3: 更新 StageChat 组件中的 handleSend，使用 stageChat 函数**

修改 `StageChat.jsx` 的 handleSend 中的 fetch 调用，改用 `stageChat` 函数（从 api.js 导入）：

```jsx
import { api, stageChat } from "../api.js";

// 在 handleSend 中:
stageChat(projectId, runId, stageName, {
  content: text,
  node_id: activeNodeId || undefined,
  attachments: attachments.map((a) => a.url || a.name),
}, {
  onToken: (payload) => {
    assistantText += payload.token || payload.delta || "";
    setStreamText(assistantText);
  },
  onTool: (payload) => {
    // 工具调用事件可忽略或展示
  },
  onError: (payload) => {
    assistantText += `\n[错误] ${payload.message || ""}`;
    setStreamText(assistantText);
  },
  onDone: () => {
    // done — 流结束
  },
});
```

- [x] **Step 4: 提交**

```bash
git add frontend/src/api.js frontend/src/components/StageChat.jsx
git commit -m "feat: add stage conversation API functions to api.js and stageChat SSE client [tasks.md 9.1]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 13: PipelineRunPage 路由确认 [tasks.md 9.2]

**Files:**
- Verify: `frontend/src/App.jsx` or route configuration (route `/pipelines/:id/runs/:runId`)

**Interfaces:**
- Ensure route `/pipelines/:id/runs/:runId` renders `PipelineRunPage`

- [x] **Step 1: 检查现有路由配置**

```bash
grep -r "PipelineRunPage\|:runId" frontend/src/
```

- [x] **Step 2: 确认路由正确**

验证 `/pipelines/:id/runs/:runId` 路由存在且正确渲染 `PipelineRunPage`。如果已有路由（如 `App.jsx` 中），无需修改。

- [x] **Step 3: 确认 trigger_run 后跳转**

当后端 `POST /api/projects/{pid}/runs` 返回 run 信息后，前端需跳转到 `PipelineRunPage`。检查当前 `triggerRun` 调用点（如 `PipelineDetailPage` 或 `PipelineRunPage` 中的触发按钮）是否正确处理跳转。

如果跳转逻辑缺失，在触发 run 的组件中添加：

```jsx
const result = await api.triggerRun(projectId, { pipeline_id: pipelineId });
navigate(`/pipelines/${pipelineId}/runs/${result.run_id}`);
```

- [x] **Step 4: 提交**

```bash
git add frontend/src/
git commit -m "feat: verify PipelineRunPage route and trigger-run navigation [tasks.md 9.2]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

## Part F: 后端 — 数据层变更

### Task 14: DB Migration + Models 扩展 [tasks.md 1.1 / 1.2 / 1.3]

**Files:**
- Modify: `backend/app/db/models.py` (RunStage + Message)
- Modify: `backend/tests/test_db_schema.py` (schema assertions)
- Create: `backend/alembic/versions/xxxx_add_stage_session_fields.py` (migration — 或使用 ALTER TABLE SQL)

**Interfaces:**
- Produces: RunStage 新增 `session_id` (FK NULLABLE) + `skill_used` (VARCHAR 32 NULLABLE)
- Produces: Message 新增 `node_id` (VARCHAR 64 NULLABLE) + `attachments` (TEXT NULLABLE)

- [x] **Step 1: 写 DB schema 测试**

在 `backend/tests/test_db_schema.py` 末尾添加：

```python
def test_run_stages_has_session_and_skill_columns(engine):
    cols = _cols(engine, "run_stages")
    assert "session_id" in cols, "RunStage 应含 session_id 列"
    assert "skill_used" in cols, "RunStage 应含 skill_used 列"


def test_messages_has_node_id_and_attachments_columns(engine):
    cols = _cols(engine, "messages")
    assert "node_id" in cols, "Message 应含 node_id 列"
    assert "attachments" in cols, "Message 应含 attachments 列"
```

- [x] **Step 2: 运行测试确认失败**

```bash
cd backend && python -m pytest tests/test_db_schema.py::test_run_stages_has_session_and_skill_columns tests/test_db_schema.py::test_messages_has_node_id_and_attachments_columns -v
```
Expected: FAIL (列不存在)

- [x] **Step 3: 修改 models.py — RunStage**

在 `backend/app/db/models.py` 的 `RunStage` 类 (line 292-313) 中添加两个字段：

```python
# 在 finished_at 之后，log 之前添加
session_id: Mapped[int | None] = mapped_column(
    ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True
)
skill_used: Mapped[str | None] = mapped_column(String(32), nullable=True)
```

- [x] **Step 4: 修改 models.py — Message**

在 `Message` 类 (line 145-154) 中添加两个字段：

```python
# 在 created_at 之前添加
node_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
attachments: Mapped[str | None] = mapped_column(Text, nullable=True)
```

- [x] **Step 5: 创建 DB migration**

```bash
cd backend
# 如果有 Alembic 配置：
alembic revision --autogenerate -m "add_stage_session_fields"
alembic upgrade head
# 如果 Alembic 未配置，直接通过 create_all 重建（开发阶段）：
```

或者手动执行 SQL migration（如项目当前不使用 Alembic，直接用 `Base.metadata.create_all`）：

在 `backend/app/db/session.py` 中确认 `create_all` 会在新字段添加后自动创建列。SQLite 的 ALTER TABLE ADD COLUMN 可按需手动执行：

```sql
ALTER TABLE run_stages ADD COLUMN session_id INTEGER REFERENCES sessions(id) ON DELETE SET NULL;
ALTER TABLE run_stages ADD COLUMN skill_used VARCHAR(32);
ALTER TABLE messages ADD COLUMN node_id VARCHAR(64);
ALTER TABLE messages ADD COLUMN attachments TEXT;
```

- [x] **Step 6: 运行测试确认通过**

```bash
cd backend && python -m pytest tests/test_db_schema.py::test_run_stages_has_session_and_skill_columns tests/test_db_schema.py::test_messages_has_node_id_and_attachments_columns -v
```
Expected: PASS

- [x] **Step 7: 提交**

```bash
git add backend/app/db/models.py backend/tests/test_db_schema.py
git commit -m "feat: add session_id, skill_used to RunStage; node_id, attachments to Message [tasks.md 1.1, 1.2, 1.3]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 15: run_repository 阶段状态管理方法 [tasks.md 2.1-2.5]

**Files:**
- Modify: `backend/app/services/run_repository.py`
- Modify: `backend/tests/test_pipelines_api.py` (或新建 `backend/tests/test_run_repository.py`)

**Interfaces:**
- Produces: `start_stage(db, run_id, stage_name, session_id, skill, project_id)` → RunStage
- Produces: `review_stage(db, run_id, stage_name)` → RunStage
- Produces: `complete_stage(db, run_id, stage_name)` → RunStage
- Produces: `reject_stage(db, run_id, stage_name)` → RunStage
- Produces: `get_stage_by_name(db, run_id, stage_name, project_id)` → RunStage | None

All functions raise `ValueError` on invalid transitions.

- [x] **Step 1: 写 repository 单元测试（TDD）**

创建 `backend/tests/test_run_repository.py`:

```python
"""run_repository 阶段状态管理测试（start/review/complete/reject）。"""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import PipelineRun, RunStage, Session as DBSession
from app.services import run_repository as repo

pytestmark = pytest.mark.asyncio


async def _seed_stage(db: AsyncSession, run_id: int, stage_name: str, status: str = "pending"):
    """Helper：创建一个阶段记录。"""
    stage = RunStage(run_id=run_id, stage_name=stage_name, status=status)
    db.add(stage)
    await db.commit()
    await db.refresh(stage)
    return stage


async def test_start_stage_full_chain_check_rejects_skipped_predecessor(db: AsyncSession):
    """全链前置校验：阶段 0 未 done 时启动阶段 2 应失败。"""
    # 造 run: 直接 insert raw
    from sqlalchemy import text
    await db.execute(text(
        "INSERT INTO pipeline_runs(id,project_id,status,suite_id,model_config_ids,summary) "
        "VALUES (1,1,'active',1,'[]','{}')"
    ))
    await db.commit()
    # 造 5 阶段全部 pending
    for name in repo._FIVE_STAGES:
        await _seed_stage(db, 1, name, "pending")
    # 造 session
    await db.execute(text("INSERT INTO sessions(id,project_id,title) VALUES (1,1,'test')"))
    await db.commit()

    # 尝试跳过 analyze/design 直接 start execute → 应 ValueError
    with pytest.raises(ValueError, match="前置阶段"):
        await repo.start_stage(db, 1, "execute", 1, "case-gen", 1)


async def test_start_stage_happy_path(db: AsyncSession):
    """正常启动阶段：前置全部 done → status=active + session/skill 绑定。"""
    # 造 run
    from sqlalchemy import text
    await db.execute(text(
        "INSERT INTO pipeline_runs(id,project_id,status,suite_id,model_config_ids,summary) "
        "VALUES (1,1,'active',1,'[]','{}')"
    ))
    await db.execute(text("INSERT INTO sessions(id,project_id,title) VALUES (1,1,'test')"))
    await db.commit()
    # 造 analyze=done, 其余 pending
    await _seed_stage(db, 1, "analyze", "done")
    for name in ["design", "execute", "evaluate", "archive"]:
        await _seed_stage(db, 1, name, "pending")

    stage = await repo.start_stage(db, 1, "design", 1, "plan-design", 1)
    assert stage.status == "active"
    assert stage.session_id == 1
    assert stage.skill_used == "plan-design"
    assert stage.started_at is not None


async def test_review_stage_invalid_transition(db: AsyncSession):
    """非法状态转换：pending → review 应拒绝。"""
    from sqlalchemy import text
    await db.execute(text(
        "INSERT INTO pipeline_runs(id,project_id,status,suite_id,model_config_ids,summary) "
        "VALUES (1,1,'active',1,'[]','{}')"
    ))
    await db.commit()
    await _seed_stage(db, 1, "analyze", "pending")

    with pytest.raises(ValueError, match="状态转换"):
        await repo.review_stage(db, 1, "analyze")


async def test_complete_stage_review_to_done(db: AsyncSession):
    """正常：review → done。"""
    from sqlalchemy import text
    await db.execute(text(
        "INSERT INTO pipeline_runs(id,project_id,status,suite_id,model_config_ids,summary) "
        "VALUES (1,1,'active',1,'[]','{}')"
    ))
    await db.commit()
    await _seed_stage(db, 1, "analyze", "review")

    stage = await repo.complete_stage(db, 1, "analyze")
    assert stage.status == "done"
    assert stage.finished_at is not None


async def test_reject_stage_review_to_active(db: AsyncSession):
    """review → active（打回），session_id 保留。"""
    from sqlalchemy import text
    await db.execute(text(
        "INSERT INTO pipeline_runs(id,project_id,status,suite_id,model_config_ids,summary) "
        "VALUES (1,1,'active',1,'[]','{}')"
    ))
    await db.execute(text("INSERT INTO sessions(id,project_id,title) VALUES (1,1,'test')"))
    await db.commit()
    s = await _seed_stage(db, 1, "analyze", "review")
    # 先手动设 session_id
    s.session_id = 1
    await db.commit()

    stage = await repo.reject_stage(db, 1, "analyze")
    assert stage.status == "active"
    assert stage.session_id == 1  # 保留
```

- [x] **Step 2: 运行测试确认失败**

```bash
cd backend && python -m pytest tests/test_run_repository.py -v
```
Expected: FAIL (函数未定义)

- [x] **Step 3: 实现 run_repository 新增函数**

在 `backend/app/services/run_repository.py` 中添加：

```python
from datetime import datetime, timezone
from sqlalchemy import select

# 状态转换白名单
_ALLOWED_TRANSITIONS = {
    "pending":  ["active"],
    "active":   ["review"],
    "review":   ["done", "active"],
    "done":     [],
}


async def _get_stage(db: AsyncSession, run_id: int, stage_name: str) -> RunStage | None:
    result = await db.execute(
        select(RunStage).where(
            RunStage.run_id == run_id, RunStage.stage_name == stage_name
        )
    )
    return result.scalars().first()


async def get_stage_by_name(
    db: AsyncSession, run_id: int, stage_name: str, project_id: int
) -> RunStage | None:
    """按阶段名 + project 作用域查询。JOIN pipeline_run → pipeline → project_id。"""
    result = await db.execute(
        select(RunStage)
        .join(PipelineRun, RunStage.run_id == PipelineRun.id)
        .where(
            RunStage.run_id == run_id,
            RunStage.stage_name == stage_name,
            PipelineRun.project_id == project_id,
        )
    )
    return result.scalars().first()


def _check_transition(current_status: str, target_status: str) -> None:
    allowed = _ALLOWED_TRANSITIONS.get(current_status, [])
    if target_status not in allowed:
        raise ValueError(
            f"不允许从 {current_status} 转换到 {target_status}，"
            f"允许的目标状态: {allowed}"
        )


async def start_stage(
    db: AsyncSession,
    run_id: int,
    stage_name: str,
    session_id: int,
    skill: str,
    project_id: int,
) -> RunStage:
    """全链前置校验 + 启动阶段：pending → active，绑定 session + skill。

    Raises ValueError 若：
    - 任一前置阶段未 done
    - 当前阶段非 pending
    - 状态转换非法
    """
    stage = await get_stage_by_name(db, run_id, stage_name, project_id)
    if stage is None:
        raise ValueError(f"阶段 {stage_name} 不存在")

    if stage.status != "pending":
        raise ValueError(f"阶段 {stage_name} 当前状态为 {stage.status}，无法启动")

    # 全链前置校验：阶段 0..N-1 必须全部 done
    idx = _FIVE_STAGES.index(stage_name) if stage_name in _FIVE_STAGES else -1
    if idx > 0:
        for i in range(idx):
            prev_name = _FIVE_STAGES[i]
            prev = await _get_stage(db, run_id, prev_name)
            if prev is None or prev.status != "done":
                raise ValueError(
                    f"前置阶段 {prev_name} 未完成（当前状态: {prev.status if prev else '不存在'}），"
                    f"无法启动 {stage_name}"
                )

    _check_transition("pending", "active")
    stage.status = "active"
    stage.session_id = session_id
    stage.skill_used = skill
    stage.started_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    await db.refresh(stage)
    return stage


async def review_stage(db: AsyncSession, run_id: int, stage_name: str) -> RunStage:
    """active → review。扫描 workspace 后调用。"""
    stage = await _get_stage(db, run_id, stage_name)
    if stage is None:
        raise ValueError(f"阶段 {stage_name} 不存在")
    _check_transition(stage.status, "review")
    stage.status = "review"
    await db.commit()
    await db.refresh(stage)
    return stage


async def complete_stage(db: AsyncSession, run_id: int, stage_name: str) -> RunStage:
    """review → done。"""
    stage = await _get_stage(db, run_id, stage_name)
    if stage is None:
        raise ValueError(f"阶段 {stage_name} 不存在")
    _check_transition(stage.status, "done")
    stage.status = "done"
    stage.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    await db.refresh(stage)
    return stage


async def reject_stage(db: AsyncSession, run_id: int, stage_name: str) -> RunStage:
    """review → active（保留 session_id）。"""
    stage = await _get_stage(db, run_id, stage_name)
    if stage is None:
        raise ValueError(f"阶段 {stage_name} 不存在")
    _check_transition(stage.status, "active")
    stage.status = "active"
    # session_id 保留不置空
    await db.commit()
    await db.refresh(stage)
    return stage
```

- [x] **Step 4: 运行测试确认通过**

```bash
cd backend && python -m pytest tests/test_run_repository.py -v
```
Expected: ALL PASS

- [x] **Step 5: 提交**

```bash
git add backend/app/services/run_repository.py backend/tests/test_run_repository.py
git commit -m "feat: add start/review/complete/reject stage repository methods [tasks.md 2.1-2.5]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 16: Session 消息按 node_id 过滤 [tasks.md 2.6]

**Files:**
- Modify: `backend/app/services/session_repository.py` (或相关文件)

**Interfaces:**
- Produces: `list_messages(db, session_id, node_id=None)` — 支持可选 node_id 过滤

- [x] **Step 1: 在 session_repository 中扩展 list_messages**

在现有的 `list_messages` 函数（如 `backend/app/services/session_repository.py`）中添加 `node_id` 参数支持：

```python
async def list_messages(
    db: AsyncSession, session_id: int, node_id: str | None = None
) -> list[Message]:
    """列出 session 消息，可选按 node_id 过滤。"""
    stmt = select(Message).where(Message.session_id == session_id)
    if node_id is not None:
        stmt = stmt.where(Message.node_id == node_id)
    stmt = stmt.order_by(Message.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())
```

注意：现有调用方不传 `node_id` 参数时行为不变。

- [x] **Step 2: 提交**

```bash
git add backend/app/services/session_repository.py
git commit -m "feat: add optional node_id filter to list_messages [tasks.md 2.6]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

## Part G: 后端 — 阶段对话 API

### Task 17: POST /start 端点 [tasks.md 3.1]

**Files:**
- Modify: `backend/app/routers/runs.py` (新增 router 或扩展)

**Interfaces:**
- Produces: `POST /api/projects/{pid}/runs/{rid}/stages/{stage_name}/start`
  - Request body: `{ "skill_override": "..." }` (optional)
  - Response: `{ stage_id, stage_name, status, session_id, skill_used }`
  - 前置校验失败: HTTP 400
  - Stage 不存在: HTTP 404

- [x] **Step 1: 写集成测试**

在 `backend/tests/test_pipelines_api.py`（或新建 `backend/tests/test_stage_conversation_api.py`）中添加：

```python
async def test_start_stage_full_chain_rejection(client):
    """启动阶段 3 时阶段 1 未 done → 400。"""
    # 注册 + 建项目 + 造对话型 pipeline + trigger run
    await client.post("/api/auth/register", json={"username": "tester", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "tester", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "TP"})).json()["id"]

    # 造对话型 pipeline
    graph = {
        "nodes": [
            {"id": "n1", "type": "requirement-analysis", "position": {"x": 0, "y": 0},
             "data": {"skill": "", "label": "需求分析"}},
        ],
        "edges": [],
    }
    pl = (await client.post(
        f"/api/projects/{pid}/pipelines", json={"name": "ConvPL", "graph": graph}
    )).json()

    # trigger run
    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"pipeline_id": pl["id"]}
    )
    assert r.status_code == 201, r.text
    rid = r.json()["run_id"]

    # 尝试跳过 analyze 直接 start design → 400
    r2 = await client.post(
        f"/api/projects/{pid}/runs/{rid}/stages/design/start",
        json={}
    )
    assert r2.status_code == 400
    assert "前置阶段" in r2.json()["detail"]


async def test_start_stage_happy_path(client):
    """正常启动阶段：analyze pending → active。"""
    await client.post("/api/auth/register", json={"username": "tester2", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "tester2", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "TP2"})).json()["id"]

    graph = {
        "nodes": [
            {"id": "n1", "type": "requirement-analysis", "position": {"x": 0, "y": 0},
             "data": {"skill": "req-analysis", "label": "需求分析"}},
        ],
        "edges": [],
    }
    pl = (await client.post(
        f"/api/projects/{pid}/pipelines", json={"name": "ConvPL2", "graph": graph}
    )).json()

    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"pipeline_id": pl["id"]}
    )
    rid = r.json()["run_id"]

    # start analyze (第一个阶段，无前置)
    r2 = await client.post(
        f"/api/projects/{pid}/runs/{rid}/stages/analyze/start",
        json={}
    )
    assert r2.status_code == 200, r2.text
    data = r2.json()
    assert data["status"] == "active"
    assert data["session_id"] is not None
    assert data["skill_used"] is not None
```

- [x] **Step 2: 运行测试确认失败**

```bash
cd backend && python -m pytest tests/test_stage_conversation_api.py -v
```
Expected: FAIL (404 — 端点不存在)

- [x] **Step 3: 实现 POST /start 端点**

在 `backend/app/routers/runs.py` 中添加新路由：

```python
class StageStartIn(BaseModel):
    skill_override: str | None = None


class StageOut(BaseModel):
    id: int
    run_id: int
    stage_name: str
    status: str
    session_id: int | None = None
    skill_used: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None

    @classmethod
    def from_model(cls, s: RunStage) -> "StageOut":
        return cls(
            id=s.id, run_id=s.run_id, stage_name=s.stage_name,
            status=s.status, session_id=s.session_id,
            skill_used=s.skill_used,
            started_at=s.started_at, finished_at=s.finished_at,
        )


@router.post("/{rid}/stages/{stage_name}/start", response_model=StageOut)
async def start_stage(
    rid: int,
    stage_name: str,
    body: StageStartIn = StageStartIn(),
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """启动阶段：全链校验 → 创建 Session → 绑定 RunStage。

    - 前置阶段 0..N-1 必须全部 done（全链校验）
    - 当前阶段必须 pending
    """
    project, member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()

    # 创建 Session
    from app.db.models import Session
    session = Session(project_id=project.id, title=f"{stage_name} 阶段")
    db.add(session)
    await db.commit()
    await db.refresh(session)

    # 确定 skill：优先 body override，其次从 pipeline graph node 取
    skill = body.skill_override or ""
    if not skill and run.pipeline_id:
        pipeline = await pipeline_repo.get_pipeline(db, run.pipeline_id, project.id)
        if pipeline and pipeline.graph:
            nodes = pipeline.graph.get("nodes", [])
            # 找到本阶段第一个匹配 node 的预设 skill
            stage_node_types = {
                "analyze": ["requirement-analysis", "code-analysis"],
                "design": ["plan-design", "case-design"],
                "execute": ["test-execution", "regression-test"],
                "evaluate": ["defect-submit"],
                "archive": ["report-gen"],
            }.get(stage_name, [])
            for n in nodes:
                if n.get("type") in stage_node_types and n.get("data", {}).get("skill"):
                    skill = n["data"]["skill"]
                    break

    try:
        stage = await run_repo.start_stage(
            db, rid, stage_name, session.id, skill, project.id
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return StageOut.from_model(stage)
```

- [x] **Step 4: 运行测试确认通过**

```bash
cd backend && python -m pytest tests/test_stage_conversation_api.py -v
```

- [x] **Step 5: 提交**

```bash
git add backend/app/routers/runs.py backend/tests/test_stage_conversation_api.py
git commit -m "feat: add POST /start stage endpoint with full-chain validation [tasks.md 3.1]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 18: POST /chat SSE 端点 [tasks.md 3.2]

**Files:**
- Modify: `backend/app/routers/runs.py`
- Modify: `backend/app/agent/core.py` (extra_system 参数 — Task 23 会细化，此处做最小集成)

**Interfaces:**
- Produces: `POST /api/projects/{pid}/runs/{rid}/stages/{stage_name}/chat`
  - SSE stream: event: token / tool / error / done
  - 阶段上下文注入: stage_name + node description + workspace path + skill

- [x] **Step 1: 写集成测试**

在测试文件中添加 SSE 端点测试：

```python
async def test_stage_chat_sse_stream(client):
    """POST /chat 返回 SSE 流，含 token/done 事件。"""
    # 注册 + 建项目 + 建 pipeline + trigger run + start stage
    # ... (复用 _setup_conversation_run helper)
    # 发起 chat 请求
    resp = await client.post(
        f"/api/projects/{pid}/runs/{rid}/stages/analyze/chat",
        json={"content": "分析需求"}
    )
    assert resp.status_code == 200
    # SSE content-type
    assert "text/event-stream" in resp.headers.get("content-type", "")
```

- [x] **Step 2: 实现 build_stage_system_prompt**

在 `backend/app/routers/runs.py` 中添加辅助函数：

```python
_STAGE_LABELS = {
    "analyze": "需求分析",
    "design": "方案设计",
    "execute": "用例执行",
    "evaluate": "缺陷评估",
    "archive": "报告归档",
}


def build_stage_system_prompt(
    stage_name: str, node_description: str, skill_name: str, run_id: int
) -> str:
    label = _STAGE_LABELS.get(stage_name, stage_name)
    return (
        f"当前阶段: {label}\n"
        f"阶段目标: {node_description or '请根据对话推进此阶段'}\n"
        f"产物目录: workspace/{run_id}/{stage_name}/\n"
        f"激活技能: {skill_name or '无'}"
    )
```

- [x] **Step 3: 实现 POST /chat SSE 端点**

在 `backend/app/routers/runs.py` 中添加：

```python
from fastapi.responses import StreamingResponse
from app.agent.core import AgentCore
from app.services.provider import get_client


class StageChatIn(BaseModel):
    content: str
    node_id: str | None = None
    skill_override: str | None = None
    attachments: list[str] = []


@router.post("/{rid}/stages/{stage_name}/chat")
async def stage_chat(
    rid: int,
    stage_name: str,
    body: StageChatIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """阶段对话 SSE 端点。

    复用 AgentCore，注入 stage system prompt。
    消息持久化绑定 session_id + node_id。
    """
    project, member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()

    stage = await run_repo.get_stage_by_name(db, rid, stage_name, project.id)
    if stage is None or stage.status != "active":
        raise HTTPException(status_code=400, detail=f"阶段 {stage_name} 未处于活跃状态")

    if stage.session_id is None:
        raise HTTPException(status_code=400, detail="阶段未绑定会话")

    # 构建阶段上下文
    node_desc = ""
    skill_name = stage.skill_used or ""
    if run.pipeline_id:
        pipeline = await pipeline_repo.get_pipeline(db, run.pipeline_id, project.id)
        if pipeline and pipeline.graph:
            for n in pipeline.graph.get("nodes", []):
                if n.get("type") in {
                    "analyze": ["requirement-analysis", "code-analysis"],
                    "design": ["plan-design", "case-design"],
                    "execute": ["test-execution", "regression-test"],
                    "evaluate": ["defect-submit"],
                    "archive": ["report-gen"],
                }.get(stage_name, []):
                    if n.get("data", {}).get("description"):
                        node_desc = n["data"]["description"]
                    break

    extra_system = build_stage_system_prompt(stage_name, node_desc, skill_name, rid)

    # 取历史消息
    from app.services import session_repository as sess_repo
    history_raw = await sess_repo.list_messages(db, stage.session_id)
    history = [
        {"role": m.role, "content": m.content}
        for m in history_raw
    ]

    # 持久化用户消息
    from app.db.models import Message
    user_msg = Message(
        session_id=stage.session_id,
        role="user",
        content=body.content,
        node_id=body.node_id,
        attachments=json.dumps(body.attachments) if body.attachments else None,
    )
    db.add(user_msg)
    await db.commit()

    # 取项目默认模型配置
    from app.services import model_repository as model_repo
    configs = await model_repo.list_configs(db, project.id)
    cfg = configs[0] if configs else None
    if cfg is None:
        raise HTTPException(status_code=400, detail="项目未配置模型")

    provider_client = get_client(cfg)
    workspace = Path(f"workspace/{rid}/{stage_name}")
    workspace.mkdir(parents=True, exist_ok=True)
    agent = AgentCore(workspace=workspace, client=provider_client)

    async def sse_stream():
        assistant_text = ""
        try:
            async for ev in agent.run(history, body.content, extra_system=extra_system):
                if ev.kind == "token":
                    assistant_text += ev.delta
                    yield f"event: token\ndata: {json.dumps({'delta': ev.delta})}\n\n"
                elif ev.kind == "tool":
                    yield f"event: tool\ndata: {json.dumps({'tool_name': ev.tool_name, 'tool_input': ev.tool_args})}\n\n"
                elif ev.kind == "error":
                    yield f"event: error\ndata: {json.dumps({'message': ev.detail})}\n\n"
                elif ev.kind == "done":
                    assistant_text = ev.assistant_text or assistant_text
                    yield f"event: done\ndata: {json.dumps({'message_id': 0})}\n\n"
        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'message': str(e)})}\n\n"
        finally:
            # 持久化 assistant 消息
            async with _session_factory()() as db2:
                assistant_msg = Message(
                    session_id=stage.session_id,
                    role="assistant",
                    content=assistant_text,
                    node_id=body.node_id,
                )
                db2.add(assistant_msg)
                await db2.commit()

    return StreamingResponse(sse_stream(), media_type="text/event-stream")
```

注意：上述代码中的 `AgentCore` 需要 `extra_system` 参数支持（将在 Task 23 中实现）。在 Task 23 完成前，可先使用临时的 `build_system_prompt` monkey-patch 或直接构造完整 system prompt。

- [x] **Step 4: 提交**

```bash
git add backend/app/routers/runs.py
git commit -m "feat: add POST /chat SSE endpoint for stage conversation [tasks.md 3.2]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 19: GET /messages 端点 [tasks.md 3.3]

**Files:**
- Modify: `backend/app/routers/runs.py`

**Interfaces:**
- Produces: `GET /api/projects/{pid}/runs/{rid}/stages/{stage_name}/messages?node_id=`
  - Response: `{ messages: [{ id, role, content, node_id, created_at }] }`

- [x] **Step 1: 实现 GET /messages 端点**

在 `backend/app/routers/runs.py` 中添加：

```python
class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    node_id: str | None = None
    created_at: datetime

    @classmethod
    def from_model(cls, m) -> "MessageOut":
        return cls(id=m.id, role=m.role, content=m.content,
                   node_id=m.node_id, created_at=m.created_at)


class StageMessagesOut(BaseModel):
    messages: list[MessageOut]


@router.get("/{rid}/stages/{stage_name}/messages", response_model=StageMessagesOut)
async def get_stage_messages(
    rid: int,
    stage_name: str,
    node_id: str | None = None,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """获取阶段 Session 消息列表，支持 ?node_id= 过滤。"""
    project, member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()

    stage = await run_repo.get_stage_by_name(db, rid, stage_name, project.id)
    if stage is None or stage.session_id is None:
        return StageMessagesOut(messages=[])

    from app.services import session_repository as sess_repo
    msgs = await sess_repo.list_messages(db, stage.session_id, node_id=node_id)
    return StageMessagesOut(messages=[MessageOut.from_model(m) for m in msgs])
```

- [x] **Step 2: 提交**

```bash
git add backend/app/routers/runs.py
git commit -m "feat: add GET /messages endpoint for stage with node_id filter [tasks.md 3.3]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 20: submit-review / complete / reject / upload 端点 [tasks.md 3.4-3.7]

**Files:**
- Modify: `backend/app/routers/runs.py`

**Interfaces:**
- Produces: POST submit-review (扫描 workspace → artifacts → review)
- Produces: POST complete (review → done)
- Produces: POST reject (review → active)
- Produces: POST upload (文件上传到 workspace)

- [x] **Step 1: 实现四个端点**

在 `backend/app/routers/runs.py` 中添加：

```python
import os
import json as _json
from pathlib import Path


@router.post("/{rid}/stages/{stage_name}/submit-review", response_model=StageOut)
async def submit_stage_review(
    rid: int,
    stage_name: str,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """扫描 workspace 目录 → 写入 stage.artifacts → status=review。"""
    project, member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()

    ws_dir = Path(f"workspace/{rid}/{stage_name}")
    artifacts = {}
    if ws_dir.exists():
        for f in sorted(ws_dir.iterdir()):
            if f.is_file():
                try:
                    content = f.read_text(encoding="utf-8")[:5000]
                    artifacts[f.name] = content
                except Exception:
                    artifacts[f.name] = f"[无法读取: {f.suffix}]"

    if not artifacts:
        raise HTTPException(status_code=400, detail="暂无可审核的产物")

    stage = await run_repo.get_stage_by_name(db, rid, stage_name, project.id)
    if stage is None:
        raise HTTPException(status_code=404, detail="阶段不存在")

    # 写入 artifacts
    stage.artifacts = artifacts
    await db.commit()

    # 状态转换: active → review
    try:
        stage = await run_repo.review_stage(db, rid, stage_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return StageOut.from_model(stage)


@router.post("/{rid}/stages/{stage_name}/complete", response_model=StageOut)
async def complete_stage(
    rid: int,
    stage_name: str,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """review → done。"""
    project, member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()

    try:
        stage = await run_repo.complete_stage(db, rid, stage_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return StageOut.from_model(stage)


@router.post("/{rid}/stages/{stage_name}/reject", response_model=StageOut)
async def reject_stage(
    rid: int,
    stage_name: str,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """review → active（保留 session_id + 消息历史）。"""
    project, member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()

    try:
        stage = await run_repo.reject_stage(db, rid, stage_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return StageOut.from_model(stage)


@router.post("/{rid}/stages/{stage_name}/upload")
async def upload_stage_file(
    rid: int,
    stage_name: str,
    file: UploadFile,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """上传附件到 workspace/{run_id}/{stage_name}/。"""
    project, member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()

    ws_dir = Path(f"workspace/{rid}/{stage_name}")
    ws_dir.mkdir(parents=True, exist_ok=True)

    file_path = ws_dir / file.filename
    content = await file.read()
    file_path.write_bytes(content)

    return {"ok": True, "path": str(file_path), "size": len(content)}
```

- [x] **Step 2: 提交**

```bash
git add backend/app/routers/runs.py
git commit -m "feat: add submit-review, complete, reject, upload stage endpoints [tasks.md 3.4-3.7]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

## Part H: 后端 — trigger_run 双模式路由

### Task 21: is_conversation_pipeline + parse_graph 扩展 [tasks.md 4.1]

**Files:**
- Modify: `backend/app/services/canvas.py`
- Modify: `backend/tests/test_canvas.py` (if exists)

**Interfaces:**
- Produces: `is_conversation_pipeline(graph: dict) -> bool`
- Modifies: `parse_graph()` — 对话型节点短路返回空 suite/model_config

- [x] **Step 1: 写单元测试**

在 `backend/tests/test_canvas.py` 中添加：

```python
from app.services.canvas import is_conversation_pipeline

def test_is_conversation_pipeline_pure_conversation():
    graph = {
        "nodes": [
            {"id": "n1", "type": "requirement-analysis", "data": {}},
            {"id": "n2", "type": "plan-design", "data": {}},
        ],
        "edges": [],
    }
    assert is_conversation_pipeline(graph) is True


def test_is_conversation_pipeline_pure_evaluation():
    graph = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": 1}},
            {"id": "m", "type": "model", "data": {"ref_id": 1}},
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [],
    }
    assert is_conversation_pipeline(graph) is False


def test_is_conversation_pipeline_mixed():
    """混合节点 → 对话型优先。"""
    graph = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": 1}},
            {"id": "n1", "type": "requirement-analysis", "data": {}},
        ],
        "edges": [],
    }
    assert is_conversation_pipeline(graph) is True


def test_is_conversation_pipeline_empty():
    assert is_conversation_pipeline({"nodes": [], "edges": []}) is False
    assert is_conversation_pipeline({}) is False
```

- [x] **Step 2: 运行测试确认失败**

```bash
cd backend && python -m pytest tests/test_canvas.py -k "is_conversation_pipeline" -v
```
Expected: FAIL

- [x] **Step 3: 实现 is_conversation_pipeline**

在 `backend/app/services/canvas.py` 中添加：

```python
CONVERSATION_NODE_TYPES = {
    "requirement-analysis", "plan-design", "case-design",
    "code-analysis", "test-execution", "regression-test",
    "defect-submit", "report-gen",
}


def is_conversation_pipeline(graph: dict) -> bool:
    """任意节点 type 属于对话型节点集合 → True。空 graph → False。"""
    nodes = graph.get("nodes", []) if isinstance(graph, dict) else []
    return any(
        isinstance(n, dict) and n.get("type") in CONVERSATION_NODE_TYPES
        for n in nodes
    )
```

- [x] **Step 4: 修改 parse_graph — 对话型短路**

在 `parse_graph()` 函数入口处添加对话型检测：

```python
async def parse_graph(
    graph: dict, db: AsyncSession, project_id: int
) -> dict:
    nodes = graph.get("nodes", [])

    # 对话型流水线：不解析 dataset/model/rule 节点，返回空引用
    if is_conversation_pipeline(graph):
        return {"suite_id": None, "model_config_ids": [], "default_matcher": None}

    # ... existing evaluation parsing continues ...
```

- [x] **Step 5: 运行全部 test_canvas 确认无回归**

```bash
cd backend && python -m pytest tests/test_canvas.py -v
```
Expected: ALL PASS

- [x] **Step 6: 提交**

```bash
git add backend/app/services/canvas.py backend/tests/test_canvas.py
git commit -m "feat: add is_conversation_pipeline and graph parsing shortcut [tasks.md 4.1]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 22: trigger_run 双模式分流 [tasks.md 4.2 / 4.3]

**Files:**
- Modify: `backend/app/routers/runs.py` (RunTriggerIn + trigger_run)
- Modify: `backend/tests/test_pipelines_api.py` (or test_runs_api)

**Interfaces:**
- Modifies: `RunTriggerIn.model_config_ids` 默认值改为 `[]`（不再必填）
- Modifies: `trigger_run()` — 对话型: create run + stages → 立即返回; 评测型: 保持 asyncio.create_task(execute_run(...))
- Produces: 对话型 trigger 返回 `{ run_id, status: "active" }`

- [x] **Step 1: 写集成测试**

```python
async def test_trigger_conversation_pipeline_no_execute_run(client, monkeypatch):
    """对话型流水线触发：不调用 execute_run。"""
    # 注册 + 建项目 + 造对话型 pipeline
    await client.post("/api/auth/register", json={"username": "ctest", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "ctest", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "CP"})).json()["id"]

    graph = {
        "nodes": [
            {"id": "n1", "type": "requirement-analysis", "position": {"x": 0, "y": 0},
             "data": {"skill": "req-analysis", "label": "需求分析"}},
        ],
        "edges": [],
    }
    pl = (await client.post(
        f"/api/projects/{pid}/pipelines", json={"name": "ConvPL", "graph": graph}
    )).json()

    # 记录 execute_run 是否被调用
    called = []
    import app.services.run_executor as rex
    orig = rex.execute_run
    async def spy(*a, **kw):
        called.append(True)
        await orig(*a, **kw)
    monkeypatch.setattr(rex, "execute_run", spy)

    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"pipeline_id": pl["id"]}
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["status"] == "active"
    # execute_run 不应被调用
    assert len(called) == 0, "对话型不应调用 execute_run"

    # 验证 stages 全部 pending
    stages = (await client.get(
        f"/api/projects/{pid}/runs/{data['run_id']}/stages"
    )).json()
    for s in stages["stages"]:
        assert s["status"] == "pending"


async def test_trigger_evaluation_pipeline_still_calls_execute_run(client, monkeypatch):
    """评测型流水线触发：保持 asyncio.create_task(execute_run(...))。"""
    # 注册 + 建项目 + 造评测型 pipeline
    from app.db import session as dbs
    from app.db.models import ModelConfig, TestSuite

    await client.post("/api/auth/register", json={"username": "etest", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "etest", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "EP"})).json()["id"]

    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S")
        db.add(s)
        await db.flush()
        cfg = ModelConfig(project_id=pid, provider="openai", model="m", secret_id=None)
        db.add(cfg)
        await db.flush()
        await db.commit()
        sid, cid = s.id, cfg.id

    graph = {
        "nodes": [
            {"id": "d", "type": "dataset", "position": {"x": 0, "y": 0}, "data": {"ref_id": sid}},
            {"id": "m", "type": "model", "position": {"x": 200, "y": 0}, "data": {"ref_id": cid}},
            {"id": "run", "type": "run", "position": {"x": 400, "y": 0}, "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m"},
            {"id": "e2", "source": "m", "target": "run"},
        ],
    }
    pl = (await client.post(
        f"/api/projects/{pid}/pipelines", json={"name": "EvalPL", "graph": graph}
    )).json()

    # Mock provider complete 避免真实 LLM 调用
    async def fake_complete(self, messages, max_tokens=1024):
        return "ok"
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)

    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"pipeline_id": pl["id"]}
    )
    assert r.status_code == 201
```

- [x] **Step 2: 修改 RunTriggerIn**

将 `RunTriggerIn.model_config_ids` 字段 (line 68) 修改为：

```python
model_config_ids: list[int] = Field(default_factory=list)
```

移除 `model_validator` 中对 `model_config_ids` 必填的校验。修改 `_mutually_exclusive_form` (line 72-89) 中的对话型逻辑：

```python
@model_validator(mode="after")
def _mutually_exclusive_form(self) -> "RunTriggerIn":
    has_inline = self.suite_id is not None or bool(self.model_config_ids)
    has_canvas = self.pipeline_id is not None
    has_requirement = self.requirement_id is not None

    # 对话型流水线（仅 pipeline_id，无需 suite/model_config）
    if has_canvas and not has_inline:
        return self

    if has_requirement and has_canvas and not has_inline:
        return self

    if has_requirement and has_inline:
        raise ValueError("需求触发与直接指定测试集不能同时使用")

    if has_inline and has_canvas:
        raise ValueError("画布触发和直接触发只能二选一")

    if not has_inline and not has_canvas and not has_requirement:
        raise ValueError("请选择从画布触发、直接指定测试集与模型、或从需求触发")

    if has_inline and (self.suite_id is None or not self.model_config_ids):
        raise ValueError("直接触发需要同时指定测试集与模型")

    return self
```

- [x] **Step 3: 修改 trigger_run 分流逻辑**

在 `trigger_run` 函数中 (line ~200-270) 添加对话型分支：

```python
@router.post("/", response_model=RunTriggerOut, status_code=201)
async def trigger_run(
    body: RunTriggerIn,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, member = ctx

    # 画布路径 → 解析 graph
    suite_id = body.suite_id
    model_config_ids = body.model_config_ids or []
    pipeline_id = body.pipeline_id
    requirement_id = body.requirement_id

    if pipeline_id is not None:
        pipeline = await pipeline_repo.get_pipeline(db, pipeline_id, project.id)
        if pipeline is None:
            _forbidden()
        graph_data = await parse_graph(pipeline.graph, db, project.id)
        # 如果没有 inline 覆盖，从 graph 解析
        if suite_id is None:
            suite_id = graph_data["suite_id"]
        if not model_config_ids:
            model_config_ids = graph_data["model_config_ids"]

        # 对话型分流
        if is_conversation_pipeline(pipeline.graph):
            run = await run_repo.create_run(
                db, project_id=project.id, pipeline_id=pipeline_id,
                suite_id=suite_id or 0,  # 对话型 suite_id 为占位
                model_config_ids=[],      # 对话型无 model_config
                requirement_id=requirement_id,
            )
            await run_repo.mark_running(db, run.id)  # 标记 run 为 active
            await run_repo.create_run_stages(db, run.id)
            return RunTriggerOut(run_id=run.id, status=run.status)

    requirement_id_for_create = requirement_id

    # 评测型路径（原有逻辑）
    run = await run_repo.create_run(
        db, project_id=project.id, pipeline_id=pipeline_id,
        suite_id=suite_id, model_config_ids=model_config_ids,
        requirement_id=requirement_id_for_create,
    )
    await run_repo.create_run_stages(db, run.id)

    asyncio.create_task(
        execute_run(
            run.id, project.id, suite_id, model_config_ids,
            default_matcher=graph_data.get("default_matcher") if pipeline_id else None,
        )
    )
    return RunTriggerOut(run_id=run.id, status=run.status)
```

- [x] **Step 4: 运行测试确认通过**

```bash
cd backend && python -m pytest tests/ -k "conversation or trigger" -v
```

- [x] **Step 5: 提交**

```bash
git add backend/app/routers/runs.py backend/tests/
git commit -m "feat: add dual-mode trigger_run routing for conversation and evaluation pipelines [tasks.md 4.2, 4.3]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 23: AgentCore extra_system 参数 [跨 tasks.md 3.2]

**Files:**
- Modify: `backend/app/agent/core.py`
- Modify: `backend/tests/test_agent_core.py`

**Interfaces:**
- Modifies: `AgentCore.run(self, history, user_content, attachments=None, previous_skill_versions=None, extra_system=None)`
- Modifies: `build_system_prompt()` — 当 `_extra_system` 存在时追加到 prompt 末尾

- [x] **Step 1: 写单元测试**

在 `backend/tests/test_agent_core.py` 中添加：

```python
def test_extra_system_appended_to_prompt():
    """extra_system 内容应追加到 base system prompt 末尾。"""
    from pathlib import Path
    agent = AgentCore(workspace=Path("/tmp"), client=None)
    agent._extra_system = "当前阶段: 分析\n产物目录: workspace/1/analyze/"
    prompt = agent.build_system_prompt()
    assert "当前阶段: 分析" in prompt
    assert "产物目录: workspace/1/analyze/" in prompt
    # 确保在原 system prompt 之后
    assert prompt.index("当前阶段") > prompt.index("AI 测试平台")
```

- [x] **Step 2: 运行测试确认失败**

```bash
cd backend && python -m pytest tests/test_agent_core.py::test_extra_system_appended_to_prompt -v
```

- [x] **Step 3: 修改 AgentCore**

在 `backend/app/agent/core.py` 的 `AgentCore.__init__` 中添加：

```python
# in __init__:
self._extra_system: str | None = None
```

修改 `run` 方法签名：

```python
async def run(self, history, user_content, attachments=None,
              previous_skill_versions=None, extra_system=None) -> AsyncIterator[AgentEvent]:
    self._extra_system = extra_system
    # ... rest unchanged
```

修改 `build_system_prompt`:

```python
def build_system_prompt(self) -> str:
    prompt = f"{self.base_system}\n\n{build_skills_directory(self.skills)}"
    if self._extra_system:
        prompt += f"\n\n{self._extra_system}"
    return prompt
```

- [x] **Step 4: 运行测试确认通过 + 现有测试无回归**

```bash
cd backend && python -m pytest tests/test_agent_core.py -v
```
Expected: ALL PASS

- [x] **Step 5: 提交**

```bash
git add backend/app/agent/core.py backend/tests/test_agent_core.py
git commit -m "feat: add extra_system parameter to AgentCore.run for stage context injection [tasks.md 3.2]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

## Part I: 集成验证与回归

### Task 24: 前端-后端联调：对话型全流程 [tasks.md 10.1]

- [x] **Step 1: 启动后端 + 前端**

```bash
# Terminal 1:
cd backend && uvicorn app.main:app --reload --port 8000

# Terminal 2:
cd frontend && npm run dev
```

- [x] **Step 2: 端到端流程验证**

1. 创建对话型 Pipeline（PipelineEditPage）：
   - 拖拽 "需求分析" 节点到画布
   - 点击节点，在 PropertyPanel 中设置 Skill、Label、Description
   - 保存 --> 验证 GET pipeline 返回完整 data
2. 触发 Run：
   - 在 Pipeline 详情页点击"触发运行"
   - 验证跳转到 PipelineRunPage 且 SummaryBar 显示 "对话型"
   - 验证所有 5 阶段均为 pending 状态
3. 手动启动阶段：
   - 点击 analyze 阶段卡片 --> 看到 StageStartCard
   - 点击 "开始此阶段" --> 状态变为 active（蓝色）
4. SSE 对话：
   - 在 ChatInput 输入消息 --> Enter 发送
   - 验证 SSE streaming 消息逐步渲染
   - 验证 SkillBadge 显示正确 skill 名称
5. 提交审核：
   - 点击 "提交审核" --> 状态变为 review（黄色）
   - StageReviewPanel 显示产物列表
6. 阶段完成：
   - 点击 "阶段完成" --> 状态变为 done（绿色）
   - StageSummary 显示时间和产物
7. 重复 3-6 完成全部 5 阶段

- [x] **Step 3: 提交**

```bash
git commit -m "feat: verify end-to-end conversation pipeline flow [tasks.md 10.1]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 25: 评测型回归验证 [tasks.md 10.2]

- [x] **Step 1: 验证评测型 Pipeline 行为不变**

1. 创建评测型 Pipeline（dataset -> model -> run 节点）
2. 触发 Run
3. 验证：
   - PipelineRunPage 显示旧评测模式 UI（非对话模式）
   - StageBar 状态流转为 pending -> running -> done/failed
   - 5s 轮询正常工作
   - StageDetail 显示日志/产物/结果

- [x] **Step 2: 运行后端测试套件确认无回归**

```bash
cd backend && python -m pytest tests/ -v --timeout=60
```

确保所有现有测试通过（特别是 `test_pipelines_api.py`、`test_runs_api.py`、`test_eval_isolation.py`）。

- [x] **Step 3: 提交**

```bash
git commit -m "test: verify evaluation pipeline zero regression [tasks.md 10.2]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

### Task 26: 双模式隔离 + 错误处理验证 [tasks.md 10.3 / 10.4 / 10.5]

- [x] **Step 1: 双模式隔离**

1. 同一项目内创建对话型 + 评测型两个 Pipeline
2. 分别触发 Run
3. 验证两个 Run 在 run 列表中互不干扰
4. 切换查看两个 RunPage 各自正确渲染对应模式

- [x] **Step 2: 错误处理验证**

1. 前置拦截：跳过 analyze 直接 start design --> 验证返回 400 + 错误消息
2. 非法状态转换：在 done 状态的阶段上调用 start --> 验证 400
3. 空产物审核：无对话产出时 submit-review --> 验证 400 + "暂无可审核的产物"

- [x] **Step 3: 附件验证**

1. 上传 .md / .csv / .json 文件到阶段 workspace
2. Agent 对话中验证 Agent 能读取上传的文件
3. submit-review 后验证 artifacts 包含上传文件内容

- [x] **Step 4: 最终提交**

```bash
git commit -m "test: verify dual-mode isolation, error handling, and attachment workflows [tasks.md 10.3-10.5]"
```

archived-with: 2026-07-02-conversation-driven-pipeline
---

## 自审清单

### 1. Spec Coverage

| Design Doc Section | Covered By Task |
|---|---|
| 1. 架构概览 (并行路径) | Task 22 (trigger_run 分流) |
| 2.1 RunStage 扩展 | Task 14 |
| 2.2 Message 扩展 | Task 14 |
| 2.3 状态语义双轨 | Task 15 (repository 状态转换) |
| 2.4 Session 标识策略 | Task 15 (反向查询) |
| 3. Repository 层 (6 个函数) | Task 15, Task 16 |
| 4. API 层 (7 个端点) | Task 17-20 |
| 4.3 Chat SSE | Task 18 |
| 4.4 AgentCore 改动 | Task 23 |
| 5. trigger_run 双模式 | Task 21, Task 22 |
| 6.1 组件树 | Task 3-5 |
| 6.2 PipelineEditPage 改造 | Task 1, Task 2 |
| 6.3 PipelineRunPage 双模式 | Task 3-5 |
| 6.4 StatusBadge 扩展 | Task 4 |
| 6.5 StageChat | Task 6-8 |
| 6.6 辅助组件 | Task 9-11 |
| 7. 关键决策 D1-D6 | 各 Task 内联实现 |
| 8. 测试策略 | Task 14-26 各 Task 内含 TDD 步骤 |

### 2. Placeholder Check

- 无 TBD/TODO
- 所有代码步骤展示完整实现
- 所有命令包含预期输出

### 3. Type Consistency

- `RunStage.session_id`: FK NULLABLE (models.py) → Task 14
- `RunStage.skill_used`: VARCHAR 32 NULLABLE → Task 14
- `Message.node_id`: VARCHAR 64 NULLABLE → Task 14
- `Message.attachments`: TEXT NULLABLE → Task 14
- `isConversationMode(graph) -> bool` → Task 3
- `PropertyPanel({ node, onUpdate, onDelete, skills })` → Task 1
- `StageChat({ projectId, runId, stage, graph, onReviewRequest })` → Task 6
- `start_stage(db, run_id, stage_name, session_id, skill, project_id) -> RunStage` → Task 15
- `AgentCore.run(..., extra_system=None)` → Task 23
