"""项目 CRUD + 成员管理 API（Task 2.2 + 2.3）。

  - ``POST /api/projects``                 创建项目（创建者自动 owner）
  - ``GET /api/projects``                  列出当前用户可见项目（owner 或 member）
  - ``GET /api/projects/{pid}``            项目详情（member+）
  - ``PATCH /api/projects/{pid}``          重命名（owner-only）
  - ``DELETE /api/projects/{pid}``         删除（owner-only，应用层显式级联）
  - ``POST /api/projects/{pid}/members``   加成员（owner 按用户名解析；不存在→400）
  - ``GET /api/projects/{pid}/members``    成员列表（member+，含 role）
  - ``DELETE /api/projects/{pid}/members/{user_id}``  移除成员（owner-only，last-owner 守卫）

权限模型（抗枚举）：
  - 创建 / 列表是「我的」全局操作，只需 ``get_current_user``，无路径参数无枚举面；
  - ``GET`` 详情用 ``require_project_member()``（member+）；
  - ``PATCH``/``DELETE`` 项目、``POST``/``DELETE`` members 用 ``require_project_owner()``（owner-only）。
  非成员 / 权限不足 / 不存在统一 403「禁止访问」，不暴露项目存在性。

抗枚举语义边界（重要）：
  - **403「禁止访问」** 用于项目访问场景（非成员/跨项目/项目不存在），
    由 ``require_project_owner`` / ``require_project_member`` 保证。
  - **400「用户不存在」** 用于 owner 加成员时的业务错误——这是 owner 的合法业务
    操作（已通过 owner 鉴权），用户名不存在应给明确提示，而非抗枚举 403。
    两者语义不同，不可混淆。
"""
from datetime import datetime
from typing import AsyncIterator, Optional
from unicodedata import category
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.agent.tools.paths import WorkspacePathError
from app.config import settings
from app.db.models import PipelineRun, Project, Requirement, RunResult, User
from app.db.session import get_session
from app.deps import require_project_member, require_project_owner
from app.services import project_repository as repo
from app.services import requirement_workflow_service as workflow_service
from app.services import teamcycle_sync
from app.services.teamcycle_client import (
    TeamCycleBadGateway,
    TeamCycleClient,
    TeamCycleUnavailable,
)

router = APIRouter(prefix="/api/projects", tags=["projects"])


async def get_teamcycle_client() -> AsyncIterator[TeamCycleClient]:
    client = TeamCycleClient(settings.teamcycle_token, settings.teamcycle_url)
    try:
        yield client
    finally:
        await client.aclose()


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    status: Optional[str] = None
    color: Optional[str] = None
    progress: Optional[int] = None


class ProjectOut(BaseModel):
    id: int
    name: str
    source: str
    owner_id: int
    created_at: datetime
    status: str
    color: str
    progress: int
    teamcycle_project_id: int | None = None
    project_key: str | None = None
    create_name: str | None = None
    create_login_name: str | None = None
    manager: str | None = None
    manager_id: str | None = None
    description: str | None = None
    business: str | None = None
    department: str | None = None
    template_id: int | None = None
    is_qa: bool | None = None
    create_time: str | None = None

    @classmethod
    def from_model(cls, p: Project) -> "ProjectOut":
        metadata = p.external_metadata or {}
        return cls(
            id=p.id,
            name=p.name,
            source=p.source,
            owner_id=p.owner_id,
            created_at=p.created_at,
            status=p.status,
            color=p.color,
            progress=p.progress,
            teamcycle_project_id=(
                int(p.external_project_id)
                if p.source == "teamcycle" and p.external_project_id is not None
                else None
            ),
            project_key=p.external_project_key,
            create_name=metadata.get("create_name"),
            create_login_name=metadata.get("create_login_name"),
            manager=metadata.get("manager"),
            manager_id=metadata.get("manager_id"),
            description=metadata.get("description"),
            business=metadata.get("business"),
            department=metadata.get("department"),
            template_id=metadata.get("template_id"),
            is_qa=metadata.get("is_qa"),
            create_time=metadata.get("create_time"),
        )


def reject_external_write(project: Project) -> None:
    if project.source == "teamcycle":
        raise HTTPException(409, "TeamCycle 项目为只读数据")


def _raise_teamcycle_http_error(exc: Exception) -> None:
    if isinstance(exc, TeamCycleUnavailable):
        raise HTTPException(503, str(exc)) from exc
    raise HTTPException(502, str(exc)) from exc


@router.post("", status_code=201, response_model=ProjectOut)
async def create_project(
    payload: ProjectIn,
    db: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """创建项目：同事务插 Project + owner ProjectMember。"""
    kwargs = {"name": payload.name, "owner_id": current_user.id}
    if payload.status is not None:
        kwargs["status"] = payload.status
    if payload.color is not None:
        kwargs["color"] = payload.color
    if payload.progress is not None:
        kwargs["progress"] = payload.progress
    p = await repo.create_project(db, **kwargs, commit=False)
    try:
        workflow_service.ensure_project_directory(p)
    except (WorkspacePathError, OSError) as exc:
        await db.rollback()
        raise HTTPException(400, str(exc)) from exc
    await db.commit()
    await db.refresh(p)
    return ProjectOut.from_model(p)


@router.get("", response_model=list[ProjectOut])
async def list_projects(
    db: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    teamcycle: TeamCycleClient = Depends(get_teamcycle_client),
):
    """刷新并列出当前用户可见的 TeamCycle 项目。"""
    try:
        rows = await teamcycle.list_projects()
        projects = await teamcycle_sync.sync_projects(db, current_user, rows)
        for project in projects:
            workflow_service.ensure_project_directory(project)
    except (TeamCycleUnavailable, TeamCycleBadGateway) as exc:
        _raise_teamcycle_http_error(exc)
    except teamcycle_sync.TeamCycleSyncConflict as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(502, "TeamCycle 上游响应格式异常") from exc
    return [ProjectOut.from_model(project) for project in projects]


# ============================ 全局统计（Task 5） ============================
# 注意：/stats 必须在 /{pid} 之前注册，否则 FastAPI 会把 "stats" 当作 pid 解析。


class ProjectStatsOut(BaseModel):
    total_projects: int
    active_projects: int
    total_testcases: int
    pending_defects: int  # 预留，canvas-pipeline #2 接入后实现


class ProjectGitConfigIn(BaseModel):
    repository_url: str = Field(min_length=1, max_length=1024)
    base_branch: str = Field(default="main", min_length=1, max_length=255)

    @field_validator("repository_url", mode="before")
    @classmethod
    def validate_repository_url(cls, value: object) -> str:
        if not isinstance(value, str):
            raise HTTPException(400, "仓库地址格式无效")
        if (
            "?" in value
            or "#" in value
            or any(
                character.isspace() or category(character) == "Cc"
                for character in value
            )
        ):
            raise HTTPException(400, "仓库地址格式无效")
        try:
            parsed = urlsplit(value)
            hostname = parsed.hostname
            username = parsed.username
            password = parsed.password
            _ = parsed.port
        except ValueError as exc:
            raise HTTPException(400, "仓库地址格式无效") from exc
        if (
            parsed.scheme.lower() not in {"http", "https"}
            or not parsed.netloc
            or not hostname
            or username is not None
            or password is not None
        ):
            raise HTTPException(400, "仓库地址格式无效")
        return value

    @field_validator("base_branch")
    @classmethod
    def validate_base_branch(cls, value: str) -> str:
        if any(character.isspace() or ord(character) < 32 or ord(character) == 127 for character in value):
            raise ValueError("基准分支不得包含空白或控制字符")
        if (
            ".." in value
            or "@{" in value
            or any(character in "~^:?*[\\\\" for character in value)
            or value == "@"
            or value.startswith(("/", "-"))
            or value.endswith(("/", "."))
            or "//" in value
            or any(
                component.startswith(".") or component.endswith(".lock")
                for component in value.split("/")
            )
        ):
            raise ValueError("基准分支格式无效")
        return value


class ProjectGitConfigOut(BaseModel):
    repository_url: str | None
    base_branch: str

    @classmethod
    def from_model(cls, project: Project) -> "ProjectGitConfigOut":
        return cls(
            repository_url=project.git_repository_url,
            base_branch=project.git_base_branch,
        )


@router.get("/stats", response_model=ProjectStatsOut)
async def get_project_stats(
    db: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """全局项目统计（不限当前用户，所有项目汇总）。"""
    visible_projects = (
        Project.source == "teamcycle",
        Project.external_visible.is_(True),
    )
    total_projects = await db.scalar(
        select(func.count()).select_from(Project).where(*visible_projects)
    )
    active_projects = await db.scalar(
        select(func.count())
        .select_from(Project)
        .where(*visible_projects, Project.status == "active")
    )
    total_testcases = await db.scalar(
        select(func.count())
        .select_from(Requirement)
        .join(Project, Project.id == Requirement.project_id)
        .where(
            Requirement.source == "teamcycle",
            Requirement.external_visible.is_(True),
            Project.source == "teamcycle",
            Project.external_visible.is_(True),
        )
    )

    pending_total = 0
    all_pids = (
        await db.execute(select(Project.id).where(*visible_projects))
    ).scalars().all()
    for pid in all_pids:
        latest_run_id = await db.scalar(
            select(PipelineRun.id)
            .where(PipelineRun.project_id == pid)
            .order_by(PipelineRun.id.desc())
            .limit(1)
        )
        if latest_run_id is not None:
            count = await db.scalar(
                select(func.count())
                .select_from(RunResult)
                .where(RunResult.run_id == latest_run_id)
                .where(RunResult.status.in_(["fail", "error"]))
            )
            pending_total += (count or 0)

    return ProjectStatsOut(
        total_projects=total_projects or 0,
        active_projects=active_projects or 0,
        total_testcases=total_testcases or 0,
        pending_defects=pending_total,
    )


@router.get("/{pid}/git-config", response_model=ProjectGitConfigOut)
async def get_project_git_config(
    ctx: tuple[Project, object] = Depends(require_project_member()),
):
    project, _member = ctx
    return ProjectGitConfigOut.from_model(project)


@router.put("/{pid}/git-config", response_model=ProjectGitConfigOut)
async def update_project_git_config(
    payload: ProjectGitConfigIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    project.git_repository_url = payload.repository_url
    project.git_base_branch = payload.base_branch
    await db.commit()
    await db.refresh(project)
    return ProjectGitConfigOut.from_model(project)


@router.get("/{pid}", response_model=ProjectOut)
async def get_project(
    ctx: tuple[Project, object] = Depends(require_project_member()),
):
    """项目详情：member+ 可访问（owner 亦是 member）。"""
    project, _member = ctx
    return ProjectOut.from_model(project)


@router.patch("/{pid}", response_model=ProjectOut)
async def rename_project(
    payload: ProjectIn,
    ctx: tuple[Project, object] = Depends(require_project_owner()),
    db: AsyncSession = Depends(get_session),
):
    """重命名项目：owner-only。"""
    project, _member = ctx
    reject_external_write(project)
    updated = await repo.rename_project(db, project.id, payload.name)
    # project 已由 owner 校验确保存在；rename 不会删项目，updated 必非空
    return ProjectOut.from_model(updated)


@router.delete("/{pid}", status_code=204)
async def delete_project(
    ctx: tuple[Project, object] = Depends(require_project_owner()),
    db: AsyncSession = Depends(get_session),
):
    """删除项目：owner-only，应用层显式级联清理 configs/sessions/secrets/members。"""
    project, _member = ctx
    reject_external_write(project)
    await repo.cascade_delete_project(db, project.id)
    return None


# ============================ 成员管理（Task 2.3） ============================


class MemberIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)


class MemberOut(BaseModel):
    user_id: int
    username: str
    role: str
    joined_at: datetime

    @classmethod
    def from_pair(cls, member_user: tuple[object, User]) -> "MemberOut":
        m, u = member_user
        return cls(user_id=m.user_id, username=u.username, role=m.role, joined_at=m.joined_at)


@router.post("/{pid}/members", status_code=201, response_model=MemberOut)
async def add_member(
    payload: MemberIn,
    ctx: tuple[Project, object] = Depends(require_project_owner()),
    db: AsyncSession = Depends(get_session),
):
    """owner 按用户名加成员。

    - username 不存在 → 400「用户不存在」（业务错误，非抗枚举 403）；
    - 已是该项目成员 → 幂等返回现有记录（不报错，不覆盖 role）；
    - 否则插入 role=member。

    owner 鉴权由 ``require_project_owner`` 保证（非 owner/项目不存在 → 403「禁止访问」）。
    """
    project, _member = ctx
    reject_external_write(project)
    # 按 username 解析 User —— 不存在是 owner 的业务错误，给明确提示
    result = await db.execute(select(User).where(User.username == payload.username))
    target = result.scalars().first()
    if target is None:
        raise HTTPException(400, "用户不存在")

    m, _created = await repo.add_member(
        db, project_id=project.id, user_id=target.id, role="member"
    )
    # add_member 可能返回已存在的成员（幂等），统一用 MemberOut 形态返回；
    # joined_at 等字段在已存在场景也已落库可读。
    return MemberOut(user_id=m.user_id, username=target.username, role=m.role, joined_at=m.joined_at)


@router.get("/{pid}/members", response_model=list[MemberOut])
async def list_members(
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """成员列表（member+ 可访问）。返回 ``[{user_id, username, role, joined_at}]``。"""
    project, _member = ctx
    pairs = await repo.list_members(db, project.id)
    return [MemberOut.from_pair(p) for p in pairs]


@router.delete("/{pid}/members/{user_id}", status_code=204)
async def remove_member(
    user_id: int,
    ctx: tuple[Project, object] = Depends(require_project_owner()),
    db: AsyncSession = Depends(get_session),
):
    """owner 移除成员。

    last-owner 守卫：若目标是 owner 且项目仅剩一个 owner，则 409「不可移除最后一个
    owner」，防止项目失去 owner 自锁。owner 移除自己（非最后 owner）允许。

    目标非成员（user_id 在该项目无成员行）也返回 204 —— owner 的合法操作，不暴露
    存在性差异，且无副作用。
    """
    project, _member = ctx
    reject_external_write(project)
    target = await repo.get_member(db, project.id, user_id)
    if target is not None and target.role == "owner":
        if await repo.count_owners(db, project.id) <= 1:
            raise HTTPException(409, "不能移除项目的最后一个负责人，请先转让负责人权限")
    await repo.remove_member(db, project.id, user_id)
    return None
