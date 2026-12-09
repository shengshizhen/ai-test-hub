# Brainstorm Summary

- Change: fix-skill-toolcall-and-upload-ux
- Date: 2026-06-24

## 确认的技术方案

「先修复、后补规格」回写型 change。两处已落地行为补录为 delta（ADDED Requirements），归档时合并进 main spec：

1. **skill-execution / 新 requirement「tool_call 消息需符合 OpenAI 兼容格式」**（独立新 requirement，非并入「固定工具集与安全边界」）：agent turn 循环回传 assistant tool_call 时每个元素 MUST 含顶层 `type: "function"` 与 `function: {name, arguments}`，`arguments` 为合法 JSON 字符串（`ensure_ascii=False`）。实现 `backend/app/agent/core.py:139-145`，测试 `test_assistant_tool_call_message_has_type_field`，e2e 11 用例。
2. **test-case-generation / 新 requirement「上传需求文档自动回填引用路径」**：上传/拖拽非图片文档后自动把 workspace 相对路径（`sessions/{id}/{name}`）追加到输入框；图片（png/jpg/jpeg/gif/webp）走 vision 不回填；路径 chip 可点击再次插入。实现 `frontend/src/pages/ChatPage.jsx` `onFiles`+`insertDocPath`。

## 关键取舍与风险

- **归属**（D1/D2）：tool_call 兼容归 `skill-execution`（turn 循环消息格式，非 provider 配置项）；上传回填归 `test-case-generation`（文档驱动生成是主要消费方）。不新建 session/attachment capability（明确非目标：无新增 capability）。
- **粒度（brainstorming 确认）**：tool_call 兼容性独立成 requirement，不并入既有「固定工具集与安全边界」——后者主题是工具集+安全边界，消息格式属另一关注点。
- **delta 形式（D3）**：全部 ADDED Requirements，不重写既有 requirement，避免归档期漂移。
- **风险**：上传回填归属若在 verify 被质疑 spec 漂移，按 Spec Patch 选项处理（追加 Implementation Divergence 节，或回 build 微调）。
- **核实**：实现与记录一致无漂移——上传路径格式 `sessions/{id}/{name}` ✓；tool 结果消息已含 `tool_call_id` ✓（无额外严格兼容缺口）。

## 测试策略

- 后端：`test_assistant_tool_call_message_has_type_field` 断言第二轮收到 messages 中 assistant tool_call 含 `type=function` + `function.name/arguments`；sessions API 上传/落盘/穿越拒绝测试。
- 前端：生产构建 `npm run build` 通过。
- 一致性：`bash scripts/build.sh`（pytest + 前端构建）全绿；delta 与 design doc 无矛盾，所有场景被代码/测试覆盖。

## Spec Patch

无（delta 已在 open 阶段按确认方案写好，design 阶段不回写 delta，仅确认）。
