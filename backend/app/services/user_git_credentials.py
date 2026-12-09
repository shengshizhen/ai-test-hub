"""Encrypted, per-user Git credential persistence.

Plaintext is accepted only at save time and exposed only to trusted internal
callers through :func:`get_plaintext_for_user`.  Router code must use the
masked accessor instead.
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import UserGitCredential
from app.services.crypto import decrypt_secret, encrypt_secret

_MAX_TOKEN_LENGTH = 2048


def _mask_token(token: str) -> str:
    """Mask credentials without ever revealing the complete accepted value."""
    if len(token) <= 4:
        return "*" * len(token)
    return "*" * (len(token) - 4) + token[-4:]


def _validated_token(token: str) -> str:
    """Strip and validate a token without ever persisting its plaintext."""
    normalized = token.strip()
    if not normalized or len(normalized) > _MAX_TOKEN_LENGTH:
        raise ValueError("Git token must contain 1-2048 non-whitespace characters")
    return normalized


def _credential_upsert_statement(
    dialect_name: str, *, user_id: int, encrypted_token: str
):
    values = {
        "user_id": user_id,
        "encrypted_token": encrypted_token,
    }
    if dialect_name == "sqlite":
        statement = sqlite_insert(UserGitCredential).values(**values)
        return statement.on_conflict_do_update(
            index_elements=[UserGitCredential.user_id],
            set_={
                "encrypted_token": statement.excluded.encrypted_token,
                "updated_at": func.now(),
            },
        )
    if dialect_name in {"mysql", "mariadb"}:
        statement = mysql_insert(UserGitCredential).values(**values)
        return statement.on_duplicate_key_update(
            encrypted_token=statement.inserted.encrypted_token,
            updated_at=func.now(),
        )
    raise RuntimeError(f"不支持的数据库方言: {dialect_name}")


async def save_for_user(
    db: AsyncSession, user_id: int, token: str
) -> UserGitCredential:
    """Atomically create or replace the current user's encrypted Git token."""
    encrypted_token = encrypt_secret(_validated_token(token))
    statement = _credential_upsert_statement(
        db.get_bind().dialect.name,
        user_id=user_id,
        encrypted_token=encrypted_token,
    )
    await db.execute(statement)
    await db.commit()
    credential = await db.get(
        UserGitCredential, user_id, populate_existing=True
    )
    if credential is None:
        raise RuntimeError("Git credential upsert did not persist a row")
    await db.refresh(credential)
    return credential


async def get_plaintext_for_user(db: AsyncSession, user_id: int) -> str | None:
    """Return a token only for internal runtime use; never import from routers."""
    credential = await db.get(UserGitCredential, user_id)
    if credential is None:
        return None
    return decrypt_secret(credential.encrypted_token)


async def get_masked_for_user(db: AsyncSession, user_id: int) -> dict:
    """Return the safe profile representation, without secret fields."""
    credential = await db.get(UserGitCredential, user_id)
    if credential is None:
        return {
            "configured": False,
            "masked_token": None,
            "updated_at": None,
        }
    return {
        "configured": True,
        "masked_token": _mask_token(decrypt_secret(credential.encrypted_token)),
        "updated_at": credential.updated_at,
    }
