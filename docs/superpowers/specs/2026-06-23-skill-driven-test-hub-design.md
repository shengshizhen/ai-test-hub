---
comet_change: skill-driven-test-hub
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-24-skill-driven-test-hub
status: final
---

# Design Doc — skill-driven-test-hub（AI 测试平台 MVP）

> 公司内部 QA 自用的 AI 测试平台 MVP。架构参考 **OpenClaw** 的 agent-core + SKILL.md 范式（经源码调研后定型，非照搬全部）。
> 配套 delta spec：`openspec/changes/skill-driven-test-hub/specs/{model-configuration,skill-management,skill-execution,test-case-generation}/spec.md`

## 1. Context（背景与约束）

- 全新项目（仓库当前无应用代码）。
- 用户：公司 QA 团队，**单实例共享**，无多用户/权限/SSO。
- 必须自备 LLM provider 的 api_key 与网络可达。
- 参考实现：[OpenClaw](https://github.com/openclaw/openclaw)（开源）。**仅取其 agent-core + skill 执行范式**，不照搬多渠道消息接入、语音、沙箱、节点等。

## 2. Goals / Non-Goals

**Goals**
- 跑通**对话式闭环**：配模型 → 放/附文件 → 手动 `/skill` 激活 → agent turn → markdown 结果（SSE 流式）。
- **skill = SKILL.md 指令文本（非工具）**，手动激活为主，自动路由预留。
- 文件：图片走 vision；文档（txt/md/docx/pdf）经 `read` 工具抽取文本。

**Non-Goals**
- 多用户/权限；测试资产库；执行引擎（连被测系统跑测试）；agent 全自动路由；exec/shell 工具；多渠道接入。

## 3. 架构

```
QA 用户 ⇄ [ 聊天界面（对话线程）+ 可附图片 ]
              │   手动 /skill-name 激活 skill
              ▼
┌──────────────────────────────────────────────────┐
│ FastAPI 后端                                      │
│  • 模型配置（provider/key/model：env 注入 + 掩码） │
│  • 会话管理（SQLite）                              │
│  • Agent Core：agent turn 循环 + 固定工具集        │
│      ─ read（含 docx/pdf 抽取）                    │
│      ─ vision（图片附件）                          │
│      ─ write/edit（限 workspace 内）               │
│  • Skill 引擎：SKILL.md 发现/校验 / <skill> 注入   │
│      目录进 system prompt + 正文进 user turn       │
│      + 内容哈希版本指纹                            │
│  • SSE 流式返回                                    │
└──────────────────────────────────────────────────┘
              │   openai / anthropic SDK
              ▼
        外部 LLM（OpenAI / Anthropic / OAI 兼容）
```

### 组件
- **前端 React**：聊天界面（消息流 + 图片附件上传 + `/skill` 命令）、模型配置页、skill 列表页、SSE 流式渲染与 markdown 渲染。
- **后端 FastAPI**：会话/消息、模型配置、skill 引擎、agent core、工具实现、SSE。
- **Agent Core**：单条 agent turn 循环（模型 ↔ 工具），工具集构造期固定。
- **Skill 引擎**：扫描 workspace 下 `skills/<skill>/SKILL.md`，解析 frontmatter（name/description），生成目录 prompt 与 `<skill>` 注入文本，维护 `promptVersion`（内容哈希）。
- **持久化 SQLite**：会话、消息、模型配置、skill 元数据缓存。

## 4. 核心机制（源自 OpenClaw 源码调研）

### 4.1 skill 执行（skill ≠ tool）
- 手动 `/skill-name` → 后端定位 skill → 用 `formatSkillInvocation()` 把 SKILL.md 正文包成：
  ```
  <skill name="..." location="...">
  References are relative to <skill 目录>.
  <SKILL.md 正文>
  </skill>
  ```
- 把这段文本作为**这一轮 agent turn 的 user 消息** → 进入与普通对话相同的 turn 循环。
- **工具集不变**：skill 不注册新工具，复用平台固定工具（read/vision/write/edit）。
- 依据：`packages/agent-core/src/harness/skills.ts:5-8`、`agent-harness.ts:732-743`。

### 4.2 渐进披露 + 版本指纹
- **目录层**：所有可见 skill 的 `name`/`description`/`location`/`version` 渲染成 `<available_skills>` 块，进 system prompt 的**动态后缀**（放在 prompt cache 边界之后，保证 provider prompt caching 的稳定前缀不被破坏）→ 省 token。
- **正文层**：仅在手动激活（或自动路由开启时模型自选）才把正文进 user turn。
- **版本指纹**：`promptVersion = sha256(SKILL.md 正文)`。目录中提示"version 与上轮不同则重读"，防止缓存旧版 SOP 污染结果。
- 紧凑降级：skill 数量超 token 预算时，目录降级为"仅 name + location"并附 `⚠️ Skills truncated`。

### 4.3 prompt 注入策略
- 目录 → **system prompt 动态后缀**。
- 正文 → **触发的 user turn**（`<skill>` XML）。
- **正文绝不进 system prompt**（会污染整段会话且破坏 prompt cache）。

### 4.4 工具集（MVP 固定）
| 工具 | 作用 | 说明 |
|---|---|---|
| `read` | 读 workspace 文件文本 | txt/md 直读；docx/pdf 用 python-docx/pypdf 抽取；扫描版 PDF/加密文件报"暂不支持" |
| `vision` | 图片附件 | 经 provider 多模态接口 |
| `write/edit` | 写/改 workspace 文件 | **强制限定在 workspace 目录内**（规范化路径 + 前缀校验，防路径穿越） |

**不含** `exec`/shell（安全）。

### 4.5 手动 vs 自动路由
- 双通道独立开关（抄 OpenClaw）：`user-invocable`（默认 true，手动斜杠命令）、`disable-model-invocation`（默认 true=**禁用自动**，仅手动）。
- **MVP 默认：仅手动**（`disable-model-invancement: true`）；自动路由作为 per-skill 可选项预留。

## 5. 数据流

### 5.1 `/skill` 激活到输出
```
用户发 "/generate-test-cases 读需求文档 specs/req.md"
  → 后端解析斜杠命令 → 定位 skill
  → formatSkillInvocation(skill) → <skill> 文本
  → Agent Core 起 turn：[system(含目录) + user(<skill> 注入)]
  → 模型决定调 read("specs/req.md") → 工具读+抽取 → 返回文本
  → 模型基于指令+文件内容生成测试用例
  → SSE 流式回前端，markdown 渲染
```

### 5.2 文件摄取
- 图片：前端附件上传 → 存临时/会话目录 → 该 turn 作为 vision 输入。
- 文档：用户放入 workspace（或上传到 workspace）→ agent 用 `read` 自取（docx/pdf 自动抽取）。

## 6. 数据模型 / 持久化（SQLite）

- `sessions(id, title, created_at, ...)`
- `messages(id, session_id, role, content, created_at)`（user/assistant/tool）
- `model_configs(id, provider, base_url, model, key_env, is_default, ...)`——**key 不落盘明文**，仅存环境变量名 `key_env`；真实值从 env 注入。
- `skills_meta(name, source_path, prompt_version, description, updated_at)`——发现缓存，加速目录生成。
- api_key：**环境变量注入**；UI/日志/错误全程**掩码**（仅显末 4 位）。

## 7. API 契约（关键端点，草案）

- `GET/POST /api/configs`——模型配置 CRUD（key 仅掩码返回）
- `POST /api/configs/{id}/test`——连通性校验
- `GET /api/skills`——skill 列表（含 prompt_version）
- `GET /api/skills/{name}`——skill 详情（SKILL.md 原文）
- `POST /api/sessions` / `GET /api/sessions/{id}/messages`
- `POST /api/sessions/{id}/chat`（**SSE**）——发送消息（含 `/skill` 命令、附件引用），流式返回
- `POST /api/sessions/{id}/upload`——附件上传

## 8. 关键取舍与风险

| 取舍/风险 | 处置 |
|---|---|
| skill = 指令文本（非工具） | 开发门槛低、复用固定工具；接受"skill 不能自带专用工具" |
| 手动为主 + agent turn 工具执行 | 两层共存；自动路由预留，默认关 |
| write/edit 副作用 | **强制限定 workspace 目录内**，规范化+前缀校验防穿越 |
| docx/pdf 抽取 | 依赖 python-docx/pypdf；扫描版/加密先报"暂不支持" |
| api_key 走 env | 够内部用，不在 UI 管多 key；如需，后续上 Fernet 加密落盘 |
| LLM 输出非确定 | 示例技能用结构化 prompt + 输出格式约束；验收以"可调用并产出合理结构"为准 |
| 删除 read 未支持格式 | 友好报错，不崩 |

## 9. 测试策略

- **单元**：SKILL.md frontmatter 解析与校验（name 正则 `^[a-z0-9-]+$`、description 必填）、`read` 抽取（txt/md/docx/pdf 各路径 + 不支持格式报错）、provider adapter（OpenAI/Anthropic/OAI 兼容）、api_key 掩码、write/edit 路径穿越防护。
- **集成**：手动 `/skill` 激活 → `<skill>` 注入 → agent turn → SSE 流式返回，端到端。
- **端到端冒烟**：配模型 → 放需求文档 → `/generate-test-cases` → 得测试用例；自定义 SKILL.md 自动发现可调用。
- **边界**：未配置模型、api_key 错误、网络失败、不支持文件格式、workspace 路径穿越尝试。

## 10. 部署

- **首选**：单机 `uvicorn`（后端）+ `npm run dev`（前端），本地/内部服务器可跑。
- **可选**：`docker-compose`（backend + frontend + workspace 卷）。
- 配置：`.env` 注入 api_key 与 provider 默认。

## 11. 未来扩展（预留，不在 MVP）

- 自动 skill 路由（打开 `disable-model-invocation: false`）。
- Fernet 加密落盘多 key 管理（UI 可管多 provider key）。
- 测试资产库（结构化存储/版本/关联）。
- 执行引擎（连被测系统跑测试）。
- 多用户/权限。

## 12. OpenSpec delta spec 对应

本设计的 WHAT 落在 4 个 delta spec：
- `model-configuration`：配置 CRUD、env+掩码、连通性校验。
- `skill-management`：SKILL.md 发现、frontmatter 校验、列表/详情。
- `skill-execution`：对话式、`<skill>` 注入 turn、手动激活、内容哈希版本、工具集。
- `test-case-generation`：示例技能输入(需求文档)→输出(测试用例)。
