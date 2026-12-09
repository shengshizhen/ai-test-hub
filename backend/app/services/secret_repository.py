"""项目秘钥库仓库（Task 3.1）。

负责 ``ProjectSecret`` 的持久化查询。明文加密在路由层完成（调 ``encrypt_secret``），
本仓库只接收 ``encrypted_value`` 密文落盘——仓库层永不接触明文，是密文落盘不变量
的关键边界。

接口：
  - ``upsert_secret``：先查同名 → 冲突抛 ``SecretNameExists``；否则插新 + commit。
  - ``list_secrets``：返回某项目的全部秘钥（按 id 稳定排序），调用方负责掩码。
  - ``get_by_name``：按 (project_id, name) 取单条；不存在返回 None。
  - ``delete_secret``：按对象删除，commit 处的 ``IntegrityError`` 由路由层捕获
    （``ModelConfig.secret_id`` 的 ``ondelete=RESTRICT`` 在被引用时触发）。

设计要点：
  - 同名冲突用**应用层预查**（``select`` 先看再插）而非直接捕获 DB 唯一约束异常，
    这样能在路由层给出精确的 400「秘钥名已存在」，避免与 ``IntegrityError`` 的
    多义性（RESTRICT / UNIQUE）混淆。
  - 删除的 ``IntegrityError`` 必须在**路由层的 commit 处**捕获，故本仓库的
    ``delete_secret`` 不吞异常——把 commit 留给路由层在 ``try/except`` 中执行，
    本方法只 ``delete`` + ``flush``。
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ProjectSecret


class SecretNameExists(Exception):
    """同名秘钥已存在（``UNIQUE(project_id, name)`` 冲突），路由层映射 400。"""


async def get_by_name(
    db: AsyncSession, *, project_id: int, name: str
) -> ProjectSecret | None:
    """按 (project_id, name) 取单条秘钥；不存在返回 None。"""
    result = await db.execute(
        select(ProjectSecret).where(
            ProjectSecret.project_id == project_id,
            ProjectSecret.name == name,
        )
    )
    return result.scalars().first()


async def upsert_secret(
    db: AsyncSession, *, project_id: int, name: str, encrypted_value: str
) -> ProjectSecret:
    """插入新秘钥（密文落盘）。

    同名冲突（应用层预查命中）抛 ``SecretNameExists``，路由层映射为
    400「秘钥名已存在」。明文已在路由层经 ``encrypt_secret`` 加密，本方法只
    接触密文。

    Returns:
        已 commit + refresh 的 ``ProjectSecret``（含 id）。
    """
    existing = await get_by_name(db, project_id=project_id, name=name)
    if existing is not None:
        raise SecretNameExists(name)
    secret = ProjectSecret(
        project_id=project_id, name=name, encrypted_value=encrypted_value
    )
    db.add(secret)
    await db.commit()
    await db.refresh(secret)
    return secret


async def list_secrets(db: AsyncSession, *, project_id: int) -> list[ProjectSecret]:
    """返回某项目的全部秘钥，按 id 稳定排序。掩码由路由层在内存解密后计算。"""
    result = await db.execute(
        select(ProjectSecret)
        .where(ProjectSecret.project_id == project_id)
        .order_by(ProjectSecret.id)
    )
    return list(result.scalars().all())


async def delete_secret(db: AsyncSession, secret: ProjectSecret) -> None:
    """标记秘钥待删并 flush（不 commit）。

    commit 留给路由层在 ``try/except IntegrityError`` 中执行，以便捕获
    ``ModelConfig.secret_id`` 的 ``ondelete=RESTRICT`` 约束（被引用时 DB 拒绝删除）。
    本方法若直接 commit 会吞掉该异常的路由层处理时机。
    """
    await db.delete(secret)
    await db.flush()
