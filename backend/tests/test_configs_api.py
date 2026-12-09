"""模型配置 CRUD API 的 TDD 测试（Task 4.1：重归属到 /api/projects/{pid}/configs）。

覆盖 4 个 spec 场景：
  1. 配置归属当前 project（masked_key 末 4 位 + 明文不在响应）；
  2. 默认模型 per-project 独立（A 设默认不影响 B）；
  3. 跨项目（非成员）403；
  4. 未登录 401。

另覆盖 list 掩码、set_default、delete、/test 端点 ok/400（用 monkeypatch 替换 get_client）。
"""
import pytest

pytestmark = pytest.mark.asyncio


async def _proj_with_secret(client, secret_name="OPENAI", value="sk-test-1234567890", uname="owner"):
    """注册+登录+建项目+建秘钥，返回 pid。秘钥默认名 OPENAI、值 sk-test-1234567890。"""
    await client.post("/api/auth/register", json={"username": uname, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": uname, "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    await client.post(f"/api/projects/{pid}/secrets", json={"name": secret_name, "value": value})
    return pid


# ============================ spec 4 场景 ============================


async def test_create_config_bound_to_project(client):
    """场景 1：配置归属当前 project；masked_key 末 4 位；明文不外泄。"""
    pid = await _proj_with_secret(client)
    r = await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "secret_name": "OPENAI"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["model"] == "gpt-4o-mini"
    assert body["masked_key"].endswith("7890")
    assert "sk-test-1234567890" not in r.text   # 明文绝不出现
    # key_env 字段已彻底删除
    assert "key_env" not in body


async def test_default_config_per_project_independent(client):
    """场景 2：A 项目设默认不影响 B 项目（partial unique per-project 保证独立）。"""
    pidA = await _proj_with_secret(client, uname="alice")
    pidB = await _proj_with_secret(client, uname="bob")
    # pidB 创建后当前会话以 bob 登录；操作 pidA 前切回 alice
    await client.post("/api/auth/login", json={"username": "alice", "password": "secret123"})
    cA = (await client.post(f"/api/projects/{pidA}/configs", json={
        "provider": "openai", "base_url": None, "model": "mA", "secret_name": "OPENAI"})).json()
    cA2 = (await client.post(f"/api/projects/{pidA}/configs", json={
        "provider": "openai", "base_url": None, "model": "mA2", "secret_name": "OPENAI"})).json()
    # A 设 cA2 为默认
    r = await client.post(f"/api/projects/{pidA}/configs/{cA2['id']}/default")
    assert r.status_code == 200, r.text
    # 切到 B 登录，B 的 configs 应全部非默认
    await client.post("/api/auth/login", json={"username": "bob", "password": "secret123"})
    configsB = (await client.get(f"/api/projects/{pidB}/configs")).json()
    assert all(not c["is_default"] for c in configsB)


async def test_cross_project_forbidden(client):
    """场景 3：非成员访问他人项目 configs → 403（抗枚举，不暴露存在性）。"""
    pid = await _proj_with_secret(client)
    # 另注册一个无关用户
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})
    assert (await client.get(f"/api/projects/{pid}/configs")).status_code == 403


async def test_configs_require_auth(client):
    """场景 4：未登录 → 401（即使 pid 不存在也先 401）。"""
    assert (await client.get("/api/projects/1/configs")).status_code == 401


# ============================ 其他 CRUD / 端点 ============================


async def test_list_configs_returns_masked(client):
    """list 端点同样掩码（批量取 secret，避免 N+1）。"""
    pid = await _proj_with_secret(client)
    await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "secret_name": "OPENAI"})
    resp = await client.get(f"/api/projects/{pid}/configs")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["masked_key"].endswith("7890")
    assert "sk-test-1234567890" not in resp.text


async def test_get_config_detail(client):
    """GET 单个 config 详情。"""
    pid = await _proj_with_secret(client)
    c = (await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "secret_name": "OPENAI"})).json()
    r = await client.get(f"/api/projects/{pid}/configs/{c['id']}")
    assert r.status_code == 200
    assert r.json()["masked_key"].endswith("7890")


async def test_set_default_config(client):
    """set_default per-project：A 项目内两条 config，设第二条为默认。"""
    pid = await _proj_with_secret(client)
    r1 = (await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "mA", "secret_name": "OPENAI"})).json()
    r2 = (await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "mA2", "secret_name": "OPENAI"})).json()
    resp = await client.post(f"/api/projects/{pid}/configs/{r2['id']}/default")
    assert resp.status_code == 200, resp.text
    listing = (await client.get(f"/api/projects/{pid}/configs")).json()
    default = [c for c in listing if c["is_default"]]
    assert len(default) == 1 and default[0]["id"] == r2["id"]


async def test_delete_config(client):
    """DELETE config → 204，list 归零。"""
    pid = await _proj_with_secret(client)
    c = (await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "secret_name": "OPENAI"})).json()
    d = await client.delete(f"/api/projects/{pid}/configs/{c['id']}")
    assert d.status_code == 204
    assert len((await client.get(f"/api/projects/{pid}/configs")).json()) == 0


async def test_create_config_with_unknown_secret_name_400(client):
    """secret_name 不存在 → 400「所选环境变量不存在」（i18n 后文案）。"""
    pid = await _proj_with_secret(client)
    r = await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini",
        "secret_name": "NOPE_NOT_EXIST"})
    assert r.status_code == 400
    assert "环境变量不存在" in r.text


async def test_create_config_without_secret_name(client):
    """secret_name=None → secret_id=None（本地无 key 部署），masked_key=<unset>。"""
    pid = await _proj_with_secret(client)
    r = await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "secret_name": None})
    assert r.status_code == 201, r.text
    assert r.json()["masked_key"] == "<unset>"


# ============================ /test 端点 ============================


class _OkClient:
    async def test_connection(self):
        return None


class _FailClient:
    async def test_connection(self):
        from app.services.provider import ProviderError
        raise ProviderError("401 unauthorized")


async def test_connectivity_ok(client, monkeypatch):
    """/test 成功 → 200 {ok:true}。"""
    from app.routers import configs as cfg_router
    monkeypatch.setattr(cfg_router, "get_client", lambda c: _OkClient())
    pid = await _proj_with_secret(client)
    c = (await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "secret_name": "OPENAI"})).json()
    resp = await client.post(f"/api/projects/{pid}/configs/{c['id']}/test")
    assert resp.status_code == 200 and resp.json() == {"ok": True}


async def test_connectivity_failure_returns_400(client, monkeypatch):
    """/test 失败（ProviderError）→ 400 {ok:false,detail}。"""
    from app.routers import configs as cfg_router
    monkeypatch.setattr(cfg_router, "get_client", lambda c: _FailClient())
    pid = await _proj_with_secret(client)
    c = (await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "secret_name": "OPENAI"})).json()
    resp = await client.post(f"/api/projects/{pid}/configs/{c['id']}/test")
    assert resp.status_code == 400
    assert resp.json() == {"ok": False, "detail": "401 unauthorized"}
