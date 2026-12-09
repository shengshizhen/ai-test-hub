# Design — skill-driven-test-hub（高层）

> 本文为 **open 阶段的高层设计**，定架构与关键取舍；细节技术决策（具体 provider、持久化格式、流式方案、部署形态等）与 delta spec 在 **design 阶段** 经 brainstorming 产出正式 Design Doc 时细化。

## Context

- 全新项目（仓库当前无应用代码）。公司内部 QA 团队自用的 AI 测试平台。
- 用户已确认三处关键取舍：① 调用方式 = **混合（手动优先，预留 agent 自动路由）**；② 技术栈 = **FastAPI + React + openai/anthropic SDK**；③ MVP = **骨架 + 1 个内置示例技能**。
- 架构参考 **OpenClaw 的 agent-core 模式**：模型可配置、技能 = `<skill>/SKILL.md`、核心负责加载并调用。仅取其 agent-core 那一层，**不**照搬多渠道/语音/沙箱。

## Goals / Non-Goals

**Goals:**
- 跑通「配置模型 → 自定义 skill → 调用 skill 出结果」全栈闭环。
- 技能采用与 OpenClaw/Superpowers 同构的 `SKILL.md` 约定，零额外学习成本。
- agent-core 在接口层面**预留** tool-use 自动路由扩展位（MVP 仅手动调用）。
- 内置 1 个测试示例技能，使 MVP 立即具备可感知的测试价值。

**Non-Goals:**
- 多用户/权限/SSO；测试资产库结构化管理；自动化执行引擎（连被测系统跑测试）；agent 全自动多轮路由；多渠道接入。
- 以上均留作后续 change。

## Decisions（高层取舍）

1. **三层架构 + 文件式技能存储**
   - `React 前端 ⇄ FastAPI 后端 ⇄ 外部 LLM provider`
   - 技能以文件系统目录 `skills/<skill>/SKILL.md` 存储，后端自动发现（与 OpenClaw workspace 同构）。
   - *备选*：技能存数据库 → 否决，因 SKILL.md 文件约定更直观、可版本化、与既有 skill 生态一致。

2. **技能约定 = SKILL.md（frontmatter + 正文）**
   - frontmatter 至少含 `name`、`description`；正文为注入给模型的指令。
   - *理由*：复用 OpenClaw/Superpowers 已验证的范式，QA 可直接复用现有 skill。

3. **调用模式 = 手动优先 + 预留自动路由**
   - MVP：用户在 UI 选技能 + 填输入 → core 加载 SKILL.md → 拼装 prompt → 调已配置模型 → 返回。
   - `AgentCore` 接口抽象为「加载技能 + 执行」，二期接入 tool-use 调度器即可升级为自动路由，无需改 UI 主流程。
   - *理由*：MVP 先验证闭环，复杂度可控；架构不锁死升级路径。

4. **模型抽象 = Provider Adapter 层**
   - 统一 `ModelClient` 接口；OpenAI 兼容适配器（覆盖 OpenAI 及大量国产/兼容服务）+ Anthropic 原生适配器。
   - *理由*：一套调用入口，差异隔离在 adapter 内。

5. **MVP 输出形态 = 文本/结构化测试资产（不执行）**
   - 示例技能产出「测试用例」文本；结果可查看/复制。不连被测系统、不入资产库。

## Risks / Trade-offs

- **[api_key 泄露风险]** → MVP 至少做：服务端存储、不明文回显、本地/内部网络限定；加密存储与具体方案在 design 阶段定。
- **[手动调用能力有限 vs 完整 agent]** → 接口预留 tool-use 扩展位，二期平滑升级。
- **[LLM 输出非确定性，测试用例质量不稳定]** → 示例技能用结构化 prompt + 输出格式约束，验收以"可调用并产出合理结构"为准，不强求每次一致。
- **[无结果持久化]** → MVP 接受临时展示/导出；资产库留后续 change。
- **[无多用户隔离]** → 内部单实例共享，配置全局；如需隔离后续再加。

## Open Questions（留 design 阶段定）

1. 内置示例技能精确范围（「需求 → 测试用例」的输入/输出格式）。
2. MVP 具体支持的 provider 清单与默认值。
3. 持久化方式（JSON / SQLite）与 api_key 加密方案。
4. 前端是否需流式输出（SSE/WS）。
5. 部署形态（单机 dev / docker-compose）。

## Migration Plan

- 全新项目，无迁移。首版以单机可运行（`后端 + 前端 + 本地配置`）为交付基线；上线方式随 Open Question 5 决定。
