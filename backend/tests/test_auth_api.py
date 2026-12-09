"""注册/登录/me/登出 API 测试。"""
import pytest

pytestmark = pytest.mark.asyncio


async def test_register_success(client):
    resp = await client.post("/api/auth/register", json={
        "username": "alice", "password": "secret123",
    })
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["username"] == "alice"
    assert "password" not in resp.text
    assert "password_hash" not in resp.text
    # 注册不自动登录：无 cookie
    assert resp.cookies.get("aitesthub_token") is None


async def test_register_duplicate_username(client):
    await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    resp = await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    assert resp.status_code == 409
    assert "占用" in resp.json()["detail"]


async def test_register_invalid_username(client):
    # 太短
    r1 = await client.post("/api/auth/register", json={"username": "ab", "password": "secret123"})
    assert r1.status_code == 422
    # 非法字符
    r2 = await client.post("/api/auth/register", json={"username": "bad name!", "password": "secret123"})
    assert r2.status_code == 422


async def test_register_short_password(client):
    r = await client.post("/api/auth/register", json={"username": "carol", "password": "1234567"})
    assert r.status_code == 422


async def test_password_hashed_no_plaintext(client):
    await client.post("/api/auth/register", json={"username": "dave", "password": "secret123"})
    # 直接查库确认 bcrypt 哈希、无明文
    from app.db.session import SessionLocal
    from app.db.models import User
    from sqlalchemy import select
    async with SessionLocal() as db:
        u = (await db.execute(select(User).where(User.username == "dave"))).scalar_one()
        assert u.password_hash.startswith("$2")
        assert "secret123" not in u.password_hash


async def test_login_success_sets_cookie(client):
    await client.post("/api/auth/register", json={"username": "eve", "password": "secret123"})
    resp = await client.post("/api/auth/login", json={"username": "eve", "password": "secret123"})
    assert resp.status_code == 200, resp.text
    assert resp.cookies.get("aitesthub_token") is not None
    body = resp.json()
    assert body["username"] == "eve"
    assert "password" not in resp.text


async def test_login_wrong_password(client):
    await client.post("/api/auth/register", json={"username": "frank", "password": "secret123"})
    resp = await client.post("/api/auth/login", json={"username": "frank", "password": "WRONG"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "用户名或密码错误"
    assert resp.cookies.get("aitesthub_token") is None


async def test_login_unknown_username_same_message(client):
    resp = await client.post("/api/auth/login", json={"username": "ghost", "password": "whatever"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "用户名或密码错误"   # 与密码错完全一致


async def test_me_returns_current_user_without_sensitive(client):
    await client.post("/api/auth/register", json={"username": "grace", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "grace", "password": "secret123"})
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 200
    body = resp.json()
    assert body["username"] == "grace"
    assert "password_hash" not in body
    assert "password" not in body


async def test_me_without_token_returns_401(client):
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 401


async def test_me_with_invalid_token_returns_401(client):
    resp = await client.get("/api/auth/me", cookies={"aitesthub_token": "garbage"})
    assert resp.status_code == 401


async def test_logout_deletes_cookie(client):
    await client.post("/api/auth/register", json={"username": "heidi", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "heidi", "password": "secret123"})
    resp = await client.post("/api/auth/logout")
    assert resp.status_code == 200
    # cookie 被服务端删除（Set-Cookie expires=0 / Max-Age=0）
    sc = resp.headers.get("set-cookie", "")
    assert "aitesthub_token=" in sc and ("Max-Age=0" in sc or "expires=" in sc.lower())
