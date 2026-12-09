# Brainstorm Summary

- Change: skill-driven-test-execution
- Date: 2026-06-29

## 确认的技术方案

5 项决策已锁定（均采用推荐项）：

1. **frontmatter (A1)**：`_parse_frontmatter`（skill_engine.py:27）改用 `yaml.safe_load`，支持嵌套 `metadata.requires`；`ParsedSkill` 增字段 `command_dispatch` / `command_tool` / `requires`。PyYAML 6.0.3 已在环境，无新增依赖。
2. **双路径分流 (B1)**：分流插入点 = `AgentCore.run()`（core.py:94，`_build_user_turn` 之后、`_turn_loop` 之前）。激活 skill 且 `command_dispatch=="tool"` 时：用 frontmatter 静态请求模板（含 `{host}` 等占位符）填入用户 raw args → `await dispatch_tool(command_tool, resolved_args, workspace)` → yield 结果，**不进 `_turn_loop`、不调 provider、零 token**。否则走现有 LLM 编排（探索路径）保持不变。
3. **gating (D1)**：`discover_skills` 阶段校验 `requires`（bins: `shutil.which`；env: `os.environ.get`；config: 指定配置项；os: `platform.system()` 归一），不达标设独立 `visible=False`；`build_skills_directory` 过滤 `valid and visible`；日志层记录被隐藏的 skill+原因。无 `requires` 无条件可见（零回归）。
4. **http_request (C1)**：registry 新增 schema + dispatch（httpx，host 进程内）。入参 method/url/headers/query/body/timeout + 可选 `expect:{status_code, body_contains[]}`（多值 AND）。返回结构化 ToolResult；body 截断 8KB；超时默认 30s；凭证经 ProjectSecret 内存解密注入、返回/日志全程掩码（末 4 位）。复杂断言交 LLM。
5. **command-tool (E1)**：单步（一个 command-tool），多步链式留后续 change。

## 关键取舍与风险

- 分流在 `run()` 而非 `_build_user_turn`/`dispatch_tool`：保持探索路径 `_turn_loop` 原封不动，工具层不耦合 skill 语义 → 回归面最小。
- gating 用独立 `visible` 标志而非复用 `valid`：bad-name（校验失败）与 env-mismatch（gating）语义不同，分开避免污染。
- 静态模板+占位符 (B1)：回归型核心是「固定请求可重复」，模板化最贴合；占位符让变量可变，不要求用户写 JSON。
- 风险：YAML 解析替换手写 parser 有小回归面 → 单测覆盖 frontmatter 各路径兜底。
- 风险：gating 隐藏或致「skill 不见」困惑 → 接受隐藏语义，日志层留排查痕迹。

## 测试策略

- **单测**：YAML frontmatter 解析（嵌套/缺失/非法）；双路径分流（command-dispatch 零 provider 调用+确定性、普通 skill 走 `_turn_loop`）；gating（满足可见/缺 env·bins·os 隐藏/无 requires 无条件可见）；http_request（成功/断言 pass·fail/凭证掩码/超时/连接错误不抛异常）；模板占位符填充。
- **集成**：激活 api-test（LLM 编排）发请求；激活 api-regression（command-dispatch）bypass 模型、结果可重复。
- **回归**：现有 read/write/edit/vision 单测全过；run_executor/画布冒烟零回归。

## Spec Patch

无。open 阶段写的 delta spec（skill-execution / skill-management）已与 5 项决策一致：`metadata.requires` 嵌套、`expect` status_code/body_contains AND、command-dispatch 原文透传。模板/占位符属 HOW，入 Design Doc 不入 spec。

## 恢复锚点

压缩后重新加载以下文件继续 comet-design Step 2（创建 Design Doc）：
- 本文件（brainstorm-summary.md）
- `openspec/changes/skill-driven-test-execution/.comet/handoff/design-context.md`
- `openspec/changes/skill-driven-test-execution/.comet/handoff/design-context.json`
- OpenSpec 产物：`proposal.md` / `design.md` / `tasks.md` / `specs/*/spec.md`
