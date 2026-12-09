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
