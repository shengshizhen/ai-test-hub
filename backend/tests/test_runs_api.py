"""PipelineRun HTTP API 测试（Task 3.2）：触发 / 轮询 / 矩阵 / 通过率 + RBAC。

fake provider：monkeypatch ``_OpenAICompatClient.complete`` 控控行为，避免真调用 LLM。
后台执行经 ``asyncio.create_task`` 派发——httpx ASGITransport 不用 TaskGroup 包请求，
故请求内创建的任务在请求返回后继续存活于测试事件循环，前端轮询 ``GET /runs/{rid}``
能看到 status 推进 pending→running→done。

覆盖（对齐 Design Doc §8 runs、test-evaluation spec）：
  1. inline 触发立即返回 pending + run_id；
  2. 轮询到 done，矩阵格含 status/output/matcher/duration_ms，summary 通过率正确；
  3. 多模型横评：每 (case, model) 一格，summary per_model 分别给出通过率；
  4. error 格：provider 报错 → 该格 status=error 且记 error 文本，仍 done；
  5. 抗枚举：非成员 / 跨项目 / 不存在的 run → 同一 403「禁止访问」，字节级不可区分；
  6. 跨项目 model_config 引用被拒（403 抗枚举，不泄露存在性）；
  7. 跨项目 suite 引用被拒（403 抗枚举）；
  8. 列表轻量（不含 results）。
"""
import asyncio

import pytest

pytestmark = pytest.mark.asyncio


async def _seed(client, n_models=1, n_cases=1, uname="owner"):
    """造项目 + 1 用例集（n_cases 用例）+ N 模型配置（无 secret，fake provider 不真调用）。

    经 HTTP 注册/登录/建项目以复用项目作用域校验链路；suite/cases/models 直写库
    （无 router 强约束）。返回 (pid, suite_id, cfg_ids)。
    """
    from app.db import session as dbs
    from app.db.models import ModelConfig, TestCase, TestSuite

    await client.post("/api/auth/register", json={"username": uname, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": uname, "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S")
        db.add(s)
        await db.flush()
        for i in range(n_cases):
            db.add(TestCase(
                suite_id=s.id, name=f"c{i}", prompt=f"p{i}",
                expected="ok", matcher="exact", position=i,
            ))
        cfg_ids = []
        for i in range(n_models):
            c = ModelConfig(project_id=pid, provider="openai",
                            model=f"m{i}", secret_id=None)
            db.add(c)
            await db.flush()
            cfg_ids.append(c.id)
        await db.commit()
        return pid, s.id, cfg_ids


def _patch_complete_ok(monkeypatch):
    async def fake_complete(self, messages, max_tokens=1024):
        return "ok"
    monkeypatch.setattr(
        "app.services.provider._OpenAICompatClient.complete", fake_complete
    )


async def _poll_to_done(client, pid, rid, timeout_s=5.0):
    """轮询 GET /runs/{rid} 直到 done，返回最终 body。超时则返回最后一次 body。"""
    body = {}
    deadline = asyncio.get_event_loop().time() + timeout_s
    while asyncio.get_event_loop().time() < deadline:
        body = (await client.get(f"/api/projects/{pid}/runs/{rid}")).json()
        if body.get("status") == "done":
            return body
        await asyncio.sleep(0.05)
    return body


# ============================ 触发 + 轮询 + 矩阵 ============================


async def test_trigger_run_returns_pending(client, monkeypatch):
    """inline 触发 → 201，body {run_id, status:"pending"}；立即返回不阻塞。"""
    pid, sid, cfg_ids = await _seed(client)
    _patch_complete_ok(monkeypatch)

    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": sid, "model_config_ids": cfg_ids},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "pending"
    assert isinstance(body["run_id"], int)


async def test_poll_to_done_with_matrix(client, monkeypatch):
    """轮询到 done；矩阵 1 格 status=pass/output=ok/matcher=exact/duration_ms；
    summary per_model.m0.pass_rate == 1.0。"""
    pid, sid, cfg_ids = await _seed(client)
    _patch_complete_ok(monkeypatch)

    rid = (await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": sid, "model_config_ids": cfg_ids},
    )).json()["run_id"]

    body = await _poll_to_done(client, pid, rid)
    assert body["status"] == "done", body
    assert len(body["results"]) == 1
    cell = body["results"][0]
    assert cell["status"] == "pass"
    assert cell["output"] == "ok"
    assert cell["matcher"] == "exact"
    assert cell["expected"] == "ok"
    assert isinstance(cell["duration_ms"], int) and cell["duration_ms"] >= 0
    assert body["summary"]["per_model"]["m0"]["pass_rate"] == 1.0
    assert body["summary"]["totals"]["total"] == 1


async def test_multi_model_matrix(client, monkeypatch):
    """2 模型 × 2 用例 → 4 格；fake 全 "ok" → 全 pass；per_model 各 1.0。"""
    pid, sid, cfg_ids = await _seed(client, n_models=2, n_cases=2)
    _patch_complete_ok(monkeypatch)

    rid = (await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": sid, "model_config_ids": cfg_ids},
    )).json()["run_id"]

    body = await _poll_to_done(client, pid, rid)
    assert body["status"] == "done"
    assert len(body["results"]) == 4
    labels = {r["model_label"] for r in body["results"]}
    assert labels == {"m0", "m1"}
    for r in body["results"]:
        assert r["status"] == "pass"
    assert body["summary"]["per_model"]["m0"]["pass_rate"] == 1.0
    assert body["summary"]["per_model"]["m1"]["pass_rate"] == 1.0
    assert body["summary"]["totals"]["total"] == 4


async def test_error_cell_recorded(client, monkeypatch):
    """provider 报错 → 该格 status=error 且记 error 文本；run 仍 done。"""
    from app.services.provider import ProviderError

    pid, sid, cfg_ids = await _seed(client)

    async def fake_complete(self, messages, max_tokens=1024):
        raise ProviderError("boom")
    monkeypatch.setattr(
        "app.services.provider._OpenAICompatClient.complete", fake_complete
    )

    rid = (await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": sid, "model_config_ids": cfg_ids},
    )).json()["run_id"]

    body = await _poll_to_done(client, pid, rid)
    assert body["status"] == "done"
    assert len(body["results"]) == 1
    cell = body["results"][0]
    assert cell["status"] == "error"
    assert cell["error"]   # 非空错误文本
    # error 计入通过率分母 → pass_rate=0.0
    assert body["summary"]["per_model"]["m0"]["pass_rate"] == 0.0


# ============================ 列表 ============================


async def test_list_runs_lightweight(client, monkeypatch):
    """GET /runs 列表：含 id/status/started_at/finished_at，**不含** results/summary。"""
    pid, sid, cfg_ids = await _seed(client)
    _patch_complete_ok(monkeypatch)

    rid = (await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": sid, "model_config_ids": cfg_ids},
    )).json()["run_id"]
    # 等后台完成（避免列表读到 pending/running 的瞬态）
    await _poll_to_done(client, pid, rid)

    r = await client.get(f"/api/projects/{pid}/runs")
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1
    item = items[0]
    assert item["id"] == rid
    assert item["status"] == "done"
    assert "started_at" in item
    assert "finished_at" in item
    # 列表轻量：不回 results / summary / 矩阵
    assert "results" not in item
    assert "summary" not in item


# ============================ RBAC / 抗枚举 ============================


async def test_non_member_forbidden(client, monkeypatch):
    """非成员访问本项目 runs → 403「禁止访问」。"""
    pid, sid, cfg_ids = await _seed(client)
    _patch_complete_ok(monkeypatch)
    # 另一用户登录（非成员）
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})

    # 列表
    assert (await client.get(f"/api/projects/{pid}/runs")).status_code == 403
    # 触发
    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": sid, "model_config_ids": cfg_ids},
    )
    assert r.status_code == 403


async def test_cross_project_run_403_indistinguishable(client, monkeypatch):
    """跨项目访问他项目的 run_id → 403「禁止访问」，与项目不存在/非成员不可区分。

    断言：三种情况（他项目 run / 不存在 run / 非成员）返回字节级一致——同状态码 + 同 detail。
    """
    _patch_complete_ok(monkeypatch)
    # 用户在 P1 建 run
    pid1, sid1, cfg1 = await _seed(client)
    rid1 = (await client.post(
        f"/api/projects/{pid1}/runs",
        json={"suite_id": sid1, "model_config_ids": cfg1},
    )).json()["run_id"]
    await _poll_to_done(client, pid1, rid1)

    # 同一用户再建 P2（成为 owner）
    pid2 = (await client.post("/api/projects", json={"name": "P2"})).json()["id"]

    # 用 P2 的项目作用域去读 P1 的 run → 抗枚举 403
    r_cross = await client.get(f"/api/projects/{pid2}/runs/{rid1}")
    # 不存在的 run（在 P2 作用域内）
    r_missing = await client.get(f"/api/projects/{pid2}/runs/999999")
    # 非成员读 P1（注销后换号）
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})
    r_nonmember = await client.get(f"/api/projects/{pid1}/runs/{rid1}")

    for r in (r_cross, r_missing, r_nonmember):
        assert r.status_code == 403
        assert r.json()["detail"] == "禁止访问"


async def test_cross_project_model_config_rejected(client, monkeypatch):
    """跨项目/不存在的 model_config_id → 403 抗枚举（不泄露存在性）。"""
    _patch_complete_ok(monkeypatch)
    pid, sid, cfg_ids = await _seed(client)
    # 不存在（或属他项目）的 model id
    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": sid, "model_config_ids": [999999]},
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "禁止访问"


async def test_cross_project_suite_rejected(client, monkeypatch):
    """跨项目/不存在的 suite_id → 403 抗枚举。"""
    _patch_complete_ok(monkeypatch)
    pid, _sid, cfg_ids = await _seed(client)
    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": 999999, "model_config_ids": cfg_ids},
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "禁止访问"


async def test_empty_model_configs_rejected(client, monkeypatch):
    """空 model_config_ids → 拒绝（Pydantic min_length=1 → 422，非抗枚举语义）。"""
    pid, sid, _cfg_ids = await _seed(client)
    _patch_complete_ok(monkeypatch)
    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": sid, "model_config_ids": []},
    )
    # 422 = Pydantic 模型校验（FastAPI 标准行为）；非 403 抗枚举
    assert r.status_code == 422


# ============================ Task 4.2：从画布触发 run ============================


def _canvas_graph(suite_id, config_id, matcher="exact"):
    """合法连通画布：dataset → model → run（+ rule 节点设 default_matcher）。

    节点带 position（满足 pipelines router GraphNode 强制字段），可经 HTTP 创建。
    """
    return {
        "nodes": [
            {"id": "d1", "type": "dataset", "position": {"x": 0, "y": 0},
             "data": {"ref_id": suite_id}},
            {"id": "m1", "type": "model", "position": {"x": 200, "y": 0},
             "data": {"ref_id": config_id}},
            {"id": "r1", "type": "rule", "position": {"x": 400, "y": 0},
             "data": {"matcher": matcher}},
            {"id": "run1", "type": "run", "position": {"x": 600, "y": 0}, "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d1", "target": "m1"},
            {"id": "e2", "source": "m1", "target": "run1"},
        ],
    }


async def _create_pipeline_via_http(client, pid, graph, name="PL"):
    """经 HTTP 创建 pipeline（过 router ref 校验），返回 plid。"""
    r = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": name, "graph": graph},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def test_trigger_via_pipeline_id(client, monkeypatch):
    """pipeline_id 触发 run：合法连通图 → 201 + 轮询到 done + 矩阵 1 格。

    rule 节点 default_matcher="exact" 透传给 execute_run；用例自带 matcher 也为 exact。
    """
    pid, sid, cfg_ids = await _seed(client)
    _patch_complete_ok(monkeypatch)
    plid = await _create_pipeline_via_http(client, pid, _canvas_graph(sid, cfg_ids[0]))

    r = await client.post(f"/api/projects/{pid}/runs", json={"pipeline_id": plid})
    assert r.status_code == 201, r.text
    rid = r.json()["run_id"]
    assert r.json()["status"] == "pending"

    body = await _poll_to_done(client, pid, rid)
    assert body["status"] == "done", body
    assert len(body["results"]) == 1
    assert body["results"][0]["status"] == "pass"
    # pipeline_id 触发的 run 记录 pipeline_id 关联
    assert body["pipeline_id"] == plid


async def test_trigger_via_pipeline_id_multi_model(client, monkeypatch):
    """pipeline_id 触发：多 model 节点扇出 → 矩阵 N 格。"""
    pid, sid, cfg_ids = await _seed(client, n_models=2)
    _patch_complete_ok(monkeypatch)
    g = _canvas_graph(sid, cfg_ids[0])
    # 加第二个 model 节点 + 边
    g["nodes"].append({
        "id": "m2", "type": "model", "position": {"x": 200, "y": 100},
        "data": {"ref_id": cfg_ids[1]},
    })
    g["edges"].append({"id": "e3", "source": "d1", "target": "m2"})
    g["edges"].append({"id": "e4", "source": "m2", "target": "run1"})
    plid = await _create_pipeline_via_http(client, pid, g)

    r = await client.post(f"/api/projects/{pid}/runs", json={"pipeline_id": plid})
    assert r.status_code == 201
    rid = r.json()["run_id"]
    body = await _poll_to_done(client, pid, rid)
    assert body["status"] == "done"
    assert len(body["results"]) == 2  # 2 model × 1 case
    labels = {cell["model_label"] for cell in body["results"]}
    assert labels == {"m0", "m1"}


async def test_broken_pipeline_rejected_400(client):
    """断图（无连线）→ 400，detail 含画布校验提示，不启动 run。

    绕过 router 直接入库断图（router 会拒断图之外的，但能存无连线图）。
    """
    from app.db import session as dbs
    from app.services import pipeline_repository as pl_repo

    pid, sid, cfg_ids = await _seed(client)
    broken = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": sid}},
            {"id": "m", "type": "model", "data": {"ref_id": cfg_ids[0]}},
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [],  # 无连线 → 不连通
    }
    async with dbs.SessionLocal() as db:
        pl = await pl_repo.create_pipeline(db, project_id=pid, name="B", graph=broken)
        plid = pl.id

    r = await client.post(f"/api/projects/{pid}/runs", json={"pipeline_id": plid})
    assert r.status_code == 400
    assert "校验" in r.json()["detail"] or "连通" in r.json()["detail"]


async def test_unknown_node_type_pipeline_rejected_400(client):
    """图含未知 node.type → 400 校验失败。"""
    from app.db import session as dbs
    from app.services import pipeline_repository as pl_repo

    pid, sid, cfg_ids = await _seed(client)
    g = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": sid}},
            {"id": "m", "type": "model", "data": {"ref_id": cfg_ids[0]}},
            {"id": "run", "type": "run", "data": {}},
            {"id": "x", "type": "loop", "data": {}},  # 未知类型
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m"},
            {"id": "e2", "source": "m", "target": "run"},
        ],
    }
    async with dbs.SessionLocal() as db:
        pl = await pl_repo.create_pipeline(db, project_id=pid, name="U", graph=g)
        plid = pl.id

    r = await client.post(f"/api/projects/{pid}/runs", json={"pipeline_id": plid})
    assert r.status_code == 400


async def test_pipeline_and_inline_mutually_exclusive_422(client, monkeypatch):
    """同时给 pipeline_id + inline {suite_id, model_config_ids} → 422（互斥校验）。"""
    pid, sid, cfg_ids = await _seed(client)
    _patch_complete_ok(monkeypatch)
    plid = await _create_pipeline_via_http(client, pid, _canvas_graph(sid, cfg_ids[0]))

    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"pipeline_id": plid, "suite_id": sid, "model_config_ids": cfg_ids},
    )
    assert r.status_code == 422  # Pydantic model_validator 拒


async def test_neither_pipeline_nor_inline_rejected_422(client):
    """既不给 pipeline_id 也不给 inline → 422（二选一必填）。"""
    pid, _sid, _cfg_ids = await _seed(client)
    r = await client.post(f"/api/projects/{pid}/runs", json={})
    assert r.status_code == 422


async def test_pipeline_id_form_does_not_break_inline(client, monkeypatch):
    """回归保护：pipeline_id 形态存在后，inline 形态仍正常工作（向后兼容）。"""
    pid, sid, cfg_ids = await _seed(client)
    _patch_complete_ok(monkeypatch)
    # inline 触发（不带 pipeline_id）
    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": sid, "model_config_ids": cfg_ids},
    )
    assert r.status_code == 201
    rid = r.json()["run_id"]
    body = await _poll_to_done(client, pid, rid)
    assert body["status"] == "done"
    assert body["pipeline_id"] is None  # inline 触发的 run 不关联 pipeline


async def test_cross_project_pipeline_id_403(client, monkeypatch):
    """他项目 / 不存在的 pipeline_id → 403 抗枚举（与「禁止访问」一致）。"""
    pid, sid, cfg_ids = await _seed(client)
    _patch_complete_ok(monkeypatch)
    # 不存在的 pipeline_id
    r = await client.post(f"/api/projects/{pid}/runs", json={"pipeline_id": 999999})
    assert r.status_code == 403
    assert r.json()["detail"] == "禁止访问"


async def test_cross_project_pipeline_ref_rejected_403(client, monkeypatch):
    """画布节点 ref 被篡改为他项目资源（绕过 router 直写入库）→ parse_graph 抗枚举 403。

    场景：P1 的 suite/config 被画布引用，但 pipeline 属 P2（用 P2 作用域触发）。
    parse_graph 在 P2 作用域内查不到 P1 的 suite → 抗枚举拒绝。
    """
    from app.db import session as dbs
    from app.db.models import TestCase, TestSuite
    from app.services import pipeline_repository as pl_repo

    _patch_complete_ok(monkeypatch)
    # 用户在 P1 造 suite
    pid1, _sid1, _cfg1 = await _seed(client, uname="owner1")
    # 同用户在 P2 造项目
    pid2 = (await client.post("/api/projects", json={"name": "P2"})).json()["id"]

    # 取 P1 的一个 suite（直接查库拿 id）
    async with dbs.SessionLocal() as db:
        s1 = TestSuite(project_id=pid1, name="S1")
        db.add(s1)
        await db.flush()
        db.add(TestCase(
            suite_id=s1.id, name="c0", prompt="p0",
            expected="ok", matcher="exact", position=0,
        ))
        await db.commit()
        suite1_id = s1.id

    # 在 P2 作用域造一个 pipeline，graph 里 dataset.ref_id 指向 P1 的 suite
    # （直写 DB 绕过 router 的 ref 校验，模拟篡改/跨项目泄漏场景）
    tampered = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": suite1_id}},
            {"id": "m", "type": "model", "data": {"ref_id": 999999}},
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m"},
            {"id": "e2", "source": "m", "target": "run"},
        ],
    }
    async with dbs.SessionLocal() as db:
        pl = await pl_repo.create_pipeline(db, project_id=pid2, name="tampered", graph=tampered)
        plid = pl.id

    # 用 P2 作用域触发 → parse_graph 发现 dataset.ref_id 不属 P2 → 抗枚举 403
    r = await client.post(f"/api/projects/{pid2}/runs", json={"pipeline_id": plid})
    assert r.status_code == 403
    assert r.json()["detail"] == "禁止访问"


async def test_workflow_execute_records_per_node_skill_usage(client, monkeypatch):
    from sqlalchemy import select
    from app.db import session as dbs
    from app.db.models import ModelConfig, PipelineRun, ProjectMember, SkillInvocation

    pid, suite_id, cfg_ids = await _seed(client, uname="wf_exec_owner")
    async with dbs.SessionLocal() as db:
        db.add(
            ModelConfig(
                project_id=pid,
                provider="openai",
                model="default",
                secret_id=None,
                is_default=True,
            )
        )
        run = PipelineRun(
            project_id=pid,
            suite_id=suite_id,
            model_config_ids=cfg_ids,
            status="pending",
        )
        db.add(run)
        await db.commit()
        rid = run.id

    async def fake_execute_workflow(**kwargs):
        yield {"kind": "node_start", "node_id": "analyze", "node_name": "需求分析"}
        yield {"kind": "node_end", "node_id": "analyze", "output": "分析输出"}
        yield {"kind": "done", "full_output": "分析输出"}

    monkeypatch.setattr(
        "app.routers.runs.execute_workflow",
        fake_execute_workflow,
    )

    response = await client.post(
        f"/api/projects/{pid}/runs/{rid}/workflow-execute",
        json={
            "content": "执行",
            "nodes": [{
                "id": "analyze",
                "type": "requirement-analysis",
                "data": {"label": "需求分析", "skill": "requirement-analysis"},
            }],
            "edges": [],
        },
    )
    assert response.status_code == 200, response.text
    retry_response = await client.post(
        f"/api/projects/{pid}/runs/{rid}/workflow-execute",
        json={
            "content": "再次执行",
            "nodes": [{
                "id": "analyze",
                "type": "requirement-analysis",
                "data": {"label": "需求分析", "skill": "requirement-analysis"},
            }],
            "edges": [],
        },
    )
    assert retry_response.status_code == 200, retry_response.text

    async with dbs.SessionLocal() as db:
        member = (
            await db.execute(
                select(ProjectMember).where(ProjectMember.project_id == pid)
            )
        ).scalar_one()
        invocations = (
            await db.execute(
                select(SkillInvocation).order_by(SkillInvocation.attempt_no)
            )
        ).scalars().all()
        invocation = invocations[0]
    assert invocation.project_id == pid
    assert invocation.skill_name == "requirement-analysis"
    assert invocation.skill_source == "project"
    assert invocation.caller_type == "user"
    assert invocation.invocation_kind == "workflow"
    assert invocation.source_module == "pipeline"
    assert invocation.pipeline_run_id == rid
    assert invocation.business_key == f"workflow:{rid}:node:analyze"
    assert invocation.user_id == member.user_id
    assert invocation.status == "succeeded"
    assert [row.attempt_no for row in invocations] == [1, 2]


async def test_workflow_execute_marks_active_skill_cancelled(client, monkeypatch):
    from sqlalchemy import select
    from app.db import session as dbs
    from app.db.models import ModelConfig, PipelineRun, SkillInvocation

    pid, suite_id, cfg_ids = await _seed(client, uname="wf_cancel_owner")
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="default", is_default=True))
        run = PipelineRun(project_id=pid, suite_id=suite_id, model_config_ids=cfg_ids, status="pending")
        db.add(run)
        await db.commit()
        rid = run.id

    async def cancelled_workflow(**_kwargs):
        yield {"kind": "node_start", "node_id": "analyze", "node_name": "需求分析"}
        raise asyncio.CancelledError("client disconnected")

    monkeypatch.setattr("app.routers.runs.execute_workflow", cancelled_workflow)

    await client.post(
        f"/api/projects/{pid}/runs/{rid}/workflow-execute",
        json={
            "content": "执行",
            "nodes": [{"id": "analyze", "data": {"skill": "requirement-analysis"}}],
            "edges": [],
        },
    )

    async with dbs.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
    assert invocation.status == "cancelled"
    assert invocation.error_message == "client disconnected"
