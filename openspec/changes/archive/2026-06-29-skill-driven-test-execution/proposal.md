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
