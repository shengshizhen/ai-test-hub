"""Fernet 信封加密：用全局 KEK（settings.project_secret_key）加解密 ProjectSecret 明文。

KEK 仅内存：模块级单例 `_fernet` 缓存由 settings.project_secret_key 构造的 Fernet；
conftest 在每用例切换 KEK 后会重置 `_fernet = None` 以触发重建。"""
from __future__ import annotations
from cryptography.fernet import Fernet
from app.config import settings

_fernet: Fernet | None = None


def _client() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(settings.project_secret_key.encode())
    return _fernet


def encrypt_secret(plaintext: str) -> str:
    return _client().encrypt(plaintext.encode()).decode()


def decrypt_secret(token: str) -> str:
    return _client().decrypt(token.encode()).decode()
