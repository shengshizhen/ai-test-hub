"""回归测试凭据管理：加密存储、JIT 解密、掩码读取。

明文只在写入（encrypt_secret）与执行前（decrypt_secret）短暂存在，
绝不落库、不回显、不写入 debug_result。
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ProjectSecret
from app.services import crypto, secret_repository
from app.services.secrets import mask_key


def env_auth_token_secret_name(env_id: int) -> str:
    return f"regression:env:{env_id}:auth_token"


def data_robot_key_secret_name(data_id: int) -> str:
    return f"regression:data:{data_id}:robot_key"


def data_robot_token_secret_name(data_id: int) -> str:
    return f"regression:data:{data_id}:robot_token"


async def upsert_secret_value(
    db: AsyncSession, *, project_id: int, name: str, plaintext: str
) -> int:
    """写入或覆盖一个加密凭据，返回 secret_id；明文为空则返回 0。"""
    value = str(plaintext or "").strip()
    if not value:
        return 0
    encrypted = crypto.encrypt_secret(value)
    existing = await secret_repository.get_by_name(db, project_id=project_id, name=name)
    if existing is None:
        secret = ProjectSecret(
            project_id=project_id, name=name, encrypted_value=encrypted
        )
        db.add(secret)
        await db.flush()
        return int(secret.id)
    existing.encrypted_value = encrypted
    await db.flush()
    return int(existing.id)


async def decrypt(db: AsyncSession, secret_id: int | None) -> str:
    """JIT 解密凭据明文；secret 不存在或解密失败返回空串。"""
    if not secret_id:
        return ""
    secret = await db.get(ProjectSecret, secret_id)
    if secret is None:
        return ""
    try:
        return crypto.decrypt_secret(secret.encrypted_value)
    except Exception:
        return ""


async def secret_mask(db: AsyncSession, secret_id: int | None) -> str:
    """读取并掩码展示（只显末 4 位）；无凭据返回空串。"""
    plain = await decrypt(db, secret_id)
    return mask_key(plain) if plain else ""


async def delete_secret_by_id(db: AsyncSession, secret_id: int | None) -> None:
    """删除凭据（flush，commit 由调用方负责）。"""
    if not secret_id:
        return
    secret = await db.get(ProjectSecret, secret_id)
    if secret is not None:
        await db.delete(secret)
        await db.flush()
