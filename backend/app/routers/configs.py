"""模型配置 API（Task 4.1：重归属到 /api/projects/{pid}/configs）。

设计要点（对齐 Design Doc §7 configs、§6）：

  - **prefix 迁移**：``/api/projects/{pid}/configs``，所有路由首参 ``pid: int``，
    鉴权用 ``require_project_member()``（抗枚举：非成员/跨项目/项目不存在统一 403）。
  - **旧 env-var 引用全删 → secret_name 引用**：``ConfigIn`` 接收 ``secret_name: str | None``，
    router 内查 ``secret_repo.get_by_name(db, pid, name)`` 转 ``secret_id``。
    ``secret_name=None`` → ``secret_id=None``（本地无 key 部署）；
    ``secret_name`` 存在但查不到 → 400「秘钥名不存在」。
  - **masked_key 接通**：``ConfigOut.from_model(m, encrypted_value)`` 显式接收
    secret 的密文（由 router 加载），避免在模型层 N+1 查询；``encrypted_value=None``
    → ``<unset>``（不泄露密钥是否存在）。
  - **per-project 默认**：``set_default``/``get_default``/``list_configs`` 全部传
    ``project_id=pid``，partial unique ``ux_model_configs_default_per_project`` 保证
    A/B 项目默认独立。
  - **/test 端点**：``get_client(cfg)`` 触发 provider ``_ensure``（3.2 内存解密）；
    catch ``ProviderError`` → 400。
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Project, ProjectMember, ProjectSecret
from app.db.session import get_session
from app.deps import require_project_member
from app.services import model_repository as repo
from app.services import secret_repository as secret_repo
from app.services.provider import ProviderError, get_client

router = APIRouter(prefix="/api/projects/{pid}/configs", tags=["configs"])


class ConfigIn(BaseModel):
    provider: str
    base_url: str | None = None
    model: str
    secret_name: str | None = None
    appkey: str | None = None


class ConfigOut(BaseModel):
    id: int
    provider: str
    base_url: str | None
    model: str
    is_default: bool
    masked_key: str
    masked_appkey: str
    created_at: datetime

    @classmethod
    def from_model(cls, m, encrypted_value: str | None = None) -> "ConfigOut":
        """序列化 ModelConfig；encrypted_value 由 router 按 secret_id 加载后传入。

        无 secret_id 或无 encrypted_value 都走 ``masked_key(None)`` → ``<unset>``，
        不泄露密钥是否存在。masked_appkey 由 ModelConfig 自行解密掩码。
        """
        return cls(
            id=m.id, provider=m.provider, base_url=m.base_url, model=m.model,
            is_default=m.is_default, masked_key=m.masked_key(encrypted_value),
            masked_appkey=m.masked_appkey(),
            created_at=m.created_at,
        )


async def _resolve_secret_id(db: AsyncSession, pid: int, secret_name: str | None) -> int | None:
    """secret_name → secret_id 解析。

    - ``secret_name is None`` → ``None``（本地无 key 部署）；
    - 存在但查不到 → 抛 ``HTTPException(400, "秘钥名不存在")``；
    - 否则返回 ``secret.id``。
    """
    if secret_name is None:
        return None
    secret = await secret_repo.get_by_name(db, project_id=pid, name=secret_name)
    if secret is None:
        raise HTTPException(400, "所选环境变量不存在，请先在环境变量页面创建")
    return secret.id


async def _load_secret_ciphertext_map(db: AsyncSession, pid: int) -> dict[int, str]:
    """批量加载某 project 的全部 ProjectSecret，返回 ``{id: encrypted_value}``。

    list 端点用此避免 N+1（逐 config 按 secret_id 查密文）。
    """
    result = await db.execute(
        select(ProjectSecret.id, ProjectSecret.encrypted_value)
        .where(ProjectSecret.project_id == pid)
    )
    return {sid: enc for sid, enc in result.all()}


async def _load_one_ciphertext(db: AsyncSession, secret_id: int | None) -> str | None:
    """单个 config 序列化用：按 secret_id 取密文；secret_id=None → None。"""
    if secret_id is None:
        return None
    result = await db.execute(
        select(ProjectSecret.encrypted_value).where(ProjectSecret.id == secret_id)
    )
    row = result.first()
    return row[0] if row is not None else None


@router.post("", status_code=201, response_model=ConfigOut)
async def create_config(
    payload: ConfigIn,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """创建配置（归属当前 project）：secret_name 解析为 secret_id 后落盘；appkey 加密落盘。"""
    from app.services.crypto import encrypt_secret

    project, _member = ctx
    secret_id = await _resolve_secret_id(db, project.id, payload.secret_name)
    appkey_encrypted = encrypt_secret(payload.appkey) if payload.appkey else None
    try:
        cfg = await repo.create_config(
            db, project_id=project.id, provider=payload.provider,
            base_url=payload.base_url, model=payload.model, secret_id=secret_id,
            appkey_encrypted=appkey_encrypted,
        )
    finally:
        del appkey_encrypted  # 内存中密文用毕即弃

    # 若该项目尚无默认配置，自动将第一个配置设为默认（消除"配了但忘了设默认"的困惑）
    existing_default = await repo.get_default(db, project.id)
    if existing_default is None:
        cfg = await repo.set_default(db, cfg.id, project.id)

    encrypted_value = await _load_one_ciphertext(db, cfg.secret_id)
    return ConfigOut.from_model(cfg, encrypted_value)


@router.get("", response_model=list[ConfigOut])
async def list_configs(
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """列出当前 project 的全部配置（批量取 secret 密文避免 N+1）。"""
    project, _member = ctx
    configs = await repo.list_configs(db, project.id)
    sec_map = await _load_secret_ciphertext_map(db, project.id)
    return [ConfigOut.from_model(c, sec_map.get(c.secret_id)) for c in configs]


@router.get("/{config_id}", response_model=ConfigOut)
async def get_config(
    config_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """配置详情（member+）；不存在或属他项目 → repo 返 None → 403（抗枚举）。"""
    project, _member = ctx
    cfg = await repo.get_config(db, config_id, project.id)
    if cfg is None:
        raise HTTPException(403, "禁止访问")
    encrypted_value = await _load_one_ciphertext(db, cfg.secret_id)
    return ConfigOut.from_model(cfg, encrypted_value)


@router.post("/{config_id}/default", response_model=ConfigOut)
async def set_default(
    config_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """设默认（per-project）：事务内清同 project 其他默认再置目标。"""
    project, _member = ctx
    cfg = await repo.set_default(db, config_id, project.id)
    if cfg is None:
        raise HTTPException(403, "禁止访问")
    encrypted_value = await _load_one_ciphertext(db, cfg.secret_id)
    return ConfigOut.from_model(cfg, encrypted_value)


@router.delete("/{config_id}", status_code=204)
async def delete_config(
    config_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """删除配置（member+）；不存在或属他项目 → 403。"""
    project, _member = ctx
    ok = await repo.delete_config(db, config_id, project.id)
    if not ok:
        raise HTTPException(403, "禁止访问")
    return None


@router.post("/{config_id}/test")
async def test_connection(
    config_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """测试连通性：``get_client(cfg)`` 触发 provider ``_ensure``（3.2 内存解密）。

    ``ProviderError`` → 400 ``{ok:false,detail}``；成功 → 200 ``{ok:true}``。
    """
    project, _member = ctx
    cfg = await repo.get_config(db, config_id, project.id)
    if cfg is None:
        raise HTTPException(403, "禁止访问")
    client = get_client(cfg)
    try:
        await client.test_connection()
        return {"ok": True}
    except ProviderError as e:
        return JSONResponse(status_code=400, content={"ok": False, "detail": str(e)})
