# skill-execution Specification

## Purpose
TBD - created by archiving change skill-driven-test-hub. Update Purpose after archive.
## Requirements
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

### Requirement: 渐进披露与内容哈希版本指纹
系统 SHALL 把所有可见 skill 的目录（name/description/location/version）注入 system prompt 的动态后缀，正文仅在激活时进 user turn；每个 skill 维护 `promptVersion = sha256(SKILL.md 正文)`，当本轮 version 与上一轮不同时提示重读以防使用旧版指令。

#### Scenario: 目录进 system prompt 省正文
- **WHEN** 一个会话开始且存在多个可见 skill
- **THEN** system prompt 仅含各 skill 的目录信息，不含正文

#### Scenario: 正文变更触发重读
- **WHEN** 某 skill 的 SKILL.md 被修改导致 promptVersion 变化
- **THEN** 后续轮次提示该 skill 版本已变，应重读正文后再使用

### Requirement: SSE 流式输出
系统 SHALL 以 SSE（Server-Sent Events）流式返回 agent turn 的生成内容。

#### Scenario: 流式返回生成内容
- **WHEN** agent turn 生成测试用例
- **THEN** 内容以增量片段流式推送到前端，边生成边渲染

### Requirement: 默认仅手动激活，自动路由预留
系统 SHALL 默认仅允许手动 `/skill` 激活（`disable-model-invocation: true`）；自动路由作为 per-skill 可选项预留，MVP 默认关闭。

#### Scenario: 默认不自动路由
- **WHEN** 一个未特别配置的 skill
- **THEN** 仅可被用户手动 `/skill-name` 激活，模型不自动选用

### Requirement: tool_call 消息需符合 OpenAI 兼容格式

系统 SHALL 在 agent turn 循环中回传 assistant 的 `tool_calls` 消息时，构造符合 OpenAI tool calling 规范的结构：每个 tool_call 元素 MUST 含顶层 `type: "function"` 与 `function: { "name": <string>, "arguments": <json-string> }`，以保证 OpenAI 及 DeepSeek 等严格 OpenAI 兼容 provider 在续轮反序列化时不报错。`arguments` MUST 为合法 JSON 字符串。

#### Scenario: 严格 OpenAI 兼容 provider 接受 tool_call 续轮

- **WHEN** agent 第一轮调用工具后，第二轮向严格 OpenAI 兼容 provider（如 DeepSeek）发送含 assistant tool_call 的 messages
- **THEN** 该消息每个 tool_call 元素含 `type: "function"` 与 `function` 对象，provider 不报 `missing field type`，正常续轮返回

#### Scenario: 标准 OpenAI 同样兼容

- **WHEN** 向标准 OpenAI 发送相同结构的 assistant tool_call 消息
- **THEN** 正常续轮，不因补 `type` 字段而报错（该字段属标准规范）

#### Scenario: arguments 序列化为合法 JSON 字符串

- **WHEN** tool_call 的参数含非 ASCII 内容（如中文）
- **THEN** `arguments` 字段为合法 JSON 字符串（`ensure_ascii=False`），provider 能正确解析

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

