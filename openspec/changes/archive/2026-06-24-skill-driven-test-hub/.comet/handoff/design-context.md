# Comet Design Handoff

- Change: skill-driven-test-hub
- Phase: design
- Mode: compact
- Context hash: 71443bf00f7138497e949d70c803783adb0743b5a9c5c959e345062fd9eb6d90

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/skill-driven-test-hub/proposal.md

- Source: openspec/changes/skill-driven-test-hub/proposal.md
- Lines: 1-34
- SHA256: be6ee180f674b9c95040cbd682814151a5fdb78029638447b77916130d25c2ff

```md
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
```

## openspec/changes/skill-driven-test-hub/design.md

- Source: openspec/changes/skill-driven-test-hub/design.md
- Lines: 1-64
- SHA256: 016baabeb6d2548b5dbe34c57f9847d22525afc11ceb6f39feee5f20e6b81476

```md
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
```

## openspec/changes/skill-driven-test-hub/tasks.md

- Source: openspec/changes/skill-driven-test-hub/tasks.md
- Lines: 1-50
- SHA256: 77018b8c20d5a8958001c4f176ed98a61496267aa5d05217b7e036251c48d8e4

```md
# Tasks — skill-driven-test-hub（草稿）

> 本文为 **open 阶段任务草稿**，按依赖粗排；build 阶段经 `writing-plans` 技能细化为可执行实现计划。每个 capability 对应 proposal 中的新建能力。

## 1. 项目初始化与脚手架

- [ ] 1.1 建立仓库结构（`backend/` FastAPI、`frontend/` React、`skills/` 技能目录）
- [ ] 1.2 后端：FastAPI 工程骨架、依赖管理（fastapi/uvicorn/openai/anthropic 等）、配置加载
- [ ] 1.3 前端：React 工程骨架、路由、API 客户端封装
- [ ] 1.4 约定 API 契约（前后端接口形状）与错误响应规范

## 2. 模型配置能力（model-configuration）

- [ ] 2.1 设计模型配置数据模型（provider 类型 / base_url / api_key / 模型名）
- [ ] 2.2 实现配置的增删改查与持久化（方式待 design 定：JSON / SQLite）
- [ ] 2.3 api_key 保护存储与不回显明文
- [ ] 2.4 配置校验（连通性/可用性校验，失败友好提示）

## 3. 技能管理能力（skill-management）

- [ ] 3.1 定义 SKILL.md 解析规则（frontmatter name/description + 正文）
- [ ] 3.2 实现技能目录自动发现与列表接口
- [ ] 3.3 实现技能详情读取（SKILL.md 内容）

## 4. 技能调用引擎 / agent-core（skill-execution）

- [ ] 4.1 设计 `ModelClient` Provider Adapter 抽象（OpenAI 兼容 + Anthropic）
- [ ] 4.2 实现 `AgentCore`：加载技能 → 拼装 prompt → 调模型 → 返回（手动调用路径）
- [ ] 4.3 预留 tool-use 自动路由扩展位（接口抽象，MVP 不启用）
- [ ] 4.4 错误处理（未配置模型 / api_key 错误 / 网络失败 → 友好提示，不崩溃）

## 5. 内置示例技能（test-case-generation）

- [ ] 5.1 编写示例技能 `skills/generate-test-cases/SKILL.md`（输入需求 → 结构化测试用例）
- [ ] 5.2 设计示例技能的 prompt 与输出格式约束
- [ ] 5.3 验证示例技能可被 4.x 的 AgentCore 调用并产出合理结果

## 6. 前端界面（React）

- [ ] 6.1 模型配置页（填写 provider/base_url/api_key/模型，保存、校验反馈）
- [ ] 6.2 技能列表/管理页（展示已发现技能、查看详情）
- [ ] 6.3 技能调用交互页（选技能 + 填输入 + 运行 + 查看结果，流式可选）
- [ ] 6.4 全局错误提示与空状态（未配置模型等）引导

## 7. 集成验证与部署基线

- [ ] 7.1 端到端冒烟：配置模型 → 调用示例技能 → 得到测试用例
- [ ] 7.2 自定义技能冒烟：新增 `<my-skill>/SKILL.md` → 列表识别 → 可调用
- [ ] 7.3 边界场景验证（未配置 / 调用失败）
- [ ] 7.4 部署/运行基线（单机可运行；部署形态待 design 定）
```

## openspec/changes/skill-driven-test-hub/specs/model-configuration/spec.md

- Source: openspec/changes/skill-driven-test-hub/specs/model-configuration/spec.md
- Lines: 1-34
- SHA256: 76e289d40f08ff39acd7634271aa39e0fb42cc889ace64b6f0265605c8c7e970

```md
## ADDED Requirements

### Requirement: 模型 Provider 配置管理
系统 SHALL 允许用户配置 LLM provider（类型、base_url、模型名），并持久化保存，重启后保留。

#### Scenario: 创建并保存配置
- **WHEN** 用户在配置页填写 provider 类型、base_url、模型名并保存
- **THEN** 系统持久化该配置（SQLite），重启后配置仍在

#### Scenario: 设置默认配置
- **WHEN** 存在多条配置时用户选择一条设为默认
- **THEN** 后续 skill 调用使用该默认配置对应的模型

### Requirement: api_key 通过环境变量注入且全程掩码
系统 SHALL 仅从环境变量读取 api_key，不在任何持久化存储中保存明文，并在 UI、日志、错误信息中对 key 全程掩码（仅显末 4 位）。

#### Scenario: api_key 不落盘明文
- **WHEN** 用户保存一个 provider 配置
- **THEN** 持久化记录中只存环境变量名，不含明文 key

#### Scenario: UI 与日志掩码
- **WHEN** 任意页面、API 响应或日志需要展示 key 相关信息
- **THEN** 仅显示掩码（如 ****1234），不出现完整 key

### Requirement: 模型连通性校验
系统 SHALL 在用户请求时对配置的 provider 发起一次最小调用以校验可用性，并返回明确的成功/失败反馈。

#### Scenario: 校验成功
- **WHEN** 用户对一个已正确配置 key 的 provider 触发校验
- **THEN** 系统返回成功，提示该配置可用

#### Scenario: 校验失败
- **WHEN** api_key 错误或网络不可达时触发校验
- **THEN** 系统返回友好的失败原因，不崩溃
```

## openspec/changes/skill-driven-test-hub/specs/skill-execution/spec.md

- Source: openspec/changes/skill-driven-test-hub/specs/skill-execution/spec.md
- Lines: 1-56
- SHA256: e2052e1b48e7ee82b3b11cd16ad374da08631827ca5794763ab3e9afa9c9af1f

```md
## ADDED Requirements

### Requirement: 手动激活 skill 经 `<skill>` 注入执行
系统 SHALL 支持用户以 `/skill-name` 手动激活 skill；激活时把该 skill 的 SKILL.md 正文包成 `<skill name="..." location="...">` 文本作为该轮 agent turn 的 user 消息，进入与普通对话相同的 turn 循环执行；激活不改变工具集。

#### Scenario: 手动激活并执行
- **WHEN** 用户发送 `/generate-test-cases 读 specs/req.md`
- **THEN** 系统定位该 skill，注入 `<skill>` 文本，执行 agent turn 并流式返回结果

#### Scenario: skill 不注册新工具
- **WHEN** 任意 skill 被激活
- **THEN** 该 turn 使用的工具集与普通对话一致（read/vision/write/edit），不因 skill 增减工具

### Requirement: 固定工具集与安全边界
系统 SHALL 向 agent 提供固定的工具集 `read`、`vision`、`write`、`edit`，且 `write`/`edit` 的目标路径 MUST 规范化并限定在 workspace 目录内，禁止路径穿越；MVP 不提供 exec/shell 工具。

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
```

## openspec/changes/skill-driven-test-hub/specs/skill-management/spec.md

- Source: openspec/changes/skill-driven-test-hub/specs/skill-management/spec.md
- Lines: 1-30
- SHA256: a3083b9ebe63c96dce38ca40e98e627a098f8013e4a5a8d9f1f3511be43fd68d

```md
## ADDED Requirements

### Requirement: SKILL.md 自动发现
系统 SHALL 自动扫描 workspace 下 `skills/<skill>/SKILL.md`，发现并以列表形式呈现所有可用 skill。

#### Scenario: 发现已有 skill
- **WHEN** workspace 的 skills/ 下存在含 SKILL.md 的目录
- **THEN** 该 skill 出现在列表中，含 name、description、版本指纹

#### Scenario: 新增 skill 自动识别
- **WHEN** 用户在 skills/ 下新建 `<my-skill>/SKILL.md`（含合规 frontmatter）
- **THEN** 无需重启，该 skill 被自动识别并出现在列表中

### Requirement: SKILL.md frontmatter 校验
系统 SHALL 解析 SKILL.md 的 frontmatter，要求 `name` 符合正则 `^[a-z0-9-]+$`（禁首尾/连续连字符）且 `description` 非空；不合规的 skill 标记为不可用并给出原因。

#### Scenario: 合规 skill 可用
- **WHEN** SKILL.md frontmatter 的 name 为 `generate-test-cases`、description 非空
- **THEN** 该 skill 被判定可用

#### Scenario: name 不合规被拒
- **WHEN** frontmatter 的 name 含大写字母、中文或首尾连字符
- **THEN** 该 skill 被标记不可用并提示 name 规则

### Requirement: skill 详情可读
系统 SHALL 提供读取单个 skill 的 SKILL.md 原文内容的能力。

#### Scenario: 查看 skill 详情
- **WHEN** 用户在列表中查看某 skill
- **THEN** 系统返回该 skill 的 frontmatter 与正文原文
```

## openspec/changes/skill-driven-test-hub/specs/test-case-generation/spec.md

- Source: openspec/changes/skill-driven-test-hub/specs/test-case-generation/spec.md
- Lines: 1-16
- SHA256: 4e509cb97cb781b12e451d7a764e92371f14c714d0beef7cf52e7766e25d23f5

```md
## ADDED Requirements

### Requirement: 内置示例技能 generate-test-cases
系统 SHALL 内置一个示例 skill `generate-test-cases`，其 SKILL.md 指令指导模型根据输入的需求文档生成结构化的测试用例（markdown）。

#### Scenario: 由需求文档生成测试用例
- **WHEN** 用户把需求文档放入 workspace 并发送 `/generate-test-cases 读 <文档路径>`
- **THEN** agent 读取文档内容，按 skill 指令生成结构化测试用例，并以 markdown 流式返回

#### Scenario: 支持常见需求文档格式
- **WHEN** 输入文档为 docx 或 pdf
- **THEN** read 工具抽取其文本后正常生成测试用例

#### Scenario: 示例技能默认手动激活
- **WHEN** 未显式开启自动路由时
- **THEN** generate-test-cases 仅由用户手动激活，不被模型自动调用
```

