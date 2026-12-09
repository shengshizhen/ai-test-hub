"""项目秘钥库 API（Task 3.1）安全验收。

覆盖 Design Doc §7 秘钥库 + §4 不变量：
  - 密文落盘（DB grep 无明文）；
  - GET 只返掩码末 4 位，明文绝不出现；
  - 同名冲突 400；
  - 被 ModelConfig 引用删除 400（FK RESTRICT）；
  - 未引用删除 204；
  - 非成员 403。
"""
import pytest

pytestmark = pytest.mark.asyncio


async def _proj(client, name="owner"):
    """注册+登录+建项目，返回项目 id。"""
    await client.post("/api/auth/register", json={"username": name, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": name, "password": "secret123"})
    return (await client.post("/api/projects", json={"name": "P"})).json()["id"]


async def test_save_secret_ciphertext_no_plaintext(client, tmp_path):
    pid = await _proj(client)
    plain = "sk-test-1234567890abcdef"
    r = await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": plain})
    assert r.status_code == 201
    # POST 响应只返 {id, name}，绝不返 value / encrypted_value
    assert "value" not in r.json() and "encrypted_value" not in r.json()
    # 落盘的是密文：直接查 DB 无明文
    from app.db import session as dbs
    from app.db.models import ProjectSecret
    from sqlalchemy import select

    async with dbs.SessionLocal() as db:
        s = (
            await db.execute(
                select(ProjectSecret).where(ProjectSecret.project_id == pid)
            )
        ).scalar_one()
        assert plain not in s.encrypted_value
        assert s.encrypted_value.startswith("gAAAAA")  # Fernet token


async def test_list_secrets_returns_mask_only(client):
    pid = await _proj(client)
    await client.post(
        f"/api/projects/{pid}/secrets",
        json={"name": "OPENAI", "value": "sk-1234567890abcdef"},
    )
    r = await client.get(f"/api/projects/{pid}/secrets")
    items = r.json()
    assert len(items) == 1 and items[0]["name"] == "OPENAI"
    assert items[0]["masked"].endswith("cdef")
    assert "sk-1234567890abcdef" not in r.text  # 明文绝不出现


async def test_duplicate_name_rejected(client):
    pid = await _proj(client)
    await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": "k1"})
    r = await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": "k2"})
    assert r.status_code == 400 and "已存在" in r.json()["detail"]


async def test_delete_referenced_secret_blocked(client):
    pid = await _proj(client)
    await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": "k1"})
    # 造一个 config 引用该 secret（FK RESTRICT）
    from app.db import session as dbs
    from app.db.models import ModelConfig, ProjectSecret
    from sqlalchemy import select

    async with dbs.SessionLocal() as db:
        s = (
            await db.execute(
                select(ProjectSecret).where(ProjectSecret.project_id == pid)
            )
        ).scalar_one()
        db.add(
            ModelConfig(project_id=pid, provider="openai", model="gpt", secret_id=s.id)
        )
        await db.commit()
    r = await client.delete(f"/api/projects/{pid}/secrets/OPENAI")
    assert r.status_code == 400 and "引用" in r.json()["detail"]


async def test_delete_unreferenced_secret_ok(client):
    pid = await _proj(client)
    await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": "k1"})
    r = await client.delete(f"/api/projects/{pid}/secrets/OPENAI")
    assert r.status_code == 204
    assert len((await client.get(f"/api/projects/{pid}/secrets")).json()) == 0


async def test_secret_api_requires_member(client):
    pid = await _proj(client)
    # 换一个非成员用户
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})
    assert (await client.get(f"/api/projects/{pid}/secrets")).status_code == 403


async def test_db_file_contains_no_plaintext(client, tmp_path):
    """端到端 grep：保存 secret 后，落盘的 sqlite 文件字节流无明文 value。

    这是 Task 6.2 安全验收核心：加密发生在写入 DB 之前，落盘的是 Fernet
    密文；即使直接 grep sqlite 二进制，明文也绝不出现。conftest temp_db 把
    库挂在 tmp_path/test.db，故可直接读字节断言。
    """
    pid = await _proj(client)
    plain = "sk-DB-PLAIN-9f8e7d6c5b4a"
    r = await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": plain})
    assert r.status_code == 201
    # 读取落盘的 sqlite 文件字节流（绕过任何 ORM / 解密层）
    db_bytes = (tmp_path / "test.db").read_bytes()
    assert plain.encode() not in db_bytes   # 明文绝不入库
    # 反向佐证：Fernet 密文头确实落盘（防止“啥都没写”的伪绿）
    assert b"gAAAAA" in db_bytes


async def test_mask_exposes_only_last_four(client):
    """掩码回归补强：listed secret 只暴露末 4 位，前缀与中间段绝不外泄。"""
    pid = await _proj(client)
    plain = "sk-mask-PREFIX-mid-XYZW"
    await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": plain})
    body = (await client.get(f"/api/projects/{pid}/secrets")).json()
    item = body[0]
    assert item["masked"].endswith("XYZW")     # 末 4 位
    assert "PREFIX" not in item["masked"]      # 前缀不外泄
    assert "mid" not in item["masked"]         # 中间段不外泄
    assert plain not in repr(item)             # 整条明文不出现于序列化结果
