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
