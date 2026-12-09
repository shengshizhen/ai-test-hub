"""Task 2.1：项目级 RBAC 依赖函数级抗枚举测试。

覆盖 4 场景（对齐 project-management spec）：
  1. member 访问 min_role=member 通过；
  2. member 访问 min_role=owner 被拦 403；
  3. 非成员（跨项目）访问被拦 403；
  4. 不存在项目被拦 403，且 message 与场景 3 完全一致（抗枚举）。

端点级抗枚举测试（真实 HTTP 响应字节比对）在 Task 6.1 补；本任务直测依赖函数
本身——FastAPI 依赖可脱离路由直接 await 调用。

注意：调用约定遵循**闭包工厂**签名——先 ``require_project_member(min_role=...)``
取内层 ``_dep``，再 ``await _dep(pid, db, user)``。``min_role`` 是闭包捕获量，
不是端点查询参数（防 ``?min_role=member`` 降级攻击）。
"""
import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.auth import hash_password
from app.db.models import Project, ProjectMember, User


async def _seed(db, owner="own", member="mem", outsider="out"):
    """造项目 + owner 成员 + member 成员 + 外部用户；返回 (pid, owner_id, member_id, outsider_id)。"""
    o = User(username=owner, password_hash=hash_password("secret123"))
    db.add(o)
    await db.flush()
    p = Project(name="p", owner_id=o.id)
    db.add(p)
    await db.flush()
    db.add(ProjectMember(project_id=p.id, user_id=o.id, role="owner"))

    mem_id = None
    if member:
        m = User(username=member, password_hash=hash_password("secret123"))
        db.add(m)
        await db.flush()
        db.add(ProjectMember(project_id=p.id, user_id=m.id, role="member"))
        mem_id = m.id

    out_id = None
    if outsider:
        out = User(username=outsider, password_hash=hash_password("secret123"))
        db.add(out)
        await db.flush()
        out_id = out.id

    await db.commit()
    return p.id, o.id, mem_id, out_id


@pytest.mark.asyncio
async def test_member_passes_member_level():
    """非 owner 的 member 访问 min_role=member 通过，返回 (project, member)。"""
    from app.db import session as dbs
    from app.deps import require_project_member

    async with dbs.SessionLocal() as db:
        pid, _owner_id, mem_id, _ = await _seed(db)
        mem = await db.get(User, mem_id)
        dep = require_project_member(min_role="member")
        project, m = await dep(pid, db, mem)
        assert project.id == pid
        assert m.role == "member"
        assert m.user_id == mem_id


@pytest.mark.asyncio
async def test_member_blocked_at_owner_level():
    """member 访问 min_role=owner 被拦 403。"""
    from app.db import session as dbs
    from app.deps import require_project_member

    async with dbs.SessionLocal() as db:
        pid, _owner_id, mem_id, _ = await _seed(db)
        mem = await db.get(User, mem_id)
        dep = require_project_member(min_role="owner")
        with pytest.raises(HTTPException) as exc:
            await dep(pid, db, mem)
        assert exc.value.status_code == 403
        assert exc.value.detail == "禁止访问"


@pytest.mark.asyncio
async def test_non_member_blocked():
    """非成员（无 ProjectMember 行）访问被拦 403。"""
    from app.db import session as dbs
    from app.deps import require_project_member

    async with dbs.SessionLocal() as db:
        pid, _owner_id, _mem_id, out_id = await _seed(db)
        out = await db.get(User, out_id)
        dep = require_project_member(min_role="member")
        with pytest.raises(HTTPException) as exc:
            await dep(pid, db, out)
        assert exc.value.status_code == 403
        assert exc.value.detail == "禁止访问"


@pytest.mark.asyncio
async def test_nonexistent_project_blocked_like_forbidden():
    """不存在的项目也 403，且 detail 与非成员完全一致（抗枚举：不可区分）。"""
    from app.db import session as dbs
    from app.deps import require_project_member

    async with dbs.SessionLocal() as db:
        _pid, _owner_id, _mem_id, out_id = await _seed(db)
        out = await db.get(User, out_id)
        dep = require_project_member(min_role="member")
        with pytest.raises(HTTPException) as exc:
            await dep(999999, db, out)
        assert exc.value.status_code == 403
        assert exc.value.detail == "禁止访问"  # 与 test_non_member_blocked 同


@pytest.mark.asyncio
async def test_owner_passes_owner_level():
    """owner 访问 min_role=owner 通过（owner 即最高级 member）。"""
    from app.db import session as dbs
    from app.deps import require_project_owner

    async with dbs.SessionLocal() as db:
        pid, owner_id, _mem_id, _ = await _seed(db)
        owner = await db.get(User, owner_id)
        dep = require_project_owner()
        project, m = await dep(pid, db, owner)
        assert project.id == pid
        assert m.role == "owner"


@pytest.mark.asyncio
async def test_anti_enumeration_messages_identical():
    """抗枚举硬约束：非成员与不存在项目的 403 异常 detail/status 完全相同。"""
    from app.db import session as dbs
    from app.deps import require_project_member

    async with dbs.SessionLocal() as db:
        pid, _owner_id, _mem_id, out_id = await _seed(db)
        out = await db.get(User, out_id)
        dep = require_project_member(min_role="member")

        non_member_exc = None
        nonexistent_exc = None
        try:
            await dep(pid, db, out)
        except HTTPException as e:
            non_member_exc = e
        try:
            await dep(999999, db, out)
        except HTTPException as e:
            nonexistent_exc = e

        assert non_member_exc is not None and nonexistent_exc is not None
        # 两种情况 status + detail 字节级一致——攻击者无从区分"项目不存在"与"无权限"
        assert non_member_exc.status_code == nonexistent_exc.status_code == 403
        assert non_member_exc.detail == nonexistent_exc.detail == "禁止访问"


# ---------------------------------------------------------------------------
# Task 6.1：端点级抗枚举测试（真 HTTP 请求，跨项目/非成员/项目不存在 不可区分）
#
# 函数级用例（上方）直测依赖本身；此处经 httpx ``client`` 走完整路由链路，
# 验证 FastAPI 把依赖抛出的 HTTPException 原样序列化为响应体——三类 403 的
# ``detail`` 字段在 HTTP 层字节级一致（抗枚举核心：跨项目 / 非成员 / 不存在
# 项目不可区分）。同时补 member 在自己项目内的正向边界用例（非全拒）。
# ---------------------------------------------------------------------------

# 抗枚举统一断言值
_FORBIDDEN = "禁止访问"


async def _seed_two_projects(client):
    """造 o1/P1、o2/P2；o2 是 P2 成员但非 P1 成员。返回 (p1_id, p2_id)，并以 o2 登录收尾。"""
    for u in ("owner1", "owner2"):
        r = await client.post("/api/auth/register", json={"username": u, "password": "secret123"})
        assert r.status_code == 201, r.text
    # owner1 建 P1
    await client.post("/api/auth/login", json={"username": "owner1", "password": "secret123"})
    r = await client.post("/api/projects", json={"name": "P1"})
    assert r.status_code == 201, r.text
    p1 = r.json()["id"]
    # owner2 建 P2
    await client.post("/api/auth/login", json={"username": "owner2", "password": "secret123"})
    r = await client.post("/api/projects", json={"name": "P2"})
    assert r.status_code == 201, r.text
    p2 = r.json()["id"]
    return p1, p2


@pytest.mark.asyncio
async def test_endpoint_cross_project_nonmember_nonexistent_identical_403(client):
    """端点级抗枚举：o2（P2 成员）访问 P1 / 不存在项目 / 自身 P2 之外的资源。

    跨项目（P1）、非成员、项目不存在（pid=999999）三类场景在 configs / sessions /
    secrets / members 多类端点上均返回 403，且 ``detail`` 字段完全相同 ==
    ``"禁止访问"``——攻击者无法据响应体区分「项目不存在」与「无权限」。
    """
    p1, p2 = await _seed_two_projects(client)
    # 此时 client 已以 o2（P2 成员，非 P1 成员）登录

    # 多类端点 × 三类场景（跨项目 P1 / 不存在 999999）；P2 作为对照（应可访问）
    endpoints = [
        ("GET", f"/api/projects/{p1}/configs", None),
        ("GET", f"/api/projects/999999/configs", None),
        ("GET", f"/api/projects/{p1}/sessions", None),
        ("GET", f"/api/projects/999999/sessions", None),
        ("GET", f"/api/projects/{p1}/secrets", None),
        ("GET", f"/api/projects/999999/secrets", None),
        ("GET", f"/api/projects/{p1}/members", None),
        ("GET", f"/api/projects/999999/members", None),
    ]

    details = set()
    for method, path, body in endpoints:
        if method == "GET":
            r = await client.get(path)
        else:
            r = await client.post(path, json=body)
        assert r.status_code == 403, f"{method} {path} => {r.status_code} {r.text}"
        detail = r.json()["detail"]
        assert detail == _FORBIDDEN, f"{method} {path} detail={detail!r}"
        details.add(detail)

    # 抗枚举核心：所有 403 响应体 detail 收敛为单一字符串
    assert details == {_FORBIDDEN}


@pytest.mark.asyncio
async def test_endpoint_nonexistent_project_detail_equals_cross_project(client):
    """跨项目 403 与项目不存在 403 的响应体在 HTTP 层字节级一致（单点强断言）。

    brief Step 1 原始用例的端点化版本：用同一端点（GET configs）比对两类 403。
    """
    p1, p2 = await _seed_two_projects(client)

    r_cross = await client.get(f"/api/projects/{p1}/configs")          # o2 访问 P1（跨项目/非成员）
    r_nonexistent = await client.get("/api/projects/999999/configs")   # 任意用户访问不存在项目

    assert r_cross.status_code == r_nonexistent.status_code == 403
    assert r_cross.json()["detail"] == r_nonexistent.json()["detail"] == _FORBIDDEN


@pytest.mark.asyncio
async def test_member_can_operate_within_own_project(client):
    """正向边界：o2 在自己所属的 P2 内可正常操作（建 session / 列 configs / 用 secret）。

    验证 member 权限边界正确——抗枚举 403 不是「全拒」，member 在自己项目内仍可
    读写资源（status 200/201，非 403）。
    """
    p1, p2 = await _seed_two_projects(client)
    # client 已以 o2 登录；o2 是 P2 的 owner（创建者），即 member+

    # 列 configs（空列表也行，关键是不被 403）
    r = await client.get(f"/api/projects/{p2}/configs")
    assert r.status_code == 200, r.text
    assert r.json() == []

    # 建 session（member 可操作）
    r = await client.post(f"/api/projects/{p2}/sessions", json={"title": "t"})
    assert r.status_code == 201, r.text
    sid = r.json()["id"]

    # 列 session
    r = await client.get(f"/api/projects/{p2}/sessions")
    assert r.status_code == 200, r.text
    assert any(s["id"] == sid for s in r.json())

    # 用 secret（member 可操作）
    r = await client.post(
        f"/api/projects/{p2}/secrets",
        json={"name": "K", "value": "v"},
    )
    assert r.status_code == 201, r.text
    assert set(r.json().keys()) >= {"id", "name"}

    # 列 secret（响应只返掩码）
    r = await client.get(f"/api/projects/{p2}/secrets")
    assert r.status_code == 200, r.text
    assert any(s["name"] == "K" for s in r.json())
