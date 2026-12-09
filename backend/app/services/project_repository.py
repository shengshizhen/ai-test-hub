"""项目仓库（per-project RBAC 查询 + 项目 CRUD）。

RBAC 查询（``get_member`` / ``get_project``）在 Task 2.1 落地，供
``require_project_member`` / ``require_project_owner`` 依赖使用。项目 CRUD
（``create_project`` / ``list_my_projects`` / ``rename_project`` /
``cascade_delete_project``）在 Task 2.2 补齐。
"""
from __future__ import annotations

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ModelConfig,
    Pipeline,
    PipelineRun,
    Project,
    ProjectMember,
    ProjectSecret,
    Session,
    TestSuite,
    User,
)


async def get_member(db: AsyncSession, project_id: int, user_id: int) -> ProjectMember | None:
    """按 (project_id, user_id) 定位成员关系；不存在返回 None（由调用方决定 403）。"""
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
    )
    return result.scalars().first()


async def get_project(db: AsyncSession, project_id: int) -> Project | None:
    """按主键取项目；不存在返回 None（并发删除兜底，由调用方统一 403）。"""
    return await db.get(Project, project_id)


async def create_project(
    db: AsyncSession,
    *,
    name: str,
    owner_id: int,
    status: str = "active",
    color: str = "#7c3aed",
    progress: int = 0,
    commit: bool = True,
) -> Project:
    """创建项目：同事务插 Project + owner ProjectMember，commit + refresh 后返回。

    owner 成员关系在同一事务内建立，避免「项目存在但无 owner」的中间态。
    """
    project = Project(
        name=name,
        owner_id=owner_id,
        status=status,
        color=color,
        progress=progress,
    )
    db.add(project)
    await db.flush()  # 取到 project.id 再插成员
    db.add(ProjectMember(project_id=project.id, user_id=owner_id, role="owner"))
    if commit:
        await db.commit()
        await db.refresh(project)
    return project


async def list_my_projects(db: AsyncSession, user_id: int) -> list[Project]:
    """返回该用户作为 owner 或 member 能看到的所有项目。

    join ProjectMember：用户只要有该项目的成员行即出现（owner 也是成员）。
    """
    result = await db.execute(
        select(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user_id)
        .order_by(Project.id)
    )
    return list(result.scalars().all())


async def rename_project(db: AsyncSession, project_id: int, name: str) -> Project | None:
    """重命名项目。owner-only 已由路由层 ``require_project_owner`` 校验，仓库只更新 name。

    返回更新后的 Project；项目不存在返回 None（路由层 owner 校验已挡，此处仅兜底）。
    """
    await db.execute(
        update(Project).where(Project.id == project_id).values(name=name)
    )
    await db.commit()
    return await db.get(Project, project_id)


async def cascade_delete_project(db: AsyncSession, project_id: int) -> None:
    """应用层显式级联删除项目及其全部从属行。

    顺序关键（避免触发 ``ModelConfig.secret_id`` 的 ``ondelete=RESTRICT``
    与 ``PipelineRun.suite_id`` 的 ``ondelete=RESTRICT``）：

      1. 先删 configs —— 它们可能引用 secrets，必须先于 secrets 删除；
      2. 删 runs —— 它们可能 RESTRICT 住 test_suites，必须先于 suites 删除；
         （run_results 经 pipeline_runs 的 ondelete=CASCADE 自动清）
      3. 删 pipelines —— runs 的 pipeline_id 为 SET NULL，无依赖；
      4. 删 sessions —— messages 经 session 的 ondelete=CASCADE 自动清；
      5. 删 test suites —— test_cases 经 suite 的 ondelete=CASCADE 自动清；
         此时已无 run 通过 suite_id RESTRICT 住 suites；
      6. 再删 secrets —— 此时已无 config 引用，不会触发 RESTRICT；
      7. 删 members；
      8. 最后删 project 本身。

    虽然 PRAGMA foreign_keys=ON 已让多数 ondelete=CASCADE 生效，但 secret / suite
    的 RESTRICT 约束与跨驱动一致性要求显式控制删除顺序，故不 solely 依赖 pragma。
    """
    await db.execute(delete(ModelConfig).where(ModelConfig.project_id == project_id))
    await db.execute(delete(PipelineRun).where(PipelineRun.project_id == project_id))
    await db.execute(delete(Pipeline).where(Pipeline.project_id == project_id))
    await db.execute(delete(Session).where(Session.project_id == project_id))
    await db.execute(delete(TestSuite).where(TestSuite.project_id == project_id))
    await db.execute(delete(ProjectSecret).where(ProjectSecret.project_id == project_id))
    await db.execute(delete(ProjectMember).where(ProjectMember.project_id == project_id))
    await db.execute(delete(Project).where(Project.id == project_id))
    await db.commit()


async def add_member(
    db: AsyncSession, *, project_id: int, user_id: int, role: str = "member"
) -> tuple[ProjectMember, bool]:
    """插入成员关系；幂等——已存在则返回现有行（created=False），不报错不覆盖 role。

    Returns:
        ``(member, created)``。owner 级鉴权与 username→user_id 解析由路由层负责，
    本方法只关心落库。
    """
    existing = await get_member(db, project_id, user_id)
    if existing is not None:
        return existing, False
    m = ProjectMember(project_id=project_id, user_id=user_id, role=role)
    db.add(m)
    await db.commit()
    await db.refresh(m)
    return m, True


async def list_members(db: AsyncSession, project_id: int) -> list[tuple[ProjectMember, User]]:
    """返回项目全部成员，join User 取 username。按 user_id 稳定排序。"""
    result = await db.execute(
        select(ProjectMember, User)
        .join(User, User.id == ProjectMember.user_id)
        .where(ProjectMember.project_id == project_id)
        .order_by(ProjectMember.user_id)
    )
    return [(m, u) for m, u in result.all()]


async def remove_member(db: AsyncSession, project_id: int, user_id: int) -> bool:
    """删除成员关系。返回是否真的删除了一行（不存在返回 False）。"""
    result = await db.execute(
        delete(ProjectMember)
        .where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
    )
    await db.commit()
    return result.rowcount > 0


async def count_owners(db: AsyncSession, project_id: int) -> int:
    """统计项目 owner 数量，供 last-owner 守卫判断是否可移除最后一个 owner。"""
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.role == "owner",
        )
    )
    return len(result.scalars().all())
