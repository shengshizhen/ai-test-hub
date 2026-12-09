"""项目级 RBAC 依赖：``require_project_member`` / ``require_project_owner``。

泛化认证 change 的 owner 过滤为项目成员 + 角色等级校验。设计要点：

1. **闭包工厂（closure factory）而非 flat 签名**：``min_role`` 作为外层工厂参数被
   闭包捕获，不是 FastAPI 可解析的端点参数。若用 flat 签名（``min_role`` 与
   ``pid``/``db``/``current_user`` 平级），FastAPI 会把 ``min_role`` 当作**查询参数**
   解析——任何端点若误用 ``Depends(require_project_member)``（漏写括号或用错工厂），
   攻击者可传 ``?min_role=member`` 把 owner 级校验**降级**，构成权限提升隐患。
   闭包捕获彻底消除该攻击面：``min_role`` 不出现在内层依赖签名里，FastAPI 无从解析。

2. **抗枚举 403**：非成员 / 权限不足 / 项目不存在，三种情况一律
   ``HTTPException(403, "禁止访问")``，响应字节级不可区分——禁止用 404 暴露项目
   存在性。无 JWT（未登录）才是 401，由 ``get_current_user`` 负责，不在本依赖内。

端点用法（下游 2.2/3.1/4.x 接入）::

    @router.post("/")
    async def create(_: tuple[Project, ProjectMember] = Depends(require_project_member())):
        ...

    @router.delete("/{pid}")
    async def delete(_: tuple[Project, ProjectMember] = Depends(require_project_owner())):
        ...
"""
from __future__ import annotations

from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.db.models import Project, ProjectMember, User
from app.db.session import get_session
from app.services import project_repository as repo

# 角色等级：数值越大权限越高。新增角色在此登记。
_ROLE_RANK = {"member": 1, "owner": 2}


def require_project_member(min_role: str = "member"):
    """项目级 RBAC 依赖工厂。

    ``min_role`` 闭包捕获，作为内层依赖的隐式常量，防止 query 串篡改降级。

    Returns:
        一个 ``async def _dep(pid, db, current_user) -> (Project, ProjectMember)``
        的 FastAPI 依赖函数。非成员 / 权限不足 / 项目不存在统一 403「禁止访问」。
    """
    required_rank = _ROLE_RANK[min_role]  # 工厂调用期一次性解析，便于早期暴露拼写错误

    async def _dep(
        pid: int,
        db: AsyncSession = Depends(get_session),
        current_user: User = Depends(get_current_user),
    ) -> tuple[Project, ProjectMember]:
        m = await repo.get_member(db, pid, current_user.id)
        if m is None or _ROLE_RANK[m.role] < required_rank:
            # 抗枚举：非成员与权限不足不可区分
            raise HTTPException(403, "禁止访问")
        project = await repo.get_project(db, pid)
        if project is None:
            # 并发删除兜底，同样 403（不暴露项目存在性）
            raise HTTPException(403, "禁止访问")
        return project, m

    return _dep


def require_project_owner():
    """Owner 级依赖：等价于 ``require_project_member(min_role="owner")`` 的语法糖。"""
    return require_project_member(min_role="owner")
