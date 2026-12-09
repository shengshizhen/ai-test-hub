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

```python
CONVERSATION_NODE_TYPES = {
    "requirement-analysis", "plan-design", "case-design",
    "code-analysis", "test-execution", "regression-test",
    "defect-submit", "report-gen",
}
EVALUATION_NODE_TYPES = {"dataset", "model", "rule", "run"}

def is_conversation_pipeline(graph: dict) -> bool:
    nodes = graph.get("nodes", [])
    types = {n.get("type") for n in nodes if isinstance(n, dict)}
    return bool(types & CONVERSATION_NODE_TYPES)
```

- 对话型：建 RunStage(pending) + 等待用户手动启动（不调用 execute_run）
- 评测型：建 RunStage(pending) + asyncio.create_task(execute_run(...))（现有行为）
- 混合型（两类节点都有）：v1 按对话型处理，评测型节点在 execute 阶段作为旧式执行子步骤

### D4: 产物收集机制

submit-review 时：

```python
async def collect_artifacts(run_id: int, stage_name: str) -> dict:
    workspace_root = settings.workspace_dir
    stage_dir = workspace_root / str(run_id) / stage_name
    if not stage_dir.exists():
        return {"files": [], "summary": "无产物"}
    
    files = []
    for f in stage_dir.rglob("*"):
        if f.is_file():
            rel = str(f.relative_to(workspace_root))
            st = f.stat()
            files.append({
                "rel": rel,
                "name": f.name,
                "size": st.st_size,
                "mime": _guess_mime(f.suffix),
            })
    return {
        "files": sorted(files, key=lambda x: x["name"]),
        "summary": f"{len(files)} 个文件",
    }
```

选择扫描而非实时追踪的理由：
- AgentCore 的 tool dispatch 是异步的，前端 SSE 可能丢失 tool 事件（刷新、断网）
- 扫描可以拿到最终一致性（Agent 写完后 file system 即权威）
- 不需要在 AgentCore 内部加钩子，侵入性最小

### D5: AgentCore 上下文注入

阶段对话的 system prompt 需要阶段级上下文（不修改 AgentCore 核心逻辑）：

```python
def build_stage_system(stage_name: str, node: dict) -> str:
    """在 AgentCore.build_system_prompt 基础上叠加阶段上下文。"""
    return f"""当前阶段: {STAGE_META[stage_name]['label']}
阶段目标: {node.get('data', {}).get('description', '完成本阶段工作')}
激活 Skill: {node.get('data', {}).get('skill', '无')}
请专注完成当前阶段任务，产物请写入 workspace 当前阶段目录。"""
```

注入方式：chat endpoint 调用 `core.run()` 前，将阶段 system prompt 作为 `extra_system` 参数传入。AgentCore 内部 `build_system_prompt()` 将 `extra_system` 追加到 skill system prompt 之后。

备选：在 API 层构造 skill 调用语法（`/node-skill user message`），无需改 AgentCore。更简洁但灵活性稍低。v1 选此方案。

## Risks / Trade-offs

| Risk | Impact | Mitigation |
|------|--------|------------|
| Session 消息量大导致上下文膨胀 | 多节点阶段可能累积 50+ 轮对话 | AgentCore 内部 `_MAX_TOOL_ITERS=8` 限制单轮；前端按子步骤过滤消息展示 |
| 双模式维护成本 | PipelineRunPage 需两套渲染逻辑 | 用 `isConversationMode` 判断 + 条件渲染，共享 RunSummaryBar 和 StageBar |
| Agent 写的文件不在阶段目录 | artifacts 扫描遗漏 | system prompt 明确约束产物路径；submit-review 时扫描 session 目录作为补充 |
| 旧流水线触发行为不变 | `trigger_run` 改动引入回归 | 评测型路径完全保留原代码路径，仅新增对话型分支；先测试旧路径不变 |
| workspace 文件积累 | 磁盘占用增长 | 每次 run 的 workspace 目录在 run 归档后可清理（v2 加清理策略） |

## Migration Plan

1. **DB migration**：ALTER TABLE run_stages ADD COLUMN session_id, skill_used；ALTER TABLE messages ADD COLUMN node_id, attachments → 全部 NULLABLE，不影响现有数据
2. **后端**：新增路由渐进上线，现有 endpoints 不变
3. **前端**：PipelineRunPage 内部按 isConversationMode 条件渲染，旧模式路径完全保留
4. **回滚**：DB 字段 nullable 无影响；前端组件回退到旧 PipelineRunPage；后端新路由可独立禁用
5. **数据迁移**：无需——旧 run 的 RunStage 保持 session_id=NULL，PipelineRunPage 检测后渲染旧界面

## Open Questions

- （已解决）DAG 多节点映射 → 方案 C
- （已解决）execute_run 去留 → 保留双模式
- （已解决）产物收集 → submit-review 扫描
- （保留）workspace 清理策略：v2 在 run 归档时清理，v1 手动
- （保留）同一阶段内 DAG 节点间的拓扑排序与依赖：v1 由用户自行按子步骤标签页顺序推进，v2 可加节点间前置校验
