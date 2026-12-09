---
comet_change: fix-skill-toolcall-and-upload-ux
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-24-fix-skill-toolcall-and-upload-ux
status: final
---

# Design Doc — fix-skill-toolcall-and-upload-ux

> 「先修复、后补规格」回写型 change。两处已落地并验证的行为补录为 delta requirement，归档时合并进 main spec。

## 1. 背景与现状

`skill-driven-test-hub` 归档合并进 main spec 后，接 DeepSeek provider 做真实 e2e 联调与用户上手时暴露两个未入规格的增量：

1. **agent turn 循环续轮 400**：第一轮 `read` 工具调用后，第二轮向 DeepSeek 发送的 assistant 消息 `tool_calls` 数组元素缺顶层 `type` 字段。标准 OpenAI 对此宽松可正常运行；DeepSeek 等严格 OpenAI 兼容服务反序列化时强制要求 `tool_calls[].type`，故报 `missing field type`。
2. **上传文档路径不可达**：会话里上传/拖入的需求文档，其 workspace 路径不会出现在输入框，模型无法 `read` 读取，用户必须手敲路径。

两处已在 main 用 TDD 修复并验证（端到端成功生成 11 个测试用例）。本 change 把这两项行为补录为正式 requirement。

## 2. 技术方案

### 2.1 tool_call 消息兼容性（skill-execution）

turn 循环回传 assistant tool_call 时，每个元素构造为：

```json
{ "id": "<tool_id>", "type": "function",
  "function": { "name": "<name>", "arguments": "<json-string>" } }
```

- `type` 顶层字段为严格 OpenAI 兼容 provider 续轮所必需。
- `arguments` 用 `json.dumps(args, ensure_ascii=False)` 序列化为合法 JSON 字符串，非 ASCII（中文）正确解析。
- 影响面：`backend/app/agent/core.py:139-145` 的 `tool_calls` 列表构造。
- 相关但无需变更：tool 结果消息已含 `tool_call_id`（`core.py:152`），无额外严格兼容缺口。

### 2.2 上传文档自动回填路径（test-case-generation）

会话 `onFiles` 处理上传结果时分支：

- 非图片文档 → `setDocs` 记录 + `insertDocPath(path)` 把 workspace 相对路径 `sessions/{id}/{name}` 追加到输入框（供模型 `read`）。
- 图片（png/jpg/jpeg/gif/webp）→ 走 `setImages` 作为 vision 附件随消息发送，**不**回填路径。
- 已上传文档的路径 chip 可点击 → 再次 `insertDocPath`。

影响面：`frontend/src/pages/ChatPage.jsx` 的 `onFiles` + `insertDocPath`。

## 3. 归属与粒度决策

- **D1 / D2（归属）**：tool_call 兼容归 `skill-execution`（turn 循环消息格式属执行编排，非 provider 配置）；上传回填归 `test-case-generation`（文档驱动生成是其主要消费方）。**不新建 session/attachment capability**——本次明确无新增 capability。
- **粒度（brainstorming 确认）**：tool_call 兼容性**独立**成 requirement，不并入既有「固定工具集与安全边界」（后者主题是工具集+安全边界，消息格式属另一关注点，合并会模糊主题）。
- **D3（delta 形式）**：全部 `## ADDED Requirements`，不重写既有 requirement，避免归档期漂移。

## 4. 测试策略

- **后端**：`test_assistant_tool_call_message_has_type_field` 断言第二轮收到的 messages 中 assistant tool_call 消息每个元素含 `type=="function"` 与 `function.name/arguments`；sessions API 上传落盘 / 路径穿越拒绝 / 空文件名拒绝测试。
- **前端**：`npm run build` 生产构建通过（逻辑变更小，靠现有 e2e 行为覆盖）。
- **一致性门禁**：`bash scripts/build.sh`（pytest + 前端构建）全绿；delta 与本 design doc 无矛盾；两 requirement 的所有 scenario 均被代码/测试覆盖。

## 5. 风险与权衡

| 风险 | 缓解 |
|------|------|
| 上传回填归属在 verify 被质疑 spec 漂移 | 在 verify 按 Spec Patch 选项处理：追加 Implementation Divergence 节，或回 build 微调 delta |
| `type=function` 属实现细节是否值得立 normative requirement | 它直接决定跨 provider 续轮成败（有 DeepSeek 400 失败场景作验收依据），属 SHALL 级行为，值得规格化 |
| 代码已先行修复与「spec 驱动」流程的张力 | 诚实标注为「补录」；build 阶段以 delta 落地 + 一致性验证为主，不重复实现 |

## 6. 非目标

不新增/修改 API 契约；不新增 capability；不重做 provider 抽象；不引入 exec/shell；api_key 仍仅作 `key_env`、始终掩码的安全约定不变；不回溯重写既有 requirement。

## 7. 迁移

无数据迁移、无 schema 变更、无新增依赖。代码已在 main 生效，归档时 delta 按语义合并进 main spec，主 spec 不残留 delta-only section 标题。
