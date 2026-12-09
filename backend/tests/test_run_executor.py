"""run 执行器测试：异步矩阵扇出 + 逐格 error 隔离 + 通过率汇总（error 计分母）。

fake provider：monkeypatch ``_OpenAICompatClient.complete`` 按用例返回预设 output
或抛 ``ProviderError``，脱离真实 SDK。覆盖三条硬约束：
  1. M 用例 × N 模型 → M*N RunResult 全写库；
  2. 某模型 provider 报错 → 该格 error，其他格不受影响，run status=done；
  3. summary 通过率 = pass/(pass+fail+error)，error 计入分母。
"""
import pytest

pytestmark = pytest.mark.asyncio


async def _seed_project_with_suite_and_models(client, n_models=2):
    """造项目 + 1 用例集（2 用例）+ N 模型配置（无 secret，executor 用 fake provider 不真调用）。

    通过 HTTP 注册/登录/建项目以复用项目作用域校验链路；suite/cases/models 直接
    经 SessionLocal 写入（这些表无 router 强约束，直写更贴近 executor 自身依赖）。
    """
    from app.db import session as dbs
    from app.db.models import TestCase, TestSuite, ModelConfig

    await client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "alice", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    async with dbs.SessionLocal() as db:
        suite = TestSuite(project_id=pid, name="S")
        db.add(suite)
        await db.flush()
        for i in range(2):
            db.add(TestCase(
                suite_id=suite.id, name=f"c{i}", prompt=f"p{i}",
                expected=f"e{i}", matcher="exact", position=i,
            ))
        cfg_ids = []
        for i in range(n_models):
            cfg = ModelConfig(project_id=pid, provider="openai",
                              model=f"m{i}", secret_id=None)
            db.add(cfg)
            await db.flush()
            cfg_ids.append(cfg.id)
        await db.commit()
        return pid, suite.id, cfg_ids


@pytest.mark.asyncio
async def test_matrix_executes_each_cell(client, monkeypatch):
    """M 用例 × N 模型 → M*N RunResult；fake 反转 prompt ≠ expected → 全 fail。"""
    pid, sid, cfg_ids = await _seed_project_with_suite_and_models(client, n_models=2)

    async def fake_complete(self, messages, max_tokens=1024):
        return messages[0]["content"][::-1]   # 反转 prompt，与 expected 不符 → fail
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
        assert all(r.status == "fail" for r in results)
        # 每格快照自包含：model_label 覆盖两个模型
        labels = {r.model_label for r in results}
        assert labels == {"m0", "m1"}


@pytest.mark.asyncio
async def test_provider_error_isolates_cell(client, monkeypatch):
    """m0 provider 报错 → m0 格全 error；m1 格不因 m0 报错而 error；run done。"""
    pid, sid, cfg_ids = await _seed_project_with_suite_and_models(client, n_models=2)

    from app.services.provider import ProviderError
    async def fake_complete(self, messages, max_tokens=1024):
        if self.config.model == "m0":
            raise ProviderError("key invalid")
        return "ok"   # m1 返回 "ok"，expected=e0/e1 → fail（非 pass）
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
        # m0：逐格 error 隔离生效，error 文本记录了 ProviderError 信息
        assert len(m0) == 2
        assert all(r.status == "error" and r.error for r in m0)
        # m1：未受 m0 报错波及——status 非 error（fake 返 "ok" 与 expected 不符 → fail）
        assert len(m1) == 2
        assert all(r.status in ("pass", "fail") for r in m1)


@pytest.mark.asyncio
async def test_summary_pass_rate_with_error_denominator(client, monkeypatch):
    """通过率 = pass/(pass+fail+error)；error 计入分母。m0 全 error→0.0，m1 全 pass→1.0。"""
    pid, sid, cfg_ids = await _seed_project_with_suite_and_models(client, n_models=2)
    from app.services.provider import ProviderError

    async def fake_complete(self, messages, max_tokens=1024):
        if self.config.model == "m0":
            raise ProviderError("err")
        # m1：按 prompt 内容返 expected，使其 exact pass
        return "e0" if "p0" in messages[0]["content"] else "e1"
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
        # m0：2 格全 error → pass_rate 0.0（分母含 error）
        assert pm["m0"]["error"] == 2
        assert pm["m0"]["pass_rate"] == 0.0
        # m1：2 格全 pass → pass_rate 1.0
        assert pm["m1"]["pass"] == 2
        assert pm["m1"]["pass_rate"] == 1.0
        # totals：pass=2, error=2, total=4
        t = run.summary["totals"]
        assert t["pass"] == 2 and t["error"] == 2 and t["total"] == 4


@pytest.mark.asyncio
async def test_default_matcher_fallback_when_case_matcher_empty(client, monkeypatch):
    """case.matcher 为空 → 回退 default_matcher（画布 rule 节点传入）。"""
    from app.db import session as dbs
    from app.db.models import TestSuite, TestCase

    await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "bob", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P2"})).json()["id"]
    async with dbs.SessionLocal() as db:
        suite = TestSuite(project_id=pid, name="S2")
        db.add(suite)
        await db.flush()
        # matcher 留空字符串 → executor 应回退 default_matcher
        db.add(TestCase(suite_id=suite.id, name="cx", prompt="hello",
                        expected="HELLO", matcher="", position=0))
        from app.db.models import ModelConfig
        cfg = ModelConfig(project_id=pid, provider="openai", model="mx", secret_id=None)
        db.add(cfg)
        await db.flush()
        cfg_id = cfg.id
        await db.commit()
        sid = suite.id

    async def fake_complete(self, messages, max_tokens=1024):
        return messages[0]["content"].upper()
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)

    from app.services import run_repository as run_repo
    from app.services.run_executor import execute_run
    async with dbs.SessionLocal() as db:
        rid = (await run_repo.create_run(db, project_id=pid, pipeline_id=None,
                                         suite_id=sid, model_config_ids=[cfg_id])).id
    # default_matcher=exact：回退后应 pass（"hello".upper()=="HELLO"）
    await execute_run(rid, pid, sid, [cfg_id], default_matcher="exact")

    async with dbs.SessionLocal() as db:
        results = await run_repo.list_results(db, rid)
        assert len(results) == 1
        assert results[0].status == "pass"
        # RunResult 快照里 matcher 应为回退后的值
        assert results[0].matcher == "exact"


@pytest.mark.asyncio
async def test_cross_project_model_config_skipped(client, monkeypatch):
    """model_config_ids 含他项目 config id → 经 get_config(cid, project_id) 过滤为 None，跳过。"""
    from app.db import session as dbs
    from app.db.models import TestSuite, TestCase, ModelConfig

    await client.post("/api/auth/register", json={"username": "carol", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "carol", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "Pa"})).json()["id"]
    pid_other = (await client.post("/api/projects", json={"name": "Pb"})).json()["id"]
    async with dbs.SessionLocal() as db:
        suite = TestSuite(project_id=pid, name="Sa")
        db.add(suite)
        await db.flush()
        db.add(TestCase(suite_id=suite.id, name="c", prompt="x",
                        expected="x", matcher="exact", position=0))
        cfg_mine = ModelConfig(project_id=pid, provider="openai", model="mine", secret_id=None)
        cfg_other = ModelConfig(project_id=pid_other, provider="openai", model="other", secret_id=None)
        db.add_all([cfg_mine, cfg_other])
        await db.flush()
        await db.commit()
        sid = suite.id
        mine_id, other_id = cfg_mine.id, cfg_other.id

    async def fake_complete(self, messages, max_tokens=1024):
        return messages[0]["content"]   # exact pass
    monkeypatch.setattr("app.services.provider._OpenAICompatClient.complete", fake_complete)

    from app.services import run_repository as run_repo
    from app.services.run_executor import execute_run
    # 故意混入他项目 config id
    async with dbs.SessionLocal() as db:
        rid = (await run_repo.create_run(db, project_id=pid, pipeline_id=None,
                                         suite_id=sid,
                                         model_config_ids=[mine_id, other_id])).id
    await execute_run(rid, pid, sid, [mine_id, other_id])

    async with dbs.SessionLocal() as db:
        results = await run_repo.list_results(db, rid)
        # 仅 mine 格被执行；other 经 project 作用域过滤跳过
        assert len(results) == 1
        assert results[0].model_label == "mine"
