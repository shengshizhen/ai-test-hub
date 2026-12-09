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
