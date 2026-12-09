"""需求仓库：per-project 需求的 CRUD + 统计 + display_id 生成。

display_id（格式 RZ-{pk:05d}）在 create_requirement 中动态拼接，不持久化存储。
"""
from __future__ import annotations

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Requirement


async def create_requirement(
    db: AsyncSession,
    project_id: int,
    title: str,
    priority: str = "中",
    status: str = "待处理",
    manager: str = "",
    type: str = "功能需求",
    prd_filename: str | None = None,
    commit_id: str | None = None,
    commit: bool = True,
) -> Requirement:
    """创建需求：INSERT 后 flush 获取 PK，动态设置 display_id 后返回。

    display_id 不是数据库列，仅在 ORM 对象上作为实例属性存在，供 router 层读取。
    """
    req = Requirement(
        project_id=project_id,
        title=title,
        priority=priority,
        status=status,
        manager=manager,
        type=type,
        prd_filename=prd_filename,
        commit_id=commit_id,
    )
    db.add(req)
    await db.flush()  # 获取 req.id
    if commit:
        await db.commit()
        await db.refresh(req)
    req.display_id = f"RZ-{req.id:05d}"  # 动态属性，不存库
    return req


async def list_requirements(
    db: AsyncSession,
    project_id: int,
    status: str | None = None,
    search: str | None = None,
) -> list[Requirement]:
    """列出项目下的需求，支持可选 status 筛选与 title 模糊搜索。

    按 create_date DESC, id DESC 排序。
    """
    stmt = select(Requirement).where(Requirement.project_id == project_id)

    if status:
        stmt = stmt.where(Requirement.status == status)

    if search:
        stmt = stmt.where(Requirement.title.like(f"%{search}%"))

    stmt = stmt.order_by(Requirement.create_date.desc(), Requirement.id.desc())

    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_requirements_page(
    db: AsyncSession,
    project_id: int,
    *,
    page: int,
    page_size: int,
    status: str | None = None,
    search: str | None = None,
) -> tuple[list[Requirement], int]:
    """Return one deterministic page and the filtered total."""
    filters = [Requirement.project_id == project_id]
    if status:
        filters.append(Requirement.status == status)
    if search:
        filters.append(Requirement.title.like(f"%{search}%"))

    total = await db.scalar(
        select(func.count()).select_from(Requirement).where(*filters)
    )
    result = await db.execute(
        select(Requirement)
        .where(*filters)
        .order_by(Requirement.create_date.desc(), Requirement.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(result.scalars().all()), int(total or 0)


async def get_requirement(
    db: AsyncSession, project_id: int, req_id: int
) -> Requirement | None:
    """按 id + project_id 双重校验获取需求；不存在返回 None（防止跨项目访问）。"""
    result = await db.execute(
        select(Requirement).where(
            Requirement.id == req_id,
            Requirement.project_id == project_id,
        )
    )
    return result.scalars().first()


async def update_requirement(
    db: AsyncSession, project_id: int, req_id: int, **fields
) -> Requirement | None:
    """部分更新需求：仅更新 fields 中非 None 的字段。

    display_id 依赖 PK，PK 不变因此无需更新。
    """
    req = await get_requirement(db, project_id, req_id)
    if req is None:
        return None

    updatable = {
        "title",
        "priority",
        "status",
        "manager",
        "type",
        "prd_filename",
        "commit_id",
    }
    for key, value in fields.items():
        if key in updatable:
            setattr(req, key, value)

    await db.commit()
    await db.refresh(req)
    return req


async def delete_requirement(
    db: AsyncSession, project_id: int, req_id: int
) -> bool:
    """删除需求；存在则删除返回 True，不存在返回 False。"""
    req = await get_requirement(db, project_id, req_id)
    if req is None:
        return False

    await db.delete(req)
    await db.commit()
    return True


async def get_stats(db: AsyncSession, project_id: int) -> dict:
    """统计项目下各状态需求数量。

    Returns:
        ``{"total": N, "pending": N, "testing": N, "completed": N}``
    """
    result = await db.execute(
        select(Requirement.status, func.count(Requirement.id))
        .where(Requirement.project_id == project_id)
        .group_by(Requirement.status)
    )
    rows = result.all()

    status_map: dict[str, int] = {row[0]: row[1] for row in rows}
    total = sum(status_map.values())

    return {
        "total": total,
        "pending": status_map.get("待处理", 0),
        "testing": status_map.get("测试中", 0),
        "completed": status_map.get("已完成", 0),
    }
