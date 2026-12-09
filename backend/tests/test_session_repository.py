"""会话/消息仓库测试（Task 4.2：迁 project_id）。

session_repository 签名已全改 project_id（1.1 落地）；session.project_id 是
FK 指向 projects.id（PRAGMA foreign_keys=ON），故需先建 Project 取 project_id，
再 create_session / get_session（保留原测试意图：create+get / missing /
add+list_messages / empty）。
"""
import pytest

from app.db import session as db_session
from app.db.models import Project, ProjectMember, User
from app.services import session_repository as repo


async def _seed_project():
    """建 User + Project(+ owner 成员关系) 返回 project_id。

    session.project_id 是 FK 指向 projects.id；projects.owner_id NOT NULL 且
    需配套 ProjectMember(owner) 以满足成员语义。返回 project_id 供 session CRUD。
    """
    async with db_session.SessionLocal() as db:
        u = User(username="owner", password_hash="x")
        db.add(u)
        await db.flush()
        p = Project(name="P1", owner_id=u.id)
        db.add(p)
        await db.flush()
        db.add(ProjectMember(project_id=p.id, user_id=u.id, role="owner"))
        await db.commit()
        await db.refresh(p)
        return p.id


@pytest.mark.asyncio
async def test_create_and_get_session():
    pid = await _seed_project()
    async with db_session.SessionLocal() as db:
        s = await repo.create_session(db, pid, title="第一会话")
        await db.commit()
        got = await repo.get_session(db, s.id, pid)
        assert got is not None
        assert got.title == "第一会话"


@pytest.mark.asyncio
async def test_get_session_missing():
    pid = await _seed_project()
    async with db_session.SessionLocal() as db:
        # 不存在的 session id → None
        assert await repo.get_session(db, 9999, pid) is None


@pytest.mark.asyncio
async def test_add_and_list_messages_in_order():
    pid = await _seed_project()
    async with db_session.SessionLocal() as db:
        s = await repo.create_session(db, pid)
        await db.commit()
        await repo.add_message(db, s.id, "user", "你好")
        await repo.add_message(db, s.id, "assistant", "你好，有何帮助？")
        await db.commit()
        msgs = await repo.list_messages(db, s.id)
        assert [m.role for m in msgs] == ["user", "assistant"]
        assert msgs[0].content == "你好"


@pytest.mark.asyncio
async def test_list_messages_empty():
    pid = await _seed_project()
    async with db_session.SessionLocal() as db:
        s = await repo.create_session(db, pid)
        await db.commit()
        assert await repo.list_messages(db, s.id) == []
