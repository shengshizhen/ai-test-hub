"""Fernet 信封加密往返 + KEK fail-fast（Task 1.2，对齐 project-secrets spec）。"""
import pytest
from cryptography.fernet import Fernet


def test_encrypt_decrypt_roundtrip(monkeypatch):
    from app.services import crypto
    crypto._fernet = None
    plaintext = "sk-test-1234567890abcdef"
    token = crypto.encrypt_secret(plaintext)
    assert token != plaintext                       # 密文≠明文
    assert crypto.decrypt_secret(token) == plaintext


def test_ciphertext_is_fernet_token(monkeypatch):
    from app.services import crypto
    crypto._fernet = None
    token = crypto.encrypt_secret("hello")
    # Fernet token 以 gAAAAA 开头
    assert token.startswith("gAAAAA")


def test_kek_missing_fails_fast(monkeypatch, tmp_path):
    """缺 PROJECT_SECRET_KEY 时 Settings() 报 ValidationError（同 jwt_secret 模式）。"""
    from pydantic import ValidationError
    from app.config import Settings
    monkeypatch.setitem(
        Settings.model_config,
        "env_file",
        tmp_path / ".intentionally-missing-env",
    )
    monkeypatch.delenv("PROJECT_SECRET_KEY", raising=False)
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings()
