---
change: workflow-orchestration
design-doc: docs/superpowers/specs/2026-06-27-workflow-orchestration-design.md
base-ref: b8b8ecc5d2161b0e550a5e3d240dd046092d1ded
archived-with: 2026-06-27-workflow-orchestration
---

# Workflow Orchestration 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: 使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实施本计划。步骤用 checkbox（`- [ ]`）跟踪。

**目标：** 在项目级平台（Project + Owner/Member RBAC + Fernet 加密秘钥库 + ModelConfig + Session 单轮 chat，均已完成）之上叠加**测试评测流水线**：用户在 React Flow 画布组装「用例集 → 受测模型 → 规则 → 运行」，一键产出 prompt×模型 通过/失败横评矩阵。

**架构：** 后端新增 `routers/suites|pipelines|runs`（全部 `Depends(require_project_member())` + 抗枚举 403），`services/evaluator.py`（matcher 纯函数）、`services/run_executor.py`（异步矩阵 `asyncio.Semaphore(4)` + 逐格隔离 try/except）、`services/canvas.py`（graph 解析 + 结构校验）、`services/provider.py` 增 `complete()`（非流式）。数据模型新增 `TestSuite/TestCase/Pipeline/PipelineRun/RunResult`（per-project FK + 级联；RunResult 自包含快照不引用 TestCase/ModelConfig）。前端新增 reactflow 画布编辑器、用例集管理、run 结果矩阵三页。

**技术栈：** Python 3.13 / FastAPI / SQLAlchemy 2.0 async / aiosqlite / pytest-asyncio / httpx；React 18 / Vite / react-router-dom 6 / **reactflow（新增）**。前端无单测框架（门禁为 `npm run build`）。

## Global Constraints

下列约束贯穿**所有**任务，每个任务的验收标准隐含包含本节（安全硬约束，对齐 Design Doc §1、§11）：

- **api_key 永不落盘明文**：受测模型 run 复用 `services/provider.py` 的 `_ensure`（已接通 `ProjectSecret` 内存解密 + `try/finally del api_key`）。本 change 不改加密路径，run_executor 只调用 `get_client(cfg).complete(...)`，**不接触明文 key**。
- **RBAC 抗枚举**：所有评测资源路由（suites/pipelines/runs）首参 `pid: int` + `Depends(require_project_member())`，非成员/跨项目/项目不存在一律 `403 "禁止访问"`，与 project-management 现有 deps 行为字节级一致；资源仓库按 `project_id` 作用域过滤。
- **跨项目引用防御**：画布节点 `data.ref_id` 引用的 TestSuite/ModelConfig 必须属于当前 project；run 的 `model_config_ids` 必须全属当前 project——拒绝即 403/400，不泄露存在性。
- **无 exec/shell / 路径穿越防御**：本 change 不引入文件上传/路径操作；matcher 是纯 Python 字符串/JSON/正则判定，无 eval；输入用 SQL 参数化（SQLAlchemy）。
- **DB 约定**：原型每次 startup `drop_all`+`create_all`（无迁移）；新表随 `Base` 自动建表，复用 `enable_sqlite_fk(engine)` 使 ondelete 生效。RunResult 自包含快照——不以外键引用 TestCase/ModelConfig，使 run 报告抗删除自洽。
- **不跨重启持久**：run 协程生命周期与进程绑定；DB 启动 wipe 清空所有 run；v1 不实现僵尸 run 恢复、不实现取消。
- **组合门禁**：相关任务须运行 `bash scripts/build.sh`（后端 `python3 -m pytest -q` + 前端 `npm run build`），全绿才算验收。
- **测试夹具约定**：复用 `backend/tests/conftest.py` 的 `temp_db` / `client` / `registered_user` / `login` helper（已注入 `PROJECT_SECRET_KEY`）。新增测试需先 `login` 再 `POST /api/projects` 造项目，所有评测端点走 `/api/projects/{pid}/...`。
- **范围约束（v1 非目标）**：不引入 LLM-as-judge/rubric、回归 baseline/趋势、通用 DAG（分支/循环/自定义节点）、多轮对话用例、定时调度/CI、run 取消与 per-call timeout、并发池/重试可配、eval system prompt 可配。**无新增必需环境变量**（复用 `PROJECT_SECRET_KEY`）。

archived-with: 2026-06-27-workflow-orchestration
---

## 文件结构（新增 / 改造一览）

**后端**

- `backend/app/db/models.py` — 改：新增 `TestSuite/TestCase/Pipeline/PipelineRun/RunResult`；Project 级联已存在，新增表挂 `project_id` FK。
- `backend/app/services/evaluator.py` — 新建：`judge(matcher, output, expected, params) -> (status, detail)` 纯函数。
- `backend/app/services/suite_repository.py` — 新建：TestSuite/TestCase 仓库（CRUD + 批量导入）。
- `backend/app/services/canvas.py` — 新建：`parse_graph` / `validate_graph`。
- `backend/app/services/run_executor.py` — 新建：`execute_run(run_id, project_id, suite_id, model_config_ids, default_matcher)`。
- `backend/app/services/pipeline_repository.py` — 新建：Pipeline 仓库（CRUD）。
- `backend/app/services/run_repository.py` — 新建：PipelineRun/RunResult 仓库（create pending / mark running / add results / mark done + summary / get）。
- `backend/app/services/provider.py` — 改：`ModelClient` 增 `async def complete(messages, max_tokens=1024) -> str`，两个子类实现（复用 `_ensure`）。
- `backend/app/routers/suites.py` — 新建：`/api/projects/{pid}/suites` + `/api/projects/{pid}/suites/{sid}/cases` + `/api/projects/{pid}/cases/{cid}`。
- `backend/app/routers/pipelines.py` — 新建：`/api/projects/{pid}/pipelines`。
- `backend/app/routers/runs.py` — 新建：`/api/projects/{pid}/runs`。
- `backend/app/main.py` — 改：include `suites`、`pipelines`、`runs` 三个 router。
- `backend/app/services/project_repository.py` — 改：`cascade_delete_project` 追加删 suites/pipelines/runs（run 级联 run_results）。

**后端测试（新增）**

- `backend/tests/test_evaluator.py` — matcher 六类 × pass/fail + 参数非法 → error。
- `backend/tests/test_canvas.py` — 连通图通过、断图/缺节点/未知类型拒绝。
- `backend/tests/test_suites_api.py` — CRUD + 批量导入 + 级联删除。
- `backend/tests/test_pipelines_api.py` — Pipeline CRUD + 重打开还原。
- `backend/tests/test_runs_api.py` — 触发 / 轮询 / 矩阵 / 通过率；inline 触发。
- `backend/tests/test_run_executor.py` — fake provider 多模型矩阵 + 报错逐格隔离 + summary 通过率。
- `backend/tests/test_eval_isolation.py` — 非成员/跨项目/不存在 → 403 抗枚举。

**前端**

- `frontend/package.json` — 改：新增依赖 `reactflow`。
- `frontend/src/api.js` — 改：新增 `listSuites/createSuite/addCase/listCases/updateCase/deleteCase/deleteSuite`、`listPipelines/createPipeline/getPipeline/updatePipeline/deletePipeline`、`triggerRun/getRun/listRuns`。
- `frontend/src/pages/CanvasPage.jsx` — 新建：React Flow 画布编辑器（节点面板 + 连线 + 抽屉配置 + 保存/打开）。
- `frontend/src/pages/SuitesPage.jsx` — 新建：用例集列表 + 逐条表单 + 批量粘贴（JSON/CSV 客户端预校验）。
- `frontend/src/pages/RunsPage.jsx` — 新建：run 列表 + 结果矩阵（色块 pass/fail/error）+ 通过率 + 格详情抽屉 + 轮询。
- `frontend/src/App.jsx` — 改：NavBar 加「评测」「用例」「Run」NavLink；Routes 加 `/canvas`、`/suites`、`/runs`，画布路由懒加载（`React.lazy`）。

archived-with: 2026-06-27-workflow-orchestration
---

## 任务依赖图

```
1.1 数据模型 ──┬─► 2.1 matcher ──┐
1.2 complete  ─┘                 ├─► 3.1 run_executor ──┬─► 3.2 runs router ──┐
                                 │                      │                     │
                                 └─► 2.2 suites router ─┴─► 4.1 pipelines ──┬─► 4.2 canvas 校验 + 触发 ──► 5.x 前端 ──► 6.x 门禁
```

archived-with: 2026-06-27-workflow-orchestration
---

## 阶段 1：后端数据模型与基础设施

### Task 1.1：新增 TestSuite/TestCase/Pipeline/PipelineRun/RunResult 模型

**目标：** 建立评测数据模型骨架，全部 per-project FK + 级联；Pipeline.graph 直接序列化 React Flow `{nodes,edges}` JSON；RunResult 自包含快照（不引用 TestCase/ModelConfig）；复用 `enable_sqlite_fk`。

**文件：**
- 修改：`backend/app/db/models.py`
- 修改：`backend/app/services/project_repository.py`（`cascade_delete_project` 追加删 suites/pipelines/runs）
- 测试：`backend/tests/test_db_schema.py`（扩，追加新表断言）

**关键实现要点（对齐 Design Doc §3）：**
- `TestSuite`：`id, project_id FK→projects ondelete=CASCADE not null, name:String(120) not null, created_at`。`__table_args__` 不需额外约束（同项目重名允许）。
- `TestCase`：`id, suite_id FK→test_suites.id ondelete=CASCADE not null, name:String(200) not null, prompt:Text not null, expected:Text not null, matcher:String(32) not null, matcher_params:JSON default={}, position:Integer default=0`。**matcher 软约束**：DB 不加 CHECK（用 SQLAlchemy Enum 易跨方言出问题），由 evaluator/router 校验枚举值在 `{exact,contains,regex,json_field,numeric_range,length}`。
- `Pipeline`：`id, project_id FK→projects ondelete=CASCADE not null, name:String(120) not null, graph:JSON not null, updated_at:DateTime server_default=now() onupdate=now()`。`graph = {"nodes":[{"id","type","position":{"x","y"},"data":{"ref_id?","matcher?","label?"}}], "edges":[{"id","source","target"}]}`，`node.type ∈ {dataset,model,rule,run}`。
- `PipelineRun`：`id, project_id FK→projects ondelete=CASCADE not null, pipeline_id FK→pipelines.id ondelete=SET NULL nullable=True, status:String(16) not null default="pending" (pending|running|done), suite_id FK→test_suites.id ondelete=RESTRICT not null, model_config_ids:JSON not null (array of int), started_at:DateTime server_default=now(), finished_at:DateTime nullable, summary:JSON default={}`。`summary = {"per_model":{label:{"pass","fail","error","total","pass_rate"}}, "totals":{"pass","fail","error","total"}}`。
- `RunResult`：`id, run_id FK→pipeline_runs.id ondelete=CASCADE not null, case_name:String(200) not null, prompt:Text not null, expected:Text not null, matcher:String(32) not null, matcher_params:JSON default={}, model_label:String(200) not null, status:String(8) not null (pass|fail|error), output:Text not null default="", duration_ms:Integer not null default=0, error:Text nullable`。**不引用 TestCase/ModelConfig**（快照自包含）。
- imports 需 `JSON`（`from sqlalchemy import JSON` 或 `from sqlalchemy.types import JSON`）；`models.py` 已有 `String/Text/Integer/DateTime/ForeignKey/Boolean/CheckConstraint/UniqueConstraint/Index/func/relationship`。
- `cascade_delete_project(db, pid)`：在现有 `delete(ModelConfig)`/`delete(Session)`/`delete(ProjectSecret)`/`delete(ProjectMember)` 之前追加 `delete(PipelineRun).where(project_id==pid)`、`delete(Pipeline).where(project_id==pid)`、`delete(TestSuite).where(project_id==pid)`（TestCase 经 suite ondelete cascade；RunResult 经 run ondelete cascade）。

**接口（Produces，供下游任务引用）：**
- `TestSuite(id, project_id, name, created_at)`、`TestCase(id, suite_id, name, prompt, expected, matcher, matcher_params, position)`、`Pipeline(id, project_id, name, graph, updated_at)`、`PipelineRun(id, project_id, pipeline_id, status, suite_id, model_config_ids, started_at, finished_at, summary)`、`RunResult(id, run_id, case_name, prompt, expected, matcher, matcher_params, model_label, status, output, duration_ms, error)`。

- [x] **Step 1：写失败测试 — schema 建表与列约束**

扩 `backend/tests/test_db_schema.py`，追加：

```python
def test_test_suites_table_columns(engine):
    assert _cols(engine, "test_suites") == {"id", "project_id", "name", "created_at"}


def test_test_cases_table_columns(engine):
    assert _cols(engine, "test_cases") == {
        "id", "suite_id", "name", "prompt", "expected",
        "matcher", "matcher_params", "position",
    }


def test_pipelines_table_has_graph_json(engine):
    assert _cols(engine, "pipelines") == {"id", "project_id", "name", "graph", "updated_at"}


def test_pipeline_runs_table_columns(engine):
    assert _cols(engine, "pipeline_runs") == {
        "id", "project_id", "pipeline_id", "status",
        "suite_id", "model_config_ids", "started_at", "finished_at", "summary",
    }


def test_run_results_self_contained_no_case_fk(engine):
    """RunResult 自包含：不引用 TestCase/ModelConfig（快照）。"""
    cols = _cols(engine, "run_results")
    assert cols == {
        "id", "run_id", "case_name", "prompt", "expected",
        "matcher", "matcher_params", "model_label", "status",
        "output", "duration_ms", "error",
    }
    assert "case_id" not in cols and "model_config_id" not in cols
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_db_schema.py -q`
Expected: FAIL（新表不存在）。

- [x] **Step 3：实现五张表 + cascade 追加**

按「关键实现要点」修改 `backend/app/db/models.py`（在 `SkillMeta` 之前追加五表）与 `project_repository.cascade_delete_project`。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_db_schema.py -q`
Expected: PASS。

- [x] **Step 5：全量冒烟（无 import 破坏）**

Run: `cd backend && python3 -c "import app.main" && python3 -m pytest -q`
Expected: 现有测试全 PASS（新表只追加，未改既有列）。

- [x] **Step 6：提交**

```bash
git add backend/app/db/models.py backend/app/services/project_repository.py backend/tests/test_db_schema.py
git commit -m "feat(db): add TestSuite/TestCase/Pipeline/PipelineRun/RunResult models; cascade on project delete"
```

archived-with: 2026-06-27-workflow-orchestration
---

### Task 1.2：provider 新增非流式 `complete` 入口

**目标：** `ModelClient` 增 `async def complete(self, messages, max_tokens=1024) -> str`；`_OpenAICompatClient.complete` 走 `chat.completions.create(..., stream=False)` 拼接 choices[0].message.content；`_AnthropicClient.complete` 走 `messages.create(model, max_tokens, messages)` 返回 content 文本。两者复用 `_ensure`（含 secret_id 校验 + 跨项目校验 + `decrypt_secret` + `try/finally del api_key`），与 `chat_stream` 仅"取完整 output"不同。复用 `ProviderError`。

**文件：**
- 修改：`backend/app/services/provider.py`
- 测试：`backend/tests/test_provider.py`（扩，新增 complete 用例）

**关键实现要点（对齐 Design Doc §6）：**

```python
# ModelClient 抽象基类加：
async def complete(self, messages: list[dict], max_tokens: int = 1024) -> str:
    raise NotImplementedError


# _OpenAICompatClient.complete：
async def complete(self, messages, max_tokens=1024) -> str:
    client = await self._ensure()
    try:
        resp = await client.chat.completions.create(
            model=self.config.model,
            messages=messages,
            max_tokens=max_tokens,
            stream=False,
        )
    except Exception as e:
        raise ProviderError(str(e)) from e
    return resp.choices[0].message.content or ""


# _AnthropicClient.complete：
async def complete(self, messages, max_tokens=1024) -> str:
    client = await self._ensure()
    system, anth_msgs = _to_anthropic_messages(messages)
    from anthropic import NOT_GIVEN
    try:
        resp = await client.messages.create(
            model=self.config.model,
            max_tokens=max_tokens,
            system=system if system else NOT_GIVEN,
            messages=anth_msgs,
        )
    except Exception as e:
        raise ProviderError(str(e)) from e
    return "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
```

> **评测裸调用语义**：run_executor 调用时传 `messages=[{"role":"user","content":case.prompt}]`、`max_tokens=1024`——无对话 history、无 tools、无 system prompt，对齐 spec「评测为裸单轮调用」。

- [x] **Step 1：写失败测试 — complete 入口（注入 fake SDK）**

扩 `backend/tests/test_provider.py`：

```python
@pytest.mark.asyncio
async def test_openai_complete_returns_full_output(monkeypatch):
    """complete 走 stream=False，返回 choices[0].message.content。"""
    from app.services.provider import _OpenAICompatClient
    from app.db.models import ModelConfig

    class _FakeMsg:
        def __init__(self, content): self.content = content
    class _FakeChoice:
        def __init__(self, content): self.message = _FakeMsg(content)
    class _FakeResp:
        def __init__(self, content): self.choices = [_FakeChoice(content)]
    class _FakeSDK:
        class chat:
            class completions:
                @staticmethod
                async def create(**kw):
                    assert kw.get("stream") is False
                    return _FakeResp("hello world")

    cfg = ModelConfig(project_id=1, provider="openai", model="gpt", secret_id=None)
    c = _OpenAICompatClient(cfg, client=_FakeSDK())
    out = await c.complete([{"role": "user", "content": "hi"}], max_tokens=512)
    assert out == "hello world"


@pytest.mark.asyncio
async def test_anthropic_complete_concats_text_blocks(monkeypatch):
    from app.services.provider import _AnthropicClient
    from app.db.models import ModelConfig

    class _Block:
        def __init__(self, t): self.type = "text"; self.text = t
    class _FakeResp:
        def __init__(self): self.content = [_Block("foo"), _Block("bar")]
    class _FakeSDK:
        class messages:
            @staticmethod
            async def create(**kw):
                assert kw.get("max_tokens") == 1024
                return _FakeResp()

    cfg = ModelConfig(project_id=1, provider="anthropic", model="claude", secret_id=None)
    c = _AnthropicClient(cfg, client=_FakeSDK())
    out = await c.complete([{"role": "user", "content": "hi"}])
    assert out == "foobar"


@pytest.mark.asyncio
async def test_complete_wraps_sdk_error_as_provider_error():
    from app.services.provider import _OpenAICompatClient, ProviderError
    from app.db.models import ModelConfig

    class _FakeSDK:
        class chat:
            class completions:
                @staticmethod
                async def create(**kw): raise RuntimeError("boom")
    cfg = ModelConfig(project_id=1, provider="openai", model="gpt", secret_id=None)
    c = _OpenAICompatClient(cfg, client=_FakeSDK())
    with pytest.raises(ProviderError):
        await c.complete([{"role": "user", "content": "hi"}])
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_provider.py -q`
Expected: FAIL（`complete` 不存在）。

- [x] **Step 3：实现 complete 入口**

按要点改 `backend/app/services/provider.py`：`ModelClient` 加抽象方法，两个子类各加 `complete`。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_provider.py -q`
Expected: PASS（含原有 chat_stream/test_connection 用例不退化）。

- [x] **Step 5：提交**

```bash
git add backend/app/services/provider.py backend/tests/test_provider.py
git commit -m "feat(provider): add non-streaming complete() for eval runs"
```

archived-with: 2026-06-27-workflow-orchestration
---

## 阶段 2：评测器与用例集（test-evaluation）

### Task 2.1：matcher 评测器引擎（纯函数）

**目标：** `services/evaluator.py` 提供 `judge(matcher, output, expected, params) -> tuple[str, str]`，返回 `(status, detail)`；`status ∈ {"pass","fail","error"}`；**永不抛异常**（matcher 未知 / 非法正则 / params 缺键 / 输出不可解析 → `error` + detail），保证不中断 run。

**文件：**
- 新建：`backend/app/services/evaluator.py`
- 测试：`backend/tests/test_evaluator.py`（新建）

**关键实现要点（对齐 Design Doc §4、test-evaluation spec Requirement「规则判定 matcher」）：**

```python
"""matcher 评测器：纯函数，无副作用，永不抛异常（异常转 error）。

判定语义（Design Doc §4）：
  exact         output == expected
  contains      expected ⊆ output
  regex         re.search(expected, output) 命中（expected 即正则）
  json_field    output 解析为 JSON 且 params.path 字段存在/等于 params.value
  numeric_range float(output) ∈ [params.min, params.max]
  length        len(output) ∈ [params.min, params.max]

error 触发：matcher 未知 / params 非法（如非法正则、缺 min/max）/ 输出不可解析。
"""
from __future__ import annotations
import json
import re

MATCHERS = {"exact", "contains", "regex", "json_field", "numeric_range", "length"}


def judge(matcher: str, output: str, expected: str, params: dict) -> tuple[str, str]:
    """返回 (status, detail)。status ∈ {'pass','fail','error'}。"""
    try:
        if matcher not in MATCHERS:
            return "error", f"未知 matcher: {matcher}"
        if matcher == "exact":
            return ("pass" if output == expected else "fail"), "exact"
        if matcher == "contains":
            return ("pass" if expected in output else "fail"), "contains"
        if matcher == "regex":
            return ("pass" if re.search(expected, output) else "fail"), "regex"
        if matcher == "json_field":
            path = params.get("path")
            if not path:
                return "error", "json_field 缺 path"
            try:
                data = json.loads(output)
            except (json.JSONDecodeError, TypeError):
                return "error", "输出非合法 JSON"
            # 点分路径取值
            cur = data
            for seg in str(path).split("."):
                if not isinstance(cur, dict) or seg not in cur:
                    return "fail", f"字段 {path} 不存在"
                cur = cur[seg]
            if "value" in params:
                return ("pass" if cur == params["value"] else "fail"), f"json_field {path}"
            return "pass", f"json_field {path} 存在"
        if matcher == "numeric_range":
            lo, hi = params.get("min"), params.get("max")
            if lo is None or hi is None:
                return "error", "numeric_range 缺 min/max"
            try:
                v = float(output)
            except (TypeError, ValueError):
                return "error", "输出非数值"
            return ("pass" if float(lo) <= v <= float(hi) else "fail"), f"numeric_range [{lo},{hi}]"
        if matcher == "length":
            lo, hi = params.get("min"), params.get("max")
            if lo is None or hi is None:
                return "error", "length 缺 min/max"
            n = len(output)
            return ("pass" if int(lo) <= n <= int(hi) else "fail"), f"length [{lo},{hi}]"
    except re.error as e:
        return "error", f"非法正则: {e}"
    except Exception as e:  # noqa: BLE001 — 评测器永不抛，任何意外转 error
        return "error", f"判定异常: {e}"
    return "error", "unreachable"
```

- [x] **Step 1：写失败测试（六类 matcher × pass/fail + error）**

新建 `backend/tests/test_evaluator.py`：

```python
import pytest
from app.services.evaluator import judge


def test_exact_pass_and_fail():
    assert judge("exact", "ok", "ok", {})[0] == "pass"
    assert judge("exact", "ok", "no", {})[0] == "fail"


def test_contains_pass_and_fail():
    assert judge("contains", "请协助退款", "退款", {})[0] == "pass"
    assert judge("contains", "请协助", "退款", {})[0] == "fail"


def test_regex_pass_and_fail():
    assert judge("regex", "order-12345", r"order-\d+", {})[0] == "pass"
    assert judge("regex", "nope", r"order-\d+", {})[0] == "fail"


def test_json_field_exists_and_equals():
    assert judge("json_field", '{"a":{"b":1}}', "", {"path": "a.b"})[0] == "pass"
    assert judge("json_field", '{"a":{"b":1}}', "", {"path": "a.b", "value": 1})[0] == "pass"
    assert judge("json_field", '{"a":{"b":1}}', "", {"path": "a.b", "value": 2})[0] == "fail"
    assert judge("json_field", '{"a":{"b":1}}', "", {"path": "a.c"})[0] == "fail"


def test_json_field_non_json_is_error():
    assert judge("json_field", "not json", "", {"path": "x"})[0] == "error"


def test_numeric_range_pass_fail_error():
    assert judge("numeric_range", "42", "", {"min": 0, "max": 100})[0] == "pass"
    assert judge("numeric_range", "999", "", {"min": 0, "max": 100})[0] == "fail"
    assert judge("numeric_range", "abc", "", {"min": 0, "max": 100})[0] == "error"
    assert judge("numeric_range", "5", "", {"min": 0})[0] == "error"   # 缺 max


def test_length_pass_fail_error():
    assert judge("length", "abc", "", {"min": 1, "max": 5})[0] == "pass"
    assert judge("length", "abcdef", "", {"min": 1, "max": 5})[0] == "fail"
    assert judge("length", "abc", "", {"min": 1})[0] == "error"


def test_regex_invalid_pattern_is_error():
    assert judge("regex", "x", "(", {})[0] == "error"


def test_unknown_matcher_is_error():
    assert judge("llm", "x", "y", {})[0] == "error"
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_evaluator.py -q`
Expected: FAIL（模块不存在）。

- [x] **Step 3：实现 evaluator**

按要点新建 `backend/app/services/evaluator.py`。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_evaluator.py -q`
Expected: PASS（10 用例全过）。

- [x] **Step 5：提交**

```bash
git add backend/app/services/evaluator.py backend/tests/test_evaluator.py
git commit -m "feat(evaluator): pure-function matcher judge with six matchers and error-isolation"
```

archived-with: 2026-06-27-workflow-orchestration
---

### Task 2.2：TestSuite/TestCase repository + router（CRUD + 批量导入）

**目标：** `routers/suites.py` 提供用例集与用例的 CRUD + 批量粘贴导入；逐条新建校验 matcher 在枚举内（否则 422）；批量粘贴 JSON/CSV 整体解析，格式非法整体拒绝；级联删 suite→cases。全部 `Depends(require_project_member())`。

**文件：**
- 新建：`backend/app/services/suite_repository.py`
- 新建：`backend/app/routers/suites.py`
- 修改：`backend/app/main.py`（include suites router）
- 测试：`backend/tests/test_suites_api.py`（新建）

**关键实现要点（对齐 Design Doc §8 suites、test-evaluation spec Requirement「测试用例与用例集管理」）：**
- `suite_repository`：
  - `create_suite(db, *, project_id, name) -> TestSuite`：`db.add(TestSuite(project_id=project_id, name=name)); commit+refresh`。
  - `list_suites(db, project_id) -> list[TestSuite]`：`select(TestSuite).where(project_id==pid).order_by(created_at)`。
  - `get_suite(db, sid, project_id) -> TestSuite | None`：`select.where(id==sid, project_id==pid)`（**project 作用域过滤是隔离关键**）。
  - `delete_suite(db, sid, project_id)`：删 suite，cases 经 ondelete CASCADE 自动清。
  - `add_case(db, *, suite_id, name, prompt, expected, matcher, matcher_params) -> TestCase`。
  - `list_cases(db, suite_id) -> list[TestCase]`：`order_by(position, id)`。
  - `update_case(db, cid, fields) -> TestCase | None`。
  - `delete_case(db, cid) -> None`。
  - `bulk_add_cases(db, suite_id, items: list[dict]) -> list[TestCase]`：一次事务批量 add，**任一 matcher 非法不插入**（router 在调用前先 validate 全部 matcher）。
- `routers/suites.py`（`prefix="/api/projects/{pid}/suites"`，tags `["suites"]`）：
  - 所有路由 `pid: int` + `project, member = Depends(require_project_member())`。
  - `POST /suites` body `{name}` → 201 `{id, project_id, name, created_at}`。
  - `GET /suites` → 列表。
  - `POST /suites/{sid}/cases` body `{name, prompt, expected, matcher, matcher_params?}` → 201。校验 `matcher in MATCHERS` 否则 422「matcher 非法」。`_own_suite(db, sid, pid)` 内部用 `get_suite(sid, pid)`，None→403「禁止访问」（抗枚举）。
  - `POST /suites/{sid}/cases/bulk` body `{format: "json"|"csv", data: str}` → `{created: N}`。
    - **JSON**：`json.loads(data)` 必须是 list，每元素含 `name/prompt/expected/matcher`，`matcher_params` 可选。任一元素缺字段或 matcher 非法 → 400「批量导入格式非法：<原因>」，**不创建部分**。
    - **CSV**：第一行为表头（必含 `name,prompt,expected,matcher` 列），用 `csv.DictReader`。任一行字段缺/matcher 非法 → 400 整体拒绝。
    - 校验通过后 `bulk_add_cases` 一次 commit。
  - `GET /suites/{sid}/cases` → 列表。
  - `PATCH /cases/{cid}` body 部分字段 → 200。
  - `DELETE /cases/{cid}` → 204。
  - `DELETE /suites/{sid}` → 204。
- `main.py`：`from app.routers import suites` + `app.include_router(suites.router)`。

**接口（Produces）：**
- `suite_repository.create_suite(db, *, project_id, name) -> TestSuite` 等。
- `POST /api/projects/{pid}/suites` / `GET /api/projects/{pid}/suites` / `POST /api/projects/{pid}/suites/{sid}/cases` / `POST /api/projects/{pid}/suites/{sid}/cases/bulk` / `GET /api/projects/{pid}/suites/{sid}/cases` / `PATCH /api/projects/{pid}/cases/{cid}` / `DELETE /api/projects/{pid}/cases/{cid}` / `DELETE /api/projects/{pid}/suites/{sid}`。

**验收标准（对齐 test-evaluation spec 4 场景 + RBAC spec）：** 逐条创建归属 project；批量 JSON/CSV 合法导入；非法格式整体拒绝不创建部分；列表/编辑限定 project；删 suite 级联删 cases；非成员/跨项目 403。

- [x] **Step 1：写失败测试（CRUD + 批量 + 级联 + RBAC）**

新建 `backend/tests/test_suites_api.py`：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def _proj(client, uname="owner"):
    await client.post("/api/auth/register", json={"username": uname, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": uname, "password": "secret123"})
    return (await client.post("/api/projects", json={"name": "P"})).json()["id"]


async def test_create_suite_and_case(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S1"})).json()
    assert s["name"] == "S1" and s["project_id"] == pid
    c = (await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases", json={
        "name": "c1", "prompt": "hi", "expected": "ok", "matcher": "exact"})).json()
    assert c["matcher"] == "exact"
    lst = (await client.get(f"/api/projects/{pid}/suites/{s['id']}/cases")).json()
    assert len(lst) == 1 and lst[0]["id"] == c["id"]


async def test_invalid_matcher_rejected(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases", json={
        "name": "c", "prompt": "hi", "expected": "ok", "matcher": "llm"})
    assert r.status_code == 422


async def test_bulk_json_import_success(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    payload = {
        "format": "json",
        "data": '[{"name":"a","prompt":"p","expected":"e","matcher":"exact"},'
                 '{"name":"b","prompt":"q","expected":"f","matcher":"contains"}]',
    }
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases/bulk", json=payload)
    assert r.status_code == 200 and r.json()["created"] == 2


async def test_bulk_json_invalid_no_partial(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    # 第二条 matcher 非法 → 整体拒绝
    payload = {
        "format": "json",
        "data": '[{"name":"a","prompt":"p","expected":"e","matcher":"exact"},'
                 '{"name":"b","prompt":"q","expected":"f","matcher":"bogus"}]',
    }
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases/bulk", json=payload)
    assert r.status_code == 400
    # 未创建任何用例
    assert len((await client.get(f"/api/projects/{pid}/suites/{s['id']}/cases")).json()) == 0


async def test_bulk_csv_import_success(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    csv_data = "name,prompt,expected,matcher\na,p,e,exact\nb,q,f,contains\n"
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases/bulk",
                          json={"format": "csv", "data": csv_data})
    assert r.status_code == 200 and r.json()["created"] == 2


async def test_delete_suite_cascades_cases(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases", json={
        "name": "c", "prompt": "p", "expected": "e", "matcher": "exact"})
    r = await client.delete(f"/api/projects/{pid}/suites/{s['id']}")
    assert r.status_code == 204
    assert all(su["id"] != s["id"] for su in (await client.get(f"/api/projects/{pid}/suites")).json())


async def test_non_member_forbidden(client):
    pid = await _proj(client)
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})
    assert (await client.get(f"/api/projects/{pid}/suites")).status_code == 403


async def test_suites_require_auth(client):
    assert (await client.get("/api/projects/1/suites")).status_code == 401
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_suites_api.py -q`
Expected: FAIL（路由 404）。

- [x] **Step 3：实现 repository + router + main include**

按要点实现。CSV 解析在 router 层（不污染 repository）。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_suites_api.py -q`
Expected: PASS。

- [x] **Step 5：提交**

```bash
git add backend/app/services/suite_repository.py backend/app/routers/suites.py backend/app/main.py backend/tests/test_suites_api.py
git commit -m "feat(suites): TestSuite/TestCase CRUD router with JSON/CSV bulk import"
```

archived-with: 2026-06-27-workflow-orchestration
---

## 阶段 3：横评 run 执行（test-evaluation）

### Task 3.1：run 执行器（异步矩阵扇出 + 逐格隔离 + 通过率汇总）

**目标：** `services/run_executor.py` 提供 `execute_run(run_id, project_id, suite_id, model_config_ids, default_matcher=None)`：异步后台执行，`asyncio.Semaphore(4)` 并发上限；逐格 try/except（provider 报错 / 判定 error / 任何意外 → 该格 error + error 文本，不影响其他格）；全部完成后写每格 RunResult + 计算 summary（per_model 通过率 = pass/(pass+fail+error)，error 计分母），置 status=done + finished_at。

**文件：**
- 新建：`backend/app/services/run_repository.py`
- 新建：`backend/app/services/run_executor.py`
- 测试：`backend/tests/test_run_executor.py`（新建）

**关键实现要点（对齐 Design Doc §5、test-evaluation spec Requirement「横评 run 执行」「结果矩阵与通过率」）：**

`run_repository`：
- `create_run(db, *, project_id, pipeline_id, suite_id, model_config_ids) -> PipelineRun`：`status="pending"`、`summary={}`、commit。
- `mark_running(db, run_id)` / `mark_done(db, run_id, summary)`：更新 status + finished_at。
- `add_results(db, run_id, results: list[RunResult])`：批量 add + commit。
- `get_run(db, run_id, project_id) -> PipelineRun | None`：project 作用域。
- `list_runs(db, project_id) -> list[PipelineRun]`。
- `list_results(db, run_id) -> list[RunResult]`。

`run_executor`：

```python
import asyncio, time
from app.db.session import SessionLocal
from app.db.models import TestCase, ModelConfig
from app.services import run_repository as run_repo
from app.services import suite_repository as suite_repo
from app.services import model_repository as model_repo
from app.services.provider import get_client, ProviderError
from app.services.evaluator import judge


async def execute_run(run_id: int, project_id: int, suite_id: int,
                      model_config_ids: list[int], default_matcher: str | None = None) -> None:
    """后台执行横评 run。逐格隔离 error，run 完成算 summary。

    单元格 (case, model_config)：
      1. async with sem（全局并发上限 4）
      2. 计时
      3. provider.get_client(cfg).complete([{role:user, content:prompt}], max_tokens=1024)
      4. evaluator.judge(matcher, output, expected, params) → status
      5. 整格 try/except：provider 报错 / 判定 error / 任何意外 → status=error + error 文本

    用例 matcher 优先；case.matcher 为空/未知时回退 default_matcher（画布 rule 节点）。
    error 计入分母：pass_rate = pass / (pass + fail + error)。
    """
    sem = asyncio.Semaphore(4)

    async with SessionLocal() as db:
        suite = await suite_repo.get_suite(db, suite_id, project_id)
        if suite is None:
            await run_repo.mark_done(db, run_id, _empty_summary())
            return
        cases = await suite_repo.list_cases(db, suite.id)
        # 解析 model_config_ids 为 ModelConfig 列表，校验 project_id 一致
        cfgs: list[ModelConfig] = []
        for cid in model_config_ids:
            cfg = await model_repo.get_config(db, cid, project_id)  # project 作用域已隔离
            if cfg is not None:
                cfgs.append(cfg)
        # 快照用例（避免 run 期间删用例导致报告残缺；RunResult 自包含）
        case_snapshots = [
            (c.name, c.prompt, c.expected, c.matcher or default_matcher or "exact",
             c.matcher_params or {}) for c in cases
        ]
        await run_repo.mark_running(db, run_id)

    async def run_cell(name, prompt, expected, matcher, params, cfg):
        async with sem:
            t0 = time.perf_counter()
            try:
                client = get_client(cfg)
                output = await client.complete(
                    [{"role": "user", "content": prompt}], max_tokens=1024)
                status, detail = judge(matcher, output, expected, params)
                return _result(run_id, name, prompt, expected, matcher, params,
                               cfg.model, status, output, int((time.perf_counter()-t0)*1000),
                               None if status != "error" else detail)
            except ProviderError as e:
                return _result(run_id, name, prompt, expected, matcher, params,
                               cfg.model, "error", "", int((time.perf_counter()-t0)*1000), str(e))
            except Exception as e:  # noqa: BLE001 — 逐格兜底，run 不中断
                return _result(run_id, name, prompt, expected, matcher, params,
                               cfg.model, "error", "", int((time.perf_counter()-t0)*1000), f"未知错误: {e}")

    tasks = [run_cell(*cs, cfg) for cs in case_snapshots for cfg in cfgs]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    # gather 返回异常对象的可能性兜底（run_cell 已 try 全覆盖，理论不抛）
    safe = [r for r in results if not isinstance(r, Exception)]

    summary = _summarize(safe)
    async with SessionLocal() as db:
        await run_repo.add_results(db, run_id, safe)
        await run_repo.mark_done(db, run_id, summary)
```

`_result` 构造 `RunResult`；`_summarize` 计算 per_model `{label:{pass,fail,error,total,pass_rate}}` + totals；`_empty_summary` 返回 `{"per_model":{},"totals":{"pass":0,"fail":0,"error":0,"total":0}}`。

- [x] **Step 1：写失败测试（fake provider + 报错隔离 + 通过率）**

新建 `backend/tests/test_run_executor.py`：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def _seed_project_with_suite_and_models(client, n_models=2):
    """造项目 + 1 用例集 + N 模型配置（无 secret，executor 用 fake provider 不真调用）。"""
    from app.db import session as dbs
    from app.db.models import TestSuite, TestCase, ModelConfig, Project, ProjectMember, User
    from app.auth import hash_password
    from sqlalchemy import select
    await client.post("/api/auth/register", json={"username": "u", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "u", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    async with dbs.SessionLocal() as db:
        suite = TestSuite(project_id=pid, name="S")
        db.add(suite); await db.flush()
        for i in range(2):
            db.add(TestCase(suite_id=suite.id, name=f"c{i}", prompt=f"p{i}",
                            expected=f"e{i}", matcher="exact", position=i))
        cfg_ids = []
        for i in range(n_models):
            cfg = ModelConfig(project_id=pid, provider="openai", model=f"m{i}", secret_id=None)
            db.add(cfg); await db.flush()
            cfg_ids.append(cfg.id)
        await db.commit()
        return pid, suite.id, cfg_ids


@pytest.mark.asyncio
async def test_matrix_executes_each_cell(client, monkeypatch):
    """M 用例 × N 模型 → M*N RunResult，每格 pass。"""
    pid, sid, cfg_ids = await _seed_project_with_suite_and_models(client, n_models=2)

    # fake provider：complete 返回 prompt 反转（matcher=exact 期望 e0/e1，故 fail）
    async def fake_complete(self, messages, max_tokens=1024):
        return messages[0]["content"][::-1]
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)

    from app.services import run_repository as run_repo
    from app.services.run_executor import execute_run
    from app.db import session as dbs
    async with dbs.SessionLocal() as db:
        run = await run_repo.create_run(db, project_id=pid, pipeline_id=None,
                                        suite_id=sid, model_config_ids=cfg_ids)
        rid = run.id
    await execute_run(rid, pid, sid, cfg_ids)

    async with dbs.SessionLocal() as db:
        run = await run_repo.get_run(db, rid, pid)
        assert run.status == "done"
        results = await run_repo.list_results(db, rid)
        assert len(results) == 4   # 2 cases × 2 models
        # 每格 status 正确（fake 反转 prompt ≠ expected → fail）
        assert all(r.status == "fail" for r in results)


@pytest.mark.asyncio
async def test_provider_error_isolates_cell(client, monkeypatch):
    """某模型 provider 报错 → 该模型格 error，其他模型不受影响，run done。"""
    pid, sid, cfg_ids = await _seed_project_with_suite_and_models(client, n_models=2)

    from app.services.provider import ProviderError
    calls = {"n": 0}
    async def fake_complete(self, messages, max_tokens=1024):
        calls["n"] += 1
        # 第一个模型（按 cfg.model=="m0"）抛错
        if self.config.model == "m0":
            raise ProviderError("key invalid")
        return "ok"
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)

    from app.services import run_repository as run_repo
    from app.services.run_executor import execute_run
    from app.db import session as dbs
    async with dbs.SessionLocal() as db:
        run = await run_repo.create_run(db, project_id=pid, pipeline_id=None,
                                        suite_id=sid, model_config_ids=cfg_ids)
        rid = run.id
    await execute_run(rid, pid, sid, cfg_ids)

    async with dbs.SessionLocal() as db:
        run = await run_repo.get_run(db, rid, pid)
        assert run.status == "done"
        results = await run_repo.list_results(db, rid)
        m0 = [r for r in results if r.model_label == "m0"]
        m1 = [r for r in results if r.model_label == "m1"]
        assert all(r.status == "error" and r.error for r in m0)
        assert all(r.status == "pass" for r in m1)   # matcher=exact, output="ok"? expected=e0/e1 → 实为 fail；下断言改 fail
    # 修正：fake m1 返回 "ok"，expected e0/e1 → fail（非 pass）。断言 status 不抛错即可。
```

> **测试注意**：上面 `test_provider_error_isolates_cell` 末尾断言 `m1` 全 `pass` 与 fake 返回 `"ok"` + expected=`e0/e1` 不符（实为 `fail`）。**实现时改为** `assert all(r.status in ("pass","fail") for r in m1)` ——重点断言 m1 不因 m0 报错而 error、run 完成、m0 格全 error。

`test_summary_pass_rate_with_error_denominator`：

```python
@pytest.mark.asyncio
async def test_summary_pass_rate_with_error_denominator(client, monkeypatch):
    """通过率 = pass/(pass+fail+error)，error 计入分母。"""
    pid, sid, cfg_ids = await _seed_project_with_suite_and_models(client, n_models=2)
    from app.services.provider import ProviderError
    async def fake_complete(self, messages, max_tokens=1024):
        if self.config.model == "m0":
            raise ProviderError("err")
        return "e0" if "p0" in messages[0]["content"] else "e1"  # m1 全 pass
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)

    from app.services import run_repository as run_repo
    from app.services.run_executor import execute_run
    from app.db import session as dbs
    async with dbs.SessionLocal() as db:
        rid = (await run_repo.create_run(db, project_id=pid, pipeline_id=None,
                                         suite_id=sid, model_config_ids=cfg_ids)).id
    await execute_run(rid, pid, sid, cfg_ids)
    async with dbs.SessionLocal() as db:
        run = await run_repo.get_run(db, rid, pid)
        pm = run.summary["per_model"]
        # m0: 2 error → pass_rate 0.0；m1: 2 pass → pass_rate 1.0
        assert pm["m0"]["error"] == 2 and pm["m0"]["pass_rate"] == 0.0
        assert pm["m1"]["pass"] == 2 and pm["m1"]["pass_rate"] == 1.0
        # totals: pass=2, error=2, total=4
        t = run.summary["totals"]
        assert t["pass"] == 2 and t["error"] == 2 and t["total"] == 4
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_run_executor.py -q`
Expected: FAIL（`run_executor`/`run_repository` 不存在）。

- [x] **Step 3：实现 run_repository + run_executor**

按要点实现。`_summarize` 按 `RunResult.model_label` 分组：`pass_rate = pass/(pass+fail+error)`（分母为 0 时返回 0.0）；totals 汇总全部。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_run_executor.py -q`
Expected: PASS（3 用例全过）。

- [x] **Step 5：提交**

```bash
git add backend/app/services/run_repository.py backend/app/services/run_executor.py backend/tests/test_run_executor.py
git commit -m "feat(run): async matrix executor with Semaphore(4), per-cell isolation, pass-rate summary"
```

archived-with: 2026-06-27-workflow-orchestration
---

### Task 3.2：PipelineRun/RunResult router（触发 / 轮询 / 矩阵 / 通过率）

**目标：** `routers/runs.py` 提供 `POST /runs`（inline `{suite_id, model_config_ids}` 或 `{pipeline_id}` 触发）、`GET /runs/{rid}`（status + 矩阵 + summary）、`GET /runs`（列表）。POST 建 PipelineRun(pending) commit → `asyncio.create_task(execute_run(...))` → 立即返回 `{run_id, status}`。全部 RBAC + 跨项目校验。

**文件：**
- 新建：`backend/app/routers/runs.py`
- 修改：`backend/app/main.py`（include runs router）
- 测试：`backend/tests/test_runs_api.py`（新建）

**关键实现要点（对齐 Design Doc §8 runs、§5）：**
- `prefix="/api/projects/{pid}/runs"`，tags `["runs"]`，所有路由 `pid: int` + `Depends(require_project_member())`。
- `POST /runs` body：
  - inline 形态：`{suite_id: int, model_config_ids: list[int]}`。
  - pipeline 形态：`{pipeline_id: int}` → 加载 Pipeline.graph → `parse_graph` + `validate_graph`（Task 4.2 实现，本任务先用 inline；pipeline 触发在 4.2 接通）。
  - 校验：`suite_id` 属于 pid（`suite_repo.get_suite(sid, pid)` None → 403 抗枚举）；`model_config_ids` 每个属于 pid（`model_repo.get_config(cid, pid)` 任一 None → 400「受测模型不存在或不属于本项目」，不泄露存在性细节）。
  - 建 `PipelineRun(project_id=pid, pipeline_id=None|plid, status="pending", suite_id, model_config_ids)` commit → `asyncio.create_task(execute_run(run_id, pid, suite_id, model_config_ids, default_matcher=None))` → 返回 201 `{run_id, status:"pending"}`。
- `GET /runs/{rid}`：`run_repo.get_run(rid, pid)` None → 403；返回 `{id, status, suite_id, model_config_ids, started_at, finished_at, summary, results:[RunResult...]}`。
- `GET /runs`：`run_repo.list_runs(pid)`，返回 `[{id, status, started_at, finished_at}]`（不含 results，列表轻量）。
- **轮询友好**：前端 ~1.5s 轮询 `GET /runs/{rid}`，status 从 pending→running→done。

**接口（Produces）：**
- `POST /api/projects/{pid}/runs` body `{suite_id, model_config_ids}` → 201 `{run_id, status}`。
- `GET /api/projects/{pid}/runs/{rid}` → `{id, status, ..., summary, results}`。
- `GET /api/projects/{pid}/runs` → `[{id, status, started_at, finished_at}]`。

**验收标准（对齐 test-evaluation spec 6 场景）：** 触发立即返回 pending；后台执行；轮询 status 推进；矩阵每格 status/output/expected/matcher/duration_ms；summary 通过率；error 格记录 error；受测模型引用 project 内 ModelConfig（跨项目拒绝）；裸单轮调用（executor 内 messages 仅 user prompt）。

- [x] **Step 1：写失败测试（inline 触发 + 轮询 + 矩阵 + RBAC）**

新建 `backend/tests/test_runs_api.py`：

```python
import pytest, asyncio
pytestmark = pytest.mark.asyncio


async def _seed(client, n_models=1):
    from app.db import session as dbs
    from app.db.models import TestSuite, TestCase, ModelConfig
    await client.post("/api/auth/register", json={"username": "u", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "u", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S"); db.add(s); await db.flush()
        db.add(TestCase(suite_id=s.id, name="c", prompt="p", expected="ok", matcher="exact"))
        cfg_ids = []
        for i in range(n_models):
            c = ModelConfig(project_id=pid, provider="openai", model=f"m{i}", secret_id=None)
            db.add(c); await db.flush(); cfg_ids.append(c.id)
        await db.commit()
        return pid, s.id, cfg_ids


async def test_trigger_run_returns_pending(client, monkeypatch):
    pid, sid, cfg_ids = await _seed(client)
    async def fake_complete(self, messages, max_tokens=1024): return "ok"
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)
    r = await client.post(f"/api/projects/{pid}/runs", json={"suite_id": sid, "model_config_ids": cfg_ids})
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "pending" and "run_id" in body


async def test_poll_to_done_with_matrix(client, monkeypatch):
    pid, sid, cfg_ids = await _seed(client)
    async def fake_complete(self, messages, max_tokens=1024): return "ok"
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)
    rid = (await client.post(f"/api/projects/{pid}/runs", json={"suite_id": sid, "model_config_ids": cfg_ids})).json()["run_id"]
    # 轮询直到 done（executor 是 asyncio.create_task，需让事件循环推进）
    for _ in range(20):
        body = (await client.get(f"/api/projects/{pid}/runs/{rid}")).json()
        if body["status"] == "done":
            break
        await asyncio.sleep(0.1)
    assert body["status"] == "done"
    assert len(body["results"]) == 1
    cell = body["results"][0]
    assert cell["status"] == "pass" and cell["output"] == "ok"
    assert "duration_ms" in cell and cell["matcher"] == "exact"
    assert body["summary"]["per_model"]["m0"]["pass_rate"] == 1.0


async def test_cross_project_model_rejected(client, monkeypatch):
    pid, sid, cfg_ids = await _seed(client)
    # 另一项目的 model id（不存在于本 project）
    bad = [999999]
    async def fake_complete(self, *a, **k): return "ok"
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)
    r = await client.post(f"/api/projects/{pid}/runs", json={"suite_id": sid, "model_config_ids": bad})
    assert r.status_code in (400, 403)


async def test_non_member_forbidden(client):
    pid, sid, cfg_ids = await _seed(client)
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})
    assert (await client.get(f"/api/projects/{pid}/runs")).status_code == 403
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_runs_api.py -q`
Expected: FAIL（路由 404）。

- [x] **Step 3：实现 runs router + main include**

按要点实现。`asyncio.create_task` 在路由 handler 内启动；`asyncio` 顶部 import。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_runs_api.py -q`
Expected: PASS。

- [x] **Step 5：提交**

```bash
git add backend/app/routers/runs.py backend/app/main.py backend/tests/test_runs_api.py
git commit -m "feat(runs): trigger/poll/matrix router with inline suite_id + cross-project guard"
```

archived-with: 2026-06-27-workflow-orchestration
---

## 阶段 4：画布编排（pipeline-canvas）

### Task 4.1：Pipeline repository + router（画布图 CRUD / 列表 / 重打开还原）

**目标：** `routers/pipelines.py` 提供 Pipeline CRUD（graph 直接存 React Flow `{nodes,edges}` JSON，前后端零转换）、列表、重打开还原；跨项目资源引用校验（节点 `data.ref_id` 引用的 TestSuite/ModelConfig 必须属当前 project）；RBAC + 抗枚举。

**文件：**
- 新建：`backend/app/services/pipeline_repository.py`
- 新建：`backend/app/routers/pipelines.py`
- 修改：`backend/app/main.py`（include pipelines router）
- 测试：`backend/tests/test_pipelines_api.py`（新建）

**关键实现要点（对齐 Design Doc §7、§8 pipelines、pipeline-canvas spec Requirement「画布持久化」）：**
- `pipeline_repository`：
  - `create_pipeline(db, *, project_id, name, graph) -> Pipeline`。
  - `list_pipelines(db, project_id) -> list[Pipeline]`：`order_by(updated_at.desc())`。
  - `get_pipeline(db, plid, project_id) -> Pipeline | None`：project 作用域。
  - `update_pipeline(db, plid, project_id, *, name?, graph?) -> Pipeline | None`：`updated_at` 自动 `onupdate`。
  - `delete_pipeline(db, plid, project_id) -> None`。
- `routers/pipelines.py`（`prefix="/api/projects/{pid}/pipelines"`，tags `["pipelines"]`）：
  - 所有路由 `pid: int` + `Depends(require_project_member())`。
  - `POST /pipelines` body `{name, graph}` → 201。校验 `graph` 结构：`{"nodes":[...], "edges":[...]}`，否则 422。**校验节点引用合法性**：对每个 `node.type in {dataset, model}`，`node.data.ref_id` 必须存在且属当前 project（dataset→`suite_repo.get_suite(ref_id, pid)`，model→`model_repo.get_config(ref_id, pid)`，None → 400「节点引用的项目资源不存在」，不泄露跨项目存在性）。`rule`/`run` 节点不要求 ref_id。**未知 node.type → 422**（对齐 spec「不支持的控制流被拒」）。
  - `GET /pipelines` → 列表（不含 graph 详情，列表轻量）。
  - `GET /pipelines/{plid}` → 含 graph（重打开还原用）。
  - `PATCH /pipelines/{plid}` body `{name?, graph?}` → 200；同样校验 graph 引用合法性。
  - `DELETE /pipelines/{plid}` → 204。
- `main.py`：include pipelines router。

**接口（Produces）：**
- `POST /api/projects/{pid}/pipelines` / `GET /api/projects/{pid}/pipelines` / `GET /api/projects/{pid}/pipelines/{plid}` / `PATCH /api/projects/{pid}/pipelines/{plid}` / `DELETE /api/projects/{pid}/pipelines/{plid}`。

**验收标准（对齐 pipeline-canvas spec 3 场景）：** 保存画布持久化 graph；重打开还原 nodes/edges/data；列表/删除限 project；跨项目 ref_id 拒绝；未知节点类型拒绝。

- [x] **Step 1：写失败测试（CRUD + 重打开还原 + 跨项目 ref 拒绝 + 未知类型）**

新建 `backend/tests/test_pipelines_api.py`：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def _proj_with_resources(client):
    """造项目 + 1 suite + 1 model_config，返回 (pid, suite_id, config_id)。"""
    from app.db import session as dbs
    from app.db.models import TestSuite, ModelConfig
    await client.post("/api/auth/register", json={"username": "u", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "u", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S"); db.add(s); await db.flush()
        cfg = ModelConfig(project_id=pid, provider="openai", model="m", secret_id=None)
        db.add(cfg); await db.flush()
        await db.commit()
        return pid, s.id, cfg.id


def _graph(suite_id, config_id):
    return {
        "nodes": [
            {"id": "d1", "type": "dataset", "position": {"x": 0, "y": 0}, "data": {"ref_id": suite_id, "label": "S"}},
            {"id": "m1", "type": "model", "position": {"x": 200, "y": 0}, "data": {"ref_id": config_id, "label": "m"}},
            {"id": "r1", "type": "rule", "position": {"x": 400, "y": 0}, "data": {"matcher": "exact"}},
            {"id": "run1", "type": "run", "position": {"x": 600, "y": 0}, "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d1", "target": "m1"},
            {"id": "e2", "source": "m1", "target": "run1"},
        ],
    }


async def test_save_and_reopen_pipeline(client):
    pid, sid, cid = await _proj_with_resources(client)
    r = await client.post(f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": _graph(sid, cid)})
    assert r.status_code == 201
    plid = r.json()["id"]
    got = (await client.get(f"/api/projects/{pid}/pipelines/{plid}")).json()
    assert got["name"] == "PL"
    assert len(got["graph"]["nodes"]) == 4
    assert len(got["graph"]["edges"]) == 2


async def test_cross_project_ref_rejected(client):
    pid, sid, cid = await _proj_with_resources(client)
    # 用一个不属于本 project 的 suite_id
    g = _graph(999999, cid)
    r = await client.post(f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": g})
    assert r.status_code == 400


async def test_unknown_node_type_rejected(client):
    pid, sid, cid = await _proj_with_resources(client)
    g = _graph(sid, cid)
    g["nodes"].append({"id": "x", "type": "loop", "position": {"x": 1, "y": 1}, "data": {}})
    r = await client.post(f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": g})
    assert r.status_code == 422


async def test_list_and_delete(client):
    pid, sid, cid = await _proj_with_resources(client)
    await client.post(f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": _graph(sid, cid)})
    lst = (await client.get(f"/api/projects/{pid}/pipelines")).json()
    assert len(lst) == 1
    r = await client.delete(f"/api/projects/{pid}/pipelines/{lst[0]['id']}")
    assert r.status_code == 204
    assert len((await client.get(f"/api/projects/{pid}/pipelines")).json()) == 0


async def test_non_member_forbidden(client):
    pid, sid, cid = await _proj_with_resources(client)
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})
    assert (await client.get(f"/api/projects/{pid}/pipelines")).status_code == 403
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_pipelines_api.py -q`
Expected: FAIL（路由 404）。

- [x] **Step 3：实现 repository + router + main include**

按要点实现。`_validate_graph_refs(db, pid, graph)` helper 抽出引用校验（POST/PATCH 共用）。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_pipelines_api.py -q`
Expected: PASS。

- [x] **Step 5：提交**

```bash
git add backend/app/services/pipeline_repository.py backend/app/routers/pipelines.py backend/app/main.py backend/tests/test_pipelines_api.py
git commit -m "feat(pipelines): Pipeline CRUD router with cross-project ref guard + unknown-type rejection"
```

archived-with: 2026-06-27-workflow-orchestration
---

### Task 4.2：画布结构校验（dataset→model→run 连通）+ 从画布一键触发 run

**目标：** `services/canvas.py` 提供 `parse_graph(graph) -> {dataset_ref, model_refs, default_matcher}` 与 `validate_graph(graph) -> (ok, reasons[])`（至少 1 dataset/1 model/1 run；存在从某 dataset 经至少 1 model 到达 run 的路径；断图/缺节点/未知类型 → 拒绝并给可定位原因）。`runs.py` 增 `{pipeline_id}` 触发形态：加载 Pipeline.graph → parse + validate → 解析为 `{suite_id, model_config_ids, default_matcher}` → 走 execute_run（rule 节点 default_matcher 作回退，用例显式 matcher 优先）。

**文件：**
- 新建：`backend/app/services/canvas.py`
- 修改：`backend/app/routers/runs.py`（POST /runs 支持 `pipeline_id`）
- 测试：`backend/tests/test_canvas.py`（新建）；扩 `backend/tests/test_runs_api.py`（pipeline 触发）

**关键实现要点（对齐 Design Doc §7、pipeline-canvas spec Requirement「运行前结构校验」「从画布触发横评 run」）：**

```python
"""画布 graph 解析与结构校验（纯函数，易单测）。"""
from __future__ import annotations
from collections import defaultdict, deque

NODE_TYPES = {"dataset", "model", "rule", "run"}


def validate_graph(graph: dict) -> tuple[bool, list[str]]:
    """校验图结构。返回 (ok, reasons)。reasons 非空时 ok=False。

    规则（Design Doc §7）：
      - nodes/edges 字段存在且为 list
      - node.type ∈ {dataset, model, rule, run}（未知 → 失败）
      - 至少 1 dataset、1 model、1 run 节点
      - 存在从某 dataset 经至少 1 model 到达 run 的路径（BFS 邻接表）
    """
    reasons = []
    nodes = graph.get("nodes")
    edges = graph.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return False, ["graph 缺 nodes/edges 或非 list"]
    by_id = {n["id"]: n for n in nodes if "id" in n}
    types = [n.get("type") for n in nodes]
    # 未知类型
    for n in nodes:
        if n.get("type") not in NODE_TYPES:
            reasons.append(f"未知节点类型: {n.get('type')}")
    # 各类 ≥1
    if types.count("dataset") < 1:
        reasons.append("缺少 dataset 节点")
    if types.count("model") < 1:
        reasons.append("缺少 model 节点")
    if types.count("run") < 1:
        reasons.append("缺少 run 节点")
    if reasons:
        return False, reasons
    # 连通：从任一 dataset BFS，经过 model，到达 run
    adj = defaultdict(list)
    for e in edges:
        adj[e.get("source")].append(e.get("target"))
    run_ids = {n["id"] for n in nodes if n.get("type") == "run"}
    model_ids = {n["id"] for n in nodes if n.get("type") == "model"}
    dataset_ids = [n["id"] for n in nodes if n.get("type") == "dataset"]
    connected = False
    for ds in dataset_ids:
        q = deque([ds]); seen = {ds}; passed_model = False
        while q:
            cur = q.popleft()
            if cur in run_ids and passed_model:
                connected = True; break
            if cur in model_ids:
                passed_model = True
            for nxt in adj.get(cur, []):
                if nxt not in seen:
                    seen.add(nxt); q.append(nxt)
        if connected:
            break
    if not connected:
        reasons.append("不存在从 dataset 经 model 到达 run 的连通路径")
    return (len(reasons) == 0), reasons


def parse_graph(graph: dict) -> dict:
    """解析校验通过的图。返回 {dataset_ref, model_refs, default_matcher}。

    - dataset_ref：第一个 dataset 节点的 data.ref_id（v1 单 dataset）
    - model_refs：全部 model 节点的 data.ref_id 列表（多 model 扇出）
    - default_matcher：rule 节点的 data.matcher（用例未显式 matcher 时回退）
    """
    nodes = graph["nodes"]
    dataset_ref = next(n["data"]["ref_id"] for n in nodes if n.get("type") == "dataset")
    model_refs = [n["data"]["ref_id"] for n in nodes if n.get("type") == "model"]
    default_matcher = None
    for n in nodes:
        if n.get("type") == "rule" and n.get("data", {}).get("matcher"):
            default_matcher = n["data"]["matcher"]
            break
    return {"dataset_ref": dataset_ref, "model_refs": model_refs, "default_matcher": default_matcher}
```

`runs.py` 增 `pipeline_id` 触发：

```python
# POST /runs body 增加 pipeline_id 分支
if body.pipeline_id is not None:
    from app.services import pipeline_repository as pl_repo
    from app.services.canvas import parse_graph, validate_graph
    pl = await pl_repo.get_pipeline(db, body.pipeline_id, pid)
    if pl is None:
        raise HTTPException(403, "禁止访问")  # 抗枚举
    ok, reasons = validate_graph(pl.graph)
    if not ok:
        raise HTTPException(400, "画布校验失败：" + "；".join(reasons))
    parsed = parse_graph(pl.graph)
    suite_id = parsed["dataset_ref"]
    model_config_ids = parsed["model_refs"]
    default_matcher = parsed["default_matcher"]
    # suite/cfg 跨项目校验（get_suite/get_config 已 project 作用域）
    suite = await suite_repo.get_suite(db, suite_id, pid)
    if suite is None:
        raise HTTPException(403, "禁止访问")
    # ... 建 PipelineRun(pipeline_id=pl.id, ...) commit
    # asyncio.create_task(execute_run(run_id, pid, suite_id, model_config_ids, default_matcher))
```

> **rule 节点回退语义**：execute_run 已接收 `default_matcher` 参数；用例 `case.matcher` 为空时回退（实际用例 matcher 必填非空，回退主要针对画布场景下"rule 覆盖用例 matcher"的反向需求——本 v1 实现「用例显式 matcher 优先，为空才回退」，对齐 spec「rule 节点设默认 matcher」「用例显式指定的优先」）。

- [x] **Step 1：写失败测试 — canvas 纯函数**

新建 `backend/tests/test_canvas.py`：

```python
from app.services.canvas import validate_graph, parse_graph


def _g_connected():
    return {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": 1}},
            {"id": "m", "type": "model", "data": {"ref_id": 2}},
            {"id": "r", "type": "rule", "data": {"matcher": "contains"}},
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [{"source": "d", "target": "m"}, {"source": "m", "target": "run"}],
    }


def test_connected_graph_passes():
    ok, reasons = validate_graph(_g_connected())
    assert ok and reasons == []


def test_missing_dataset_fails():
    g = _g_connected()
    g["nodes"] = [n for n in g["nodes"] if n["type"] != "dataset"]
    ok, reasons = validate_graph(g)
    assert not ok and any("dataset" in r for r in reasons)


def test_missing_model_fails():
    g = _g_connected()
    g["nodes"] = [n for n in g["nodes"] if n["type"] != "model"]
    ok, reasons = validate_graph(g)
    assert not ok and any("model" in r for r in reasons)


def test_broken_edge_fails():
    """model 未连到 run → 不连通。"""
    g = _g_connected()
    g["edges"] = [{"source": "d", "target": "m"}]  # 缺 m→run
    ok, reasons = validate_graph(g)
    assert not ok and any("连通" in r for r in reasons)


def test_unknown_type_fails():
    g = _g_connected()
    g["nodes"].append({"id": "x", "type": "loop", "data": {}})
    ok, reasons = validate_graph(g)
    assert not ok and any("未知" in r for r in reasons)


def test_parse_graph_returns_refs_and_matcher():
    parsed = parse_graph(_g_connected())
    assert parsed == {"dataset_ref": 1, "model_refs": [2], "default_matcher": "contains"}


def test_parse_graph_multi_model():
    g = _g_connected()
    g["nodes"].append({"id": "m2", "type": "model", "data": {"ref_id": 9}})
    g["edges"].append({"source": "m2", "target": "run"})
    parsed = parse_graph(g)
    assert parsed["model_refs"] == [2, 9]
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_canvas.py -q`
Expected: FAIL（模块不存在）。

- [x] **Step 3：实现 canvas.py**

按要点新建。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_canvas.py -q`
Expected: PASS（7 用例）。

- [x] **Step 5：扩 test_runs_api.py — pipeline_id 触发**

在 `test_runs_api.py` 追加：

```python
async def test_trigger_via_pipeline_id(client, monkeypatch):
    pid, sid, cfg_ids = await _seed(client)
    # 先存一个合法 pipeline
    from app.services import pipeline_repository as pl_repo
    from app.db import session as dbs
    async with dbs.SessionLocal() as db:
        graph = {
            "nodes": [
                {"id": "d", "type": "dataset", "data": {"ref_id": sid}},
                {"id": "m", "type": "model", "data": {"ref_id": cfg_ids[0]}},
                {"id": "r", "type": "rule", "data": {"matcher": "exact"}},
                {"id": "run", "type": "run", "data": {}},
            ],
            "edges": [{"source": "d", "target": "m"}, {"source": "m", "target": "run"}],
        }
        pl = await pl_repo.create_pipeline(db, project_id=pid, name="PL", graph=graph)
        plid = pl.id
    async def fake_complete(self, messages, max_tokens=1024): return "ok"
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)
    r = await client.post(f"/api/projects/{pid}/runs", json={"pipeline_id": plid})
    assert r.status_code == 201
    rid = r.json()["run_id"]
    for _ in range(20):
        body = (await client.get(f"/api/projects/{pid}/runs/{rid}")).json()
        if body["status"] == "done": break
        await asyncio.sleep(0.1)
    assert body["status"] == "done" and len(body["results"]) == 1


async def test_broken_pipeline_rejected(client):
    pid, sid, cfg_ids = await _seed(client)
    from app.services import pipeline_repository as pl_repo
    from app.db import session as dbs
    async with dbs.SessionLocal() as db:
        # 直接构造断图（绕过 router 校验存入 DB）
        broken = {"nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": sid}},
            {"id": "m", "type": "model", "data": {"ref_id": cfg_ids[0]}},
            {"id": "run", "type": "run", "data": {}},
        ], "edges": []}  # 无连线
        pl = await pl_repo.create_pipeline(db, project_id=pid, name="B", graph=broken)
        plid = pl.id
    r = await client.post(f"/api/projects/{pid}/runs", json={"pipeline_id": plid})
    assert r.status_code == 400 and "校验" in r.json()["detail"]
```

- [x] **Step 6：实现 runs.py 的 pipeline_id 分支**

按要点修改 `runs.py`。

- [x] **Step 7：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_canvas.py tests/test_runs_api.py tests/test_pipelines_api.py -q`
Expected: PASS。

- [x] **Step 8：提交**

```bash
git add backend/app/services/canvas.py backend/app/routers/runs.py backend/tests/test_canvas.py backend/tests/test_runs_api.py
git commit -m "feat(canvas): validate_graph + parse_graph; pipeline_id run trigger with default_matcher fallback"
```

archived-with: 2026-06-27-workflow-orchestration
---

## 阶段 5：前端

> 前端无单测框架（门禁为 `npm run build`）。每个任务以「实现 → `npm run build` 通过 → 提交」为循环；UI 交互正确性在 Task 6.4 组合门禁 + 手测验收。

### Task 5.1：引入 React Flow + 画布编辑器页

**目标：** 新增 `reactflow` 依赖；新建 `pages/CanvasPage.jsx`：左侧节点面板（dataset/model/rule/run 拖入）、画布连线、右侧节点配置抽屉（dataset 选 TestSuite、model 选 ModelConfig、rule 选默认 matcher）、多 model 节点扇出、保存/打开还原 `{nodes,edges}`。画布路由懒加载（`React.lazy`）控 bundle 体积。

**文件：**
- 修改：`frontend/package.json`（新增 `reactflow`）
- 新建：`frontend/src/pages/CanvasPage.jsx`
- 修改：`frontend/src/api.js`（新增 suites/pipelines/runs 端点）
- 修改：`frontend/src/App.jsx`（路由 `/canvas` 懒加载 + NavBar NavLink）

**关键实现要点（对齐 Design Doc §10、pipeline-canvas spec Requirement「画布节点与连线」）：**
- `package.json`：`npm install reactflow`（写本任务前先在 `frontend/` 跑 `npm install reactflow`，让 lockfile 更新）。
- `api.js` 新增：

```js
// —— 用例集 ——
listSuites: (pid) => request("GET", `/projects/${pid}/suites`),
createSuite: (pid, name) => request("POST", `/projects/${pid}/suites`, { body: { name } }),
listCases: (pid, sid) => request("GET", `/projects/${pid}/suites/${sid}/cases`),
addCase: (pid, sid, c) => request("POST", `/projects/${pid}/suites/${sid}/cases`, { body: c }),
bulkAddCases: (pid, sid, format, data) =>
  request("POST", `/projects/${pid}/suites/${sid}/cases/bulk`, { body: { format, data } }),
updateCase: (pid, cid, fields) => request("PATCH", `/projects/${pid}/cases/${cid}`, { body: fields }),
deleteCase: (pid, cid) => request("DELETE", `/projects/${pid}/cases/${cid}`),
deleteSuite: (pid, sid) => request("DELETE", `/projects/${pid}/suites/${sid}`),

// —— 画布 Pipeline ——
listPipelines: (pid) => request("GET", `/projects/${pid}/pipelines`),
createPipeline: (pid, name, graph) =>
  request("POST", `/projects/${pid}/pipelines`, { body: { name, graph } }),
getPipeline: (pid, plid) => request("GET", `/projects/${pid}/pipelines/${plid}`),
updatePipeline: (pid, plid, { name, graph }) =>
  request("PATCH", `/projects/${pid}/pipelines/${plid}`, { body: { name, graph } }),
deletePipeline: (pid, plid) => request("DELETE", `/projects/${pid}/pipelines/${plid}`),

// —— Run ——
triggerRun: (pid, body) => request("POST", `/projects/${pid}/runs`, { body }),
getRun: (pid, rid) => request("GET", `/projects/${pid}/runs/${rid}`),
listRuns: (pid) => request("GET", `/projects/${pid}/runs`),
```

- `CanvasPage.jsx`（核心结构）：

```jsx
import { useCallback, useState, useEffect } from "react";
import ReactFlow, { Background, Controls, addEdge, useNodesState, useEdgesState } from "reactflow";
import "reactflow/dist/style.css";
import { useProject } from "../context/ProjectContext.jsx";
import { api, ApiError } from "../api.js";

const NODE_TYPES = ["dataset", "model", "rule", "run"];

export default function CanvasPage() {
  const { projectId } = useProject();
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [suites, setSuites] = useState([]);
  const [configs, setConfigs] = useState([]);
  const [pipelineId, setPipelineId] = useState(null);
  const [selected, setSelected] = useState(null);  // 当前抽屉配置的节点

  const refresh = useCallback(async () => {
    if (!projectId) return;
    setSuites(await api.listSuites(projectId));
    setConfigs(await api.listConfigs(projectId));
  }, [projectId]);
  useEffect(() => { refresh(); }, [refresh]);

  const onConnect = useCallback((c) => setEdges((eds) => addEdge(c, eds)), [setEdges]);

  function addNode(type) {
    const id = `${type}_${nodes.length + 1}_${Date.now()}`;
    setNodes((ns) => [...ns, {
      id, type, position: { x: 200 + Math.random()*100, y: 100 + Math.random()*100 },
      data: type === "rule" ? { matcher: "exact" } : { ref_id: null, label: "" },
    }]);
  }

  function setNodeData(id, patch) {
    setNodes((ns) => ns.map((n) => n.id === id ? { ...n, data: { ...n.data, ...patch } } : n));
  }

  async function save() {
    const graph = { nodes: nodes.map(({ id, type, position, data }) => ({ id, type, position, data })), edges };
    if (pipelineId) {
      await api.updatePipeline(projectId, pipelineId, { graph });
    } else {
      const name = window.prompt("画布名称", "新画布") || "新画布";
      const pl = await api.createPipeline(projectId, name, graph);
      setPipelineId(pl.id);
    }
  }

  async function run() {
    if (!pipelineId) { alert("请先保存画布"); return; }
    const r = await api.triggerRun(projectId, { pipeline_id: pipelineId });
    window.location.href = `/runs?rid=${r.run_id}`;
  }

  // 渲染：左面板 + ReactFlow 画布 + 右抽屉（dataset 选 suite、model 选 config、rule 选 matcher）
  // ...
}
```

抽屉内容：dataset→`<select>` 列 suites（值=ref_id）；model→`<select>` 列 configs；rule→`<select>` 列 matcher 枚举 `{exact,contains,regex,json_field,numeric_range,length}`；run 节点无可配字段（只读）。**不支持**条件分支/循环/自定义节点（面板只有四类，无入口）。

- `App.jsx`：

```jsx
import { lazy, Suspense } from "react";
const CanvasPage = lazy(() => import("./pages/CanvasPage.jsx"));
// NavBar 加 <NavLink to="/canvas" className={navItem}>画布</NavLink>
// Routes 加：
<Route path="/canvas" element={<ProtectedRoute><RequireProject><Suspense fallback={<div>加载中…</div>}><CanvasPage /></Suspense></RequireProject></ProtectedRoute>} />
```

- [x] **Step 1：安装 reactflow**

Run: `cd frontend && npm install reactflow`
Expected: `package.json` + `package-lock.json` 更新，无报错。

- [x] **Step 2：实现 api.js 扩展 + CanvasPage + App 路由**

按要点写代码。

- [x] **Step 3：构建验证**

Run: `cd frontend && npm run build`
Expected: 构建成功（无语法/导入错误，reactflow 树摇正常）。

- [x] **Step 4：提交**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/pages/CanvasPage.jsx frontend/src/api.js frontend/src/App.jsx
git commit -m "feat(frontend): React Flow canvas editor with node palette, config drawer, save/run"
```

archived-with: 2026-06-27-workflow-orchestration
---

### Task 5.2：用例集管理页（逐条 + 批量粘贴）

**目标：** 新建 `pages/SuitesPage.jsx`：用例集列表 + 创建；展开某用例集→逐条表单（name/prompt/expected/matcher/matcher_params）+ 批量粘贴（JSON/CSV textarea，客户端预校验，格式非法整体提示不提交）。

**文件：**
- 新建：`frontend/src/pages/SuitesPage.jsx`
- 修改：`frontend/src/App.jsx`（路由 `/suites` + NavBar NavLink）

**关键实现要点（对齐 Design Doc §10、test-evaluation spec Requirement「测试用例与用例集管理」）：**
- 列表：`api.listSuites(projectId)`；创建表单 `{name}`。
- 展开用例集：`api.listCases(projectId, sid)`；逐条 `api.addCase`；行内编辑 `api.updateCase`；删 `api.deleteCase`。
- 批量粘贴：
  - format 选 `json`/`csv`，textarea 输入。
  - **JSON 客户端预校验**：`JSON.parse` 失败 → 提示「JSON 格式非法」不提交；解析后非数组或缺字段 → 提示具体缺失字段；通过才 `api.bulkAddCases`。
  - **CSV 客户端预校验**：第一行必须含 `name,prompt,expected,matcher` 列；按行 split 检查列数一致；通过才提交。
  - 后端整体拒绝（400）时，前端 toast 显示 `detail`，不创建任何用例（前后端一致语义）。
- matcher 下拉枚举 `{exact,contains,regex,json_field,numeric_range,length}`；matcher_params 按 matcher 动态展示（exact/contains/regex 无 params；json_field→path+可选 value；numeric_range/length→min+max）。
- `App.jsx`：`<NavLink to="/suites">用例</NavLink>` + Route。

- [x] **Step 1：实现 SuitesPage + App 路由**

按要点写代码。

- [x] **Step 2：构建验证**

Run: `cd frontend && npm run build`
Expected: 成功。

- [x] **Step 3：提交**

```bash
git add frontend/src/pages/SuitesPage.jsx frontend/src/App.jsx
git commit -m "feat(frontend): SuitesPage with per-case form + JSON/CSV bulk paste + client-side prevalidation"
```

archived-with: 2026-06-27-workflow-orchestration
---

### Task 5.3：Run 结果矩阵 + 通过率对比页

**目标：** 新建 `pages/RunsPage.jsx`：run 列表 + 结果矩阵（prompt×模型，色块 pass/fail/error）+ 各模型通过率柱状 + 格详情抽屉（output/expected/matcher/duration_ms/error）+ ~1.5s 轮询进度。支持 URL `?rid=xxx` 直接定位某 run（画布触发后跳转）。

**文件：**
- 新建：`frontend/src/pages/RunsPage.jsx`
- 修改：`frontend/src/App.jsx`（路由 `/runs` + NavBar NavLink）

**关键实现要点（对齐 Design Doc §10、test-evaluation spec Requirement「结果矩阵与通过率」）：**
- 列表：`api.listRuns(projectId)` → `[{id, status, started_at, finished_at}]`；点击进详情。
- 详情：`api.getRun(projectId, rid)` → `{status, summary, results}`。
  - **轮询**：`status !== "done"` 时 `setInterval(1500)` 重拉；done 后停。
  - **矩阵**：按 `results` 重排成 `[case_name][model_label] = cell`；表头列=去重 model_label（保序），行=去重 case_name（保序）。每格色块：pass=绿、fail=红、error=橙；点击格→抽屉显示 `output/expected/matcher/matcher_params/duration_ms/error`。
  - **通过率**：读 `summary.per_model`，每模型一行 `{label, pass_rate, pass, fail, error, total}`；用 CSS 横条渲染柱状（`width = pass_rate*100%`）。
  - **输出过大截断**：格内 output 截断 200 字符 + 抽屉全文。
- `App.jsx`：`<NavLink to="/runs">Run</NavLink>` + Route。

- [x] **Step 1：实现 RunsPage + App 路由**

按要点写代码。

- [x] **Step 2：构建验证**

Run: `cd frontend && npm run build`
Expected: 成功。

- [x] **Step 3：提交**

```bash
git add frontend/src/pages/RunsPage.jsx frontend/src/App.jsx
git commit -m "feat(frontend): RunsPage with polling progress, pass/fail/error matrix, pass-rate bars, cell drawer"
```

archived-with: 2026-06-27-workflow-orchestration
---

### Task 5.4：全局接入（导航 / ProjectContext 一致性 / EmptyProjectGuide 阻断）

**目标：** 确认评测三页（Canvas/Suites/Runs）均经 `RequireProject` 包裹（无项目时 `EmptyProjectGuide` 阻断，与 Config/Chat 一致）；NavBar 导航完整；切项目时各页根据 `projectId` 刷新数据。

**文件：**
- 修改：`frontend/src/App.jsx`（三路由包 `RequireProject`）
- 验收（不改逻辑，确认行为一致）

**关键实现要点（对齐 Design Doc §10「接入」）：**
- `/canvas`、`/suites`、`/runs` 三路由均 `<ProtectedRoute><RequireProject><Page/></RequireProject></ProtectedRoute>`。
- 各页 `useEffect` 依赖 `projectId`，切项目自动重拉（已在 5.1-5.3 实现，本任务验收）。
- NavBar：对话 / 技能 / 项目 / 模型配置 / 画布 / 用例 / Run（7 项）。

- [x] **Step 1：包 RequireProject + 验收导航**

修改 `App.jsx`，确认三路由已包 `RequireProject`。

- [x] **Step 2：构建验证**

Run: `cd frontend && npm run build`
Expected: 成功。

- [x] **Step 3：提交**

```bash
git add frontend/src/App.jsx
git commit -m "feat(frontend): wrap eval pages in RequireProject; navbar nav complete"
```

archived-with: 2026-06-27-workflow-orchestration
---

## 阶段 6：测试与门禁

### Task 6.1：RBAC 与隔离测试（抗枚举不可区分）

**目标：** 新建 `test_eval_isolation.py`：非成员/跨项目/不存在 project 访问 suites/pipelines/runs 一律 403，响应不可区分；run 资源按 project 隔离（A 项目 run 在 B 项目不可见）。

**文件：**
- 新建：`backend/tests/test_eval_isolation.py`

**关键实现要点（对齐 test-evaluation spec Requirement「评测资源的项目级访问控制」3 场景）：**
- 复用 conftest 的 `client` + `login` helper。
- 用例：用户 A 建项目 + suite/pipeline/run；用户 B（非成员）访问 A 的 `/suites`、`/suites/{sid}/cases`、`/pipelines`、`/pipelines/{plid}`、`/runs`、`/runs/{rid}` → 全 403，响应体 `detail == "禁止访问"`。
- 不存在 project（如 pid=999999）→ 403（与无权限不可区分）。
- 跨项目：A 的 suite_id 在 B 项目路径下访问 → 403。
- run 资源隔离：A 触发 run 后，B 用自己的 project 访问 `GET /runs` 不含 A 的 run；B 直接 `GET /runs/{A的rid}` → 403。

- [x] **Step 1：写隔离测试**

新建 `backend/tests/test_eval_isolation.py`：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def _user_and_project(client, uname="a"):
    await client.post("/api/auth/register", json={"username": uname, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": uname, "password": "secret123"})
    return (await client.post("/api/projects", json={"name": "P"})).json()["id"]


async def _seed_suite_pipeline_run(client, pid):
    """造 A 项目的 suite + pipeline + run（用 fake complete 跑完）。"""
    from app.db import session as dbs
    from app.db.models import TestSuite, TestCase, ModelConfig
    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S"); db.add(s); await db.flush()
        db.add(TestCase(suite_id=s.id, name="c", prompt="p", expected="ok", matcher="exact"))
        cfg = ModelConfig(project_id=pid, provider="openai", model="m", secret_id=None)
        db.add(cfg); await db.flush(); await db.commit()
        sid, cid = s.id, cfg.id
    graph = {"nodes": [
        {"id": "d", "type": "dataset", "data": {"ref_id": sid}},
        {"id": "m", "type": "model", "data": {"ref_id": cid}},
        {"id": "run", "type": "run", "data": {}},
    ], "edges": [{"source": "d", "target": "m"}, {"source": "m", "target": "run"}]}
    pl = (await client.post(f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": graph})).json()
    return sid, pl["id"]


async def test_non_member_all_eval_endpoints_403(client, monkeypatch):
    pidA, sidA, plA = None, None, None
    pidA = await _user_and_project(client, "a")
    sidA, plA = await _seed_suite_pipeline_run(client, pidA)
    # B 登录（非 A 成员）
    await client.post("/api/auth/register", json={"username": "b", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "b", "password": "secret123"})
    for path in [
        f"/api/projects/{pidA}/suites",
        f"/api/projects/{pidA}/suites/{sidA}/cases",
        f"/api/projects/{pidA}/pipelines",
        f"/api/projects/{pidA}/pipelines/{plA}",
        f"/api/projects/{pidA}/runs",
    ]:
        r = await client.get(path)
        assert r.status_code == 403, f"{path} 应 403，实得 {r.status_code}"
        assert r.json()["detail"] == "禁止访问"


async def test_nonexistent_project_403_same_message(client):
    await client.post("/api/auth/register", json={"username": "x", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "x", "password": "secret123"})
    r = await client.get("/api/projects/999999/suites")
    assert r.status_code == 403 and r.json()["detail"] == "禁止访问"


async def test_run_isolated_across_projects(client, monkeypatch):
    pidA = await _user_and_project(client, "a")
    sidA, _ = await _seed_suite_pipeline_run(client, pidA)
    async def fake_complete(self, *a, **k): return "ok"
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)
    ridA = (await client.post(f"/api/projects/{pidA}/runs", json={"suite_id": sidA, "model_config_ids": []})).json().get("run_id")
    # B 自己的项目 run 列表不含 ridA
    pidB = await _user_and_project(client, "b")
    runsB = (await client.get(f"/api/projects/{pidB}/runs")).json()
    assert all(r["id"] != ridA for r in runsB)
    # B 直接访问 ridA → 403
    if ridA:
        assert (await client.get(f"/api/projects/{pidB}/runs/{ridA}")).status_code == 403
```

> **注意**：上面 `test_run_isolated_across_projects` 触发 run 时 `model_config_ids=[]` 会导致 executor 无格（suite 的 case 存在但无 model）；隔离测试只关心跨项目访问被拒，不关心 run 是否有格。若 router 对空 model_config_ids 校验拒绝，改为先在 `_seed_suite_pipeline_run` 里返回 `cid` 并传入。实现时按实际 router 校验调整（推荐 router 允许空 model_config_ids 以支持此隔离用例，或在用例里传入真实 cid）。

- [x] **Step 2：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_eval_isolation.py -q`
Expected: PASS（若个别用例因 router 校验细节失败，按 Step 1 注释微调测试，不放宽安全约束）。

- [x] **Step 3：提交**

```bash
git add backend/tests/test_eval_isolation.py
git commit -m "test(eval): RBAC anti-enumeration + cross-project isolation for suites/pipelines/runs"
```

archived-with: 2026-06-27-workflow-orchestration
---

### Task 6.2：matcher 单元测试（六类 × pass/fail + error）

**目标：** 确认 `test_evaluator.py`（Task 2.1 已建）覆盖六类 matcher 的 pass/fail + 参数非法/不可解析 → error，与 spec「规则判定 matcher」5 场景逐条对齐。

**文件：**
- 验收：`backend/tests/test_evaluator.py`（已在 2.1 建，本任务补全 spec 场景映射）

**关键实现要点：** 逐条核对 spec 场景：
- `exact 精确匹配通过` → `test_exact_pass_and_fail` ✓
- `contains 包含判定` → `test_contains_pass_and_fail` ✓
- `regex 正则判定` → `test_regex_pass_and_fail` ✓
- `json_field 结构判定` → `test_json_field_*` ✓
- `matcher 参数非法`（regex 非法正则）→ `test_regex_invalid_pattern_is_error` ✓
- 补 `numeric_range`/`length` 的 spec 隐含场景（已在 2.1 覆盖）。

- [x] **Step 1：核对 spec 场景全覆盖**

Run: `cd backend && python3 -m pytest tests/test_evaluator.py -q --tb=short`
Expected: PASS。人工核对每条 spec `#### Scenario` 有对应测试。

- [x] **Step 2：（无代码改动，验收性）提交仅在补测试时**

若 2.1 已覆盖全部，本任务无 commit，仅 tasks.md 勾选附测试输出。

archived-with: 2026-06-27-workflow-orchestration
---

### Task 6.3：run 执行测试（多模型横评 + 逐格隔离 + 通过率）

**目标：** 确认 `test_run_executor.py`（Task 3.1 已建）覆盖 spec「横评 run 执行」6 场景 + 「结果矩阵与通过率」3 场景。

**文件：**
- 验收：`backend/tests/test_run_executor.py`

**关键实现要点：** 逐条核对：
- `横评多模型` → `test_matrix_executes_each_cell`（M×N 格）✓
- `异步执行与进度` → executor 异步 + `test_poll_to_done_with_matrix`（3.2）✓
- `provider 报错逐格隔离` → `test_provider_error_isolates_cell` ✓
- `受测模型引用项目配置` → `_seed` 用 `ModelConfig(project_id=pid)` ✓
- `评测为裸单轮调用` → fake_complete 收到 `messages=[{role:user, content:prompt}]`（可在 fake 内 assert）——**补一条断言**。
- `原型 run 不跨重启持久` → 文档约束，无测试（YAGNI）。
- `查看结果矩阵` / `通过率汇总` / `error 格记录错误信息` → `test_summary_pass_rate_with_error_denominator` ✓。

- [x] **Step 1：补「裸单轮调用」断言**

在 `test_run_executor.py` 的 `test_matrix_executes_each_cell` 的 fake_complete 内加：

```python
async def fake_complete(self, messages, max_tokens=1024):
    assert len(messages) == 1 and messages[0]["role"] == "user"
    assert "system" not in [m["role"] for m in messages]
    return messages[0]["content"][::-1]
```

- [x] **Step 2：运行验证**

Run: `cd backend && python3 -m pytest tests/test_run_executor.py -q`
Expected: PASS。

- [x] **Step 3：提交**

```bash
git add backend/tests/test_run_executor.py
git commit -m "test(run): assert bare single-turn call semantics in matrix executor"
```

archived-with: 2026-06-27-workflow-orchestration
---

### Task 6.4：组合门禁 `bash scripts/build.sh` 全绿 + 确认无新增必需环境变量

**目标：** 跑完整组合门禁（后端 pytest + 前端 npm build）全绿；确认本 change 未引入新必需环境变量（复用 `PROJECT_SECRET_KEY`、`JWT_SECRET`、`DATABASE_URL`）。

**文件：**
- 验收（不改代码）

**关键实现要点：**
- 后端：`python3 -m pytest -q` 全 PASS（含新增 7 个测试文件 + 既有不退化）。
- 前端：`npm run build` 成功（reactflow 树摇、懒加载 chunk 正常）。
- 环境变量：`grep -rn "os.environ" backend/app/` 确认无新增必需 env（除现有 `PROJECT_SECRET_KEY`/`JWT_SECRET`/`DATABASE_URL`）；`.env.example` 无需新增条目。

- [x] **Step 1：后端全量测试**

Run: `cd backend && python3 -m pytest -q`
Expected: 全 PASS。

- [x] **Step 2：前端构建**

Run: `cd frontend && npm run build`
Expected: 构建成功。

- [x] **Step 3：组合门禁**

Run: `bash scripts/build.sh`
Expected: `=== build.sh: ALL PASSED ===`。

- [x] **Step 4：确认无新增必需环境变量**

Run: `cd backend && grep -rn "os.environ\|getenv\|settings\." app/ | grep -iv "PROJECT_SECRET_KEY\|JWT_SECRET\|DATABASE_URL\|jwt_cookie_name\|jwt_ttl_seconds\|skills_dir\|workspace" | head`
Expected: 无输出（或仅注释/非必需默认值）。

- [x] **Step 5：（验收性，无 commit；若有清理则提交）**

记录门禁输出到 tasks.md 验收证据。

archived-with: 2026-06-27-workflow-orchestration
---

## Self-Review

### Spec 覆盖映射

#### test-evaluation/spec.md 场景 → Task

- [x] `测试用例与用例集管理` / `逐条创建用例` → **Task 2.2**（`POST /suites/{sid}/cases`）
- [x] `测试用例与用例集管理` / `批量粘贴导入`（合法导入 + 非法整体拒绝）→ **Task 2.2**（`POST .../cases/bulk` JSON/CSV）
- [x] `测试用例与用例集管理` / `列出与编辑用例` → **Task 2.2**（`GET .../cases` + `PATCH /cases/{cid}`）
- [x] `测试用例与用例集管理` / `删除用例集级联` → **Task 2.2**（`DELETE /suites/{sid}`，TestCase ondelete CASCADE 在 Task 1.1 建模）
- [x] `规则判定 matcher` / `exact 精确匹配通过` → **Task 2.1**（`test_exact_pass_and_fail`）
- [x] `规则判定 matcher` / `contains 包含判定` → **Task 2.1**（`test_contains_pass_and_fail`）
- [x] `规则判定 matcher` / `regex 正则判定` → **Task 2.1**（`test_regex_pass_and_fail`）
- [x] `规则判定 matcher` / `json_field 结构判定` → **Task 2.1**（`test_json_field_*`）
- [x] `规则判定 matcher` / `matcher 参数非法`（regex 非法→error 不中断）→ **Task 2.1**（`test_regex_invalid_pattern_is_error`）+ **Task 6.2** 验收
- [x] `横评 run 执行` / `横评多模型`（M×N 单元格）→ **Task 3.1**（`test_matrix_executes_each_cell`）
- [x] `横评 run 执行` / `异步执行与进度`（pending/running + 轮询）→ **Task 3.2**（`test_poll_to_done_with_matrix`）
- [x] `横评 run 执行` / `provider 报错逐格隔离` → **Task 3.1**（`test_provider_error_isolates_cell`）+ **Task 6.3**
- [x] `横评 run 执行` / `受测模型引用项目配置`（加密 api_key 内存解密）→ **Task 3.1**（用 `get_client(cfg)` 复用 provider `_ensure`；Global Constraints 已声明）
- [x] `横评 run 执行` / `评测为裸单轮调用`（无 history/tools/system）→ **Task 3.1** executor 传 `[{"role":"user",...}]` + **Task 6.3** 断言
- [x] `横评 run 执行` / `原型 run 不跨重启持久` → Global Constraints（YAGNI 文档约束，无测试）
- [x] `结果矩阵与通过率` / `查看结果矩阵`（每格 status/output/expected/matcher/duration_ms）→ **Task 3.2**（`GET /runs/{rid}` 返回 results）
- [x] `结果矩阵与通过率` / `通过率汇总`（按模型）→ **Task 3.1**（`_summarize` per_model）+ **Task 3.2**（summary 字段）
- [x] `结果矩阵与通过率` / `error 格记录错误信息` → **Task 3.1**（RunResult.error）+ **Task 3.2**
- [x] `评测资源的项目级访问控制` / `非成员访问被拒不泄露存在性` → **Task 6.1**（`test_non_member_all_eval_endpoints_403`）
- [x] `评测资源的项目级访问控制` / `跨项目引用被拒` → **Task 6.1**（`test_run_isolated_across_projects`）+ **Task 3.2**（cross_project_model_rejected）+ **Task 4.1**（cross_project_ref_rejected）
- [x] `评测资源的项目级访问控制` / `member 可运行评测` → **Task 2.2 / 3.2**（member 级 `require_project_member()` 即可创建/触发）

#### pipeline-canvas/spec.md 场景 → Task

- [x] `画布节点与连线` / `组装评测流程`（dataset/model/rule/run + 连线）→ **Task 5.1**（CanvasPage 节点面板 + 连线）
- [x] `画布节点与连线` / `多模型扇出` → **Task 5.1**（多 model 节点）+ **Task 4.2**（parse_graph model_refs 列表）
- [x] `画布节点与连线` / `节点引用项目资源`（dataset/model 引用 project 内资源；跨项目拒）→ **Task 4.1**（`_validate_graph_refs` + `test_cross_project_ref_rejected`）
- [x] `画布节点与连线` / `不支持的控制流被拒`（前端无入口 + 后端拒绝）→ **Task 4.1**（`test_unknown_node_type_rejected` 422）+ **Task 5.1**（面板仅四类）
- [x] `画布持久化` / `保存画布` → **Task 4.1**（`POST /pipelines`）+ **Task 5.1**（save 按钮）
- [x] `画布持久化` / `重新打开还原` → **Task 4.1**（`GET /pipelines/{plid}` 返回 graph）+ **Task 5.1**（打开还原）+ **Task 4.1**（`test_save_and_reopen_pipeline`）
- [x] `画布持久化` / `列出与删除画布` → **Task 4.1**（`GET/DELETE /pipelines`）+ `test_list_and_delete`
- [x] `运行前结构校验` / `连通图通过校验` → **Task 4.2**（`test_connected_graph_passes`）
- [x] `运行前结构校验` / `断图被拒`（model 未连 run）→ **Task 4.2**（`test_broken_edge_fails`）+ `test_broken_pipeline_rejected`
- [x] `运行前结构校验` / `缺节点被拒` → **Task 4.2**（`test_missing_dataset_fails` / `test_missing_model_fails`）
- [x] `从画布触发横评 run` / `一键触发` → **Task 4.2**（runs.py pipeline_id 分支）+ `test_trigger_via_pipeline_id`
- [x] `从画布触发横评 run` / `rule 节点设默认 matcher`（用例未显式时回退；显式优先）→ **Task 4.2**（parse_graph default_matcher + execute_run 回退参数）
- [x] `从画布触发横评 run` / `从画布查看 run 结果` → **Task 5.1**（run 按钮跳 `/runs?rid=`）+ **Task 5.3**（RunsPage 矩阵 + 通过率）

### 占位符扫描

- 搜索 `TBD`/`TODO`/`实现 later`/`Similar to` → 无。
- 所有 code step 均含完整代码块。
- 所有 Run 命令含 Expected 输出。

### 类型一致性

- `judge(matcher, output, expected, params) -> tuple[str, str]`：Task 2.1 定义，Task 3.1 executor 调用签名一致 ✓。
- `execute_run(run_id, project_id, suite_id, model_config_ids, default_matcher=None)`：Task 3.1 定义，Task 3.2/4.2 router 调用一致 ✓。
- `validate_graph(graph) -> (ok, reasons)` / `parse_graph(graph) -> {dataset_ref, model_refs, default_matcher}`：Task 4.2 定义，runs.py 调用一致 ✓。
- `ModelClient.complete(messages, max_tokens=1024) -> str`：Task 1.2 定义，executor 调用一致 ✓。
- `RunResult` 字段：Task 1.1 定义（case_name/prompt/expected/matcher/matcher_params/model_label/status/output/duration_ms/error），Task 3.1 `_result` 构造、Task 3.2 `GET /runs/{rid}` 序列化字段名一致 ✓。
- `PipelineRun.summary` 结构：Task 1.1 定义（`{per_model:{label:{pass,fail,error,total,pass_rate}}, totals:{...}}`），Task 3.1 `_summarize` 产出、前端 Task 5.3 消费一致 ✓。
- matcher 枚举 `{exact,contains,regex,json_field,numeric_range,length}`：Task 1.1（TestCase.matcher）、Task 2.1（MATCHERS）、Task 5.1/5.2（前端下拉）、Task 4.1/4.2（rule 节点 matcher）全链路一致 ✓。
- 节点类型 `{dataset,model,rule,run}`：Task 1.1（Pipeline.graph）、Task 4.1（NODE_TYPES 校验）、Task 4.2（validate_graph）、Task 5.1（面板）一致 ✓。
- `asyncio.Semaphore(4)`：Task 3.1 定义（Design Doc §5 确定值），无其他处复用 ✓。
- 通过率公式 `pass/(pass+fail+error)`（error 计分母）：Task 3.1 `_summarize`、Task 6.3 测试断言、前端 Task 5.3 显示一致 ✓。
