---
change: skill-driven-test-hub
design-doc: docs/superpowers/specs/2026-06-23-skill-driven-test-hub-design.md
base-ref: a2b69f22223801bc4a91bd680a744d54399e674d
archived-with: 2026-06-24-skill-driven-test-hub
---

# Implementation Plan — skill-driven-test-hub

> 对应 Design Doc：`docs/superpowers/specs/2026-06-23-skill-driven-test-hub-design.md`
> OpenSpec 任务边界：`openspec/changes/skill-driven-test-hub/tasks.md`
> 语言：中文。架构 = OpenClaw 式 agent-core（skill=指令文本，手动 `/skill` 激活，固定工具集，渐进披露+内容哈希）。

## 概览

从零搭建公司内部 QA 自用的 AI 测试平台 MVP。后端 FastAPI + 前端 React + SQLite，对话式交互，skill 以 `SKILL.md` 指令文本经 `<skill>` 注入执行，文件经 `read`/vision 进入 agent。

## 技术栈与目录

```
backend/        FastAPI (Python)  — agent-core / skill 引擎 / 工具 / API / SSE
frontend/       React + Vite      — 聊天 UI / 配置页 / skill 列表
workspace/      运行时工作区       — skills/<skill>/SKILL.md + 用户文件
docs/           设计/计划
openspec/       spec 生命周期
```
依赖：fastapi, uvicorn, openai, anthropic, python-docx, pypdf, aiosqlite/sqlalchemy, pydantic；前端 react, vite, react-markdown。

archived-with: 2026-06-24-skill-driven-test-hub
---

## Phase 0 — 项目脚手架

- [x] 0.1 `backend/`：pyproject/requirements、`app/main.py`(FastAPI)、`app/config.py`(读 env)、目录骨架(routers/services/agent/tools/skills/db)
- [x] 0.2 `frontend/`：Vite+React 初始化、路由、API client 封装、目录骨架
- [x] 0.3 `workspace/skills/` 占位目录 + `.gitkeep`
- [x] 0.4 `.env.example`（api_key 变量名示例）+ 根 `README.md`（如何跑）
- **验证**：`uvicorn app.main:app` 起得来；`npm run dev` 起得来；二者健康检查通

## Phase 1 — 持久化层（SQLite）

- [x] 1.1 定义模型：`sessions`、`messages`、`model_configs`(只存 key_env 不存明文)、`skills_meta`(含 prompt_version)
- [x] 1.2 DB 初始化/迁移脚本（启动时建表，幂等）
- [x] 1.3 repository 层（CRUD）
- **验证**：建表幂等；CRUD 单测通过；model_configs 不含明文 key

## Phase 2 — 模型配置能力（model-configuration）

- [x] 2.1 `ModelClient` Provider Adapter：统一接口，OpenAI 兼容适配器 + Anthropic 原生适配器（openai/anthropic SDK）
- [x] 2.2 配置 CRUD API `GET/POST/PUT/DELETE /api/configs`（响应里 key 全程掩码 `****1234`）
- [x] 2.3 连通性校验 `POST /api/configs/{id}/test`（最小调用，友好失败）
- [x] 2.4 api_key 仅从 env 读取（按 `key_env` 字段取环境变量）
- **验证**：delta spec `model-configuration` 场景全覆盖；掩码单测；连通性成功/失败两条路径

## Phase 3 — 技能管理能力（skill-management）

- [x] 3.1 SKILL.md 发现：扫描 `workspace/skills/<skill>/SKILL.md`
- [x] 3.2 frontmatter 解析 + 校验：`name` 正则 `^[a-z0-9-]+$`、`description` 必填；不合规标记不可用+原因
- [x] 3.3 `promptVersion = sha256(SKILL.md 正文)`
- [x] 3.4 API `GET /api/skills`（列表，含 prompt_version）、`GET /api/skills/{name}`（详情原文）
- [x] 3.5 `skills_meta` 缓存与刷新
- **验证**：delta spec `skill-management` 场景全覆盖；name 不合规被拒；新增 skill 免重启识别

## Phase 4 — 技能执行能力（skill-execution，agent-core 核心）

- [x] 4.1 Agent Core：单 turn 循环（模型 ↔ 工具），工具集构造期固定
- [x] 4.2 工具 `read`：txt/md 直读；docx 用 python-docx、pdf 用 pypdf 抽取；不支持格式友好报错
- [x] 4.3 工具 `vision`：图片附件经 provider 多模态接口
- [x] 4.4 工具 `write`/`edit`：**路径规范化 + workspace 前缀校验**，防穿越；不支持 exec/shell
- [x] 4.5 `formatSkillInvocation()`：把 SKILL.md 正文包成 `<skill name=... location=...>`（含"相对路径基于 skill 目录"提示）
- [x] 4.6 渐进披露：`<available_skills>` 目录进 system prompt 动态后缀（cache 边界后）；正文仅在激活时进 user turn
- [x] 4.7 版本指纹：轮间比对 promptVersion，变了提示重读
- [x] 4.8 手动激活路由：解析 `/skill-name [args]` → 注入 `<skill>` → 跑 turn；`disable-model-invocation` 默认 true（仅手动）
- [x] 4.9 SSE 流式返回 `POST /api/sessions/{id}/chat`（含附件引用、`/skill` 命令）
- [x] 4.10 会话/消息 API + 附件上传 `POST /api/sessions/{id}/upload`
- **验证**：delta spec `skill-execution` 场景全覆盖；路径穿越被拒；SSE 流式；不支持的格式不崩溃

## Phase 5 — 内置示例技能（test-case-generation）

- [x] 5.1 `workspace/skills/generate-test-cases/SKILL.md`：frontmatter(name/description)+ 指令正文（输入需求文档→结构化测试用例 markdown，含输出格式约束）
- [x] 5.2 端到端验证：`/generate-test-cases 读 <需求文档>` → read 抽取 → 生成测试用例（docx/pdf 路径也通）
- **验证**：delta spec `test-case-generation` 场景全覆盖

## Phase 6 — 前端（React）

- [x] 6.1 聊天界面：消息流 + 图片附件拖拽/选择上传 + `/skill` 命令输入
- [x] 6.2 SSE 接收 + markdown 增量渲染
- [x] 6.3 模型配置页（provider/base_url/model/key_env 保存、掩码、连通性校验反馈）
- [x] 6.4 skill 列表/详情页（含 prompt_version、不合规提示）
- [x] 6.5 全局错误与空状态引导（未配置模型等）
- **验证**：手动走通 配置→列表→聊天→`/skill` 全链路

## Phase 7 — 集成验证与部署基线

- [x] 7.1 单元测试：frontmatter 校验、read 抽取(txt/md/docx/pdf)、provider adapter、api_key 掩码、write/edit 路径穿越
- [x] 7.2 集成测试：`/skill` → `<skill>` 注入 → agent turn → SSE
- [x] 7.3 端到端冒烟：配模型 → 放需求文档 → `/generate-test-cases` → 得用例；自定义 SKILL.md 自动发现可调用
- [x] 7.4 边界：未配置模型、api_key 错误、网络失败、不支持格式
- [x] 7.5 可选 `docker-compose`（backend + frontend + workspace 卷）+ README 部署说明
- **验证**：全部测试通过；`openspec validate skill-driven-test-hub` 通过

archived-with: 2026-06-24-skill-driven-test-hub
---

## 非目标（本计划不做）
多用户/权限；测试资产库；执行引擎（连被测系统）；agent 全自动路由；exec/shell 工具；多渠道。

## 风险与对策
- write/edit 副作用 → 强制 workspace 沙箱（路径规范化+前缀校验），单测覆盖穿越用例
- docx/pdf 抽取失败 → 不支持格式友好报错，不崩
- LLM 输出非确定 → 示例技能用结构化 prompt + 输出格式约束
- api_key 泄露 → env 注入 + 全程掩码，持久化只存 key_env

## 执行与提交节奏
- 每完成一个 task：按 tdd_mode/review_mode 验收 → 勾选 tasks.md 对应项 → 单次 commit（message 体现设计意图）
- 任务粒度按上方 checkbox；超 200 行的单任务考虑拆分
