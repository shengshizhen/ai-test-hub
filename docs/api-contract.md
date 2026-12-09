# API 契约与错误响应规范 — skill-driven-test-hub

> 前后端接口形状与错误约定的**单一事实源**。对应 design doc §7（草案）与本文件（细化）。
> 所有路径前缀 `/api`。除非特别说明，请求/响应体均为 JSON（UTF-8）。

## 1. 通用约定

### 1.1 错误响应信封

普通 JSON 端点统一用 FastAPI 默认信封：

```json
{ "detail": "<人类可读的错误说明，中文>" }
```

- `detail` 必须是面向用户的可读说明，**不得泄露 api_key 明文或内部栈**。
- 自定义校验/业务失败也走 `{"detail": "..."}`，区别仅在 HTTP 状态码。
- 唯一例外：`POST /api/configs/{id}/test` 连通性失败时返回 `400 {"ok": false, "detail": "..."}`（连通性失败是**预期的业务结果**，用结构化 body 的 `ok:false` 表达，而非 5xx 栈错误；前端据 `ok` 字段判定，不视为崩溃）。

### 1.2 状态码

| 状态码 | 含义 | 示例 |
|--------|------|------|
| 200 | 成功（含 `ok:false` 的连通性失败） | 配置列表、连通性测试 |
| 201 | 创建成功 | `POST /api/configs`、`POST /api/sessions` |
| 204 | 删除成功，无响应体 | `DELETE /api/configs/{id}` |
| 400 | 业务错误（配置非法、不支持格式等） | read 不支持的文件格式 |
| 404 | 资源不存在 | skill/config/session 未找到 |
| 422 | 请求体校验失败（FastAPI 自动） | 字段缺失/类型错误 |
| 500 | 服务端内部错误 | 未捕获异常 |

### 1.3 时间与 ID

- 时间字段（`created_at` 等）：ISO 8601 UTC 字符串。
- 主键 `id`：整数自增。

---

## 2. 模型配置 `/api/configs`

| 方法 | 路径 | 说明 | 成功响应 |
|------|------|------|----------|
| POST | `/api/configs` | 新建配置 | 201 `ConfigOut` |
| GET | `/api/configs` | 列表 | 200 `ConfigOut[]` |
| GET | `/api/configs/{id}` | 详情 | 200 `ConfigOut` / 404 |
| POST | `/api/configs/{id}/default` | 设为默认 | 200 `ConfigOut` / 404 |
| DELETE | `/api/configs/{id}` | 删除 | 204 / 404 |
| POST | `/api/configs/{id}/test` | 连通性校验 | 200 `{ok:true}` 或 400 `{ok:false,detail}` / 404 |

**ConfigIn**（请求体）：
```json
{ "provider": "openai|anthropic|<兼容>", "base_url": null, "model": "gpt-4o", "key_env": "OPENAI_API_KEY" }
```
**ConfigOut**（响应，**api_key 全程掩码**，绝不返回明文）：
```json
{ "id": 1, "provider": "openai", "base_url": null, "model": "gpt-4o",
  "key_env": "OPENAI_API_KEY", "is_default": true,
  "masked_key": "****1234", "created_at": "2026-06-23T..." }
```
- `key_env` 是**环境变量名**，真实 key 不落盘、仅从 env 读取。
- `masked_key`：末 4 位可见，其余 `*`；空 key 为 `****`，≤4 位原样。

---

## 3. 技能 `/api/skills`

| 方法 | 路径 | 说明 | 成功响应 |
|------|------|------|----------|
| GET | `/api/skills` | 已发现技能列表（含合法性/版本） | 200 `SkillSummary[]` |
| GET | `/api/skills/{name}` | 详情（SKILL.md 正文） | 200 `SkillDetail` / 404 |

**SkillSummary**：`{ name, description, prompt_version, valid, error }`
**SkillDetail** extends Summary：`+ body, source_path`
- `valid:false` 时带 `error`（name 不合规 / 缺 description）。
- `prompt_version` = sha256(正文)，用于前端展示与版本漂移提示。

---

## 4. 会话与聊天 `/api/sessions`

| 方法 | 路径 | 说明 | 成功响应 |
|------|------|------|----------|
| GET | `/api/sessions` | 会话列表（id 倒序） | 200 `Session[]` |
| POST | `/api/sessions` | 新建会话 | 201 `{ id, title, created_at }` |
| GET | `/api/sessions/{id}/messages` | 历史消息 | 200 `Message[]` / 404 |
| POST | `/api/sessions/{id}/chat` | 发送消息（**SSE 流式**） | `text/event-stream` |
| POST | `/api/sessions/{id}/upload` | 上传附件 | 201 `{ name, path, kind }` |

### 4.1 `POST /api/sessions/{id}/chat`（核心，SSE）

请求体：
```json
{ "content": "/generate-test-cases 读 specs/req.md", "attachments": ["sessions/2/req.md"] }
```
- `content` 以 `/skill-name [args]` 开头时，**后端解析为手动激活**：定位 skill → `formatSkillInvocation()` 包成 `<skill name=... location=...>` → 作为本轮 user turn 注入 → 进入 agent turn 循环（模型 ↔ read/vision/write/edit 工具）。
- 普通文本走标准对话 turn。
- `attachments`：workspace 相对路径数组（取自 `upload` 返回的 `path`）。图片经 `vision` 工具作为多模态输入；文档由 agent 用 `read` 自取（需在 `content` 中引用路径）。

响应：`text/event-stream`，逐行 SSE 事件（`event: <type>\ndata: <json>\n\n`）：

| event | data | 含义 |
|-------|------|------|
| `token` | `{ "delta": "..." }` | 模型流式输出增量（markdown 原文片段） |
| `tool` | `{ "name": "read", "args": {...}, "status": "ok\|error", "detail": "..." }` | 工具调用过程通知 |
| `error` | `{ "detail": "...", "retryable": true\|false }` | 流内错误（未配置模型/api_key 错误/网络失败/不支持格式）。`retryable:false` 提示检查配置 |
| `done` | `{ "message_id": ..., "prompt_version_changed": false }` | turn 结束；`prompt_version_changed:true` 提示 skill 正文已变更需重读 |

**SSE 内错误不走 HTTP 状态码**（流已 200 开启）；用 `error` 事件表达，前端据 `retryable` 决定是否提示重新配置。开启流前的致命错误（如 session 不存在、skill 非法）才用 HTTP 4xx/5xx。

### 4.2 `POST /api/sessions/{id}/upload`

`multipart/form-data`（字段 `file`）。返回 `{ name, path, kind }`：
- `kind`：`image`（→ 该 turn 作 vision 输入）或 `document`（→ 放入 workspace，agent 用 `read` 自取）。
- `path`：workspace 内相对路径，前端可回填到消息 `/skill ... 读 <path>`。

---

## 5. 安全约束（API 层强制）

- **api_key 全程掩码**：任何响应/日志/错误不得返回明文。
- **write/edit 沙箱**：路径规范化 + workspace 前缀校验，防穿越（`../`、绝对路径）；违例返回 400。
- **不含 exec/shell** 工具。
- read 不支持的格式（扫描版 PDF/加密/未知二进制）→ `tool` 事件 `status:error` + 友好提示，不崩溃。

---

## 6. 一致性说明

- 本文件与 delta spec（`openspec/changes/.../specs/*/spec.md`）的验收场景对齐；冲突时 spec 场景为验收依据，本文件为实现契约。
- 新增端点须先回写本文件再实现。
