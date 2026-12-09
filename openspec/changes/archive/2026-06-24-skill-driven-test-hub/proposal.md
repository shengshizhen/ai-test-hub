## Why

公司 QA 团队需要一个**内部自用**的 AI 测试平台，让测试人员能借助「可配置的大模型 + 可自定义的技能（skill）」，快速生成测试用例等测试资产。当前没有统一平台，测试设计高度依赖人工经验，效率与一致性受限。

本变更交付平台的 **MVP**，先跑通「**配置模型 → 自定义 skill → 调用 skill 出结果**」的核心闭环，验证参考 OpenClaw 的 agent-core 架构在测试场景下的可行性，为后续用例库管理、执行编排、报告等能力打地基。

## What Changes

- **新增模型配置**：支持配置 OpenAI / Anthropic / OpenAI 兼容 provider（base_url + api_key + 模型选择），持久化保存，重启后保留，api_key 做保护存储。
- **新增技能管理**：技能以 `<skill>/SKILL.md`（frontmatter `name`/`description` + 指令正文）形式定义，平台自动发现并列出已有技能。
- **新增技能调用（agent-core）**：手动选择技能 + 输入 → 核心加载 SKILL.md → 调用已配置模型 → 返回结果。架构上**预留 agent 自动路由（tool-use 调度）扩展位**，MVP 不启用。
- **新增内置示例技能**：自带「需求描述 → 生成测试用例」示例技能，让 QA 一打开即可体验测试价值，同时验证技能系统打通。
- **新增 Web 界面（React）**：模型配置页、技能列表/管理页、技能调用交互页。
- 后端基于 **FastAPI + openai/anthropic SDK**。

## Capabilities

### New Capabilities
- `model-configuration`: 模型 provider 的配置与持久化（provider 类型、base_url、api_key、模型选择），含 api_key 的保护存储与校验。
- `skill-management`: 基于 SKILL.md 的自定义技能定义与自动发现（创建、列出、展示技能）。
- `skill-execution`: agent-core 技能调用引擎——加载技能、调用已配置模型、返回结果（手动调用优先，预留自动路由扩展位）。
- `test-case-generation`: 内置示例技能——根据需求描述生成结构化测试用例。

### Modified Capabilities
<!-- openspec/specs/ 当前为空，本次均为全新建能力，无既有 spec 被修改 -->
（无）

## Impact

- **新增代码**：后端（FastAPI：模型配置模块、技能管理模块、agent-core 调用引擎、示例技能）、前端（React：配置页 / 技能列表页 / 调用交互页）。
- **新增依赖**：FastAPI、openai SDK、anthropic SDK、React 等（具体版本与选型在 design 阶段定）。
- **外部依赖**：调用外部 LLM provider API（需用户自备 api_key 且网络可达）。
- **不涉及**对既有系统的改动——仓库当前为全新项目，无应用代码。
- **MVP 边界**：不连接被测系统执行测试，不引入结构化测试资产库（留作后续 change）。
