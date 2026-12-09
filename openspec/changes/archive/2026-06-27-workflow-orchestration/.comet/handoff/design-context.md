# Comet Design Handoff

- Change: workflow-orchestration
- Phase: design
- Mode: compact
- Context hash: 39b3a9433dabbd0166ee6d0f585b5e0c0640f2b4faa6e487d280193d5061507c

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/workflow-orchestration/proposal.md

- Source: openspec/changes/workflow-orchestration/proposal.md
- Lines: 1-31
- SHA256: a8b655b2b14f988ee3ab5e09f0cd8f8f375fa99944cc71b9cc2fdb489417fb35

```md
## Why

当前 AI Test Hub 只能"单轮 chat"——一次 `/chat` 跑一个 agent turn loop，无法回答"同一批测试用例，哪个模型表现更好"这类横评问题。测试与选型仍靠人工逐个 session 跑、肉眼比对，缺乏可复用、可记录、可视化的评测手段。本 change 引入项目级**测试评测流水线**：在可视化画布上把用例集、受测模型、判定规则组装成评测流程，一键产出 prompt×模型 通过/失败横评矩阵。

## What Changes

- 新增**测试用例 / 用例集**：用例 = `{name, prompt, expected, matcher, matcher_params}`，归组为 TestSuite，per-project 管理；支持表单逐条录入与批量粘贴（JSON/CSV）。
- 新增**规则判定评测器**：确定性 matcher（精确匹配 / 包含 / 正则 / JSON 结构 / 数值范围 / 长度区间），不引入 LLM-as-judge。
- 新增**横评 run**：一次 run = 用例集 × N 个受测模型，逐格执行 provider 调用并按用例自带 matcher 判定 pass/fail；provider 报错的格子隔离为 error，不影响其他格子。
- 新增**可视化画布编辑器**（React Flow）：受约束评测域节点（用例集 / 模型 / 规则 / 运行），模型节点可多个扇出，连线表达数据流；画布即配置，可持久化、可重跑；运行前做结构校验（节点须连通）。
- 新增**结果矩阵 + 通过率横评**：run 完成后展示 prompt×模型 通过/失败矩阵（含实际 output、耗时），并汇总各模型通过率。
- 复用现有 `model-configuration`（模型节点引用 ModelConfig）与项目级 RBAC（`require_project_member` + 抗枚举 403）；评测调用走 provider 的非流式完整输出。
- **非目标**：不做 LLM-as-judge / rubric 主观打分；不做回归 baseline / 跨 run 趋势；不做通用 DAG（条件分支 / 循环 / 自定义代码节点）；不做多轮对话用例；不做定时调度 / CI 触发。

## Capabilities

### New Capabilities
- `test-evaluation`: 测试用例与用例集管理、规则 matcher 判定、横评 run 执行（用例集 × N 模型）、结果矩阵与通过率汇总；per-project 隔离与 RBAC；provider 报错逐格隔离。
- `pipeline-canvas`: 可视化画布编排——受约束评测节点（用例集 / 模型 / 规则 / 运行）、模型扇出、画布图持久化、结构校验、一键触发 run。

### Modified Capabilities
<!-- 本次为纯增量，不改写任何现有 capability 的 requirement。评测复用 model-configuration（引用 ModelConfig）与 project-management 的 RBAC 模式，但不改变它们既有的规格要求。 -->
（无）

## Impact

- **后端**：新增 TestCase / TestSuite / Pipeline（画布图）/ PipelineRun / RunResult 模型（per-project）；评测器引擎（matcher 集合）；异步 run 执行器（矩阵扇出，v1 低并发/限流）；新增 routers（suites / pipelines / runs）；`provider` 增加非流式完整输出入口（现有仅有 `chat_stream`）；复用 `require_project_member` RBAC 与加密秘钥库。
- **前端**：引入 React Flow；新增画布编辑器、用例集管理、run 结果矩阵 + 通过率对比页；接入现有 ProjectContext / 鉴权 / 项目 switcher。
- **依赖**：新增 `reactflow`（前端）；后端无新重型依赖。
- **数据**：原型 DB 每次 startup `drop_all`+`create_all`，无需迁移脚本。
- **安全**：评测调用同样走 api_key 加密秘钥库（内存解密、用毕即弃，不持久化明文）；画布 / 用例 / run 全部 per-project + RBAC 抗枚举；无 exec/shell。
```

## openspec/changes/workflow-orchestration/design.md

- Source: openspec/changes/workflow-orchestration/design.md
- Lines: 1-52
- SHA256: 5c81bb005cbdeb3394d05a56f987f6076ac2cc7e481fef4d1599dc4781a88463

```md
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
```

## openspec/changes/workflow-orchestration/tasks.md

- Source: openspec/changes/workflow-orchestration/tasks.md
- Lines: 1-39
- SHA256: 252ea23976375105820d0176b9eede2467c6800b68eb71cea0da47a9a610d004

```md
# Tasks

> 实现顺序按依赖：后端模型/基础设施 → 评测器与用例集 → 横评 run → 画布编排 → 前端 → 测试与门禁。
> 设计决策见 `design.md`（D1-D7）；规格见 `specs/test-evaluation` 与 `specs/pipeline-canvas`。
> 全部资源 per-project，复用 `require_project_member` RBAC + 抗枚举 403；api_key 复用加密秘钥库（内存解密、用毕即弃）。

## 1. 后端数据模型与基础设施

- [ ] 1.1 新增数据模型 TestCase / TestSuite / Pipeline / PipelineRun / RunResult（per-project FK + 级联；Pipeline 存画布图 JSON `{nodes,edges}` + 节点 config；RunResult 每格 status/output/expected/matcher/duration_ms/error）；复用 `enable_sqlite_fk`
- [ ] 1.2 provider 新增非流式完整输出口（`complete`/等价），复用 `_ensure` 的内存解密 + `try/finally del api_key`，不走 token 流（D5）

## 2. 评测器与用例集（test-evaluation）

- [ ] 2.1 matcher 评测器引擎：`exact`/`contains`/`regex`/`json_field`/`numeric_range`/`length` 六类判定；matcher_params 非法（如非法正则）→ 判定异常返回 error，不抛中断（D2）
- [ ] 2.2 TestSuite/TestCase repository + router：逐条 CRUD + 批量粘贴（JSON/CSV，格式非法整体拒绝）；per-project RBAC + 抗枚举；删除用例集级联删除用例

## 3. 横评 run 执行（test-evaluation）

- [ ] 3.1 run 执行器：异步矩阵扇出（用例集 × N 模型），v1 低并发/串行；逐格独立 try/except，provider 报错或判定异常 → 该格 error，run 不中断（D4）
- [ ] 3.2 PipelineRun/RunResult repository + router：触发 run / 状态轮询（pending/running/done）/ 结果矩阵 / 各模型通过率；受测模型引用项目内 ModelConfig；per-project RBAC + 抗枚举

## 4. 画布编排（pipeline-canvas）

- [ ] 4.1 Pipeline repository + router：画布图 CRUD / 列表 / 重打开还原；节点（dataset/model/rule/run）引用项目内 TestSuite/ModelConfig，跨项目引用被拒；per-project RBAC + 抗枚举
- [ ] 4.2 画布结构校验（dataset→model→run 连通 + 各 ≥1，断图/缺节点拒绝并提示）+ 从画布一键触发 run（解析节点 → 横评 run，rule 节点默认 matcher 回退，用例显式 matcher 优先）（D7）

## 5. 前端

- [ ] 5.1 引入 React Flow + 画布编辑器页：节点面板（dataset/model/rule/run）、连线、多 model 扇出、保存/重打开还原；不支持分支/循环/自定义节点
- [ ] 5.2 用例集管理页：用例逐条 CRUD + 批量粘贴（JSON/CSV）；接入项目上下文与鉴权
- [ ] 5.3 run 结果矩阵 + 通过率对比页：轮询 run 进度、逐格回填（pass/fail/error 区分）、各模型通过率汇总
- [ ] 5.4 全局接入：导航/路由、ProjectContext 一致性、EmptyProjectGuide 阻断空项目、与既有 Config/Chat 页协同

## 6. 测试与门禁

- [ ] 6.1 RBAC 与隔离测试：非成员/跨项目/不存在访问评测资源均 403 抗枚举不可区分；run 资源按项目隔离
- [ ] 6.2 matcher 单元测试：六类 matcher 的 pass/fail + 参数非法 → error
- [ ] 6.3 run 执行测试：多模型横评产出矩阵 + provider 报错逐格隔离（error 不影响其他格）+ 通过率汇总正确
- [ ] 6.4 组合门禁 `bash scripts/build.sh`（后端 pytest + 前端 npm build）全绿；确认无新增必需环境变量（复用 PROJECT_SECRET_KEY）
```

## openspec/changes/workflow-orchestration/specs/pipeline-canvas/spec.md

- Source: openspec/changes/workflow-orchestration/specs/pipeline-canvas/spec.md
- Lines: 1-65
- SHA256: 937c2f16daa18ece5d550f5504b16dacb33f455f8bc487f7c8e2f5dc48201637

```md
## ADDED Requirements

### Requirement: 画布节点与连线
系统 SHALL 提供可视化画布编辑器，节点类型 SHALL 限定为评测域四类：`dataset`（引用一个项目内 TestSuite）、`model`（引用一个项目内 ModelConfig）、`rule`（设默认 matcher）、`run`（触发执行并汇出结果）；节点间 SHALL 以有向连线表达数据流；同一画布 SHALL 允许放置多个 model 节点以表达横评扇出；系统 SHALL NOT 支持任意条件分支、循环或自定义代码节点。

#### Scenario: 组装评测流程
- **WHEN** 成员在画布上放置并连接 dataset、model、rule、run 节点
- **THEN** 系统记录节点与其有向连线，形成评测流程图

#### Scenario: 多模型扇出
- **WHEN** 成员在画布上放置多个 model 节点并连向 run
- **THEN** 触发 run 时系统对全部 model 节点执行横评（用例集 × 各模型）

#### Scenario: 节点引用项目资源
- **WHEN** 成员配置 dataset/model 节点
- **THEN** 节点引用该项目内的 TestSuite / ModelConfig；跨项目引用被拒

#### Scenario: 不支持的控制流被拒
- **WHEN** 成员试图配置条件分支/循环/自定义代码节点
- **THEN** 系统不提供此类节点类型（前端无该入口，后端拒绝此类图）

### Requirement: 画布持久化
系统 SHALL 将画布图（含节点、连线、各节点 config）持久化为 Pipeline，归属单一项目；系统 SHALL 支持画布的创建、读取、更新、删除与列表；重新打开画布 SHALL 还原完整图结构与节点配置。

#### Scenario: 保存画布
- **WHEN** 成员保存当前画布
- **THEN** 系统持久化其节点/连线/节点 config 为项目内 Pipeline

#### Scenario: 重新打开还原
- **WHEN** 成员重新打开已保存的 Pipeline
- **THEN** 画布还原全部节点、连线与节点配置

#### Scenario: 列出与删除画布
- **WHEN** 成员请求项目内 Pipeline 列表或删除某 Pipeline
- **THEN** 系统返回项目内 Pipeline 或删除之，均限定在该项目

### Requirement: 运行前结构校验
系统 SHALL 在从画布触发 run 前校验图结构：图中 SHALL 至少含 1 个 dataset、1 个 model、1 个 run 节点，且从 dataset 经 model 到 run 的数据流 SHALL 连通；校验不通过 SHALL 拒绝触发并返回可定位的友好错误，SHALL NOT 启动 run。

#### Scenario: 连通图通过校验
- **WHEN** 成员触发一个 dataset→model→run 连通且各 ≥1 的画布
- **THEN** 校验通过，run 启动

#### Scenario: 断图被拒
- **WHEN** 成员触发一个 model 节点未连到 run 的画布
- **THEN** 校验失败，系统拒绝触发并提示断开位置，不启动 run

#### Scenario: 缺节点被拒
- **WHEN** 成员触发一个缺少 dataset 节点的画布
- **THEN** 校验失败，系统拒绝触发并提示缺失节点类型

### Requirement: 从画布触发横评 run
系统 SHALL 允许成员从校验通过的画布一键触发 run；触发时系统 SHALL 解析 dataset 节点为受测用例集、各 model 节点为受测模型、rule 节点为默认 matcher（用例未显式指定时回退），随后执行横评 run（见 test-evaluation 能力）；触发的 run SHALL 关联到该 Pipeline，便于从画布查看其结果矩阵。

#### Scenario: 一键触发
- **WHEN** 成员在校验通过的画布点击运行
- **THEN** 系统解析节点并启动横评 run，返回 run 标识

#### Scenario: rule 节点设默认 matcher
- **WHEN** 画布含 rule 节点指定默认 matcher，而某用例未显式指定 matcher
- **THEN** 该用例回退使用 rule 节点的默认 matcher 判定；用例显式指定的优先

#### Scenario: 从画布查看 run 结果
- **WHEN** 成员在画布查看某次已触发 run 的结果
- **THEN** 系统返回该 run 的用例×模型结果矩阵与通过率
```

## openspec/changes/workflow-orchestration/specs/test-evaluation/spec.md

- Source: openspec/changes/workflow-orchestration/specs/test-evaluation/spec.md
- Lines: 1-100
- SHA256: 00be1819691985875d40efea95aed7dac76163f34d51ef4b61c23bbacfa6079e

[TRUNCATED]

```md
## ADDED Requirements

### Requirement: 测试用例与用例集管理
系统 SHALL 允许项目成员在项目内创建测试用例（TestCase），每条用例 SHALL 包含 `name`、`prompt`、`expected`（期望输出）、`matcher`（判定方式）、`matcher_params`（判定参数）；用例 SHALL 归组为用例集（TestSuite，一个项目内 1:N）；系统 SHALL 支持表单逐条新建与批量粘贴（JSON/CSV）两种录入方式；用例与用例集 SHALL 归属单一项目，删除用例集 SHALL 级联删除其用例。

#### Scenario: 逐条创建用例
- **WHEN** 项目成员在用例集内提交 name/prompt/expected/matcher 创建用例
- **THEN** 系统创建用例并归属该用例集与项目

#### Scenario: 批量粘贴导入
- **WHEN** 项目成员粘贴一段合法 JSON/CSV（含多条用例字段）导入用例集
- **THEN** 系统解析并批量创建对应用例；格式非法时整体拒绝并返回友好错误，不创建部分用例

#### Scenario: 列出与编辑用例
- **WHEN** 项目成员请求用例集的用例列表或修改某条用例
- **THEN** 系统返回或更新该用例集内用例，均限定在该项目内

#### Scenario: 删除用例集级联
- **WHEN** 项目成员删除一个用例集
- **THEN** 系统删除该用例集及其全部用例

### Requirement: 规则判定 matcher
系统 SHALL 提供确定性 matcher 对模型输出与期望进行判定，matcher 类型 SHALL 包含：`exact`（与期望完全相等）、`contains`（输出包含期望子串）、`regex`（输出匹配期望给出的正则）、`json_field`（输出为 JSON 且指定字段存在或等于期望值）、`numeric_range`（输出数值落在期望区间）、`length`（输出长度落在期望区间）；判定 SHALL 不依赖任何 LLM 主观打分；matcher 与 matcher_params 随用例存储。

#### Scenario: exact 精确匹配通过
- **WHEN** 用例 matcher 为 exact、期望为 "ok"，模型输出恰为 "ok"
- **THEN** 该格判定为 pass

#### Scenario: contains 包含判定
- **WHEN** 用例 matcher 为 contains、期望为 "退款"，模型输出包含 "退款"
- **THEN** 该格判定为 pass；输出不含该子串则 fail

#### Scenario: regex 正则判定
- **WHEN** 用例 matcher 为 regex、期望给出合法正则，模型输出匹配该正则
- **THEN** 该格判定为 pass；不匹配则 fail

#### Scenario: json_field 结构判定
- **WHEN** 用例 matcher 为 json_field、matcher_params 指定字段路径与期望值，模型输出为合法 JSON 且该字段满足期望
- **THEN** 该格判定为 pass；输出非合法 JSON 或字段不满足则 fail

#### Scenario: matcher 参数非法
- **WHEN** 用例 matcher 为 regex 但 expected 不是合法正则
- **THEN** 该格在判定时标记为 error（判定异常），不抛出中断 run

### Requirement: 横评 run 执行
系统 SHALL 支持横评 run：一次 run SHALL 对一个用例集与一组受测模型（≥1，引用项目内 ModelConfig）的笛卡尔积逐格执行——对每个 (用例, 模型) 单元格，系统 SHALL 以该用例 prompt 调用对应模型的 provider 取完整输出，再按该用例自带 matcher 判定；run SHALL 异步执行，前端 SHALL 能轮询其进度；任一单元格 provider 调用或判定异常 SHALL 仅把该格标记为 error，SHALL NOT 导致整个 run 失败或中断其他单元格。

#### Scenario: 横评多模型
- **WHEN** 成员对一个含 M 条用例的用例集、N 个模型触发 run
- **THEN** 系统执行 M×N 个单元格，每格独立调用并判定

#### Scenario: 异步执行与进度
- **WHEN** run 被触发
- **THEN** 系统立即返回 run 标识与 pending/running 状态，后台执行，前端可轮询直到完成

#### Scenario: provider 报错逐格隔离
- **WHEN** 某模型在若干单元格上 provider 报错（key 错、超时、模型名错等）
- **THEN** 这些格标记为 error 并记录错误信息，其他模型/单元格继续执行，run 正常完成

#### Scenario: 受测模型引用项目配置
- **WHEN** run 的某受测模型引用一个 ModelConfig
- **THEN** 系统用该 ModelConfig 的 provider/base_url/model 与其加密秘钥库 api_key（内存解密、用毕即弃）发起调用

#### Scenario: 评测为裸单轮调用
- **WHEN** 系统对某单元格发起受测调用
- **THEN** 调用为单轮（无对话 history）、不携带 tools/skills、不带 system prompt，prompt 即用例 prompt；取模型完整输出后按用例 matcher 判定

#### Scenario: 原型 run 不跨重启持久
- **WHEN** 服务在 run 执行期间或之后重启
- **THEN** 原型环境下 run 与结果不保证跨重启存活（DB 启动重建），不实现僵尸 run 恢复（已知原型约束）

### Requirement: 结果矩阵与通过率
系统 SHALL 为每个 run 持久化每格 RunResult，至少包含 `status`（pass|fail|error）、模型实际 `output`、用例 `expected`、`matcher`、`duration_ms`、错误信息（error 时）；系统 SHALL 按模型汇总通过率并支持按用例×模型查看矩阵；run 完成后系统 SHALL 能返回完整矩阵与各模型通过率。

#### Scenario: 查看结果矩阵
- **WHEN** run 完成后成员请求其结果
- **THEN** 系统返回用例×模型矩阵，每格含 status/output/expected/matcher/duration_ms

#### Scenario: 通过率汇总
- **WHEN** 成员请求 run 的通过率
```

Full source: openspec/changes/workflow-orchestration/specs/test-evaluation/spec.md

