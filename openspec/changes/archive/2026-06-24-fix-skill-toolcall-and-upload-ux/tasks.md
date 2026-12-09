## 1. Delta spec 补录

- [x] 1.1 在 `specs/skill-execution/spec.md` delta 新增「tool_call 消息需符合 OpenAI 兼容格式」requirement（含严格 provider 续轮 / 标准兼容 / arguments 序列化 3 个场景）
- [x] 1.2 在 `specs/test-case-generation/spec.md` delta 新增「上传需求文档自动回填引用路径」requirement（含上传 / 拖拽 / 图片不回填 / 再次插入 4 个场景）

## 2. 实现与测试对齐（已在 main）

- [x] 2.1 确认 `backend/app/agent/core.py` 回传的 `tool_calls` 含 `type: "function"` 与 `function.arguments`（JSON 字符串），保留 `test_assistant_tool_call_message_has_type_field`
- [x] 2.2 确认 `frontend/src/pages/ChatPage.jsx` 的 `onFiles`：文档分支 `insertDocPath`、图片走 vision 不回填、路径 chip 可点击再次插入

## 3. 文档与契约

- [x] 3.1 确认 `docs/api-contract.md` §4.1 attachments 示例为 workspace 相对路径形式（如 `sessions/<id>/<name>`）

## 4. 构建与验证

- [x] 4.1 运行 `bash scripts/build.sh`（后端 pytest + 前端生产构建）全绿
- [x] 4.2 完整验证：delta spec 与 design doc 无矛盾，两 requirement 的所有场景均被代码/测试覆盖
