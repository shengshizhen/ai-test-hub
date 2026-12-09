---
comet_change: skill-driven-test-execution
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-29-skill-driven-test-execution
status: final
---

# 技术设计：skill-driven-test-execution

> 本文档是 HOW 层技术设计。WHAT（目标/范围/非目标/验收场景）以上游 OpenSpec delta spec 为 canonical source：
> `openspec/changes/skill-driven-test-execution/specs/{skill-execution,skill-management}/spec.md`。
> 本文不重复需求 spec，只定实现方案、代码改动点、技术风险与测试策略。

## 1. 背景与改动定位

平台 skill 执行现状（`skill-driven-test-hub` 已归档）：仅落地 OpenClaw 范式的 agent-core 一层——

- **激活**：`AgentCore._build_user_turn`（[core.py:60](backend/app/agent/core.py#L60)）解析 `/skill-name`，调 `format_skill_invocation` 把 SKILL.md 正文包成 `<skill>` 文本注入该轮 user 消息。
- **编排**：`AgentCore._turn_loop`（[core.py:123](backend/app/agent/core.py#L123)）用固定 `_MAX_TOOL_ITERS=8` 编排 agent turn，流式产出 token、处理 tool_calls。
- **分发**：`dispatch_tool(name, args, workspace) -> ToolResult`（[registry.py:73](backend/app/agent/tools/registry.py#L73)），工具集仅 `read/vision/write/edit`，明确不含 exec/shell。`ToolResult` 含 `ok/content/detail/args`，永不抛异常。
- **发现**：`skill_engine.discover_skills`（skill_engine.py）枚举 workspace `skills/<name>/SKILL.md`，手写扁平 frontmatter parser（`_parse_frontmatter`，skill_engine.py:27），不识别嵌套 `metadata.requires`。

**核心缺口**：工具集连一个出站 HTTP 请求都发不出去，skill 无法驱动真实测试；且只有「LLM 编排」一条路径，无法表达「确定性可重复」的回归语义。

**本次补齐 OpenClaw 五件套中的三件**：②http_request 工具 + ③gating（requires）+ ④双路径分流（command-dispatch）。⑤沙箱/exec/browser 明确留后续 change。

## 2. 五项锁定决策（brainstorming 定稿）

### 决策 A1 — frontmatter 解析切换 PyYAML

**问题**：现 `_parse_frontmatter`（skill_engine.py:27）是手写扁平解析，无法读嵌套 `metadata.requires`，而 gating 依赖它。

**方案**：改用 `yaml.safe_load` 解析 frontmatter 块。`ParsedSkill` dataclass（skill_engine.py:17，字段 `name/description/body/source_path/prompt_version/valid/error`）新增字段：

| 新字段 | 类型 | 来源 frontmatter 键 |
|--------|------|---------------------|
| `command_dispatch` | `str \| None` | `command-dispatch`（值为 `tool` 时表示确定性派发） |
| `command_tool` | `str \| None` | `command-tool`（派发目标工具名，如 `http_request`） |
| `requires` | `dict \| None` | `metadata.requires`（含 `bins/env/config/os` 子键） |
| `visible` | `bool` | 由 gating 阶段计算（默认 `True`，详见决策 D1） |

**约束**：PyYAML 6.0.3 已在环境（无新增依赖）。解析失败仍按现 `valid=False` 语义处理（不抛异常，回传 error），保持「解析永不崩」。

**回归面**：替换手写 parser 有小回归面 → 单测覆盖各路径（合规/缺失/非法 frontmatter、嵌套 requires）。

### 决策 B1 — 双路径分流插入点：`AgentCore.run()` 激活入口

**问题**：command-dispatch 的语义是「skill = 一条确定性命令」，分流放哪一层最干净。

**方案**：分流插入点 = `AgentCore.run()`（[core.py:94](backend/app/agent/core.py#L94)），位置在 `_build_user_turn` 解析出激活 skill 之后、进入 `_turn_loop` 之前。

```
run(user_input):
  parsed = _build_user_turn(...)          # 解析 /skill-name，得到激活 skill 的 ParsedSkill
  if parsed.skill_activated and parsed.command_dispatch == "tool":
      → 确定性派发路径（决策 B1）
      resolved = _resolve_command_args(parsed, user_raw_args)   # 静态模板填占位符
      result = await dispatch_tool(parsed.command_tool, resolved, workspace)
      yield result_to_stream(result)
      return                              # 不进 _turn_loop、不调 provider、零 token
  → 探索路径（保持原状）
  await self._turn_loop(...)              # LLM 编排，工具集含 http_request
```

**关键约束**：
- 探索路径 `_turn_loop` 原封不动，回归面最小。
- 确定性路径 **零 provider 调用、零 token 消耗**——这是 command-dispatch 的核心价值。
- 工具层 `dispatch_tool` 不感知 skill 语义，保持「工具是平台能力、skill 教如何用工具」的分层。

**替代方案（已否决）**：① 在 `dispatch_tool` 内按调用来源分流 → 工具层耦合 skill 语义，破坏分层；② 新增独立 command-executor 服务 → MVP 过度设计，单进程内函数调用即可。

**参数契约（raw 透传 + 静态模板）**：参考 OpenClaw `{command, commandName, skillName}` + `command-arg-mode: raw`。用户 `/skill-name <args>` 的 `<args>` 原文不经模型改写；命令参数到工具入参（method/url/headers/body/断言）的映射由该 skill 的 frontmatter 静态请求模板（含 `{host}` 等占位符）填入用户 raw args 后得到。

**模板形态**：frontmatter 内一个静态结构，例如：

```yaml
command-dispatch: tool
command-tool: http_request
command-template:            # 静态请求模板
  method: GET
  url: "{host}/get"
  headers:
    Authorization: "Bearer {token}"
  expect:
    status_code: 200
```

占位符 `{host}` `{token}` 由用户 raw args（`/api-regression host=httpbin.org` 形式）或 ProjectSecret 引用填充。模板化最贴合「固定请求可重复」的回归语义，且不要求用户写 JSON。

### 决策 C1 — http_request 工具契约（结构化断言 + 截断 + 超时）

**位置**：`registry.py` 新增 `http_request` 的 OpenAI function-calling schema + dispatch 实现（httpx，host 进程内）。

**入参**：

| 字段 | 类型 | 说明 |
|------|------|------|
| `method` | str | HTTP 方法 |
| `url` | str | 完整 URL |
| `headers` | dict \| None | 请求头 |
| `query` | dict \| None | query 参数 |
| `body` | dict \| str \| None | 请求体 |
| `timeout` | float \| None | 超时秒数，**默认 30s** |
| `expect` | dict \| None | 基础断言（见下） |

**`expect` 断言 DSL（最小够用）**：
- `status_code: int` — 响应状态码必须等于。
- `body_contains: list[str]` — 响应 body 必须包含列表中每一项（多个即 **AND**）。

满足全部断言 → `pass`；否则 → `fail` 并附差异摘要（实际状态码 + body 摘要）。复杂/语义化断言（JSONPath、字段语义）**不内置**，探索路径交 LLM 判定。

**返回**：结构化 `ToolResult`（复用现有 dataclass），`detail` 含 `status_code / headers / body / elapsed_ms / assertion_result`。body **截断 8KB**（超长截断 + 标记 `[truncated]`），避免长响应撑爆 LLM 上下文。

**凭证注入（安全核心）**：
- 凭证**不**作为工具入参明文传入；由 skill 模板引用 ProjectSecret 条目（如 `{token}` 占位符绑定 secret key）。
- 工具在 host 进程内**内存解密**注入（如填入 `Authorization` header）。
- 返回结果与日志中凭证**全程掩码**（仅显末 4 位），不落盘、不进日志。
- 复用现有 `project-secrets` 的 Fernet 解密链路。

**永不抛异常**：连接错误、超时、DNS 失败均返回 `ToolResult.ok=False`（沿用 `dispatch_tool` 现有异常吞并语义）。

### 决策 D1 — gating 钩子位置：discover 阶段，失败语义=隐藏 + 独立 visible 标志

**位置**：`skill_engine.discover_skills` 发现阶段，对每个 skill 校验 `metadata.requires`。

**校验实现**：
- `bins`：`shutil.which(name)` 非空。
- `env`：`os.environ.get(name)` 非空。
- `config`：校验指定配置项满足（来源为本 change 暂定的运行时配置，MVP 可先支持 env 类）。
- `os`：当前 `platform.system()` 归一后（大小写不敏感）在声明列表内。

**失败语义**：不满足约束 → 设 `ParsedSkill.visible = False`（**独立于 `valid`**）。`build_skills_directory`（[skill_prompt.py:33](backend/app/agent/tools/skill_prompt.py#L33)）过滤条件由 `valid` 改为 `valid and visible`。

**为何用独立 `visible` 而非复用 `valid`**：bad-name（frontmatter 校验失败）与 env-mismatch（gating 不达标）语义不同——前者是 skill 本身有问题，后者是环境不匹配，混用会污染目录语义。

**为何完全隐藏而非灰显+原因**：gating 失败的 skill 在当前环境本就无法执行，灰显+原因会污染目录 prompt 且无实际价值。日志层记录被隐藏的 skill 名 + 原因，留排查痕迹。

**零回归约束**：无 `metadata.requires` 的 skill 视为无条件可见（`visible=True`），与现状一致。

### 决策 E1 — command-tool 单步

本次 command-dispatch 路径只支持**单个** command-tool（一个请求一步出结果）。多步链式（一个 skill 串多个工具/请求）留后续 change。理由：MVP 聚焦验证「双路径 + 确定性可重复」核心价值，多步编排属增量能力。

## 3. 改动文件清单与改动面

| 文件 | 改动 | 决策 |
|------|------|------|
| `backend/app/services/skill_engine.py` | `_parse_frontmatter` 改 yaml；`ParsedSkill` 加 4 字段；`discover_skills` 加 gating 计算 `visible` | A1, D1 |
| `backend/app/agent/tools/skill_prompt.py` | `build_skills_directory` 过滤 `valid and visible` | D1 |
| `backend/app/agent/core.py` | `run()` 激活入口插入双路径分流分支 + `_resolve_command_args` 模板填充 | B1 |
| `backend/app/agent/tools/registry.py` | 新增 `http_request` schema + dispatch（httpx + expect 断言 + 凭证注入 + 掩码 + 截断/超时） | C1 |
| `skills/api-test/SKILL.md` | 新增示例 skill（无 command-dispatch，探索型） | — |
| `skills/api-regression/SKILL.md` | 新增示例 skill（command-dispatch: tool，回归型） | B1, E1 |

**严格不动**：`run_executor`、画布、评测主线、ProjectSecret 加密链路（只复用解密）。无 schema 变更、无破坏性 API、无数据迁移。

## 4. 数据流

### 探索路径（api-test，无 command-dispatch）
```
用户 /api-test 测 httpbin.org /get
  → _build_user_turn 解析，注入 <skill> 文本
  → _turn_loop（LLM 编排）
  → 模型自主调 http_request(method=GET, url=..., expect={status_code:200})
  → dispatch_tool → httpx 发请求 → 结构化 ToolResult（凭证掩码）
  → 模型基于响应做探索性断言 → 流式返回
```

### 回归路径（api-regression，command-dispatch: tool）
```
用户 /api-regression host=httpbin.org
  → _build_user_turn 解析，识别 command_dispatch==tool
  → run() 分流：_resolve_command_args（模板 {host} 填入 httpbin.org）
  → dispatch_tool(http_request, resolved) → httpx 发请求 → expect 断言
  → yield 结构化结果 → return
  （零 provider 调用、零 token、结果可重复）
```

## 5. 测试策略

**单测**：
- frontmatter 解析（A1）：嵌套 requires / 缺失 / 非法 YAML / command-dispatch+command-tool 各路径。
- 双路径分流（B1）：command-dispatch skill 零 provider 调用 + 结果确定性；普通 skill 仍走 `_turn_loop`；模板占位符填充正确。
- gating（D1）：满足约束可见 / 缺 env·bins·os 隐藏 / 无 requires 无条件可见；`visible` 与 `valid` 互不污染。
- http_request（C1）：成功请求 / 断言 pass·fail（含差异摘要）/ 凭证掩码（末 4 位）/ 超时 / 连接错误不抛异常（返回 ok=False）/ body 截断 8KB。

**集成**：激活 api-test（LLM 编排）发请求；激活 api-regression（command-dispatch）bypass 模型、结果可重复。

**回归**：现有 read/write/edit/vision 单测全过；run_executor/画布冒烟零回归；command-dispatch 路径零 provider 调用验证（mock provider 断言未被调用）。

## 6. 风险与取舍

- **替换手写 frontmatter parser 有小回归面** → 单测覆盖兜底；解析失败仍回 `valid=False` 不崩。
- **gating 隐藏致「skill 不见」困惑** → 接受隐藏语义，日志层留排查痕迹；debug 显原因留后续。
- **http_request 凭证泄露风险** → 仅内存解密、注入请求、返回/日志全程掩码；host 进程内执行（非沙箱）；单测覆盖掩码。
- **基础断言表达力有限** → 接受 MVP 范围（status_code + body_contains AND）；复杂断言留后续或探索路径 LLM 兜底。
- **双路径增加激活入口复杂度** → 分流逻辑抽成纯函数 + 单测；探索路径 `_turn_loop` 不变。

## 7. 安全边界（维持现状）

- **不引入** exec/shell、沙箱、browser/Playwright（明确留后续 change）。
- `write/edit` 目标路径继续规范化并限定 workspace 内，拒绝路径穿越。
- 凭证经 Fernet 加密存储、内存解密仅调用期存活、全程掩码（末 4 位）、不落盘不进日志。
- http_request 在 host 进程内执行（非沙箱），目标为出站 HTTP。
