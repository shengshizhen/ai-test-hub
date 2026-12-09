# Brainstorm Summary

- Change: workflow-orchestration
- Date: 2026-06-27

## 确认的技术方案

项目级 AI 测试评测流水线 + 可视化画布。后端 FastAPI/SQLAlchemy async，前端 React + React Flow。

**数据模型（per-project，RunResult 自包含快照）**：
- TestSuite(id, project_id FK, name) 1:N TestCase(id, suite_id CASCADE, name, prompt, expected, matcher, matcher_params JSON, position)
- Pipeline(id, project_id FK, name, graph JSON, updated_at)；graph = React Flow 原生 `{nodes:[{id,type(dataset|model|rule|run),position,data:{ref_id,matcher?,label?}}], edges:[{id,source,target}]}`
- PipelineRun(id, project_id FK, pipeline_id FK?, status: pending|running|done, suite_id FK, model_config_ids JSON, started_at, finished_at, summary JSON)
- RunResult(id, run_id CASCADE, case 快照{name,prompt,expected,matcher}, model_label, status: pass|fail|error, output TEXT, expected, matcher, duration_ms, error?)——每格自包含，报告不依赖原行存在

**横评 run 执行**：POST run → 建 PipelineRun(pending) + `asyncio.create_task` 后台执行 → 全局 `asyncio.Semaphore(4)` 限同时在飞调用；逐格 provider.complete → matcher.judge → 写 RunResult，每格独立 try/except（error 隔离）；status running→done；前端 ~1.5s 轮询。原型 DB 启动 wipe，重启全清，无僵尸 run。

**matcher 引擎**：纯函数 `judge(matcher, output, expected, params) -> (status, detail)`，status∈{pass,fail,error}；六类 exact/contains/regex/json_field/numeric_range/length；参数非法/输出不可解析→error。无 LLM-judge。

**provider 非流式**：ModelClient 加 `async complete(messages, max_tokens)->str`，两适配器共用 `_ensure`/内存解密/try-finally del api_key。

**eval 调用参数**：单轮、无 history、无 tools/skills、**无 system prompt**（裸 prompt→output）；max_tokens 固定上限 1024。

**画布**：React Flow，受约束四类节点；模型节点多选扇出；持久化 graph JSON；运行前结构校验（建邻接表查 dataset→model→run 连通 + 各≥1）；从画布触发 run（解析 dataset→suite、models→configs、rule→默认 matcher 回退）。

**通过率**：pass / (pass+fail+error)，error 计入分母。

**API**（prefix /api/projects/{pid}，全部 require_project_member + 抗枚举 403）：
- suites: GET/POST /suites; POST /suites/{sid}/cases（逐条+批量粘贴 JSON/CSV）; GET/PATCH/DELETE /cases/{cid}; DELETE /suites/{sid}
- pipelines: GET/POST /pipelines; GET/PATCH/DELETE /pipelines/{plid}
- runs: POST /runs（pipeline_id 或 inline {suite_id, model_config_ids}）; GET /runs/{rid}（status+矩阵+通过率）; GET /runs

## 关键取舍与风险

- [大矩阵耗时/限流] → Semaphore(4) 低并发；记录 duration_ms 便于诊断；后续可调+重试。
- [RunResult 自包含快照 vs 引用] → 选快照，报告抗删除、自洽；代价是冗余存储（原型可接受）。
- [原型 DB wipe] → 重启清空所有 run，无跨重启持久；不做僵尸 run 恢复（YAGNI）。
- [eval 无 system prompt] → 判定干净可比；牺牲"角色化"测试能力（v1 非目标）。
- [画布 JSON 被篡改] → 运行前结构校验 + 后端解析容错。
- [provider 流式/非流式分叉] → 共用 _ensure/密钥加载，仅取 output 方式不同。

## 测试策略

- matcher 单测：六类 × pass/fail + 参数非法→error
- run 执行器集成测：fake provider，多模型矩阵 + provider 报错逐格隔离 + 通过率（error 计入分母）正确
- RBAC 测：非成员/跨项目/不存在访问评测资源 → 403 抗枚举不可区分
- 画布校验单测：连通图通过、断图/缺节点拒绝
- 组合门禁 bash scripts/build.sh（后端 pytest + 前端 npm build）

## Spec Patch（将回写 delta spec）

回写 `specs/test-evaluation/spec.md`，在「横评 run 执行」requirement 下补 2 个边界 scenario：
1. eval 裸调用：受测调用为单轮、无 history、无 tools/skills、无 system prompt。
2. 原型不跨重启持久：run 不保证跨服务重启存活（原型约束）。
（其余需求 open 阶段 delta spec 已覆盖，无结构/范围改动。）
