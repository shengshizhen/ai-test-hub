# Comet Design Handoff

- Change: fix-skill-toolcall-and-upload-ux
- Phase: design
- Mode: compact
- Context hash: 4c8ff591f64058c5d74b876c4e0ac53ae5411211893e31d0c7d75e128b496dd4

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/fix-skill-toolcall-and-upload-ux/proposal.md

- Source: openspec/changes/fix-skill-toolcall-and-upload-ux/proposal.md
- Lines: 1-33
- SHA256: edc342e9639f7e251028f609f4545bad4568aad3684f3f92455d3c50f06e565d

```md
## Why

`skill-driven-test-hub` 归档合并到 main spec 后，接 DeepSeek provider 做真实 e2e 联调与用户上手体验时暴露两个需要回写规格的增量：

1. agent turn 循环回传的 assistant `tool_calls` 消息缺 `type: "function"` 字段，导致 DeepSeek 等严格 OpenAI 兼容 provider 在续轮时立即返回 400 `"missing field type"`，标准 OpenAI 因对此宽松而未暴露；
2. 用户在会话中上传/拖入需求文档后，其 workspace 路径不会自动回填到输入框，模型无法 `read` 读取该文档，必须手敲路径，可用性差。

两处代码已在 main 分支用 TDD 修复并验证（端到端成功生成 11 个测试用例）。本 change 把这两项已落地行为补录进对应 capability 的 spec，并完成归档。

## What Changes

- **skill-execution**：新增「tool_call 消息需符合 OpenAI 兼容格式」requirement —— 规定 turn 循环回传 assistant tool_call 时必须构造含 `type: "function"` 与 `function: {name, arguments}` 的消息结构，保证严格兼容 provider 续轮不报错。
- **test-case-generation**：新增「上传需求文档自动回填引用路径」requirement —— 规定上传/拖拽非图片文档后自动把 workspace 相对路径插入输入框（供模型 `read` 读取），图片走 vision 输入不回填，已上传文档路径条可点击再次插入。

**非变更（明确非目标）**：不新增/修改 API 契约；不新增 capability；无破坏性改动；不重做 provider 抽象；不引入 exec/shell；api_key 仍仅作 key_env、始终掩码的安全约定不变。代码已在 main，本 change 以规格补录与归档为主。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `skill-execution`：新增 assistant tool_call 回传消息必须符合 OpenAI 兼容格式（含 `type` 字段）的 requirement。
- `test-case-generation`：新增上传/拖入需求文档后自动回填 workspace 路径到输入框的 requirement。

## Impact

- **代码**：`backend/app/agent/core.py`（`tool_calls` 补 `type: "function"`）、`frontend/src/pages/ChatPage.jsx`（`onFiles` 文档分支 `insertDocPath`）已在 main 修复。
- **测试**：`backend/tests/test_agent_core.py::test_assistant_tool_call_message_has_type_field`；`backend/tests/test_sessions_api.py` 上传/落盘相关；端到端 11 用例生成验证。
- **文档**：`docs/api-contract.md` §4.1 attachments 示例已改为 workspace 相对路径形式（如 `sessions/2/req.md`）。
- **数据/依赖**：无数据迁移，无新增依赖。
```

## openspec/changes/fix-skill-toolcall-and-upload-ux/design.md

- Source: openspec/changes/fix-skill-toolcall-and-upload-ux/design.md
- Lines: 1-40
- SHA256: 0dbb6973e9549650acf1c6d292642c392bb1cb6ec66a40552cbbf806b8e7edb4

```md
## Context

`skill-driven-test-hub` 已归档并合并进 main spec（`openspec/specs/`）。随后接 DeepSeek provider 做真实 e2e 联调时，agent 第一轮调用 `read` 工具后的续轮立即返回 HTTP 400 `"missing field type"`。根因：发给 provider 的 assistant 消息 `tool_calls` 数组每个元素只含 `id/function`，缺顶层 `type` 字段；标准 OpenAI 对此宽松可正常运行，而 DeepSeek 等严格 OpenAI 兼容服务反序列化时强制要求 `tool_calls[].type`，故报错。

用户上手体验中又发现：会话里上传（附件选择或拖拽）的需求文档，其 workspace 路径不会出现在输入框，模型因此无法 `read` 读取文档，用户必须手动输入路径才能触发文档驱动的用例生成，易用性差。

两处已在 main 分支用 TDD 修复并验证（端到端成功生成 11 个测试用例）。本 change 是「先修复、后补规格」的回写，把已落地行为补录为正式 requirement。

## Goals / Non-Goals

**Goals:**

- 把 tool_call 消息兼容性补录为 `skill-execution` 的 requirement（delta），归档时合并进 main spec。
- 把上传文档自动回填路径补录为 `test-case-generation` 的 requirement（delta），归档时合并进 main spec。
- 确保实现、测试、文档与新增 requirement 一致。

**Non-Goals:**

- 不新增/修改 API 契约；不新增 capability。
- 不重做 provider 抽象或引入 exec/shell 工具。
- 不改变 api_key 仅作 `key_env`、始终掩码（仅末 4 位可见）的安全约定。
- 不回溯重写既有 requirement 的结构或范围。

## Decisions

- **D1：tool_call 兼容性归属 `skill-execution` 而非 `model-configuration`。** 它是 agent turn 循环（skill-execution 领域）回传消息的格式规范，属执行编排行为，而非 provider 配置项。备选：归入 `model-configuration`——否决，因 `model-configuration` 描述 provider 连接/校验，不涉及 turn 内消息构造。验证方式：在 `core.py` 层断言第二轮收到的 messages 中 assistant tool_call 消息含 `type: "function"`（`test_assistant_tool_call_message_has_type_field`）。
- **D2：上传自动回填路径归属 `test-case-generation`。** 文档驱动的用例生成是上传文档的主要消费方（`/generate-test-cases 读 <文档路径>`）。图片走 vision 输入、不回填；非图片文档回填 workspace 相对路径供 `read` 工具读取。备选：新建 session/attachment capability——否决，因本次明确无新增 capability，且回填行为的直接受益者是文档驱动生成。
- **D3：delta 全部使用 `## ADDED Requirements`。** 两项均为「实现已存在但规格未覆盖」的新行为补录，不重写既有 requirement，避免 MODIFIED 语义带来的结构变更与归档期漂移风险。

## Risks / Trade-offs

- **[上传回填归属可能引发 spec 漂移质疑]** → 在 proposal/design 明确记录归属理由（D2）；归档前 verify 阶段若 design doc 被质疑与 delta 矛盾，按 Spec Patch 选项处理（追加 Implementation Divergence 节，或回 build 微调）。
- **[type=function 属实现细节是否值得立 normative requirement]** → 它直接决定跨 provider 的正确性（严格 provider 续轮成败），属 SHALL 级行为，值得规格化；且已有对应失败场景（DeepSeek 400）作验收依据。
- **[代码已先行修复与「spec 驱动」流程的张力]** → 本 change 诚实标注为「补录」，build 阶段以 delta 落地与一致性验证为主，不重复实现。

## Migration Plan

- 无数据迁移、无 schema 变更、无依赖新增。
- 代码（`core.py`、`ChatPage.jsx`）已在 main 生效，无需额外部署步骤。
- 归档时 delta 按语义合并进 main spec，主 spec 不应残留 delta-only section 标题。
```

## openspec/changes/fix-skill-toolcall-and-upload-ux/tasks.md

- Source: openspec/changes/fix-skill-toolcall-and-upload-ux/tasks.md
- Lines: 1-18
- SHA256: f0f9395837c1d715ad4a7b005c6973205d2444564ed8a1f4ddf653ed98ce4446

```md
## 1. Delta spec 补录

- [ ] 1.1 在 `specs/skill-execution/spec.md` delta 新增「tool_call 消息需符合 OpenAI 兼容格式」requirement（含严格 provider 续轮 / 标准兼容 / arguments 序列化 3 个场景）
- [ ] 1.2 在 `specs/test-case-generation/spec.md` delta 新增「上传需求文档自动回填引用路径」requirement（含上传 / 拖拽 / 图片不回填 / 再次插入 4 个场景）

## 2. 实现与测试对齐（已在 main）

- [ ] 2.1 确认 `backend/app/agent/core.py` 回传的 `tool_calls` 含 `type: "function"` 与 `function.arguments`（JSON 字符串），保留 `test_assistant_tool_call_message_has_type_field`
- [ ] 2.2 确认 `frontend/src/pages/ChatPage.jsx` 的 `onFiles`：文档分支 `insertDocPath`、图片走 vision 不回填、路径 chip 可点击再次插入

## 3. 文档与契约

- [ ] 3.1 确认 `docs/api-contract.md` §4.1 attachments 示例为 workspace 相对路径形式（如 `sessions/<id>/<name>`）

## 4. 构建与验证

- [ ] 4.1 运行 `bash scripts/build.sh`（后端 pytest + 前端生产构建）全绿
- [ ] 4.2 完整验证：delta spec 与 design doc 无矛盾，两 requirement 的所有场景均被代码/测试覆盖
```

## openspec/changes/fix-skill-toolcall-and-upload-ux/specs/skill-execution/spec.md

- Source: openspec/changes/fix-skill-toolcall-and-upload-ux/specs/skill-execution/spec.md
- Lines: 1-20
- SHA256: a58289c72274f7232d4c81761394ea531b690786743f49837e5c4d0241b469a7

```md
## ADDED Requirements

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
```

## openspec/changes/fix-skill-toolcall-and-upload-ux/specs/test-case-generation/spec.md

- Source: openspec/changes/fix-skill-toolcall-and-upload-ux/specs/test-case-generation/spec.md
- Lines: 1-25
- SHA256: 870051b6d61da460ea92b628e96b223067e113b6bd13acbb54b62cb121de391e

```md
## ADDED Requirements

### Requirement: 上传需求文档自动回填引用路径

系统 SHALL 在用户于会话中通过附件选择或拖拽上传非图片文档后，自动把该文档的 workspace 相对路径插入（追加）到输入框，使模型能通过 `read` 工具读取该文档并驱动用例生成。图片附件 SHALL 以附件形式直接作为 vision 输入，不回填路径。系统 SHALL 允许用户点击已上传文档的路径条再次把路径插入输入框。

#### Scenario: 上传非图片文档自动填路径

- **WHEN** 用户在会话中通过「+ 附件」上传一个 docx/pdf/md 等非图片文档
- **THEN** 该文档的 workspace 相对路径（如 `sessions/<id>/<name>`）自动追加到输入框

#### Scenario: 拖拽上传同样自动回填

- **WHEN** 用户把非图片文档拖入会话输入区
- **THEN** 上传成功后同样把 workspace 路径自动回填到输入框

#### Scenario: 图片附件不回填路径

- **WHEN** 用户上传图片（png/jpg/jpeg/gif/webp 等）
- **THEN** 图片以附件 chip 形式作为 vision 输入直接随消息发送，不把路径回填到输入框

#### Scenario: 路径条可点击再次插入

- **WHEN** 用户点击已上传文档的路径条（chip）
- **THEN** 该 workspace 路径再次插入到输入框，便于多次引用
```

