"""密码哈希与 JWT 工具的单元测试。"""
import time
import pytest

pytestmark = pytest.mark.asyncio


def test_hash_and_verify_password():
    from app.auth import hash_password, verify_password
    h = hash_password("supersecret")
    assert h != "supersecret"
    assert verify_password("supersecret", h) is True
    assert verify_password("wrong", h) is False


def test_hash_is_bcrypt_format():
    from app.auth import hash_password
    h = hash_password("anotherpw12")
    assert h.startswith("$2")  # bcrypt 前缀


def test_create_and_decode_token():
    from app.auth import create_access_token, decode_access_token
    tok = create_access_token(user_id=42)
    payload = decode_access_token(tok)
    assert payload is not None
    assert payload["sub"] == "42"


def test_decode_invalid_token_returns_none():
    from app.auth import decode_access_token
    assert decode_access_token("not.a.jwt") is None
    assert decode_access_token("") is None


def test_decode_expired_token_returns_none():
    from app.auth import decode_access_token
    from jose import jwt as _jwt
    from app.config import settings
    tok = _jwt.encode(
        {"sub": "1", "exp": 1},  # 1970 年即过期
        settings.jwt_secret, algorithm="HS256",
    )
    assert decode_access_token(tok) is None
