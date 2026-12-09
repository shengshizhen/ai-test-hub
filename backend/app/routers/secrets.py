"""项目秘钥库 API（Task 3.1）—— 安全关键路由。

明文永不外泄，由 pydantic ``response_model`` 强约束字段集保证：
  - POST 响应**只返** ``{id, name}``（``SecretCreatedOut``，无 value/encrypted_value）；
  - GET 响应**只返** ``[{id, name, masked}]``（``SecretListItem``），``masked`` 由
    路由层 ``mask_key(decrypt_secret(encrypted_value))`` 在内存解密后计算末 4 位掩码；
  - 任何响应都绝不包含密文或明文。

权限：member+ 即可操作（秘钥属项目资源，member 可用），由 ``require_project_member()``
保证（非成员 / 跨项目 / 项目不存在 → 403「禁止访问」，抗枚举）。

接口：
  - ``POST /api/projects/{pid}/secrets`` body ``{name, value}`` → 201 ``{id, name}``；
  - ``GET  /api/projects/{pid}/secrets`` → ``[{id, name, masked}]``；
  - ``DELETE /api/projects/{pid}/secrets/{name}`` → 204（被 config 引用 → 400）。
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Project
from app.db.session import get_session
from app.deps import require_project_member
from app.services import secret_repository as repo
from app.services.crypto import decrypt_secret, encrypt_secret
from app.services.secrets import mask_key
from app.routers.projects import reject_external_write

router = APIRouter(prefix="/api/projects", tags=["secrets"])


class SecretIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    value: str = Field(min_length=1)


class SecretCreatedOut(BaseModel):
    """POST 响应模型：强约束只返 id/name，杜绝 value/encrypted_value 泄露。"""

    id: int
    name: str


class SecretListItem(BaseModel):
    """GET 响应模型：强约束只返 id/name/masked，无任何密文/明文字段。"""

    id: int
    name: str
    masked: str


@router.post(
    "/{pid}/secrets",
    status_code=201,
    response_model=SecretCreatedOut,
)
async def create_secret(
    payload: SecretIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """保存秘钥：明文经 ``encrypt_secret`` 加密后落盘，响应只返 ``{id, name}``。"""
    project, _member = ctx
    reject_external_write(project)
    encrypted = encrypt_secret(payload.value)  # 明文仅此一次接触，落盘的是密文
    try:
        secret = await repo.upsert_secret(
            db,
            project_id=project.id,
            name=payload.name,
            encrypted_value=encrypted,
        )
    except repo.SecretNameExists:
        raise HTTPException(400, "秘钥名已存在")
    return SecretCreatedOut(id=secret.id, name=secret.name)


@router.get(
    "/{pid}/secrets",
    response_model=list[SecretListItem],
)
async def list_secrets(
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """列秘钥：内存解密后掩码，响应只返 ``[{id, name, masked}]``（末 4 位）。"""
    project, _member = ctx
    secrets = await repo.list_secrets(db, project_id=project.id)
    return [
        SecretListItem(
            id=s.id,
            name=s.name,
            masked=mask_key(decrypt_secret(s.encrypted_value)),
        )
        for s in secrets
    ]


@router.delete("/{pid}/secrets/{name}", status_code=204)
async def delete_secret(
    name: str,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """删秘钥：被 ``ModelConfig`` 引用 → 400「秘钥正被配置引用，请先解绑」。

    ``IntegrityError`` 捕获必须在 commit 处：``delete_secret`` 仓库只 flush 不
    commit，路由层在 ``try/except IntegrityError`` 中执行 commit，捕获到则回滚并
    映射 400（``ModelConfig.secret_id`` 的 ``ondelete=RESTRICT`` 在被引用时触发）。
    """
    project, _member = ctx
    reject_external_write(project)
    secret = await repo.get_by_name(db, project_id=project.id, name=name)
    if secret is None:
        # 与成员访问语义一致：不暴露存在性差异，统一 403/404 这里用 404（资源不存在）。
        # 注：require_project_member 已挡非成员/跨项目/项目不存在（403）；此处仅是
        # member 访问本项目内不存在的秘钥名，404 是正确业务语义。
        raise HTTPException(404, "秘钥不存在")

    await db.delete(secret)
    try:
        await db.commit()
    except IntegrityError:
        # FK RESTRICT：被 ModelConfig.secret_id 引用，DB 拒绝删除
        await db.rollback()
        raise HTTPException(400, "秘钥正被配置引用，请先解绑")
    return None
