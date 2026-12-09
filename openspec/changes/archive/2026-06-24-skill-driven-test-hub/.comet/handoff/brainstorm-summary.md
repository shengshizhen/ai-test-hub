# Brainstorm Summary

- Change: skill-driven-test-hub
- Date: 2026-06-23
- 状态: 设计方案已成型，待用户确认（design Step 1c）

## 确认的技术方案

### 总体（来自 open 阶段）
- 三层架构：React 前端 ⇄ FastAPI 后端 ⇄ 外部 LLM provider。
- 技术栈：FastAPI + React + openai/anthropic SDK。
- 公司内部 QA 自用，单实例共享（无多用户/权限）。
- 4 能力：model-configuration / skill-management / skill-execution / test-case-generation。

### 交互与文件模型（OpenClaw 式，源码调研后定型）
- **对话式聊天界面**（对话线程），用户发消息可附图片。
- 文件两条路：① **图片附件 → vision provider**；② **文档/文件入 workspace → agent 用 read 工具自取**。
- **skill = SKILL.md 指令文本（非工具）**；**手动 `/skill-name` 激活为主**，自动路由默认关（按 skill 开关 `disable-model-invocation`）。
- **skill 执行 = 一个普通 agent turn**：把 SKILL.md 正文包成 `<skill name=... location=...>` XML 作为该轮 user 文本；工具集固定不变。
- **渐进披露**：目录(name/desc)进 system prompt 动态后缀（cache 边界后）；正文触发时进 user turn；`promptVersion`=内容哈希，变了重读防旧版。
- 输出 = 对话中 markdown 回复（渲染 + 可复制）。

### 本轮拍板的剩余决策
- **文件格式**：read 工具**内置抽取**——txt/md 直读，docx/pdf 用 `python-docx`/`pypdf` 抽取文本（agent 透明读取）。
- **工具集 MVP**：`read`（含抽取）+ `vision`（图片）+ `write/edit`（agent 可写/改文件，如保存生成的用例）。**不含 exec/shell**（安全）。
- **持久化**：**SQLite**（会话、模型配置、skill 元数据；为未来资产库留扩展）。
- **api_key**：**环境变量注入 + UI/日志全程掩码**，不落盘明文。
- **流式**：agent turn 用 **SSE 流式**返回。
- **providers**：OpenAI + Anthropic + OpenAI 兼容口。
- **部署**：单机 `uvicorn + npm dev` 优先，附可选 `docker-compose`。

### 内置示例技能
- `generate-test-cases`：放入/上传需求文档 → 生成结构化测试用例（markdown）。

## 关键取舍与风险
- **skill=指令文本（非工具）**：开发门槛低、复用固定工具；代价是 skill 不能自带专用工具（接受）。
- **手动为主 + agent turn 工具执行**：两层共存，安全可控；自动路由预留。
- **write/edit 引入副作用**：agent 可改 workspace 文件 → **必须限定在 workspace 目录内**（防路径穿越）。
- **docx/pdf 抽取**依赖 python-docx/pypdf；扫描版 PDF/加密文件先报"暂不支持"。
- **api_key 走环境变量**：不在 UI 管理多 key（够内部用）；如需多 key 管理后续再上加密落盘。
- **LLM 输出非确定**：测试用例质量波动 → 示例技能用结构化 prompt + 输出格式约束。

## 测试策略
- **单元**：SKILL.md frontmatter 解析与校验、read 抽取（txt/md/docx/pdf 各路径）、provider adapter、api_key 掩码、路径穿越防护。
- **集成**：手动 `/skill` 激活 → `<skill>` 注入 → agent turn → SSE 流式返回，端到端。
- **端到端冒烟**：配模型 → 放需求文档 → `/generate-test-cases` → 得测试用例；自定义 SKILL.md 自动发现可调用。
- **边界**：未配置模型、api_key 错误、网络失败、不支持的文件格式、workspace 路径穿越。

## Spec Patch（将回写的 delta spec）
- `skill-execution`：补"对话式 + skill=`<skill>`XML 注入 turn + 手动激活 + 内容哈希版本"验收场景。
- `skill-management`：补 SKILL.md frontmatter 校验（name 正则 `^[a-z0-9-]+$`、description 必填）+ 自动发现。
- `model-configuration`：补"环境变量注入 + 掩码 + 连通性校验"验收场景。
- `test-case-generation`：补示例技能输入(需求文档)→输出(测试用例)验收场景。

## 设计研究依据（OpenClaw 源码 + 文档）
- **skill 执行源码**：`packages/agent-core/src/harness/skills.ts`、`agent-harness.ts:732-743`、`src/skills/**`（双触发通道、`<skill>` 注入、渐进披露、内容哈希）。
- **文件处理**：对话式，图片附件→vision；文档附件被 Gateway 丢弃（issues #48123/#45487），文档走 workspace read 工具。
- **砍掉的过度设计**：`command-dispatch:tool` 十层策略管线、`skill-prompt-blobs` 内容寻址持久化、`install/requires` 二进制依赖自动安装。
