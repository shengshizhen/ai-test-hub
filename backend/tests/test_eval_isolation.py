"""评测资源跨项目隔离 / 抗枚举整合测试（Task 6.1，对齐 Design Doc §12）。

本文件是 **跨资源抗枚举权威整合测试**：把 suites / cases / pipelines / runs
四类评测资源的「非成员 / 跨项目 / 不存在」三类访问汇聚到统一的字节级一致断言，
确保任何一类资源都不会因状态码或响应体差异泄露资源存在性。

范围边界（避免重复 CRUD）：
  - 不重复 test_suites_api / test_pipelines_api / test_runs_api 的逐条 CRUD；
  - 本文件只做 **整合的字节级一致断言** + **run 项目隔离显式强化**；
  - 现有分散测试（test_pipelines_api::test_anti_enumeration_responses_identical、
    test_runs_api::test_cross_project_run_403_indistinguishable）覆盖单类资源，
    本文件补齐 suites/cases 的整合断言，并对全部四类做自洽覆盖。

抗枚举核心：三类响应 **不可区分**——同 403 + 同 detail「禁止访问」，
任何资源（含不存在的 id）都不得返回 404 暴露存在性。
"""
import asyncio

import pytest

pytestmark = pytest.mark.asyncio


# ============================ 通用种子 / helper ============================


async def _register_login(client, uname):
    """注册 + 登录（复用同一 client 的 cookie jar 切换身份）。

    username 须 >= 3 字符（auth router min_length=3）。
    """
    await client.post("/api/auth/register", json={"username": uname, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": uname, "password": "secret123"})


async def _make_project(client, name="P"):
    """已登录用户建项目，返回 pid（创建者自动成为 owner）。"""
    return (await client.post("/api/projects", json={"name": name})).json()["id"]


async def _seed_eval_resources(client, pid, *, n_cases=1, n_models=1):
    """在项目 pid 下直写库造 suite + cases + ModelConfig，并经 HTTP 建 pipeline。

    返回 (suite_id, case_ids, cfg_ids, pipeline_id)。直写库绕开 router 的强约束，
    镜像 test_runs_api::_seed 的做法；pipeline 走 HTTP 以同时覆盖 pipeline 路由链。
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
                suite_id=s.id, name=f"c{i}", prompt=f"p{i}",
                expected="ok", matcher="exact", position=i,
            )
            db.add(c)
            await db.flush()
            case_ids.append(c.id)
        cfg_ids = []
        for i in range(n_models):
            cfg = ModelConfig(
                project_id=pid, provider="openai", model=f"m{i}", secret_id=None,
            )
            db.add(cfg)
            await db.flush()
            cfg_ids.append(cfg.id)
        await db.commit()
        sid = s.id

    # pipeline graph：dataset -> model -> run（对齐 test_pipelines_api::_graph 的
    # 合法画布结构：node 须含 position，edge 须含 id）
    graph = {
        "nodes": [
            {"id": "d", "type": "dataset", "position": {"x": 0, "y": 0},
             "data": {"ref_id": sid}},
            {"id": "m", "type": "model", "position": {"x": 200, "y": 0},
             "data": {"ref_id": cfg_ids[0]}},
            {"id": "run", "type": "run", "position": {"x": 400, "y": 0}, "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m"},
            {"id": "e2", "source": "m", "target": "run"},
        ],
    }
    pl = (
        await client.post(
            f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": graph}
        )
    ).json()
    return sid, case_ids, cfg_ids, pl["id"]


def _patch_complete_ok(monkeypatch):
    """fake provider.complete → 固定返回 "ok"，避免真调用 LLM（镜像 test_runs_api）。"""
    async def fake_complete(self, messages, max_tokens=1024):
        return "ok"
    monkeypatch.setattr(
        "app.services.provider._OpenAICompatClient.complete", fake_complete
    )


async def _trigger_run(client, pid, suite_id, cfg_ids):
    """inline 触发 run，返回 run_id。"""
    r = await client.post(
        f"/api/projects/{pid}/runs",
        json={"suite_id": suite_id, "model_config_ids": cfg_ids},
    )
    assert r.status_code == 201, r.text
    return r.json()["run_id"]


# ============================ 整合：四类资源 × 三类 403 字节级一致 ============================


async def test_suites_three_class_403_indistinguishable(client):
    """suites：非成员 / 跨项目 suite / 不存在 suite → 三类 403 字节级一致。

    覆盖 GET /suites（列表）与 GET /suites/{sid}/cases（详情级）。
    """
    await _register_login(client, "owner")
    pidA = await _make_project(client, "PA")
    sidA, *_ = await _seed_eval_resources(client, pidA)

    # 同一用户再建 P2，作为「跨项目作用域」视角
    pidB = await _make_project(client, "PB")

    # 跨项目：用 P2 作用域访问 P1 的 suite → 403
    r_cross = await client.get(f"/api/projects/{pidB}/suites/{sidA}/cases")
    # 不存在 suite（P2 作用域内）
    r_missing = await client.get(f"/api/projects/{pidB}/suites/999999/cases")
    # 不存在 project（已登录）→ 403，与非成员不可区分
    r_no_project = await client.get("/api/projects/999999/suites")

    # 切到非成员身份
    await _register_login(client, "out")
    r_nonmember_list = await client.get(f"/api/projects/{pidA}/suites")
    r_nonmember_detail = await client.get(f"/api/projects/{pidA}/suites/{sidA}/cases")

    for r in (r_cross, r_missing, r_no_project, r_nonmember_list, r_nonmember_detail):
        assert r.status_code == 403, f"应 403，实得 {r.status_code}"
        assert r.json()["detail"] == "禁止访问"


async def test_cases_three_class_403_indistinguishable(client):
    """cases：非成员 / 跨项目 case / 不存在 case → 三类 403 字节级一致。

    cases 挂 suite；通过 suite_id 路径访问。不存在 case 经 POST 创建非法 ref
    路径不强求，这里聚焦 GET 层抗枚举（list cases / 跨项目 suite_id）。
    """
    await _register_login(client, "owner")
    pidA = await _make_project(client, "PA")
    sidA, case_ids, *_ = await _seed_eval_resources(client, pidA, n_cases=1)
    cidA = case_ids[0]

    pidB = await _make_project(client, "PB")

    # 跨项目：用 P2 作用域列 P1 suite 的 cases → 403
    r_cross = await client.get(f"/api/projects/{pidB}/suites/{sidA}/cases")
    # 不存在 suite（P2 作用域内列 cases）→ 403
    r_missing_suite = await client.get(f"/api/projects/{pidB}/suites/999999/cases")

    # 非成员视角
    await _register_login(client, "out")
    r_nonmember = await client.get(f"/api/projects/{pidA}/suites/{sidA}/cases")

    for r in (r_cross, r_missing_suite, r_nonmember):
        assert r.status_code == 403
        assert r.json()["detail"] == "禁止访问"


async def test_pipelines_three_class_403_indistinguishable(client):
    """pipelines：非成员 / 跨项目 pipeline / 不存在 pipeline → 三类 403 字节级一致。

    整合自洽覆盖（test_pipelines_api 已有同类断言，本文件保证四类齐全）。
    """
    await _register_login(client, "owner")
    pidA = await _make_project(client, "PA")
    _sid, _cid, _cfg, plidA = await _seed_eval_resources(client, pidA)

    pidB = await _make_project(client, "PB")

    # 跨项目：用 P2 作用域读 P1 的 pipeline → 403
    r_cross = await client.get(f"/api/projects/{pidB}/pipelines/{plidA}")
    # 不存在 pipeline（P2 作用域内）
    r_missing = await client.get(f"/api/projects/{pidB}/pipelines/999999")
    # 不存在 project
    r_no_project = await client.get("/api/projects/999999/pipelines")

    # 非成员视角
    await _register_login(client, "out")
    r_nonmember = await client.get(f"/api/projects/{pidA}/pipelines/{plidA}")

    for r in (r_cross, r_missing, r_no_project, r_nonmember):
        assert r.status_code == 403
        assert r.json()["detail"] == "禁止访问"


async def test_runs_three_class_403_indistinguishable(client, monkeypatch):
    """runs：非成员 / 跨项目 run / 不存在 run → 三类 403 字节级一致。

    整合自洽覆盖（test_runs_api 已有同类断言，本文件保证四类齐全）。
    """
    _patch_complete_ok(monkeypatch)
    await _register_login(client, "owner")
    pidA = await _make_project(client, "PA")
    sidA, _case, cfgA, _pl = await _seed_eval_resources(client, pidA)
    ridA = await _trigger_run(client, pidA, sidA, cfgA)

    # 同一用户再建 P2
    pidB = await _make_project(client, "PB")

    # 跨项目：用 P2 作用域读 P1 的 run → 403
    r_cross = await client.get(f"/api/projects/{pidB}/runs/{ridA}")
    # 不存在 run（P2 作用域内）
    r_missing = await client.get(f"/api/projects/{pidB}/runs/999999")
    # 不存在 project
    r_no_project = await client.get("/api/projects/999999/runs")

    # 非成员视角
    await _register_login(client, "out")
    r_nonmember = await client.get(f"/api/projects/{pidA}/runs/{ridA}")

    for r in (r_cross, r_missing, r_no_project, r_nonmember):
        assert r.status_code == 403
        assert r.json()["detail"] == "禁止访问"


# ============================ run 项目隔离（列表不可见 + 详情 403） ============================


async def test_run_isolated_across_projects(client, monkeypatch):
    """run 项目隔离：A 的 run 在 B 项目作用域不可见（列表不含 + 详情 403）。

    对齐 brief：A 触发 run 后，B 用自己 project 访问 GET /runs 不含 A 的 run；
    B 直接 GET /runs/{A的rid} → 403。
    """
    _patch_complete_ok(monkeypatch)
    # 用户 A 建 P1 + 触发 run
    await _register_login(client, "alice")
    pidA = await _make_project(client, "PA")
    sidA, _case, cfgA, _pl = await _seed_eval_resources(client, pidA)
    ridA = await _trigger_run(client, pidA, sidA, cfgA)

    # 用户 B（非 A 项目成员）建自己的 P2
    await _register_login(client, "bob")
    pidB = await _make_project(client, "PB")

    # B 列自己的 runs：不含 A 的 ridA
    runsB = (await client.get(f"/api/projects/{pidB}/runs")).json()
    assert all(item["id"] != ridA for item in runsB), f"B 项目 runs 不应含 A 的 run {ridA}"

    # B 直接访问 A 的 run → 403「禁止访问」（抗枚举，不暴露存在性）
    r = await client.get(f"/api/projects/{pidB}/runs/{ridA}")
    assert r.status_code == 403
    assert r.json()["detail"] == "禁止访问"


# ============================ 未登录 401（鉴权先于成员校验） ============================


async def test_eval_resources_require_auth(client):
    """四类评测资源未登录 → 401（get_current_user 拦截，不进入 require_project_member）。"""
    for path in (
        "/api/projects/1/suites",
        "/api/projects/1/suites/1/cases",
        "/api/projects/1/pipelines",
        "/api/projects/1/runs",
    ):
        assert (await client.get(path)).status_code == 401, f"{path} 未登录应 401"
