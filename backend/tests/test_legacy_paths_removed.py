"""旧顶层路径 /api/configs、/api/sessions 已干净移除（无 shim）。

Task 4.4 验收：4.1/4.2 把 router prefix 迁到 /api/projects/{pid}/... 后，
已认证用户访问旧顶层路径应 404（路由不存在，无业务处理）。
"""
import pytest

pytestmark = pytest.mark.asyncio


async def _login(client, username="u"):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})


async def test_legacy_configs_path_gone(client):
    """GET /api/configs 不再被任何 router 挂载 → 404。"""
    await _login(client)
    r = await client.get("/api/configs")
    assert r.status_code == 404


async def test_legacy_sessions_path_gone(client):
    """GET /api/sessions 不再被任何 router 挂载 → 404。"""
    await _login(client)
    r = await client.get("/api/sessions")
    assert r.status_code == 404
