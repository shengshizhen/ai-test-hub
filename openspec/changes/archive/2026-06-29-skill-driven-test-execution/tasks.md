# Implementation Tasks — skill-driven-test-execution

> 任务按依赖排序：先定 frontmatter 契约与解析，再双路径分流，再 gating，再 http_request 工具，再示例 skill，最后回归验证。
> 带标注的任务（TBD）需在 design 阶段 brainstorming 定稿参数契约/断言 DSL 后再实现。

## 1. frontmatter 契约与解析

- [x] 1.1 在 `skill_prompt.py`（或 skill 元数据解析处）扩展 frontmatter 解析：识别 `command-dispatch`、`command-tool`、`metadata.requires`（含 bins/env/config/os），产出结构化元数据
- [x] 1.2 单测覆盖新 frontmatter 字段解析（合规/缺失/非法值各路径）

## 2. skill 激活双路径分流（Decision D1, D2）

- [x] 2.1 [TBD: 待 design brainstorming 定稿 command-dispatch 参数契约] 在 skill 激活入口（core.py，`_build_user_turn` 之后、`_turn_loop` 之前）插入分流：`command-dispatch: tool` → 直接 `dispatch_tool(command_tool, resolved_args, workspace)` 返回，不进入 `_turn_loop`、不调用 provider
- [x] 2.2 实现 raw 参数透传：`/skill-name <args>` 的 `<args>` 原文透传给声明工具，不经模型改写
- [x] 2.3 单测覆盖双路径分流：command-dispatch skill 不调用 provider、结果确定性；普通 skill 仍走 `_turn_loop`

## 3. skill gating 过滤可见性（Decision D3）

- [x] 3.1 [TBD: 待 design brainstorming 定稿 gating 失败可见性粒度] 在 skill_engine 发现阶段对每个 skill 校验 `metadata.requires`（bins: `shutil.which`；env: `os.environ.get`；config: 指定配置项；os: `platform.system()` 归一），不满足则从可见列表移除
- [x] 3.2 无 `metadata.requires` 视为无条件可见（零回归）
- [x] 3.3 单测覆盖 gating：满足约束可见、缺 env/bins/os 隐藏、无 requires 无条件可见

## 4. http_request 工具（Decision D4）

- [x] 4.1 在 `registry.py` 新增 `http_request` 工具的 OpenAI function-calling schema（method/url/headers/query/body/timeout/可选 expect）
- [x] 4.2 [TBD: 待 design brainstorming 定稿 expect 断言 DSL/截断阈值/超时默认] 实现 `http_request` dispatch：httpx 在 host 进程内发请求，返回结构化 ToolResult（status_code/headers/body/elapsed_ms）
- [x] 4.3 实现内置基础断言 `expect`（status_code / body_contains，多条件 AND）：pass/fail + 差异摘要
- [x] 4.4 凭证注入：经 ProjectSecret 内存解密注入（如 header），返回结果与日志全程掩码（末 4 位），不落盘/不进日志
- [x] 4.5 单测覆盖 http_request：成功请求、断言 pass/fail、凭证掩码、超时、连接错误不抛异常（返回 ToolResult.ok=False）

## 5. 示例 skill（Decision D5）

- [x] 5.1 创建 `skills/api-test/SKILL.md`（无 command-dispatch，LLM 编排探索型），正文教 agent 用 http_request 探测接口并做探索性断言
- [x] 5.2 创建 `skills/api-regression/SKILL.md`（command-dispatch: tool + command-tool: http_request，回归型），frontmatter 声明固定请求模板与基础断言
- [x] 5.3 手动验收：激活 api-test 走 LLM 编排能发请求；激活 api-regression bypass 模型、结果可重复

## 6. 回归与零回归验证

- [x] 6.1 验证现有 read/write/edit/vision 工具行为零回归（既有工具单测全过）
- [x] 6.2 验证 LLM 横评 run（run_executor）与画布行为零回归（本次未改动，冒烟确认）
- [x] 6.3 验证 command-dispatch 路径零 provider 调用、零 token 消耗
- [x] 6.4 端到端验收场景（见 spec 验收场景）：gating 生效、双路径各跑通、凭证掩码
