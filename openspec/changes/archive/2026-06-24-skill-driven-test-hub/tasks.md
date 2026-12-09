# Tasks — skill-driven-test-hub（草稿）

> 本文为 **open 阶段任务草稿**，按依赖粗排；build 阶段经 `writing-plans` 技能细化为可执行实现计划。每个 capability 对应 proposal 中的新建能力。

## 1. 项目初始化与脚手架

- [x] 1.1 建立仓库结构（`backend/` FastAPI、`frontend/` React、`skills/` 技能目录）
- [x] 1.2 后端：FastAPI 工程骨架、依赖管理（fastapi/uvicorn/openai/anthropic 等）、配置加载
- [x] 1.3 前端：React 工程骨架、路由、API 客户端封装
- [x] 1.4 约定 API 契约（前后端接口形状）与错误响应规范

## 2. 模型配置能力（model-configuration）

- [x] 2.1 设计模型配置数据模型（provider 类型 / base_url / api_key / 模型名）
- [x] 2.2 实现配置的增删改查与持久化（方式待 design 定：JSON / SQLite）
- [x] 2.3 api_key 保护存储与不回显明文
- [x] 2.4 配置校验（连通性/可用性校验，失败友好提示）

## 3. 技能管理能力（skill-management）

- [x] 3.1 定义 SKILL.md 解析规则（frontmatter name/description + 正文）
- [x] 3.2 实现技能目录自动发现与列表接口
- [x] 3.3 实现技能详情读取（SKILL.md 内容）

## 4. 技能调用引擎 / agent-core（skill-execution）

- [x] 4.1 设计 `ModelClient` Provider Adapter 抽象（OpenAI 兼容 + Anthropic）
- [x] 4.2 实现 `AgentCore`：加载技能 → 拼装 prompt → 调模型 → 返回（手动调用路径）
- [x] 4.3 预留 tool-use 自动路由扩展位（接口抽象，MVP 不启用）
- [x] 4.4 错误处理（未配置模型 / api_key 错误 / 网络失败 → 友好提示，不崩溃）

## 5. 内置示例技能（test-case-generation）

- [x] 5.1 编写示例技能 `skills/generate-test-cases/SKILL.md`（输入需求 → 结构化测试用例）
- [x] 5.2 设计示例技能的 prompt 与输出格式约束
- [x] 5.3 验证示例技能可被 4.x 的 AgentCore 调用并产出合理结果

## 6. 前端界面（React）

- [x] 6.1 模型配置页（填写 provider/base_url/api_key/模型，保存、校验反馈）
- [x] 6.2 技能列表/管理页（展示已发现技能、查看详情）
- [x] 6.3 技能调用交互页（选技能 + 填输入 + 运行 + 查看结果，流式可选）
- [x] 6.4 全局错误提示与空状态（未配置模型等）引导

## 7. 集成验证与部署基线

- [x] 7.1 端到端冒烟：配置模型 → 调用示例技能 → 得到测试用例
- [x] 7.2 自定义技能冒烟：新增 `<my-skill>/SKILL.md` → 列表识别 → 可调用
- [x] 7.3 边界场景验证（未配置 / 调用失败）
- [x] 7.4 部署/运行基线（单机可运行；部署形态待 design 定）

---

## 代码审查记录（build → verify 前，review_mode=standard）

派发 code-reviewer 子代理对 base-ref `a2b69f2`..HEAD 做了一次审查。结论：架构/安全范式/测试真实性达高质量 MVP。修复与接受如下：

### 已修复（TDD，128 后端测试绿）

- **C1（Critical）** `/upload` filename 未沙箱化 → 取 basename + `resolve_workspace_path` 二次校验，禁止写到 workspace 之外（+3 安全测试）。
- **I1** provider 报错时不再持久化空/残缺 assistant 消息（持久化移入 done 分支，+1 测试）。
- **I6** done 事件补 `message_id`（契约 §4.1，+1 测试）。
- **I3** 删除 `test_agent_core.py` 中未使用的死代码 `ErrClient`。
- **I5** api-contract §4.1 `attachments` 示例由 `file_id` 对齐为实际使用的 workspace 相对路径（单一事实源）。
- **M5** `GET /api/skills/{name}` 入口加 `NAME_RE` 校验，防 `../` 越界读其他目录 SKILL.md（+1 测试）。

### 接受并记录理由（非 CRITICAL，本轮不修）

- **I2** `test_connection` 回显 `str(e)`：SDK 异常文本不含 api_key（key 走 header 不回显），仅可能含 base_url；base_url 对配置该 provider 的 QA 用户本可见，非机密。保留诊断细节优于过度脱敏；白名单化映射留待后续加固。
- **M1** `models.masked_key` 局部 import：注释说明避免循环依赖，`secrets` 现虽不依赖 models 但保留局部 import 无害，可读性微小折损可接受。
- **M2** `AgentCore(provider="openai")` 默认值注释：openai-compatible 归 openai 分支正确，注释/类型可更明确，非阻塞。
- **M3** `scripts/build.sh` 用独立 `cd` 行规避 comet guard 元字符限制：符合约束，可接受。
- **M4** `ChatPage` send 失败态：`streamChat` 内部已 try/catch fetch 走 `onError`，基本不抛同步异常；加 finally 为增强项，非必需。

