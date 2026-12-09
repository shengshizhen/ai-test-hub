# Comet Design Handoff

- Change: skill-driven-test-execution
- Phase: design
- Mode: compact
- Context hash: 99e34eb6f79bfcfaaf98572d728caab9e1eeba3431b266783dc5104e3cf1dbb8

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/skill-driven-test-execution/proposal.md

- Source: openspec/changes/skill-driven-test-execution/proposal.md
- Lines: 1-33
- SHA256: e24f39be16946f6573589be80adadc35ff9b9fdcce36bb406b4ec08c1abc758d

```md
## Why

平台的 skill 执行目前只取了 OpenClaw 范式的 agent-core 一层：SKILL.md 注入 user turn + 固定工具集（read/write/edit/vision），且明确不含 exec/shell。这个工具集连一个出站 HTTP 请求都发不出去，skill 无法驱动任何真实测试。用户终态要求：通过执行不同 skill 完成 API/UI/单测等不同阶段的测试任务。

本次 change 补齐 skill 执行范式的关键缺口（双路径分流 + gating + http_request 工具），让 skill 第一次具备驱动真实 API 测试的能力，并为后续 UI/单测（沙箱/exec/browser）铺路。参考 OpenClaw skill 执行五件套（① skill 指令 ② 工具层 ③ gating ④ 双模式 ⑤ 沙箱），本次补 ②http_request + ③gating + ④双模式，⑤沙箱/exec/browser 留后续 change。

## What Changes

- **skill 激活双路径分流**：skill 激活时检测 frontmatter `command-dispatch: tool` → bypass AgentCore，直接 `dispatch_tool` 执行（确定性回归路径，结果可重复）；否则走现有 LLM 编排（探索路径）。同一套 skill 机制同时承载探索型与回归型测试，化解「探索 vs 回归」张力。
- **skill gating**：skill 发现阶段按 frontmatter `metadata.requires.bins/env/config/os` 过滤可见性——不满足环境要求的 skill 不进入可见列表（不同部署环境能力不同）。
- **新增 http_request 工具**：基于 httpx（已在依赖），出站 HTTP，host 进程内执行，复用 ProjectSecret 内存解密注入凭证。工具内置基础断言（status_code / body_contains），复杂断言交回 LLM。
- **两个示例 skill**：`api-test`（LLM 编排，探索型）、`api-regression`（command-dispatch:http_request，回归型）。

非本次范围：exec/shell、沙箱隔离层、browser_*/Playwright、LLM-as-judge、定时 run、报告导出；不改 run_executor / 画布 / 评测主线。

## Capabilities

### New Capabilities
<!-- 本次是对已有 skill 执行/管理能力的扩展，不引入新顶层 capability -->

（无）

### Modified Capabilities
- `skill-execution`: skill 激活新增双路径分流（command-dispatch 直接派发工具、bypass 模型）；工具集新增 http_request（出站 HTTP + 基础断言）。
- `skill-management`: skill 发现阶段新增 gating——按 `metadata.requires`（bins/env/config/os）过滤可见性，不满足环境要求的 skill 不进入列表。

## Impact

- **受影响代码**：`backend/app/agent/` 子树为主——`registry.py`（新增 http_request 工具 schema + dispatch 入口）、`core.py`（双路径分流分支）、`skill_engine.py`（gating 过滤）、`skill_prompt.py`（解析 command-dispatch / requires frontmatter）。新增示例 skill 目录 `skills/api-test/`、`skills/api-regression/`。
- **复用既有能力**：`project-secrets`（内存解密注入凭证给 http_request）、`model-configuration`（探索路径仍用 provider.complete）。
- **依赖**：httpx 已在依赖，无新增第三方依赖。
- **安全边界**：维持现有边界——不引入 exec/shell，不引入沙箱；http_request 在 host 进程内执行，凭证仅内存态、全程掩码。
- **回归面**：现有 read/write/edit/vision 工具、LLM 横评 run、画布行为须零回归。
```

## openspec/changes/skill-driven-test-execution/design.md

- Source: openspec/changes/skill-driven-test-execution/design.md
- Lines: 1-92
- SHA256: 20f5a850ff93e9c0f0f9ec2b7480987fe8700e99d92f50603fd25d9215934472

[TRUNCATED]

```md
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
```

Full source: openspec/changes/skill-driven-test-execution/design.md

## openspec/changes/skill-driven-test-execution/tasks.md

- Source: openspec/changes/skill-driven-test-execution/tasks.md
- Lines: 1-42
- SHA256: cb8a3799b5b9079c5d645761308e5836c2eb4d35f4b5cb6738caa9377e08e5db

```md
# Implementation Tasks — skill-driven-test-execution

> 任务按依赖排序：先定 frontmatter 契约与解析，再双路径分流，再 gating，再 http_request 工具，再示例 skill，最后回归验证。
> 带标注的任务（TBD）需在 design 阶段 brainstorming 定稿参数契约/断言 DSL 后再实现。

## 1. frontmatter 契约与解析

- [ ] 1.1 在 `skill_prompt.py`（或 skill 元数据解析处）扩展 frontmatter 解析：识别 `command-dispatch`、`command-tool`、`metadata.requires`（含 bins/env/config/os），产出结构化元数据
- [ ] 1.2 单测覆盖新 frontmatter 字段解析（合规/缺失/非法值各路径）

## 2. skill 激活双路径分流（Decision D1, D2）

- [ ] 2.1 [TBD: 待 design brainstorming 定稿 command-dispatch 参数契约] 在 skill 激活入口（core.py，`_build_user_turn` 之后、`_turn_loop` 之前）插入分流：`command-dispatch: tool` → 直接 `dispatch_tool(command_tool, resolved_args, workspace)` 返回，不进入 `_turn_loop`、不调用 provider
- [ ] 2.2 实现 raw 参数透传：`/skill-name <args>` 的 `<args>` 原文透传给声明工具，不经模型改写
- [ ] 2.3 单测覆盖双路径分流：command-dispatch skill 不调用 provider、结果确定性；普通 skill 仍走 `_turn_loop`

## 3. skill gating 过滤可见性（Decision D3）

- [ ] 3.1 [TBD: 待 design brainstorming 定稿 gating 失败可见性粒度] 在 skill_engine 发现阶段对每个 skill 校验 `metadata.requires`（bins: `shutil.which`；env: `os.environ.get`；config: 指定配置项；os: `platform.system()` 归一），不满足则从可见列表移除
- [ ] 3.2 无 `metadata.requires` 视为无条件可见（零回归）
- [ ] 3.3 单测覆盖 gating：满足约束可见、缺 env/bins/os 隐藏、无 requires 无条件可见

## 4. http_request 工具（Decision D4）

- [ ] 4.1 在 `registry.py` 新增 `http_request` 工具的 OpenAI function-calling schema（method/url/headers/query/body/timeout/可选 expect）
- [ ] 4.2 [TBD: 待 design brainstorming 定稿 expect 断言 DSL/截断阈值/超时默认] 实现 `http_request` dispatch：httpx 在 host 进程内发请求，返回结构化 ToolResult（status_code/headers/body/elapsed_ms）
- [ ] 4.3 实现内置基础断言 `expect`（status_code / body_contains，多条件 AND）：pass/fail + 差异摘要
- [ ] 4.4 凭证注入：经 ProjectSecret 内存解密注入（如 header），返回结果与日志全程掩码（末 4 位），不落盘/不进日志
- [ ] 4.5 单测覆盖 http_request：成功请求、断言 pass/fail、凭证掩码、超时、连接错误不抛异常（返回 ToolResult.ok=False）

## 5. 示例 skill（Decision D5）

- [ ] 5.1 创建 `skills/api-test/SKILL.md`（无 command-dispatch，LLM 编排探索型），正文教 agent 用 http_request 探测接口并做探索性断言
- [ ] 5.2 创建 `skills/api-regression/SKILL.md`（command-dispatch: tool + command-tool: http_request，回归型），frontmatter 声明固定请求模板与基础断言
- [ ] 5.3 手动验收：激活 api-test 走 LLM 编排能发请求；激活 api-regression bypass 模型、结果可重复

## 6. 回归与零回归验证

- [ ] 6.1 验证现有 read/write/edit/vision 工具行为零回归（既有工具单测全过）
- [ ] 6.2 验证 LLM 横评 run（run_executor）与画布行为零回归（本次未改动，冒烟确认）
- [ ] 6.3 验证 command-dispatch 路径零 provider 调用、零 token 消耗
- [ ] 6.4 端到端验收场景（见 spec 验收场景）：gating 生效、双路径各跑通、凭证掩码
```

## openspec/changes/skill-driven-test-execution/specs/skill-execution/spec.md

- Source: openspec/changes/skill-driven-test-execution/specs/skill-execution/spec.md
- Lines: 1-71
- SHA256: 2094b74e9e31b0220107cab991b0fb648b8382a7037621551fd6261c55138a50

```md
## MODIFIED Requirements

### Requirement: 手动激活 skill 经 `<skill>` 注入执行
系统 SHALL 支持用户以 `/skill-name` 手动激活 skill；激活时先检测该 skill 的 frontmatter `command-dispatch`：若为 `tool` 则进入**确定性派发路径**（见下「command-dispatch 确定性派发」requirement），bypass AgentCore 直接 `dispatch_tool` 执行并返回结果；否则把该 skill 的 SKILL.md 正文包成 `<skill name="..." location="...">` 文本作为该轮 agent turn 的 user 消息，进入与普通对话相同的 turn 循环执行（探索路径）。除 command-dispatch 路径外，激活不改变工具集。

#### Scenario: 手动激活并执行（探索路径）
- **WHEN** 用户发送 `/api-test 测试 httpbin.org 的 /get 接口`
- **THEN** 系统定位该 skill（其 frontmatter 无 `command-dispatch: tool`），注入 `<skill>` 文本，执行 agent turn 并流式返回结果

#### Scenario: skill 不注册新工具（探索路径）
- **WHEN** 一个未声明 `command-dispatch: tool` 的 skill 被激活
- **THEN** 该 turn 使用的工具集与普通对话一致（read/vision/write/edit/http_request），不因 skill 增减工具

### Requirement: 固定工具集与安全边界
系统 SHALL 向 agent 提供工具集 `read`、`vision`、`write`、`edit`、`http_request`，其中 `write`/`edit` 的目标路径 MUST 规范化并限定在 workspace 目录内，禁止路径穿越；`http_request` 的目标 SHALL 为出站 HTTP 请求、在 host 进程内执行，凭证经 ProjectSecret 内存解密注入（不落盘、不进日志、全程掩码）；MUST 不提供 exec/shell 工具。

#### Scenario: read 读取 workspace 文本文件
- **WHEN** agent 调用 read 读取 workspace 内的 txt/md 文件
- **THEN** 返回文件文本内容

#### Scenario: read 抽取 docx/pdf 文本
- **WHEN** agent 调用 read 读取 docx/pdf 文件
- **THEN** 系统用对应解析库（python-docx/pypdf）抽取并返回文本

#### Scenario: 路径穿越被拒
- **WHEN** agent 调用 write/edit 指向 workspace 之外的路径（如 `../../etc/...`）
- **THEN** 系统拒绝该操作并返回安全错误

#### Scenario: 不支持的文件格式
- **WHEN** agent 调用 read 读取扫描版 PDF 或加密文件
- **THEN** 系统返回"暂不支持"的友好提示，不崩溃

#### Scenario: http_request 不提供 exec/shell
- **WHEN** 任意 skill 执行
- **THEN** 系统不提供 exec/shell 工具，HTTP 请求在 host 进程内通过 httpx 发出

## ADDED Requirements

### Requirement: command-dispatch 确定性派发
当 skill 的 SKILL.md frontmatter 声明 `command-dispatch: tool` 时，系统 SHALL 在该 skill 被激活时 bypass 模型编排，直接以该 turn 的参数派发到其声明的工具（如 `command-tool: http_request`）执行，结果确定性可重复。派发给工具的参数契约 SHALL 由该 skill 的 frontmatter / 调用参数约定（参考 OpenClaw `{command, commandName, skillName}` + `command-arg-mode: raw`，具体契约在 design 阶段定稿）；系统 MUST 透传用户输入的命令参数原文，不经过模型改写。该路径不消耗 LLM token、不调用 provider。

#### Scenario: 回归型 skill 走确定性派发
- **WHEN** 用户激活 `api-regression`（frontmatter `command-dispatch: tool`、`command-tool: http_request`）
- **THEN** 系统 bypass 模型，直接 dispatch http_request 执行固定请求，不调用任何 provider，结果可重复

#### Scenario: 命令参数原文透传
- **WHEN** command-dispatch skill 被激活且附带命令参数
- **THEN** 参数原文透传给声明工具，不经模型改写或推断

#### Scenario: 无 command-dispatch 走 LLM 编排
- **WHEN** skill 的 frontmatter 未声明 `command-dispatch: tool`
- **THEN** 系统走现有 LLM 编排（探索路径），模型可自主选择调用 http_request 等工具

### Requirement: http_request 工具与基础断言
系统 SHALL 提供 `http_request` 工具，支持配置 method、url、headers、query、body、timeout，经 httpx 在 host 进程内发起出站 HTTP 请求并返回结构化结果（status_code、headers、body、耗时）。该工具 SHALL 支持内置基础断言：调用方可声明期望 `status_code` 与 `body_contains`（多个即 AND），工具在响应满足全部断言时返回 pass、否则返回 fail 并附差异。复杂/语义化断言（如字段语义、JSONPath 条件）不内置，交回 LLM 在探索路径中判定。凭证 SHALL 经 ProjectSecret 内存解密注入（如注入到 header / 由 skill 声明引用），不在工具返回结果或日志中明文回显。

#### Scenario: 探索型 skill 用 http_request 探测接口
- **WHEN** agent 在 api-test skill 探索路径中调用 `http_request` 对目标接口发 GET 请求
- **THEN** 工具返回结构化结果（status_code/headers/body），agent 基于响应内容做探索性断言

#### Scenario: 工具内置基础断言 pass
- **WHEN** 调用 http_request 声明期望 `status_code: 200`
- **THEN** 响应状态码为 200 时工具返回 pass

#### Scenario: 工具内置基础断言 fail
- **WHEN** 调用 http_request 声明期望 `status_code: 200` 且 `body_contains: "ok"`
- **THEN** 响应不含 "ok" 时工具返回 fail 并附实际状态码与 body 摘要

#### Scenario: 凭证注入且不回显
- **WHEN** http_request 引用 ProjectSecret 中的凭证（如 Authorization header）
- **THEN** 凭证经内存解密注入到请求，且工具返回结果与日志中该凭证被掩码（仅显末 4 位），不明文回显
```

## openspec/changes/skill-driven-test-execution/specs/skill-management/spec.md

- Source: openspec/changes/skill-driven-test-execution/specs/skill-management/spec.md
- Lines: 1-37
- SHA256: a17017c023702d87bd9285076a6b63f79c1238d6ffd040344893eddc2b7339fa

```md
## ADDED Requirements

### Requirement: skill gating 按环境能力过滤可见性
系统 SHALL 在 skill 发现阶段解析每个 SKILL.md frontmatter 的 `metadata.requires`（支持 `bins`/`env`/`config`/`os` 四类约束），仅当当前部署环境满足其全部约束时该 skill 才可见；不满足约束的 skill 不进入可见 skill 列表（gating 失败语义为隐藏，具体可见性粒度在 design 阶段定稿）。`bins` 校验可执行文件是否存在于 PATH；`env` 校验环境变量是否已设置；`config` 校验指定配置项是否满足；`os` 校验当前操作系统是否匹配。无 `metadata.requires` 的 skill 视为无条件可见。

#### Scenario: 满足环境约束则可见
- **WHEN** 某 skill 的 `metadata.requires.env` 声明 `OPENAPI_SPEC` 且当前环境已设置该变量
- **THEN** 该 skill 出现在可见 skill 列表中

#### Scenario: 缺依赖则被隐藏
- **WHEN** 某 skill 的 `metadata.requires.bins` 声明 `playwright` 但当前部署环境 PATH 中无该可执行文件
- **THEN** 该 skill 不出现在可见 skill 列表中（gating 生效）

#### Scenario: 无 requires 声明则无条件可见
- **WHEN** 某 skill 的 frontmatter 无 `metadata.requires` 字段
- **THEN** 该 skill 无条件出现在可见 skill 列表（与现有 skill 一致，零回归）

#### Scenario: os 约束过滤
- **WHEN** 某 skill 的 `metadata.requires.os` 声明 `["darwin"]` 但当前部署环境为 linux
- **THEN** 该 skill 不出现在可见 skill 列表中

## MODIFIED Requirements

### Requirement: SKILL.md 自动发现
系统 SHALL 自动扫描 workspace 下 `skills/<skill>/SKILL.md`，发现并以列表形式呈现所有可用 skill；发现阶段 SHALL 对每个 skill 应用 gating（见「skill gating 按环境能力过滤可见性」requirement），仅满足环境约束的 skill 进入可见列表。解析 frontmatter 时 SHALL 识别 `command-dispatch`、`command-tool`、`metadata.requires` 字段，供执行阶段分流使用。

#### Scenario: 发现已有 skill
- **WHEN** workspace 的 skills/ 下存在含 SKILL.md 的目录
- **THEN** 满足 gating 的 skill 出现在列表中，含 name、description、版本指纹

#### Scenario: 新增 skill 自动识别
- **WHEN** 用户在 skills/ 下新建 `<my-skill>/SKILL.md`（含合规 frontmatter）
- **THEN** 无需重启，满足 gating 的该 skill 被自动识别并出现在列表中

#### Scenario: command-dispatch 字段被识别
- **WHEN** 某 skill 的 frontmatter 含 `command-dispatch: tool`
- **THEN** 发现阶段识别该字段，执行阶段据其走确定性派发路径
```

