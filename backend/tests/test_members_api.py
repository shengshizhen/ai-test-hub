"""Task 2.3：成员管理 router 测试（HTTP 层）。

覆盖 brief 5 场景：
  1. owner 加已注册用户名为 member → 201 role=member，列表可见；
  2. 加不存在用户名 → 400「用户不存在」，不创建成员行（抗枚举语义边界：
     owner 合法业务操作走 400 业务错误；403 仅用于项目访问场景）；
  3. member 加成员 → 403（member+owner 校验由 require_project_owner 保证）；
  4. owner 移除成员使其失权（再访问项目 403）；
  5. 不可移除最后一个 owner → 409（防自锁守卫）。
"""
import pytest

pytestmark = pytest.mark.asyncio


async def _owner_and_project(client, name="owner"):
    """注册 + 登录 + 建项目；返回项目 id（创建者自动 owner）。"""
    await client.post("/api/auth/register", json={"username": name, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": name, "password": "secret123"})
    return (await client.post("/api/projects", json={"name": "P"})).json()["id"]


# ---------------------------------------------------------------- 1
async def test_add_existing_username_as_member(client):
    pid = await _owner_and_project(client)
    await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    r = await client.post(f"/api/projects/{pid}/members", json={"username": "bob"})
    assert r.status_code == 201 and r.json()["role"] == "member"
    members = (await client.get(f"/api/projects/{pid}/members")).json()
    assert any(m["username"] == "bob" for m in members)


# ---------------------------------------------------------------- 2
async def test_add_nonexistent_username_friendly_error(client):
    pid = await _owner_and_project(client)
    r = await client.post(f"/api/projects/{pid}/members", json={"username": "ghost"})
    assert r.status_code == 400 and "不存在" in r.json()["detail"]
    members = (await client.get(f"/api/projects/{pid}/members")).json()
    assert all(m["username"] != "ghost" for m in members)


# ---------------------------------------------------------------- 3
async def test_member_cannot_add_member(client):
    pid = await _owner_and_project(client)
    await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    await client.post(f"/api/projects/{pid}/members", json={"username": "bob"})
    await client.post("/api/auth/login", json={"username": "bob", "password": "secret123"})
    await client.post("/api/auth/register", json={"username": "carol", "password": "secret123"})
    r = await client.post(f"/api/projects/{pid}/members", json={"username": "carol"})
    assert r.status_code == 403


# ---------------------------------------------------------------- 4
async def test_owner_remove_member(client):
    pid = await _owner_and_project(client)
    await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    await client.post(f"/api/projects/{pid}/members", json={"username": "bob"})
    bob_id = [
        m for m in (await client.get(f"/api/projects/{pid}/members")).json()
        if m["username"] == "bob"
    ][0]["user_id"]
    r = await client.delete(f"/api/projects/{pid}/members/{bob_id}")
    assert r.status_code == 204
    # bob 失权：访问项目详情 403
    await client.post("/api/auth/login", json={"username": "bob", "password": "secret123"})
    assert (await client.get(f"/api/projects/{pid}")).status_code == 403


# ---------------------------------------------------------------- 5
async def test_cannot_remove_last_owner(client):
    pid = await _owner_and_project(client)
    me = (await client.get("/api/auth/me")).json()["id"]
    r = await client.delete(f"/api/projects/{pid}/members/{me}")
    assert r.status_code == 409 and "负责人" in r.json()["detail"]
