"""per-project 隔离测试（Task 4.4：从 per-user 语义迁到 per-project）。

原 per-user 语义（owner_id / /api/configs / /api/sessions）已彻底移除。
本文件验证新 per-project 语义：
  1. config list 只返回当前 project 的 configs（跨 project 不可见）；
  2. 跨 project（非成员）访问他项目 config → 403（抗枚举，不泄露存在性）；
  3. config 归属 project_id（路径 pid），不再有 owner_id 字段；
  4. 默认配置 per-project 独立（A 项目设默认不影响 B）；
  5. session per-project：A 项目 session 不在 B 项目列表；跨 project 访问 403。
"""
import pytest

pytestmark = pytest.mark.asyncio


async def _login(client, username):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})


async def _proj_with_secret(client, uname, secret_name="OPENAI", value="sk-test-1234567890"):
    """注册+登录+建项目+建秘钥，返回 pid。创建者自动成为 project owner。"""
    await _login(client, uname)
    pid = (await client.post("/api/projects", json={"name": f"P-{uname}"})).json()["id"]
    await client.post(f"/api/projects/{pid}/secrets", json={"name": secret_name, "value": value})
    return pid


def _cfg_json(client, pid, provider="openai", model="gpt-4o-mini", secret_name="OPENAI"):
    """config 创建 payload 构造（仅 project-scoped 字段，无 key_env）。"""
    return {
        "provider": provider, "base_url": None, "model": model, "secret_name": secret_name,
    }


# ============================ per-project 隔离 ============================


async def test_config_list_only_returns_own_project(client):
    """场景 1：member 只见其所属 project 的 configs（A 项目 config 不出现在 B 项目列表）。"""
    pidA = await _proj_with_secret(client, "alice")
    await client.post(f"/api/projects/{pidA}/configs", json=_cfg_json(client, pidA))

    pidB = await _proj_with_secret(client, "bob", secret_name="ANTHROPIC", value="sk-ant-abcdef")
    await client.post(f"/api/projects/{pidB}/configs", json={
        "provider": "anthropic", "base_url": None, "model": "claude", "secret_name": "ANTHROPIC"})

    # bob 当前登录，查 B 项目 configs：只见 B 的，不见 A 的
    resp = await client.get(f"/api/projects/{pidB}/configs")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["model"] == "claude"
    # A 的 model 不会泄漏到 B 列表
    assert all(c["model"] != "gpt-4o-mini" for c in items)


async def test_config_cross_project_access_returns_403(client):
    """场景 2：非成员访问他项目 config → 403（抗枚举，GET/POST default/DELETE 全 403）。"""
    pidA = await _proj_with_secret(client, "alice")
    cA = (await client.post(f"/api/projects/{pidA}/configs", json=_cfg_json(client, pidA))).json()

    # bob 另注册登录（非 A 项目成员）
    pidB = await _proj_with_secret(client, "bob", secret_name="ANTHROPIC", value="sk-ant-abcdef")
    # bob 试图通过 A 的路径访问 A 的 config：非成员 → 403
    assert (await client.get(f"/api/projects/{pidA}/configs/{cA['id']}")).status_code == 403
    assert (await client.post(f"/api/projects/{pidA}/configs/{cA['id']}/default")).status_code == 403
    assert (await client.delete(f"/api/projects/{pidA}/configs/{cA['id']}")).status_code == 403
    # 列表也 403（不泄露存在性）
    assert (await client.get(f"/api/projects/{pidA}/configs")).status_code == 403


async def test_config_create_binds_project(client):
    """场景 3：config 归属 project_id=路径 pid（不再有 owner_id 字段）。"""
    pid = await _proj_with_secret(client, "alice")
    r = await client.post(f"/api/projects/{pid}/configs", json=_cfg_json(client, pid))
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    # 直接查库确认 project_id 绑定（无 owner_id 列）
    from app.db.session import SessionLocal
    from app.db.models import ModelConfig
    from sqlalchemy import select
    async with SessionLocal() as db:
        c = (await db.execute(select(ModelConfig).where(ModelConfig.id == cid))).scalar_one()
        assert c.project_id == pid
        assert not hasattr(c, "owner_id")  # owner_id 字段已彻底移除


async def test_is_default_per_project_independent(client):
    """场景 4：per-project 默认独立——A 项目设默认不影响 B（API 固化）。"""
    pidA = await _proj_with_secret(client, "alice", secret_name="OA", value="sk-test-1234567890")
    a1 = (await client.post(f"/api/projects/{pidA}/configs",
                            json=_cfg_json(client, pidA, model="mA", secret_name="OA"))).json()
    a2 = (await client.post(f"/api/projects/{pidA}/configs",
                            json=_cfg_json(client, pidA, model="mA2", secret_name="OA"))).json()
    assert (await client.post(f"/api/projects/{pidA}/configs/{a2['id']}/default")).status_code == 200

    # B 项目独立 owner，设默认不应影响 A
    pidB = await _proj_with_secret(client, "bob", secret_name="OB", value="sk-bob-1234567890")
    b1 = (await client.post(f"/api/projects/{pidB}/configs",
                            json=_cfg_json(client, pidB, model="mB", secret_name="OB"))).json()
    assert (await client.post(f"/api/projects/{pidB}/configs/{b1['id']}/default")).status_code == 200

    # 切回 alice，A 的默认仍是 a2（未被 B 影响）
    await _login(client, "alice")
    listing = (await client.get(f"/api/projects/{pidA}/configs")).json()
    defaults = [c for c in listing if c["is_default"]]
    assert len(defaults) == 1 and defaults[0]["id"] == a2["id"]


async def test_session_isolation(client):
    """场景 5：session per-project——A 项目 session 不在 B 列表；跨 project 访问 403。"""
    pidA = await _proj_with_secret(client, "alice")
    sidA = (await client.post(f"/api/projects/{pidA}/sessions", json={"title": "A的会话"})).json()["id"]

    # bob 另起项目 B（非 A 成员）
    pidB = await _proj_with_secret(client, "bob", secret_name="ANTHROPIC", value="sk-ant-abcdef")
    # B 项目 sessions 列表为空（A 的 session 不泄漏）
    assert (await client.get(f"/api/projects/{pidB}/sessions")).json() == []
    # bob 跨 project 访问 A 的 session messages → 403（不泄露存在性）
    assert (await client.get(f"/api/projects/{pidA}/sessions/{sidA}/messages")).status_code == 403


async def test_skills_require_login(client):
    """/api/skills 仍要求登录（未登录 401，登录后 200）。"""
    assert (await client.get("/api/skills")).status_code == 401
    await _login(client, "alice")
    assert (await client.get("/api/skills")).status_code == 200
