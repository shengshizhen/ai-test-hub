## Context

平台 skill 执行现状（`skill-driven-test-hub` change 已归档）：仅取 OpenClaw 范式的 agent-core 一层——SKILL.md 注入 user turn + 固定工具集 `read/vision/write/edit`（明确不含 exec/shell）。agent turn 由 `AgentCore._turn_loop` 编排（`_MAX_TOOL_ITERS=8`），工具经 `dispatch_tool(name, args, workspace) -> ToolResult` 分发（`ToolResult` 含 ok/content/detail/args，永不抛异常）。

工具集连一个出站 HTTP 请求都发不出去，skill 无法驱动真实测试。本次补齐范式缺口，使 skill 第一次能驱动 API 测试，为后续 UI/单测（沙箱/exec/browser）铺路。参考 OpenClaw skill 执行五件套（① 指令 ② 工具 ③ gating ④ 双模式 ⑤ 沙箱），本次补 ②http_request + ③gating + ④双模式，⑤留后续。

约束：
- 安全边界维持现状——不引入 exec/shell、不引入沙箱；http_request 在 host 进程内执行。
- 凭证（api_key 等）复用 `project-secrets`：内存解密、仅调用期存活、全程掩码（末 4 位）、不落盘/不进日志。
- 仅动 `backend/app/agent/` 子树 + 新增示例 skill；不改 run_executor / 画布 / 评测主线。
- httpx 已在依赖，无新增第三方依赖。

利益相关方：QA 用户（用 skill 驱动 API 测试）；部署者（不同环境能力不同，需 gating 控制可见性）。

## Goals / Non-Goals

**Goals:**
- skill 激活支持双路径：`command-dispatch: tool` → bypass 模型直接派发工具（回归、确定性可重复、零 token）；默认 → 现有 LLM 编排（探索）。
- skill 发现阶段按 `metadata.requires`（bins/env/config/os）做 gating，过滤可见性。
- 新增 `http_request` 工具（httpx、host 进程内、凭证经 ProjectSecret 内存注入、内置基础断言）。
- 两个示例 skill：`api-test`（LLM 编排探索型）、`api-regression`（command-dispatch 回归型）。
- 现有 read/write/edit/vision 工具与 LLM 横评 run/画布零回归。

**Non-Goals:**
- exec/shell、沙箱隔离层（留后续 change）。
- browser_*/Playwright（留后续 change）。
- LLM-as-judge、定时 run、报告导出。
- 改动 run_executor / 画布 / 评测主线。

## Decisions

### D1. 双路径分流的位置：skill 激活入口（core.py）而非 dispatch_tool
在 `AgentCore` 激活 skill 的入口（`_build_user_turn` 解析 `/skill-name` 之后、进入 `_turn_loop` 之前）插入分流：若 skill frontmatter `command-dispatch: tool`，直接调用 `dispatch_tool(command_tool, resolved_args, workspace)` 并把结果作为该 turn 的输出返回，**不进入 `_turn_loop`、不调用 provider**。

**为何在此分流**：command-dispatch 的语义是「skill = 一条确定性命令」，最贴近激活入口；放在 dispatch_tool 内会让工具层耦合 skill 语义，破坏「工具是平台能力、skill 教如何用工具」的分层。放在激活入口保持 AgentCore 探索路径原封不动，回归面最小。

**替代方案（已否决）**：① 在 dispatch_tool 内按调用来源分流——工具层不应感知 skill；② 新增独立 command-executor 服务——MVP 过度设计，单进程内函数调用即可。

### D2. command-dispatch 参数契约（带 brainstorming 定稿）
倾向参考 OpenClaw：`{command, commandName, skillName}` + `command-arg-mode: raw`——即把用户 `/skill-name <args>` 中的 `<args>` 原文（raw）作为命令参数透传给声明的 `command-tool`，不经模型改写。命令参数到具体工具入参（method/url/headers/body/断言）的映射由该 skill 的 frontmatter / 正文约定。

**为何 raw**：回归路径的核心价值是确定性可重复；任何模型改写都会引入非确定性，违背 command-dispatch 的本意。

**Open Question**：参数映射 DSL 的具体形态（frontmatter 静态模板 vs skill 正文 JSON 结构 vs 用户 JSON 输入直接作为工具 args）——留 design 阶段 brainstorming 定稿。

### D3. gating 钩子位置：skill 发现阶段（skill_engine.py），失败语义=隐藏
在 `skill_engine` 发现并枚举 skill 时，对每个 skill 解析 `metadata.requires` 并校验，不满足的从可见列表移除（隐藏）。无 `requires` 视为无条件可见（零回归）。

**为何隐藏而非灰显+原因**：gating 失败的 skill 在当前环境本就无法执行，灰显+原因会污染目录 prompt 且无实际价值；隐藏保持目录整洁。具体可见性粒度（完全隐藏 vs 仅 debug 模式可见原因）留 design 阶段定稿。

**约束校验实现**：
- `bins`：`shutil.which(name)` 非空。
- `env`：`os.environ.get(name)` 非空。
- `config`：校验指定配置项满足（具体配置来源留 design 阶段定稿）。
- `os`：当前 `platform.system()` 在声明列表内（大小写归一）。

### D4. http_request 工具契约（带 brainstorming 定稿基础断言范围）
工具入参：`method`、`url`、`headers`、`query`、`body`、`timeout`，以及可选 `expect`（基础断言：`status_code`、`body_contains` 列表，多个 AND）。返回结构化 `ToolResult`：`status_code`、`headers`、`body`（截断超长）、`elapsed_ms`，以及断言结果（pass/fail + 差异摘要）。

**为何内置基础断言**：回归路径（command-dispatch）必须有确定性判定，否则「结果可重复」无意义；status_code/body_contains 是最小够用的确定性断言集。复杂/语义化断言（JSONPath 条件、字段语义）不内置——回归路径中可通过组合多个请求+断言近似，探索路径中交 LLM 判定。

**凭证注入**：凭证不作为工具入参明文传入；由 skill 声明引用 ProjectSecret 中的条目，工具在 host 进程内内存解密注入到请求（如 header）。返回结果与日志中凭证掩码。

**Open Question**：`expect` 断言的 DSL 形态、body 截断阈值、超时默认值——留 design 阶段 brainstorming 定稿。

### D5. 示例 skill 结构
- `skills/api-test/SKILL.md`：无 `command-dispatch`，正文教 agent 如何用 `http_request` 探测接口、基于响应做探索性断言（LLM 编排）。
- `skills/api-regression/SKILL.md`：`command-dispatch: tool` + `command-tool: http_request`，frontmatter 声明固定请求模板与基础断言，回归型、确定性可重复。

两个示例验证两条路径端到端可用，并作为用户自定义 skill 的范本。

## Risks / Trade-offs

- **[双路径分流增加激活入口复杂度]** → 分流逻辑独立成纯函数 + 单测覆盖；探索路径保持原 `_turn_loop` 不变，回归面可控。
- **[gating 隐藏导致用户困惑「为何 skill 不见」]** → 接受隐藏语义（D3）；后续可选加 debug 模式显原因，本次不做。
- **[http_request 凭证泄露风险]** → 凭证仅内存解密、注入到请求、返回/日志全程掩码；不进沙箱（host 进程）；单测覆盖掩码逻辑。
- **[基础断言不够用，回归路径表达力受限]** → 接受 MVP 范围；复杂断言留后续 change 或探索路径 LLM 兜底。
- **[command-dispatch 参数映射未定稿]** → 标为 Open Question，design 阶段 brainstorming 定稿后再实现；proposal/spec 已锁定意图（raw 透传、确定性）。

## Migration Plan

- 纯增量：新增 http_request 工具、新增双路径分流分支、新增 gating 过滤、新增示例 skill。
- 无 schema 变更、无破坏性 API 变更、无数据迁移。
- 部署：httpx 已在依赖，无需额外安装；示例 skill 放 workspace `skills/` 自动发现。
- 回滚：移除新增分支/工具/示例 skill 即恢复原状，不影响已有数据与配置。

## Open Questions

1. command-dispatch 参数映射 DSL 形态（D2）——design 阶段 brainstorming 定稿。
2. http_request `expect` 断言 DSL 形态、body 截断阈值、超时默认值（D4）——brainstorming 定稿。
3. gating 失败可见性粒度：完全隐藏 vs debug 模式显原因（D3）——brainstorming 定稿，倾向完全隐藏。
4. command-tool 声明是否支持多步（链式多个工具）——本次倾向单步，多步留后续。
