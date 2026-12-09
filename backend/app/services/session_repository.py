"""会话与消息仓库（per-project CRUD）。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Message, Session


async def create_session(db: AsyncSession, project_id: int, title: str = "新对话") -> Session:
    s = Session(project_id=project_id, title=title)
    db.add(s)
    await db.flush()
    return s


async def get_session(db: AsyncSession, session_id: int, project_id: int) -> Session | None:
    result = await db.execute(
        select(Session).where(Session.id == session_id, Session.project_id == project_id)
    )
    return result.scalars().first()


async def list_sessions(db: AsyncSession, project_id: int) -> list[Session]:
    res = await db.execute(
        select(Session).where(Session.project_id == project_id).order_by(Session.id.desc())
    )
    return list(res.scalars().all())


async def add_message(db: AsyncSession, session_id: int, role: str, content: str) -> Message:
    # 不变：归属经 session 间接判定（router 先校验 session 归属）
    m = Message(session_id=session_id, role=role, content=content)
    db.add(m)
    await db.flush()
    return m


async def list_messages(db: AsyncSession, session_id: int) -> list[Message]:
    res = await db.execute(
        select(Message).where(Message.session_id == session_id).order_by(Message.id)
    )
    return list(res.scalars().all())
