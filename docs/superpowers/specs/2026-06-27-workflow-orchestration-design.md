---
comet_change: workflow-orchestration
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-27-workflow-orchestration
status: final
---

# 技术设计 — workflow-orchestration（项目级 AI 测试评测流水线 + 可视化画布）

> OpenSpec 产物（proposal/design/tasks + delta spec `test-evaluation`/`pipeline-canvas`）是需求事实源。本文档解决 HOW：数据模型、子系统、执行模型、API、错误处理、测试策略。已确认决策见 `openspec/changes/workflow-orchestration/.comet/handoff/brainstorm-summary.md`。

## 1. 概述与上下文

在现有项目级平台（Project + Owner/Member RBAC + 加密秘钥库 + ModelConfig + Session 单轮 chat）之上，叠加**测试评测流水线**：用户在 React Flow 画布组装「用例集 → 受测模型 → 规则 → 运行」，一键产出 prompt×模型 通过/失败横评矩阵。

约束（沿用）：FastAPI + SQLAlchemy 2.0 async + aiosqlite；React + react-router-dom + Vite；api_key 永不落盘明文（Fernet 密文，调用时内存解密、用毕即弃）；无 exec/shell；原型 DB 每次 startup `drop_all`+`create_all`（无迁移）；路径穿越防御；RBAC 抗枚举（非成员/跨项目/不存在 → 同一 403）。

## 2. 架构

```
┌─ 前端（React + React Flow）───────────────────────────────┐
│  画布编辑器 │ 用例集管理 │ Run 结果矩阵+通过率 │ (接入 ProjectContext/鉴权) │
└───────────────────────┬──────────────────────────────────┘
                        │ REST (/api/projects/{pid}/...)
┌─ 后端（FastAPI）───────┴──────────────────────────────────┐
│  routers: suites │ pipelines │ runs   (全部 require_project_member) │
│    │                                                        │
│    ├─ services/evaluator.py   matcher.judge()  纯函数      │
│    ├─ services/run_executor.py 异步矩阵 Semaphore(4) + 隔离 │
│    ├─ services/provider.complete()  非流式完整输出          │
│    ├─ services/canvas.py      graph 解析 + 结构校验         │
│    └─ services/*_repository.py  TestSuite/Pipeline/Run CRUD │
│    │                                                        │
│    └─ db/models.py  TestCase/TestSuite/Pipeline/PipelineRun/RunResult │
└────────────────────────────────────────────────────────────┘
```

## 3. 数据模型（per-project）

全部表挂 `project_id`（FK→Project），复用 `enable_sqlite_fk`。级联：删 TestSuite→删其 TestCase；删 PipelineRun→删其 RunResult。删 Project 沿用现有级联（追加 suites/pipelines/runs）。

- **TestSuite**：`id, project_id FK, name, created_at`
- **TestCase**：`id, suite_id FK→TestSuite ON DELETE CASCADE, name, prompt(TEXT), expected(TEXT), matcher(ENUM: exact|contains|regex|json_field|numeric_range|length), matcher_params(JSON), position(INT)`。约束：matcher 必须在枚举内；matcher_params 形态随 matcher（见 §4）。
- **Pipeline**：`id, project_id FK, name, graph(JSON), updated_at`。`graph = {nodes:[{id, type, position, data}], edges:[{id, source, target}]}`，`node.type ∈ {dataset,model,rule,run}`，`node.data = {ref_id?(TestSuite/ModelConfig id), matcher?(rule 默认 matcher), label?}`。直接序列化 React Flow 状态，前后端零转换。
- **PipelineRun**：`id, project_id FK, pipeline_id FK NULL, status(ENUM: pending|running|done), suite_id FK, model_config_ids(JSON array), started_at, finished_at, summary(JSON)`。`summary = {per_model:{label:{pass,fail,error,total,pass_rate}}, totals:{...}}`，run 完成时计算写入。
- **RunResult**（每格自包含快照）：`id, run_id FK→PipelineRun ON DELETE CASCADE, case_name, prompt, expected, matcher, matcher_params, model_label, status(ENUM: pass|fail|error), output(TEXT), duration_ms(INT), error(TEXT NULL)`。**不以外键引用 TestCase/ModelConfig**——快照使报告抗删除、自洽。

> RunResult 自包含是有意取舍：避免 run 后删用例/配置导致报告残缺；代价是存储冗余（原型可接受）。

## 4. matcher 评测器（`services/evaluator.py`）

纯函数，无副作用、易单测：

```python
def judge(matcher: str, output: str, expected: str, params: dict) -> tuple[str, str]:
    """返回 (status, detail)。status ∈ {'pass','fail','error'}。
    error：matcher 未知 / params 非法（如非法正则）/ 输出不可解析（如 json_field 但输出非 JSON）。
    永不抛异常（异常转 error），保证不中断 run。"""
```

判定语义：
| matcher | 判定 | params |
|---|---|---|
| `exact` | output == expected | — |
| `contains` | expected ⊆ output | — |
| `regex` | re.search(expected, output) 命中（expected 即正则） | — |
| `json_field` | output 解析为 JSON 且 params.path 字段存在/等于 params.value | `{path, value?}` |
| `numeric_range` | float(output) ∈ [params.min, params.max] | `{min, max}` |
| `length` | len(output) ∈ [params.min, params.max] | `{min, max}` |

非法正则 / params 缺键 / 数值不可解析 → `error`（带 detail）。

## 5. 横评 run 执行器（`services/run_executor.py`）

- **触发**：router 收到 POST run → 在 DB 建 PipelineRun(status=pending, suite_id, model_config_ids) 并 commit → `asyncio.create_task(execute_run(run_id, ...))` → 立即返回 run_id + pending。
- **执行**（后台协程）：
  1. 置 status=running。
  2. 取 suite 的全部 TestCase 快照、解析 model_config_ids 为 ModelConfig 列表（校验 project_id 一致）。
  3. `sem = asyncio.Semaphore(4)`（全局并发上限）。
  4. 对每个 (case, model_config) 单元格建任务 `run_cell(sem, case, cfg)`，`asyncio.gather(*cells, return_exceptions=True)`。
  5. 每格 `run_cell`：`async with sem:` → 计时 → `provider.get_client(cfg).complete([{role:user,content:prompt}], max_tokens=1024)` → `evaluator.judge(...)` → 返回 RunResult。**整格 try/except**：provider 报错 / 判定 error / 任何意外 → 该格 status=error + 记录 error 文本，不影响其他格。
  6. 全部完成后写每格 RunResult，计算 summary（per_model 通过率 = pass/(pass+fail+error)，error 计入分母），置 status=done + finished_at，commit。
- **不跨重启持久**：原型 DB 启动 wipe，重启清空所有 run；不实现僵尸 run 恢复（YAGNI）。run 协程生命周期与进程绑定。
- **取消**：v1 不实现。

## 6. provider 非流式入口（`services/provider.py`）

给 `ModelClient` 加 `async def complete(self, messages, max_tokens=1024) -> str`：
- `_OpenAICompatClient.complete`：`await self._ensure()` → `client.chat.completions.create(model, messages, max_tokens, stream=False)` → 拼接 choices[0].message.content 返回。
- `_AnthropicClient.complete`：`await self._ensure()` → `client.messages.create(model, max_tokens, messages)` → 返回 content 文本。
- 共用 `_ensure`（含 secret_id 校验、`secret.project_id==cfg.project_id` 防跨项目、`decrypt_secret`、`try/finally del api_key`）。`complete` 与 `chat_stream` 仅"取完整 output"不同，密钥处理不分叉。复用 `ProviderError`；执行器捕获后转 error 格。

## 7. 画布编排（`services/canvas.py` + routers/pipelines.py）

- **graph 解析**：`parse_graph(graph) -> {dataset_ref, model_refs[], default_matcher?}`；校验所有 `node.data.ref_id` 引用的 TestSuite/ModelConfig 属于当前 project（跨项目引用→拒绝，不泄露存在性）。
- **结构校验** `validate_graph(graph) -> (ok, reasons[])`：
  - 至少 1 dataset、1 model、1 run 节点；
  - 建邻接表，存在从某 dataset 经至少 1 个 model 到达 run 的路径；
  - 不通过 → 返回可定位原因（"model 节点 X 未连接到 run" / "缺少 dataset 节点"），router 400 拒绝，不启动 run。
- **不支持的控制流**：节点类型固定四类，前端无分支/循环/自定义节点入口；后端解析到未知 type → 校验失败。
- **从画布触发 run**：POST /runs（body 含 pipeline_id）→ 加载 Pipeline.graph → parse_graph + validate_graph → 解析为 {suite_id, model_config_ids, default_matcher} → 走 §5 执行器；rule 节点 default_matcher 作为"用例未显式 matcher 时的回退"（用例 matcher 优先）。也可 POST /runs inline `{suite_id, model_config_ids}`（不经画布，便于测试与快捷调用）。

## 8. API（prefix `/api/projects/{pid}`，全部 `Depends(require_project_member())` + 抗枚举 403）

- **suites**：`GET /suites`｜`POST /suites`｜`POST /suites/{sid}/cases`（逐条 + 批量粘贴 JSON/CSV；格式非法整体拒绝）｜`GET /suites/{sid}/cases`｜`PATCH /cases/{cid}`｜`DELETE /cases/{cid}`｜`DELETE /suites/{sid}`
- **pipelines**：`GET /pipelines`｜`POST /pipelines`｜`GET /pipelines/{plid}`｜`PATCH /pipelines/{plid}`（保存画布）｜`DELETE /pipelines/{plid}`
- **runs**：`POST /runs`（pipeline_id 或 inline）→ {run_id, status}｜`GET /runs/{rid}`（status + 矩阵 + 通过率 summary）｜`GET /runs`（列表）

抗枚举：非成员/跨项目/不存在 project 的请求一律 403「禁止访问」，与 project-management 现有 deps 行为一致。

## 9. 端到端数据流（一次横评）

```
用户在画布组装(dataset→model×N→rule→run) → POST /pipelines 存图
  → POST /runs {pipeline_id}
  → router: require_project_member → load graph → parse_graph + validate_graph
  → 建 PipelineRun(pending) commit → asyncio.create_task(execute_run)
  → 返回 {run_id, status:pending}
前端 ~1.5s 轮询 GET /runs/{rid}
后台: status=running → Semaphore(4) 并发逐格 complete→judge→RunResult
     → 全部完成算 summary(pass/total, error 计分母) → status=done
前端: 矩阵逐格回填(pass/fail/error 色块) + 各模型通过率
```

## 10. 前端

- **依赖**：新增 `reactflow`（或 `@xyflow/react`，按当时稳定版）。画布路由**懒加载**（`React.lazy`）以控 bundle 体积。
- **画布编辑器页**：左侧节点面板（dataset/model/rule/run 拖入）+ 画布连线 + 右侧节点配置抽屉（dataset 选 TestSuite、model 选 ModelConfig、rule 选默认 matcher）。多 model 节点扇出。保存/打开还原 `{nodes,edges}`。
- **用例集管理页**：逐条表单 + 批量粘贴（JSON/CSV textarea，客户端预校验）。
- **Run 结果页**：轮询进度条 + prompt×模型 矩阵（色块 pass/fail/error，点击格看 output/expected/matcher/duration）+ 各模型通过率柱状。
- **接入**：复用 ProjectContext/RequireProject/EmptyProjectGuide/导航；评测页在 EmptyProjectGuide 下阻断空项目，与 Config/Chat 一致。

## 11. 错误处理与边界

- provider 报错（key 错/超时/模型名错）→ 该格 error，记录文本，run 继续。
- matcher 参数非法 / 输出不可解析 → 该格 error（不抛）。
- 画布断图/缺节点/未知节点 → 触发前 400 拒绝，不启动 run。
- 跨项目引用 TestSuite/ModelConfig → 拒绝，抗枚举。
- 大矩阵超时风险 → Semaphore(4) + 每格 duration_ms 可观测；单格无硬超时（v1；后续可加 per-call timeout）。
- 输出过大 → RunResult 存完整 output（TEXT）；矩阵格 UI 截断 + 抽屉全文。

## 12. 测试策略

- **evaluator 单测**（`tests/test_evaluator.py`）：六类 matcher × {pass, fail} + 参数非法/不可解析 → error。
- **run 执行器集成测**（`tests/test_run_executor.py`）：fake provider（monkeypatch `get_client`），多模型矩阵 → 每格 RunResult 正确；fake provider 对某模型抛错 → 该模型格 error、其他模型不受影响、run status=done；summary 通过率（error 计入分母）计算正确。
- **画布校验单测**（`tests/test_canvas.py`）：连通图通过；断图/缺节点/未知类型 → 拒绝并给原因。
- **RBAC + 隔离测**（`tests/test_eval_isolation.py`）：非成员/跨项目/不存在访问 suites/pipelines/runs → 403 抗枚举不可区分；run 资源按 project 隔离。
- **API 测**（`tests/test_suites_api.py` / `test_pipelines_api.py` / `test_runs_api.py`）：CRUD + 批量导入 + 触发 + 结果获取。
- **组合门禁**：`bash scripts/build.sh`（后端 pytest + 前端 npm build）全绿。

## 13. 未来（v1 非目标）

LLM-as-judge / rubric｜回归 baseline / 跨 run 趋势｜通用 DAG（分支/循环/自定义节点）｜多轮对话用例｜定时调度/CI｜run 取消与 per-call timeout｜并发池/重试可配｜eval system prompt 可配。
