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
