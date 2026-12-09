"""画布 graph 解析与结构校验单测（Task 4.2）。

validate_graph 是纯图结构校验（不查 DB）：连通性 / 节点类型 / 各类 ≥1。
parse_graph 是异步解析（查 DB 做跨项目 ref 校验）：跨项目 ref → 抗枚举拒绝。

设计要点（对齐 Design Doc §7、pipeline-canvas spec「运行前结构校验」）：
  - validate_graph 邞空时 ok=False，reasons 给可定位原因（如「缺少 dataset 节点」）。
  - parse_graph 返回 {suite_id, model_config_ids, default_matcher}：
      * suite_id 来自首个 dataset 节点 data.ref_id（v1 单 dataset）
      * model_config_ids 来自全部 model 节点 data.ref_id（多 model 扇出）
      * default_matcher 来自 rule 节点 data.matcher；用例显式 matcher 优先
        （execute_run 内部已实现优先级，此处只把 default_matcher 透传）
"""
import pytest

# validate_graph 是纯函数（同步）；parse_graph 是 async。
# 仅对 async 用例标 asyncio（避免同步用例继承 asyncio 标记产生 PytestWarning）。


# ============================ 测试夹具：合法连通图 ============================


def _g_connected():
    """dataset → model → rule → run 的合法连通图（React Flow 形态）。"""
    return {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": 1}},
            {"id": "m", "type": "model", "data": {"ref_id": 2}},
            {"id": "r", "type": "rule", "data": {"matcher": "contains"}},
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m"},
            {"id": "e2", "source": "m", "target": "run"},
        ],
    }


# ============================ validate_graph：结构校验 ============================


async def test_validate_connected_graph_passes():
    from app.services.canvas import validate_graph

    ok, reasons = validate_graph(_g_connected())
    assert ok is True
    assert reasons == []


def test_validate_missing_dataset_fails():
    """缺 dataset 节点 → 失败，reason 含 'dataset'。"""
    from app.services.canvas import validate_graph

    g = _g_connected()
    g["nodes"] = [n for n in g["nodes"] if n.get("type") != "dataset"]
    ok, reasons = validate_graph(g)
    assert ok is False
    assert any("dataset" in r for r in reasons)


def test_validate_missing_model_fails():
    """缺 model 节点 → 失败，reason 含 'model'。"""
    from app.services.canvas import validate_graph

    g = _g_connected()
    g["nodes"] = [n for n in g["nodes"] if n.get("type") != "model"]
    # 同时移除指向 model 的边，避免悬空边干扰
    g["edges"] = [e for e in g["edges"] if e.get("source") != "d"]
    ok, reasons = validate_graph(g)
    assert ok is False
    assert any("model" in r for r in reasons)


def test_validate_missing_run_fails():
    """缺 run 节点 → 失败，reason 含 'run'。"""
    from app.services.canvas import validate_graph

    g = _g_connected()
    g["nodes"] = [n for n in g["nodes"] if n.get("type") != "run"]
    g["edges"] = [e for e in g["edges"] if e.get("target") != "run"]
    ok, reasons = validate_graph(g)
    assert ok is False
    assert any("run" in r for r in reasons)


def test_validate_broken_edge_fails():
    """model 未连到 run（断图）→ 失败，reason 含连通性提示。"""
    from app.services.canvas import validate_graph

    g = _g_connected()
    # 只保留 d→m，去掉 m→run
    g["edges"] = [e for e in g["edges"] if e.get("source") != "m"]
    ok, reasons = validate_graph(g)
    assert ok is False
    assert any("连通" in r for r in reasons)


def test_validate_unknown_type_fails():
    """未知 node.type → 失败，reason 含 '未知'。"""
    from app.services.canvas import validate_graph

    g = _g_connected()
    g["nodes"].append({"id": "x", "type": "loop", "data": {}})
    ok, reasons = validate_graph(g)
    assert ok is False
    assert any("未知" in r for r in reasons)


def test_validate_multi_model_connected_passes():
    """多 model 扇出（两条 m→run 路径）→ 通过。"""
    from app.services.canvas import validate_graph

    g = _g_connected()
    g["nodes"].append({"id": "m2", "type": "model", "data": {"ref_id": 9}})
    g["edges"].append({"id": "e3", "source": "d", "target": "m2"})
    g["edges"].append({"id": "e4", "source": "m2", "target": "run"})
    ok, reasons = validate_graph(g)
    assert ok is True, reasons


def test_validate_dataset_not_reaching_run_fails():
    """dataset 不经 model 直接连 run → 不满足「经 model」语义，失败。"""
    from app.services.canvas import validate_graph

    g = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": 1}},
            {"id": "m", "type": "model", "data": {"ref_id": 2}},  # 孤立 model
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [{"id": "e1", "source": "d", "target": "run"}],  # d 直连 run，绕过 model
    }
    ok, reasons = validate_graph(g)
    assert ok is False
    assert any("连通" in r for r in reasons)


def test_validate_malformed_graph_fails():
    """graph 缺 nodes/edges 键或非 list → 失败。"""
    from app.services.canvas import validate_graph

    ok, reasons = validate_graph({"nodes": [], "edges": []})
    assert ok is False  # 各类节点 < 1
    ok2, _ = validate_graph({"nodes": "x"})
    assert ok2 is False
    ok3, _ = validate_graph({})
    assert ok3 is False


# ============================ parse_graph：解析 + 跨项目 ref 校验 ============================


async def test_parse_graph_returns_refs_and_matcher(client):
    """合法连通图 → parse_graph 返回 {suite_id, model_config_ids, default_matcher}。"""
    from app.services.canvas import parse_graph
    from app.db import session as dbs
    from app.db.models import ModelConfig, TestCase, TestSuite

    # 经 HTTP 建项目（复用项目作用域链路）
    await client.post("/api/auth/register", json={"username": "owner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "owner", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]

    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S")
        db.add(s)
        await db.flush()
        db.add(TestCase(
            suite_id=s.id, name="c0", prompt="p0",
            expected="ok", matcher="exact", position=0,
        ))
        c = ModelConfig(project_id=pid, provider="openai", model="m0", secret_id=None)
        db.add(c)
        await db.flush()
        cfg_id = c.id
        suite_id = s.id
        await db.commit()

    g = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": suite_id}},
            {"id": "m", "type": "model", "data": {"ref_id": cfg_id}},
            {"id": "r", "type": "rule", "data": {"matcher": "exact"}},
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m"},
            {"id": "e2", "source": "m", "target": "run"},
        ],
    }
    async with dbs.SessionLocal() as db:
        parsed = await parse_graph(g, db, pid)
    assert parsed == {"suite_id": suite_id, "model_config_ids": [cfg_id], "default_matcher": "exact"}


async def test_parse_graph_multi_model(client):
    """多 model 节点 → model_config_ids 含全部 model ref（扇出）。"""
    from app.services.canvas import parse_graph
    from app.db import session as dbs
    from app.db.models import ModelConfig, TestCase, TestSuite

    await client.post("/api/auth/register", json={"username": "owner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "owner", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]

    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S")
        db.add(s)
        await db.flush()
        db.add(TestCase(
            suite_id=s.id, name="c0", prompt="p0",
            expected="ok", matcher="exact", position=0,
        ))
        cfg_ids = []
        for i in range(2):
            c = ModelConfig(project_id=pid, provider="openai", model=f"m{i}", secret_id=None)
            db.add(c)
            await db.flush()
            cfg_ids.append(c.id)
        suite_id = s.id
        await db.commit()

    g = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": suite_id}},
            {"id": "m0", "type": "model", "data": {"ref_id": cfg_ids[0]}},
            {"id": "m1", "type": "model", "data": {"ref_id": cfg_ids[1]}},
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m0"},
            {"id": "e2", "source": "m0", "target": "run"},
            {"id": "e3", "source": "d", "target": "m1"},
            {"id": "e4", "source": "m1", "target": "run"},
        ],
    }
    async with dbs.SessionLocal() as db:
        parsed = await parse_graph(g, db, pid)
    # 多 model 顺序按节点出现顺序
    assert parsed["model_config_ids"] == cfg_ids


async def test_parse_graph_cross_project_dataset_ref_rejected(client):
    """dataset.ref_id 指向他项目 suite → 抗枚举拒绝（与「不存在」不可区分）。"""
    from app.services.canvas import parse_graph
    from app.db import session as dbs
    from app.db.models import TestCase, TestSuite

    # 用户在 P1、P2 各建一个 suite
    await client.post("/api/auth/register", json={"username": "owner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "owner", "password": "secret123"})
    pid1 = (await client.post("/api/projects", json={"name": "P1"})).json()["id"]
    pid2 = (await client.post("/api/projects", json={"name": "P2"})).json()["id"]

    async with dbs.SessionLocal() as db:
        s1 = TestSuite(project_id=pid1, name="S1")
        db.add(s1)
        await db.flush()
        db.add(TestCase(
            suite_id=s1.id, name="c0", prompt="p0",
            expected="ok", matcher="exact", position=0,
        ))
        suite1_id = s1.id
        await db.commit()

    # 在 P2 作用域内引用 P1 的 suite_id → 拒绝
    g = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": suite1_id}},
            {"id": "m", "type": "model", "data": {"ref_id": 999999}},  # 不存在
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m"},
            {"id": "e2", "source": "m", "target": "run"},
        ],
    }
    async with dbs.SessionLocal() as db:
        with pytest.raises(Exception):  # 抗枚举拒绝（具体异常类型由实现定）
            await parse_graph(g, db, pid2)


async def test_parse_graph_invalid_matcher_rejected(client):
    """rule 节点 default_matcher 非 MATCHERS 集合内 → 拒绝（防 execute_run 内部 error 格）。"""
    from app.services.canvas import parse_graph
    from app.db import session as dbs
    from app.db.models import ModelConfig, TestCase, TestSuite

    await client.post("/api/auth/register", json={"username": "owner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "owner", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]

    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S")
        db.add(s)
        await db.flush()
        db.add(TestCase(
            suite_id=s.id, name="c0", prompt="p0",
            expected="ok", matcher="exact", position=0,
        ))
        c = ModelConfig(project_id=pid, provider="openai", model="m0", secret_id=None)
        db.add(c)
        await db.flush()
        await db.commit()
        suite_id, cfg_id = s.id, c.id

    g = {
        "nodes": [
            {"id": "d", "type": "dataset", "data": {"ref_id": suite_id}},
            {"id": "m", "type": "model", "data": {"ref_id": cfg_id}},
            {"id": "r", "type": "rule", "data": {"matcher": "not_a_real_matcher"}},
            {"id": "run", "type": "run", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d", "target": "m"},
            {"id": "e2", "source": "m", "target": "run"},
        ],
    }
    async with dbs.SessionLocal() as db:
        with pytest.raises(ValueError):
            await parse_graph(g, db, pid)
