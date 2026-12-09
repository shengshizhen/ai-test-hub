## Context

AI Test Hub 现已具备：项目容器（Owner/Member + 项目级 RBAC + 抗枚举 403）、per-project 加密秘钥库（Fernet 信封，KEK←PROJECT_SECRET_KEY）、ModelConfig（openai/anthropic/openai-compatible）、Session（单轮 chat，AgentCore turn loop + 流式 SSE + 文件工具）、workspace 全局 Skills。当前缺失的是"批量、可记录、可视化的评测"——无法回答"同一批用例哪个模型更好"。本 change 在此之上叠加**项目级测试评测流水线 + 可视化画布**，全部 per-project 并复用既有 RBAC 与加密秘钥库。

约束：原型 DB 每次 startup `drop_all`+`create_all`（无迁移）；api_key 永不落盘明文；无 exec/shell；前端 React + react-router-dom + Vite。

## Goals / Non-Goals

**Goals:**
- 用户能在可视化画布上组装评测流程（用例集 → 受测模型 → 规则 → 运行），持久化、可重跑。
- 一次 run 横评多个模型，产出 prompt×模型 通过/失败矩阵 + 各模型通过率。
- 用例带标准答案，规则判定（确定性 matcher），不依赖 LLM 主观打分。
- provider 报错逐格隔离，run 不整体失败。
- 全部资源 per-project，复用项目级 RBAC 与加密秘钥库。

**Non-Goals:**
- 不做 LLM-as-judge / rubric 主观打分。
- 不做回归 baseline / 跨 run 趋势 / 历史对比。
- 不做通用 DAG（条件分支 / 循环 / 自定义代码节点）。
- 不做多轮对话测试用例（仅单轮 prompt → output）。
- 不做定时调度 / CI 触发（手动一键运行）。

## Decisions

- **D1 数据模型（per-project）**：新增 TestCase、TestSuite（1:N 用例）、Pipeline（画布图：nodes+edges+各节点 config，JSON）、PipelineRun（一次执行）、RunResult（每格 = suite 用例 × 模型）。全部挂 `project_id`，复用 `require_project_member`。备选：把画布图拆成多张关系表——不采纳，画布是图结构，JSON 存储更自然且 React Flow 原生序列化即此形态。
- **D2 matcher 绑用例而非独立阶段**：每个 TestCase 自带 `{matcher, matcher_params}`；matcher 集合 = 精确匹配 / 包含 / 正则 / JSON 结构（字段存在或相等）/ 数值范围 / 长度区间。画布"规则节点"作可视化的判定阶段 + 设默认 matcher，但判定逻辑归用例。理由：横评里期望与判定方式随 prompt 而变（"合法 JSON" vs "含某关键词"），绑用例最自然；独立规则阶段会让"哪条用例用哪条规则"的映射变复杂。
- **D3 画布 = React Flow，受约束节点**：节点类型固定为 `dataset`（引用 TestSuite）/ `model`（引用 ModelConfig，可多个 = 扇出）/ `rule`（默认 matcher）/ `run`（触发+汇出结果）。连线 = 数据流。不支持任意分支/循环/自定义节点。画布图以 React Flow 原生 `{nodes, edges}` + 节点 data 持久化为 JSON。备选：通用 DAG——不采纳（用户已明确要评测域受约束节点，执行引擎可控）。
- **D4 run 异步、矩阵扇出、低并发**：run 创建后后台执行 `用例集 × N 模型` 个单元格；v1 低并发（如顺序或小并发池）避免触发 provider 限流；每格独立 try/except，provider 报错 → 该格 status=error，run 继续。前端轮询 run 状态，逐格回填矩阵。备选：同步阻塞——不采纳（N×M 调用可能数十秒以上，HTTP 超时风险）。
- **D5 provider 非流式完整输出**：现有仅有 `chat_stream`；评测需要完整 output 才能判定，新增非流式 `complete`（或等价）入口，复用 `_ensure` 的内存解密 + `try/finally del api_key`。不走 token 流。
- **D6 结果与通过率**：RunResult 每格存 `{status: pass|fail|error, output, expected, matcher, duration_ms, error?}`；通过率 = pass / (pass+fail+error) 或 pass / (pass+fail)（design 阶段定分母语义），按模型汇总。
- **D7 运行前结构校验**：触发 run 前校验画布连通性（dataset→model→run 必须连通；至少 1 dataset、1 model、1 run），不连通则拒绝并提示。

## Risks / Trade-offs

- [大矩阵耗时与限流] → v1 低并发/串行；记录每格 duration_ms 便于诊断；后续可调并发池与重试。
- [React Flow 引入前端 bundle 体积] → 按需引入，design 阶段评估；可接受（画布是核心体验）。
- [matcher 语义歧义（如 JSON 结构匹配规则）] → 每个 matcher 的判定语义在 delta spec 里用 scenario 精确钉死。
- [画布图 JSON 被篡改导致 run 异常] → 运行前结构校验（D7）+ 后端解析容错。
- [provider 非流式与流式代码分叉] → 共用 `_ensure`/密钥加载，仅"取完整 output"不同，避免双份密钥处理逻辑。

## Migration Plan

纯增量，无破坏性变更。原型 DB `drop_all`+`create_all` 自动建新表，无需迁移脚本。回滚：删除新增 routers/模型/前端页面即可，不影响既有 chat/config/project 功能。

## Open Questions

（留给 /comet-design 的 brainstorming 深入）
- 大矩阵并发与限流/重试策略的具体参数。
- React Flow 引入方式与 bundle 影响。
- provider 非流式入口的具体 API 形态（新方法 vs 复用）。
- 通过率分母语义（error 是否计入分母）。
- 画布图 JSON schema 的字段细节与版本化。
