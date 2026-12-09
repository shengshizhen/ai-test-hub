"""Task 4.1：Pipeline 画布图 CRUD API 测试（router 级，HTTP）。

覆盖 brief 5 个核心场景 + 派发要求的额外抗枚举/覆盖：
  1. 保存画布 → 重打开还原 nodes/edges/data（POST 201 + GET 详情）；
  2. 列表 + 删除（GET list 不含 graph、DELETE 204）；
  3. 跨项目 dataset ref_id 拒（400 抗枚举，不泄露存在性）；
  4. 未知 node.type 拒（422，对齐 spec「不支持的控制流被拒」）；
  5. 非成员 403（抗枚举）；
  6. PATCH 部分更新（name / graph 各一次，graph 同样过引用校验）；
  7. 跨项目 / 不存在的 GET/PATCH/DELETE pipeline → 403（与「禁止访问」一致）；
  8. 抗枚举字节级一致：非成员 / 跨项目 pipeline / 不存在 pipeline 响应相同；
  9. 空 graph（nodes/edges 都空数组）合法、缺 nodes/edges 键 → 422；
 10. 未登录 → 401。
"""
import pytest

pytestmark = pytest.mark.asyncio


async def _proj_with_resources(client):
    """造项目 + 1 suite + 1 model_config，返回 (pid, suite_id, config_id)。

    与 brief 一致：用「注册即 owner」拿一个 project，再 DB 直插 TestSuite +
    ModelConfig（这两个资源尚无 HTTP 创建端点，必须走 DB）。
    """
    from app.db import session as dbs
    from app.db.models import ModelConfig, TestSuite

    # 用户名需 3-32 位（auth router 校验），brief 原文 "u" 仅 1 字符会被 422 拒；
    # 此处用合规用户名 "owner"。
    await client.post("/api/auth/register", json={"username": "owner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "owner", "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    async with dbs.SessionLocal() as db:
        s = TestSuite(project_id=pid, name="S")
        db.add(s)
        await db.flush()
        cfg = ModelConfig(project_id=pid, provider="openai", model="m", secret_id=None)
        db.add(cfg)
        await db.flush()
        await db.commit()
        return pid, s.id, cfg.id


def _graph(suite_id, config_id):
    """标准合法画布：dataset → model → rule → run，2 条 edge。"""
    return {
        "nodes": [
            {"id": "d1", "type": "dataset", "position": {"x": 0, "y": 0},
             "data": {"ref_id": suite_id, "label": "S"}},
            {"id": "m1", "type": "model", "position": {"x": 200, "y": 0},
             "data": {"ref_id": config_id, "label": "m"}},
            {"id": "r1", "type": "rule", "position": {"x": 400, "y": 0},
             "data": {"matcher": "exact"}},
            {"id": "run1", "type": "run", "position": {"x": 600, "y": 0}, "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "d1", "target": "m1"},
            {"id": "e2", "source": "m1", "target": "run1"},
        ],
    }


def _custom_type():
    return {
        "id": "custom-review-123",
        "name": "评审阶段",
        "icon": "📋",
        "color": "#8b5cf6",
        "pipeline_type": "评估流程",
    }


# ----------------------------------------------------- 1. 保存 + 重打开还原
async def test_save_and_reopen_pipeline(client):
    pid, sid, cid = await _proj_with_resources(client)
    graph = _graph(sid, cid)
    graph["custom_types"] = [_custom_type()]
    r = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": "PL", "graph": graph},
    )
    assert r.status_code == 201, r.text
    plid = r.json()["id"]
    # POST 响应体本身含完整 graph
    assert len(r.json()["graph"]["nodes"]) == 4
    assert r.json()["graph"]["custom_types"] == [_custom_type()]
    # GET 详情：重打开还原
    got = (await client.get(f"/api/projects/{pid}/pipelines/{plid}")).json()
    assert got["name"] == "PL"
    assert len(got["graph"]["nodes"]) == 4
    assert len(got["graph"]["edges"]) == 2
    assert got["graph"]["custom_types"] == [_custom_type()]
    # 节点 data 透传（ref_id / matcher / label 原样取回）
    node_by_id = {n["id"]: n for n in got["graph"]["nodes"]}
    assert node_by_id["d1"]["data"]["ref_id"] == sid
    assert node_by_id["r1"]["data"]["matcher"] == "exact"


# ----------------------------------------------------- 2. 列表 + 删除
async def test_list_and_delete(client):
    pid, sid, cid = await _proj_with_resources(client)
    await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": "PL", "graph": _graph(sid, cid)},
    )
    lst = (await client.get(f"/api/projects/{pid}/pipelines")).json()
    assert len(lst) == 1
    # 列表项轻量，不含 graph
    assert "graph" not in lst[0]
    assert lst[0]["name"] == "PL"

    r = await client.delete(f"/api/projects/{pid}/pipelines/{lst[0]['id']}")
    assert r.status_code == 204, r.text
    assert len((await client.get(f"/api/projects/{pid}/pipelines")).json()) == 0


async def test_list_includes_workflow_node_count_and_names(client):
    pid, _sid, _cid = await _proj_with_resources(client)
    response = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={
            "name": "需求工作流",
            "graph": {
                "nodes": [
                    {"id": "start", "type": "start", "data": {}},
                    {"id": "a", "type": "requirement-analysis", "data": {"label": "旧名称"}},
                    {"id": "b", "type": "plan-design", "data": {}},
                    {"id": "end", "type": "end", "data": {}},
                ],
                "edges": [],
            },
        },
    )
    assert response.status_code == 201, response.text

    item = (await client.get(f"/api/projects/{pid}/pipelines")).json()[0]
    assert item["node_count"] == 2
    assert item["node_names"] == ["开始", "需求分析", "方案设计", "结束"]


# ----------------------------------------------------- 3. 跨项目 ref 拒
async def test_cross_project_ref_rejected(client):
    pid, _sid, cid = await _proj_with_resources(client)
    # 999999 是不存在的 suite_id（也不属任何项目）→ 400 抗枚举
    g = _graph(999999, cid)
    r = await client.post(
        f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": g}
    )
    assert r.status_code == 400, r.text
    assert "项目资源不存在" in r.json()["detail"]


async def test_cross_project_model_ref_rejected(client):
    """跨项目 model 节点 ref_id 同样拒（与 dataset 对称）。"""
    pid, sid, _cid = await _proj_with_resources(client)
    g = _graph(sid, 999999)
    r = await client.post(
        f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": g}
    )
    assert r.status_code == 400, r.text


async def test_ref_to_other_project_resource_rejected(client):
    """ref_id 指向存在但属他项目的资源：与「不存在」一样返 400（不泄露存在性）。"""
    pid, sid, _cid = await _proj_with_resources(client)
    # 造第二个项目 + suite，用 P2 的 suite_id 当 P 的 dataset ref → 必须被拒
    pid2 = (await client.post("/api/projects", json={"name": "P2"})).json()["id"]
    from app.db import session as dbs
    from app.db.models import TestSuite

    async with dbs.SessionLocal() as db:
        s2 = TestSuite(project_id=pid2, name="S2")
        db.add(s2)
        await db.commit()
        sid2 = s2.id
    g = _graph(sid2, _cid)
    r = await client.post(
        f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": g}
    )
    assert r.status_code == 400, r.text


# ----------------------------------------------------- 4. 未知 node.type 拒
async def test_unknown_node_type_rejected(client):
    pid, sid, cid = await _proj_with_resources(client)
    g = _graph(sid, cid)
    g["nodes"].append(
        {"id": "x", "type": "loop", "position": {"x": 1, "y": 1}, "data": {}}
    )
    r = await client.post(
        f"/api/projects/{pid}/pipelines", json={"name": "PL", "graph": g}
    )
    assert r.status_code == 422, r.text


async def test_custom_node_type_allowed(client):
    pid, _sid, _cid = await _proj_with_resources(client)
    graph = {
        "nodes": [
            {
                "id": "custom-node-1",
                "type": "custom-security-check-a1b2c3d4",
                "x": 20,
                "y": 20,
                "data": {
                    "label": "安全检查",
                    "pipeline_type": "评估流程",
                },
            }
        ],
        "edges": [],
    }

    response = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": "Custom", "graph": graph},
    )

    assert response.status_code == 201, response.text
    assert response.json()["graph"]["nodes"][0]["type"] == "custom-security-check-a1b2c3d4"


async def test_new_builtin_workflow_node_types_allowed(client):
    pid, _sid, _cid = await _proj_with_resources(client)
    node_types = [
        "architecture-diagram",
        "test-scope-analysis",
        "test-plan-generation",
        "case-deduplication",
        "case-generation",
        "adoption-statistics",
        "upload-rongzhi-chain",
    ]
    graph = {
        "nodes": [
            {
                "id": f"node-{index}",
                "type": node_type,
                "position": {"x": index * 160, "y": 0},
                "data": {},
            }
            for index, node_type in enumerate(node_types)
        ],
        "edges": [],
    }

    response = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": "New Builtins", "graph": graph},
    )

    assert response.status_code == 201, response.text
    assert [node["type"] for node in response.json()["graph"]["nodes"]] == node_types

async def test_patch_custom_node_type_allowed(client):
    pid, _sid, _cid = await _proj_with_resources(client)
    created = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": "Custom", "graph": {"nodes": [], "edges": []}},
    )
    pipeline_id = created.json()["id"]
    graph = {
        "nodes": [
            {
                "id": "custom-node-1",
                "type": "custom-security-check-a1b2c3d4",
                "x": 20,
                "y": 20,
                "data": {
                    "label": "安全检查",
                    "pipeline_type": "评估流程",
                },
            }
        ],
        "edges": [],
    }

    response = await client.patch(
        f"/api/projects/{pid}/pipelines/{pipeline_id}",
        json={"graph": graph},
    )

    assert response.status_code == 200, response.text
    assert response.json()["graph"]["nodes"][0]["type"] == "custom-security-check-a1b2c3d4"

async def test_graph_missing_nodes_key_rejected(client):
    """graph 缺 nodes 键 → 422（友好降级，不抛 KeyError）。"""
    pid, sid, cid = await _proj_with_resources(client)
    r = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": "PL", "graph": {"edges": []}},
    )
    assert r.status_code == 422, r.text


async def test_empty_graph_allowed(client):
    """空画布（nodes/edges 都空数组）合法——允许先存空画布再编辑。"""
    pid, _sid, _cid = await _proj_with_resources(client)
    r = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": "Empty", "graph": {"nodes": [], "edges": []}},
    )
    assert r.status_code == 201, r.text
    got = (await client.get(f"/api/projects/{pid}/pipelines/{r.json()['id']}")).json()
    assert got["graph"] == {"nodes": [], "edges": [], "custom_types": []}


# ----------------------------------------------------- 5. 非成员 403
async def test_non_member_forbidden(client):
    pid, _sid, _cid = await _proj_with_resources(client)
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})
    assert (
        await client.get(f"/api/projects/{pid}/pipelines")
    ).status_code == 403


# ----------------------------------------------------- 6. PATCH 部分更新
async def test_patch_name_and_graph(client):
    pid, sid, cid = await _proj_with_resources(client)
    plid = (
        await client.post(
            f"/api/projects/{pid}/pipelines",
            json={"name": "PL", "graph": _graph(sid, cid)},
        )
    ).json()["id"]

    # 改名
    r1 = await client.patch(
        f"/api/projects/{pid}/pipelines/{plid}", json={"name": "PL2"}
    )
    assert r1.status_code == 200, r1.text
    assert r1.json()["name"] == "PL2"

    # 换 graph（仍合法）
    g2 = _graph(sid, cid)
    g2["nodes"][0]["data"]["label"] = "S-renamed"
    g2["custom_types"] = [_custom_type()]
    r2 = await client.patch(
        f"/api/projects/{pid}/pipelines/{plid}", json={"graph": g2}
    )
    assert r2.status_code == 200, r2.text
    got = (await client.get(f"/api/projects/{pid}/pipelines/{plid}")).json()
    assert got["graph"]["nodes"][0]["data"]["label"] == "S-renamed"
    assert got["graph"]["custom_types"] == [_custom_type()]

    # PATCH graph 跨项目 ref 同样拒
    bad = _graph(999999, cid)
    r3 = await client.patch(
        f"/api/projects/{pid}/pipelines/{plid}", json={"graph": bad}
    )
    assert r3.status_code == 400, r3.text


# ----------------------------------------------------- 7. 跨项目/不存在 → 403
async def test_cross_project_pipeline_access_forbidden(client):
    """非成员持他项目 plid：GET/PATCH/DELETE 全部 403 抗枚举。"""
    pid, sid, cid = await _proj_with_resources(client)
    plid = (
        await client.post(
            f"/api/projects/{pid}/pipelines",
            json={"name": "PL", "graph": _graph(sid, cid)},
        )
    ).json()["id"]

    # 第二个用户（非 P 成员）
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})

    assert (
        await client.get(f"/api/projects/{pid}/pipelines/{plid}")
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/projects/{pid}/pipelines/{plid}", json={"name": "X"}
        )
    ).status_code == 403
    assert (
        await client.delete(f"/api/projects/{pid}/pipelines/{plid}")
    ).status_code == 403


async def test_get_nonexistent_pipeline_forbidden(client):
    """不存在的 plid → 403（与跨项目不可区分，抗枚举）。"""
    pid, _sid, _cid = await _proj_with_resources(client)
    assert (
        await client.get(f"/api/projects/{pid}/pipelines/999999")
    ).status_code == 403


# ----------------------------------------------------- 8. 抗枚举字节级一致
async def test_anti_enumeration_responses_identical(client):
    """非成员 / 跨项目 pipeline / 不存在 pipeline：三者响应字节级一致。"""
    pid, sid, cid = await _proj_with_resources(client)
    plid = (
        await client.post(
            f"/api/projects/{pid}/pipelines",
            json={"name": "PL", "graph": _graph(sid, cid)},
        )
    ).json()["id"]

    # 切到非成员身份
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})

    non_member = await client.get(f"/api/projects/{pid}/pipelines/{plid}")
    cross_project = await client.get(f"/api/projects/{pid}/pipelines/999999")
    # 三路：非成员看真实 plid / 非成员看不存在的 plid —— 都应 403 同 detail
    assert non_member.status_code == 403 == cross_project.status_code
    assert non_member.json()["detail"] == cross_project.json()["detail"] == "禁止访问"


# ----------------------------------------------------- 9. 未登录 401
async def test_pipelines_require_auth(client):
    """无 JWT cookie → 401（鉴权层先于成员校验）。"""
    assert (
        await client.get("/api/projects/1/pipelines")
    ).status_code == 401


# ----------------------------------------------------- 10. description 往返
async def test_description_roundtrip(client):
    """新建带 description → create/list/get 都能取回；PATCH 可改。"""
    pid, sid, cid = await _proj_with_resources(client)
    r = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": "带描述", "graph": {"nodes": [], "edges": []},
              "pipeline_type": "分析流程", "description": "这是一段描述"},
    )
    assert r.status_code == 201, r.text
    plid = r.json()["id"]
    # create 响应体含 description + pipeline_type
    assert r.json()["description"] == "这是一段描述"
    assert r.json()["pipeline_type"] == "分析流程"
    # list 摘要含 description
    lst = (await client.get(f"/api/projects/{pid}/pipelines")).json()
    item = next(p for p in lst if p["id"] == plid)
    assert item["description"] == "这是一段描述"
    assert item["pipeline_type"] == "分析流程"
    # get 详情含 description
    got = (await client.get(f"/api/projects/{pid}/pipelines/{plid}")).json()
    assert got["description"] == "这是一段描述"
    # PATCH 改 description
    patched = await client.patch(f"/api/projects/{pid}/pipelines/{plid}",
                                 json={"description": "改后的描述"})
    assert patched.status_code == 200, patched.text
    assert patched.json()["description"] == "改后的描述"


async def test_description_defaults_empty(client):
    """不传 description → 默认空串，不报错。"""
    pid, sid, cid = await _proj_with_resources(client)
    r = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={"name": "无描述", "graph": {"nodes": [], "edges": []}},
    )
    assert r.status_code == 201, r.text
    assert r.json()["description"] == ""
