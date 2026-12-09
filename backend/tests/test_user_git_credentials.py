"""Per-user Git token persistence must remain encrypted and isolated."""
import asyncio
import importlib
import importlib.util

import pytest
from sqlalchemy import func, select
from sqlalchemy.dialects import mysql, sqlite

from app.db.models import User, UserGitCredential

pytestmark = pytest.mark.asyncio


def _credential_service():
    """Fail by assertion while the task module has not been implemented yet."""
    module_name = "app.services.user_git_credentials"
    assert importlib.util.find_spec(module_name) is not None, (
        "credential service module must exist"
    )
    return importlib.import_module(module_name)


async def _create_user(db, username: str) -> User:
    user = User(username=username, password_hash="not-used-by-service-tests")
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def test_save_encrypts_token_and_plaintext_is_internal_only():
    from app.db.session import SessionLocal

    credentials = _credential_service()
    async with SessionLocal() as db:
        user = await _create_user(db, "git-service-user")
        token = "  github_pat_example_1234  "

        stored = await credentials.save_for_user(db, user.id, token)

        assert stored.encrypted_token != token.strip()
        assert await credentials.get_plaintext_for_user(db, user.id) == token.strip()
        assert await credentials.get_masked_for_user(db, user.id) == {
            "configured": True,
            "masked_token": "*******************1234",
            "updated_at": stored.updated_at,
        }


async def test_save_replaces_existing_credential_instead_of_inserting():
    from app.db.session import SessionLocal

    credentials = _credential_service()
    async with SessionLocal() as db:
        user = await _create_user(db, "git-replace-user")

        first = await credentials.save_for_user(db, user.id, "first-token-1111")
        replacement = await credentials.save_for_user(db, user.id, "replacement-token-2222")

        assert replacement.user_id == first.user_id == user.id
        assert await credentials.get_plaintext_for_user(db, user.id) == "replacement-token-2222"
        assert (
            await db.scalar(
                select(func.count()).select_from(UserGitCredential).where(
                    UserGitCredential.user_id == user.id
                )
            )
        ) == 1


async def test_concurrent_first_saves_are_atomic_and_leave_one_row(monkeypatch):
    from app.db.session import SessionLocal

    credentials = _credential_service()
    async with SessionLocal() as setup_db:
        user = await _create_user(setup_db, "git-concurrent-user")
        user_id = user.id

    missing_reads = 0
    both_missing = asyncio.Event()

    async with SessionLocal() as first_db, SessionLocal() as second_db:
        first_get = first_db.get
        second_get = second_db.get

        async def gated_get(original_get, entity, ident, **kwargs):
            nonlocal missing_reads
            result = await original_get(entity, ident, **kwargs)
            if entity is UserGitCredential and result is None:
                missing_reads += 1
                if missing_reads == 2:
                    both_missing.set()
                await asyncio.wait_for(both_missing.wait(), timeout=1)
            return result

        monkeypatch.setattr(
            first_db,
            "get",
            lambda entity, ident, **kwargs: gated_get(
                first_get, entity, ident, **kwargs
            ),
        )
        monkeypatch.setattr(
            second_db,
            "get",
            lambda entity, ident, **kwargs: gated_get(
                second_get, entity, ident, **kwargs
            ),
        )

        results = await asyncio.gather(
            credentials.save_for_user(first_db, user_id, "first-concurrent"),
            credentials.save_for_user(second_db, user_id, "second-concurrent"),
            return_exceptions=True,
        )

    errors = [result for result in results if isinstance(result, Exception)]
    assert errors == []
    async with SessionLocal() as verification_db:
        assert (
            await verification_db.scalar(
                select(func.count()).select_from(UserGitCredential).where(
                    UserGitCredential.user_id == user_id
                )
            )
        ) == 1
        assert await credentials.get_plaintext_for_user(
            verification_db, user_id
        ) in {"first-concurrent", "second-concurrent"}


async def test_credential_upsert_compiles_for_sqlite_and_mysql():
    credentials = _credential_service()
    statement_factory = getattr(
        credentials, "_credential_upsert_statement", None
    )

    assert callable(statement_factory)
    sqlite_sql = str(
        statement_factory(
            "sqlite", user_id=7, encrypted_token="ciphertext"
        ).compile(dialect=sqlite.dialect())
    )
    mysql_sql = str(
        statement_factory(
            "mysql", user_id=7, encrypted_token="ciphertext"
        ).compile(dialect=mysql.dialect())
    )
    assert "ON CONFLICT (user_id) DO UPDATE" in sqlite_sql
    assert "ON DUPLICATE KEY UPDATE" in mysql_sql


async def test_get_masked_reports_absent_credential_without_secret_fields():
    from app.db.session import SessionLocal

    credentials = _credential_service()
    async with SessionLocal() as db:
        user = await _create_user(db, "git-empty-user")

        result = await credentials.get_masked_for_user(db, user.id)

        assert result == {
            "configured": False,
            "masked_token": None,
            "updated_at": None,
        }


@pytest.mark.parametrize(
    ("token", "expected_mask"),
    [
        ("x", "*"),
        ("abcd", "****"),
        ("abcde", "*bcde"),
    ],
)
async def test_git_credential_mask_never_reveals_an_entire_short_token(
    token: str, expected_mask: str,
):
    from app.db.session import SessionLocal

    credentials = _credential_service()
    async with SessionLocal() as db:
        user = await _create_user(db, f"git-mask-{len(token)}")
        await credentials.save_for_user(db, user.id, token)

        result = await credentials.get_masked_for_user(db, user.id)

        assert result["masked_token"] == expected_mask
        assert result["masked_token"] != token


@pytest.mark.parametrize("token", ["   ", "x" * 2049])
async def test_save_rejects_blank_or_overlong_token_after_stripping(token: str):
    from app.db.session import SessionLocal

    credentials = _credential_service()
    async with SessionLocal() as db:
        user = await _create_user(db, f"git-invalid-{len(token)}")

        with pytest.raises(ValueError):
            await credentials.save_for_user(db, user.id, token)
