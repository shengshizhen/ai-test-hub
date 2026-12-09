"""Requirement-Pipeline 绑定/解绑/触发 Run/历史/pending_defects/progress 测试。

覆盖：
  1. Pipeline bind/unbind/rebind + 跨项目/不存在/非成员 错误路径
  2. 需求触发 Run（requirement_id 写入 + 未绑定/跨项目 错误路径）
  3. 需求 Run 历史（倒序、空列表、非成员）
  4. pending_defects 准确性（单项目、多项目聚合、无 run 项目贡献 0）
  5. Project.progress 自动同步（run 完成后更新、初始值 0）
  6. Pipeline 删除守卫（绑定阻断 409、解绑后成功删除）

测试模式：httpx ASGITransport 直连 FastAPI app；
         每个测试由 autouse temp_db 提供独立 SQLite；
         登录 + 建项目经 HTTP，种子数据直写库或经 HTTP。
"""
import asyncio

import pytest

pytestmark = pytest.mark.asyncio


# ============================ 通用种子 / helper ============================


async def _register_login(client, uname):
    """注册 + 登录；cookie 保留在 client.cookies。"""
    r = await client.post(
        "/api/auth/register", json={"username": uname, "password": "secret123"}
    )
    # Register may return 201 (new) or 200/409 (already exists from another test)
    assert r.status_code in (200, 201, 409), f"register failed: {r.status_code} {r.text}"
    r = await client.post(
        "/api/auth/login", json={"username": uname, "password": "secret123"}
    )
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"


async def _make_project(client, name="P"):
    """以当前登录用户创建项目，返回 pid。"""
    return (await client.post("/api/projects", json={"name": name})).json()["id"]


async def _seed_eval_resources(client, pid, *, n_cases=1, n_models=1):
    """在项目 pid 下直写库造 suite + cases + ModelConfig，并经 HTTP 建 pipeline。

    返回 (suite_id, case_ids, config_ids, pipeline_id)。
    """
    from app.db import session as dbs
    from app.db.models import ModelConfig, TestCase, TestSuite

    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S")
        db.add(s)
        await db.flush()
        case_ids = []
        for i in range(n_cases):
            c = TestCase(
                suite_id=s.id,
                name=f"c{i}",
                prompt=f"p{i}",
                expected="ok",
                matcher="exact",
                position=i,
            )
            db.add(c)
            await db.flush()
            case_ids.append(c.id)
        cfg_ids = []
        for i in range(n_models):
            cfg = ModelConfig(
                project_id=pid,
                provider="openai",
                model=f"m{i}",
                secret_id=None,
            )
            db.add(cfg)
            await db.flush()
            cfg_ids.append(cfg.id)
        await db.commit()
        sid = s.id

    graph = {
        "nodes": [
            {
                "id": "d",
                "type": "dataset",
                "position": {"x": 0, "y": 0},
                "data": {"ref_id": sid},
            },
            {
                "id": "m",
                "type": "model",
                "position": {"x": 200, "y": 0},
                "data": {"ref_id": cfg_ids[0]},
            },
            {
                "id": "run",
                "type": "run",
                "position": {"x": 400, "y": 0},
                "data": {},
            },
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m"},
            {"id": "e2", "source": "m", "target": "run"},
        ],
    }
    pl = (
        await client.post(
            f"/api/projects/{pid}/pipelines",
            json={"name": "PL", "graph": graph},
        )
    ).json()
    return sid, case_ids, cfg_ids, pl["id"]


async def _create_requirement(client, pid, title="R1"):
    """经 HTTP 创建需求，返回 JSON body（含 id）。"""
    return (
        await client.post(
            f"/api/projects/{pid}/requirements",
            json={
                "title": title,
                "priority": "中",
                "status": "待处理",
                "manager": "tester",
            },
        )
    ).json()


def _patch_complete_ok(monkeypatch):
    """monkeypatch provider 返回固定 "ok"（匹配 exact matcher → 全 pass）。"""

    async def fake_complete(self, messages, max_tokens=1024):
        return "ok"

    monkeypatch.setattr(
        "app.services.provider._OpenAICompatClient.complete", fake_complete
    )


async def _poll_to_done(client, pid, rid, timeout_s=8.0):
    """轮询 GET /runs/{rid} 直到 done，超时返回最后一次 body。"""
    body = {}
    deadline = asyncio.get_event_loop().time() + timeout_s
    while asyncio.get_event_loop().time() < deadline:
        body = (await client.get(f"/api/projects/{pid}/runs/{rid}")).json()
        if body.get("status") == "done":
            return body
        await asyncio.sleep(0.1)
    return body


# ============================ 3.1 绑定/解绑 ============================


class TestBindPipeline:
    """PUT /api/projects/{pid}/requirements/{rid}/pipeline"""

    async def test_bind_pipeline_success(self, client):
        """正常绑定：PUT pipeline → RequirementOut 包含 pipeline_id 和 pipeline_name。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)

        r = await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["pipeline_id"] == plid
        assert data["pipeline_name"] == "PL"

    async def test_rebind_pipeline(self, client):
        """更换绑定：PUT 新 pipeline → 覆盖旧 pipeline_id。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid1 = await _seed_eval_resources(client, pid)

        # Create second pipeline
        pl2 = (
            await client.post(
                f"/api/projects/{pid}/pipelines",
                json={"name": "PL2", "graph": {"nodes": [], "edges": []}},
            )
        ).json()
        req = await _create_requirement(client, pid)

        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid1},
        )
        rebound = await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": pl2["id"]},
        )
        assert rebound.status_code == 200, rebound.text
        detail = await client.get(
            f"/api/projects/{pid}/requirements/{req['id']}"
        )
        assert detail.json()["pipeline_id"] == pl2["id"]

    async def test_bind_cross_project_pipeline_404(self, client):
        """跨项目绑定 → 404（Pipeline 不存在于本 project 作用域）。"""
        await _register_login(client, "u01")
        pidA = await _make_project(client, "PA")
        pidB = await _make_project(client, "PB")
        _sid, _cids, _cids, plidA = await _seed_eval_resources(client, pidA)
        req = await _create_requirement(client, pidB)

        r = await client.put(
            f"/api/projects/{pidB}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plidA},
        )
        assert r.status_code == 404, (
            f"cross-project bind should 404, got {r.status_code}"
        )

    async def test_bind_nonexistent_pipeline_404(self, client):
        """绑定不存在的 Pipeline → 404。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        req = await _create_requirement(client, pid)

        r = await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": 99999},
        )
        assert r.status_code == 404

    async def test_bind_requirement_not_in_project_403(self, client):
        """绑定需求不属于本 project（用 B 的 pid 访问 A 的 rid）→ 403。"""
        await _register_login(client, "u01")
        pidA = await _make_project(client, "PA")
        pidB = await _make_project(client, "PB")
        _sid, _cids, _cids, plidB = await _seed_eval_resources(client, pidB)
        reqA = await _create_requirement(client, pidA)

        r = await client.put(
            f"/api/projects/{pidB}/requirements/{reqA['id']}/pipeline",
            json={"pipeline_id": plidB},
        )
        assert r.status_code == 403
        assert r.json()["detail"] == "禁止访问"

    async def test_non_member_cannot_bind_403(self, client):
        """非成员尝试绑定 → 403。"""
        await _register_login(client, "owner")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)

        # Switch to non-member
        await _register_login(client, "outsider")
        r = await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )
        assert r.status_code == 403
        assert r.json()["detail"] == "禁止访问"


class TestUnbindPipeline:
    """DELETE /api/projects/{pid}/requirements/{rid}/pipeline"""

    async def test_unbind_pipeline_idempotent(self, client):
        """解绑幂等：DELETE pipeline → 204；再 DELETE 也 204。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)

        # Bind first
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )
        # Unbind
        r1 = await client.delete(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline"
        )
        assert r1.status_code == 204
        # Idempotent unbind
        r2 = await client.delete(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline"
        )
        assert r2.status_code == 204

        # Verify pipeline_id is null
        detail = await client.get(
            f"/api/projects/{pid}/requirements/{req['id']}"
        )
        assert detail.json()["pipeline_id"] is None

    async def test_non_member_cannot_unbind_403(self, client):
        """非成员尝试解绑 → 403。"""
        await _register_login(client, "owner")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )

        # Switch to non-member
        await _register_login(client, "outsider")
        r = await client.delete(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline"
        )
        assert r.status_code == 403
        assert r.json()["detail"] == "禁止访问"


# ============================ 3.1b 阶段关联 ============================


class TestStagePipelineAssociations:
    """PUT /api/projects/{pid}/requirements/{rid}/stage-pipelines"""

    async def test_save_stage_pipeline_associations_and_reload(self, client):
        """保存阶段关联后，GET requirement 能回显 stage_pipeline_ids 和名称。"""
        await _register_login(client, "stage_owner")
        pid = await _make_project(client)
        _sid, _case_ids, _cfg_ids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)

        r = await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/stage-pipelines",
            json={"stage_pipeline_ids": {"analyze": plid}},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["stage_pipeline_ids"] == {"analyze": plid}
        assert body["stage_pipeline_names"] == {"analyze": "PL"}
        assert body["pipeline_status"] == "待执行"

        detail = await client.get(
            f"/api/projects/{pid}/requirements/{req['id']}"
        )
        assert detail.status_code == 200, detail.text
        assert detail.json()["stage_pipeline_ids"] == {"analyze": plid}
        assert detail.json()["stage_pipeline_names"] == {"analyze": "PL"}

    async def test_save_stage_pipeline_rejects_unknown_stage(self, client):
        """未知阶段 id → 422。"""
        await _register_login(client, "stage_owner")
        pid = await _make_project(client)
        _sid, _case_ids, _cfg_ids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)

        r = await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/stage-pipelines",
            json={"stage_pipeline_ids": {"unknown": plid}},
        )
        assert r.status_code == 422, r.text


# ============================ 3.2 需求触发 Run ============================


class TestRequirementTriggeredRun:
    """POST /api/projects/{pid}/runs with requirement_id"""

    async def test_trigger_run_from_requirement(self, client, monkeypatch):
        """从需求触发 Run：POST {requirement_id} → Run 成功创建，requirement_id 正确写入。"""
        _patch_complete_ok(monkeypatch)
        await _register_login(client, "u01")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)

        # Bind pipeline
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )

        # Trigger run
        r = await client.post(
            f"/api/projects/{pid}/runs",
            json={"requirement_id": req["id"]},
        )
        assert r.status_code == 201, r.text
        run_id = r.json()["run_id"]

        # Poll to done and verify requirement_id on run
        detail = await _poll_to_done(client, pid, run_id)
        assert detail["status"] == "done", detail
        assert detail["requirement_id"] == req["id"]

    async def test_trigger_run_unbound_requirement_400(self, client):
        """未绑定 Pipeline 的需求触发 Run → 400。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        _sid, _cids, _cids, _plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)

        r = await client.post(
            f"/api/projects/{pid}/runs",
            json={"requirement_id": req["id"]},
        )
        assert r.status_code == 400
        assert "未绑定流水线" in r.text

    async def test_trigger_run_requirement_cross_project_403(self, client):
        """跨项目需求触发 Run → 403。"""
        await _register_login(client, "u01")
        pidA = await _make_project(client, "PA")
        pidB = await _make_project(client, "PB")
        _sid, _cids, _cids, _plidB = await _seed_eval_resources(client, pidB)
        reqA = await _create_requirement(client, pidA)

        r = await client.post(
            f"/api/projects/{pidB}/runs",
            json={"requirement_id": reqA["id"]},
        )
        assert r.status_code == 403
        assert r.json()["detail"] == "禁止访问"


class TestRequirementStageExecution:
    """POST /api/projects/{pid}/requirements/{rid}/execute"""

    async def test_execute_rejects_missing_stages_without_confirmation(self, client):
        """存在未关联阶段且 skip_missing=false → 400 并返回缺失阶段。"""
        await _register_login(client, "stage_exec")
        pid = await _make_project(client)
        _sid, _case_ids, _cfg_ids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/stage-pipelines",
            json={"stage_pipeline_ids": {"analyze": plid}},
        )

        r = await client.post(
            f"/api/projects/{pid}/requirements/{req['id']}/execute",
            json={"skip_missing": False},
        )
        assert r.status_code == 400, r.text
        assert "未关联" in r.json()["detail"]

    async def test_execute_skips_missing_and_records_prd_material(
        self, client, monkeypatch
    ):
        """确认跳过未关联阶段后，只执行已关联阶段并记录 PRD 材料。"""
        _patch_complete_ok(monkeypatch)
        await _register_login(client, "stage_exec")
        pid = await _make_project(client)
        _sid, _case_ids, _cfg_ids, plid = await _seed_eval_resources(client, pid)
        req_resp = await client.post(
            f"/api/projects/{pid}/requirements",
            json={
                "title": "功能需求",
                "type": "功能需求",
                "prd_filename": "feature-prd.docx",
            },
        )
        assert req_resp.status_code == 201, req_resp.text
        req = req_resp.json()
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/stage-pipelines",
            json={"stage_pipeline_ids": {"analyze": plid}},
        )

        r = await client.post(
            f"/api/projects/{pid}/requirements/{req['id']}/execute",
            json={"skip_missing": True},
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert len(body["run_ids"]) == 1
        assert body["executed_stages"] == ["analyze"]
        assert "design" in body["skipped_stages"]

        detail = await _poll_to_done(client, pid, body["run_ids"][0])
        assert detail["status"] == "done", detail

        requirement = await client.get(
            f"/api/projects/{pid}/requirements/{req['id']}"
        )
        assert requirement.status_code == 200, requirement.text
        assert requirement.json()["stage_outputs"]["analyze"] == "ok"

        batches = await client.get(
            f"/api/projects/{pid}/requirements/{req['id']}/run-batches"
        )
        assert batches.status_code == 200, batches.text
        assert len(batches.json()) == 1
        analyze_report = batches.json()[0]["stages"]["analyze"]
        assert analyze_report["pipeline_name"] == "PL"
        assert analyze_report["status"] == "done"
        assert analyze_report["output"] == "ok"
        assert analyze_report["results"][-1]["output"] == "ok"

        from app.db import session as dbs
        from app.db.models import PipelineRun

        async with dbs.SessionLocal() as db:
            run = await db.get(PipelineRun, body["run_ids"][0])
            assert run.trigger_context["source"] == "requirement"
            assert run.trigger_context["stage_id"] == "analyze"
            assert run.trigger_context["material_type"] == "prd"
            assert run.trigger_context["material_value"] == "feature-prd.docx"

    async def test_execute_records_commit_id_material(self, client, monkeypatch):
        """接口需求执行时，把 commit ID 写入 run trigger_context。"""
        _patch_complete_ok(monkeypatch)
        await _register_login(client, "stage_api")
        pid = await _make_project(client)
        _sid, _case_ids, _cfg_ids, plid = await _seed_eval_resources(client, pid)
        req_resp = await client.post(
            f"/api/projects/{pid}/requirements",
            json={
                "title": "接口需求",
                "type": "接口需求",
                "commit_id": "abc123def456",
            },
        )
        assert req_resp.status_code == 201, req_resp.text
        req = req_resp.json()
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/stage-pipelines",
            json={"stage_pipeline_ids": {"execute": plid}},
        )

        r = await client.post(
            f"/api/projects/{pid}/requirements/{req['id']}/execute",
            json={"skip_missing": True},
        )
        assert r.status_code == 201, r.text
        run_id = r.json()["run_ids"][0]
        await _poll_to_done(client, pid, run_id)

        from app.db import session as dbs
        from app.db.models import PipelineRun

        async with dbs.SessionLocal() as db:
            run = await db.get(PipelineRun, run_id)
            assert run.trigger_context["stage_id"] == "execute"
            assert run.trigger_context["material_type"] == "commit_id"
            assert run.trigger_context["material_value"] == "abc123def456"

    async def test_run_batches_exclude_workflow_runs(self, client, monkeypatch):
        _patch_complete_ok(monkeypatch)
        await _register_login(client, "stage_batch_filter")
        pid = await _make_project(client)
        suite_id, _case_ids, _config_ids, pipeline_id = (
            await _seed_eval_resources(client, pid)
        )
        req = (
            await client.post(
                f"/api/projects/{pid}/requirements",
                json={
                    "title": "批次隔离需求",
                    "type": "接口需求",
                    "commit_id": "batch-filter-commit",
                },
            )
        ).json()
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/stage-pipelines",
            json={"stage_pipeline_ids": {"analyze": pipeline_id}},
        )
        executed = await client.post(
            f"/api/projects/{pid}/requirements/{req['id']}/execute",
            json={"skip_missing": True},
        )
        assert executed.status_code == 201, executed.text
        await _poll_to_done(client, pid, executed.json()["run_ids"][0])

        from app.db import session as dbs
        from app.db.models import PipelineRun

        async with dbs.SessionLocal() as db:
            workflow_run = PipelineRun(
                project_id=pid,
                pipeline_id=pipeline_id,
                suite_id=suite_id,
                model_config_ids=[],
                requirement_id=req["id"],
                status="pending",
                workflow_status="pending",
                trigger_context={"source": "requirement_workflow"},
                graph_snapshot={},
                summary={},
            )
            db.add(workflow_run)
            await db.commit()
            await db.refresh(workflow_run)
            workflow_run_id = workflow_run.id

        batches = await client.get(
            f"/api/projects/{pid}/requirements/{req['id']}/run-batches"
        )

        assert batches.status_code == 200, batches.text
        assert len(batches.json()) == 1
        assert all(
            batch["batch_id"] != f"legacy-{workflow_run_id}"
            for batch in batches.json()
        )

    async def test_trigger_run_with_explicit_pipeline_id(
        self, client, monkeypatch
    ):
        """POST {requirement_id, pipeline_id} → 用传入的 pipeline_id（覆盖需求绑定）。"""
        _patch_complete_ok(monkeypatch)
        await _register_login(client, "u01")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)

        # Don't bind -- pass pipeline_id explicitly
        r = await client.post(
            f"/api/projects/{pid}/runs",
            json={"requirement_id": req["id"], "pipeline_id": plid},
        )
        assert r.status_code == 201, r.text
        run_id = r.json()["run_id"]

        detail = await _poll_to_done(client, pid, run_id)
        assert detail["status"] == "done", detail
        assert detail["requirement_id"] == req["id"]

    async def test_trigger_run_non_member_403(self, client):
        """非成员尝试从需求触发 Run → 403。"""
        await _register_login(client, "owner")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )

        # Switch to non-member
        await _register_login(client, "outsider")
        r = await client.post(
            f"/api/projects/{pid}/runs",
            json={"requirement_id": req["id"]},
        )
        assert r.status_code == 403
        assert r.json()["detail"] == "禁止访问"


# ============================ 3.3 Run 历史 ============================


class TestRequirementRunHistory:
    """GET /api/projects/{pid}/requirements/{rid}/runs"""

    async def test_requirement_run_history(self, client, monkeypatch):
        """GET requirement runs → 返回按时间倒序的 Run 列表。"""
        _patch_complete_ok(monkeypatch)
        await _register_login(client, "u01")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)

        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )

        # Trigger 2 runs
        r1 = await client.post(
            f"/api/projects/{pid}/runs", json={"requirement_id": req["id"]}
        )
        r2 = await client.post(
            f"/api/projects/{pid}/runs", json={"requirement_id": req["id"]}
        )

        # Wait for both runs to complete
        await _poll_to_done(client, pid, r1.json()["run_id"])
        await _poll_to_done(client, pid, r2.json()["run_id"])

        runs = await client.get(
            f"/api/projects/{pid}/requirements/{req['id']}/runs"
        )
        assert runs.status_code == 200
        data = runs.json()
        assert isinstance(data, list)
        assert len(data) >= 2
        # 时间倒序：r2 在前
        assert data[0]["id"] == r2.json()["run_id"]

    async def test_requirement_run_history_empty(self, client):
        """无 Run 的需求 → 200 []。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        req = await _create_requirement(client, pid)

        runs = await client.get(
            f"/api/projects/{pid}/requirements/{req['id']}/runs"
        )
        assert runs.status_code == 200
        assert runs.json() == []

    async def test_requirement_run_history_non_member_403(self, client):
        """非成员访问需求 Run 历史 → 403。"""
        await _register_login(client, "owner")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )

        # Switch to non-member
        await _register_login(client, "outsider")
        runs = await client.get(
            f"/api/projects/{pid}/requirements/{req['id']}/runs"
        )
        assert runs.status_code == 403
        assert runs.json()["detail"] == "禁止访问"


# ============================ 3.4 pending_defects ============================


class TestPendingDefects:
    """GET /api/projects/stats — pending_defects 准确性"""

    async def test_pending_defects_empty_no_runs(self, client):
        """无任何 Run → pending_defects = 0。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        # Create a requirement but no runs
        await _create_requirement(client, pid)

        stats = await client.get("/api/projects/stats")
        assert stats.status_code == 200
        assert stats.json()["pending_defects"] == 0

    async def test_pending_defects_with_single_project(
        self, client, monkeypatch
    ):
        """单项目：取最新 Run 的 fail+error 格数之和。"""
        _patch_complete_ok(monkeypatch)
        await _register_login(client, "u01")
        pid = await _make_project(client)
        sid, _cids, cids, _pl = await _seed_eval_resources(
            client, pid, n_cases=2, n_models=1
        )
        req = await _create_requirement(client, pid)
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": _pl},
        )

        r = await client.post(
            f"/api/projects/{pid}/runs",
            json={"suite_id": sid, "model_config_ids": cids},
        )
        await _poll_to_done(client, pid, r.json()["run_id"])

        stats = await client.get("/api/projects/stats")
        assert stats.status_code == 200
        # Fake provider returns "ok" matching expected "ok" → all pass → 0 defects
        assert stats.json()["pending_defects"] == 0

    async def test_pending_defects_aggregates_across_projects(
        self, client, monkeypatch
    ):
        """多项目聚合：每个项目取最新 Run 的 fail+error 格数之和。"""
        _patch_complete_ok(monkeypatch)
        await _register_login(client, "u01")

        # Project A: trigger a run
        pidA = await _make_project(client, "PA")
        sidA, _cids, cidsA, _pl = await _seed_eval_resources(
            client, pidA, n_cases=2, n_models=1
        )
        r = await client.post(
            f"/api/projects/{pidA}/runs",
            json={"suite_id": sidA, "model_config_ids": cidsA},
        )
        await _poll_to_done(client, pidA, r.json()["run_id"])

        # Verify run completed with all pass
        run_detail = await client.get(
            f"/api/projects/{pidA}/runs/{r.json()['run_id']}"
        )
        summary = run_detail.json()["summary"]
        fail_error_count = (
            summary["totals"]["fail"] + summary["totals"]["error"]
        )

        # Project B: no runs
        pidB = await _make_project(client, "PB")
        await _create_requirement(client, pidB)

        stats = await client.get("/api/projects/stats")
        assert stats.status_code == 200
        assert stats.json()["pending_defects"] == fail_error_count


# ============================ 3.5 Project.progress ============================


class TestProjectProgress:
    """Project.progress 自动同步"""

    async def test_project_progress_updated_on_run_complete(
        self, client, monkeypatch
    ):
        """Run 完成后 → project.progress = int(pass_rate * 100)。"""
        _patch_complete_ok(monkeypatch)
        await _register_login(client, "u01")
        pid = await _make_project(client)
        sid, _cids, cids, _pl = await _seed_eval_resources(
            client, pid, n_cases=2, n_models=1
        )

        # Initial progress
        proj_before = await client.get(f"/api/projects/{pid}")
        assert proj_before.json()["progress"] == 0

        # Trigger inline run (all cases match "ok" → all pass)
        r = await client.post(
            f"/api/projects/{pid}/runs",
            json={"suite_id": sid, "model_config_ids": cids},
        )
        await _poll_to_done(client, pid, r.json()["run_id"])

        proj_after = await client.get(f"/api/projects/{pid}")
        assert proj_after.json()["progress"] == 100, (
            f"Expected 100, got {proj_after.json()['progress']}"
        )

    async def test_project_progress_zero_when_no_runs(self, client):
        """无 Run 时 progress = 0。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        await _create_requirement(client, pid)

        proj = await client.get(f"/api/projects/{pid}")
        assert proj.json()["progress"] == 0

    async def test_project_progress_with_error_cell(
        self, client, monkeypatch
    ):
        """error 格计入分母 → pass_rate < 1.0 → progress 正确计算。"""
        from app.services.provider import ProviderError

        await _register_login(client, "u01")
        pid = await _make_project(client)
        sid, _cids, cids, _pl = await _seed_eval_resources(
            client, pid, n_cases=2, n_models=1
        )

        # One case will error
        call_count = [0]

        async def alternate_error(self, messages, max_tokens=1024):
            call_count[0] += 1
            if call_count[0] == 1:
                return "ok"
            raise ProviderError("simulated error")

        monkeypatch.setattr(
            "app.services.provider._OpenAICompatClient.complete",
            alternate_error,
        )

        r = await client.post(
            f"/api/projects/{pid}/runs",
            json={"suite_id": sid, "model_config_ids": cids},
        )
        run_detail = await _poll_to_done(client, pid, r.json()["run_id"])
        assert run_detail["status"] == "done"

        # 1 pass + 1 error → pass_rate = 0.5 → progress = 50
        proj = await client.get(f"/api/projects/{pid}")
        assert proj.json()["progress"] == 50, (
            f"Expected 50, got {proj.json()['progress']}"
        )


# ============================ 3.6 边界情况 ============================


class TestEdgeCases:
    """Pipeline 删除守卫 / 跨项目抗枚举"""

    async def test_pipeline_delete_409_when_bound(self, client):
        """Pipeline 被 Requirement 引用 → DELETE 返回 409。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )

        r = await client.delete(f"/api/projects/{pid}/pipelines/{plid}")
        assert r.status_code == 409
        assert "个需求绑定" in r.text

    async def test_pipeline_delete_ok_after_unbind(self, client):
        """解绑后 Pipeline 删除成功 → 204。"""
        await _register_login(client, "u01")
        pid = await _make_project(client)
        _sid, _cids, _cids, plid = await _seed_eval_resources(client, pid)
        req = await _create_requirement(client, pid)
        await client.put(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
            json={"pipeline_id": plid},
        )
        await client.delete(
            f"/api/projects/{pid}/requirements/{req['id']}/pipeline"
        )

        r = await client.delete(f"/api/projects/{pid}/pipelines/{plid}")
        assert r.status_code == 204

    async def test_cross_project_anti_enumeration(self, client):
        """跨项目访问需求端点：GET/PATCH → 404（与不存在不可区分），DELETE → 204（幂等）。"""
        await _register_login(client, "u01")
        pidA = await _make_project(client, "PA")
        pidB = await _make_project(client, "PB")
        reqA = await _create_requirement(client, pidA)

        # 用 pidB 作用域访问 reqA（属于 pidA）
        # GET detail → 404（需求在 pidB 作用域内不存在）
        r1 = await client.get(
            f"/api/projects/{pidB}/requirements/{reqA['id']}"
        )
        assert r1.status_code == 404

        # PATCH → 404
        r2 = await client.patch(
            f"/api/projects/{pidB}/requirements/{reqA['id']}",
            json={"title": "x"},
        )
        assert r2.status_code == 404

        # DELETE → 204（幂等，不暴露存在性）
        r3 = await client.delete(
            f"/api/projects/{pidB}/requirements/{reqA['id']}"
        )
        assert r3.status_code == 204
