"""内网 API WS dialog_v1 的 JWT HTTP_AUTHORIZATION 生成与缓存。

等价于 generate_test_auth.py 的逻辑，内置固定 SECRET_KEY 与环境 → user_id 映射。
Token 缓存 2 天，过期自动刷新。

用法：
  from app.modules.regression.runners.jwt_auth import get_jwt_authorization
  token = get_jwt_authorization(environment_name)
  # token = "Bearer eyJ..."
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import threading
import time as _time
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# django-insecure 固定密钥（与源项目一致）
_SECRET_KEY = "django-insecure-#r&n47yr#hllmz1my2_qv)8qavkt2+0_%wsrknb-gy!c1hr1sf"

# 环境名称 → user_id 映射
_ENV_USER_ID_MAP: dict[str, int] = {
    "pre": 8503,
    "兆维": 4532,
    "亦庄": 3867,
}

# Token 缓存有效期（秒）
_CACHE_TTL = 2 * 24 * 3600  # 2 天

# 缓存：{user_id: (token, expiry_timestamp)}
_cache: dict[int, tuple[str, float]] = {}
_lock = threading.Lock()


def _base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _generate_jwt(user_id: int, secret_key: str, expire_days: int = 5) -> str:
    """生成 JWT access token，等价于 rest_framework_simplejwt 的生成逻辑。"""
    header = {"alg": "HS256", "typ": "JWT"}
    now = datetime.utcnow()
    exp = now + timedelta(days=expire_days)

    payload = {
        "token_type": "access",
        "exp": int(exp.timestamp()),
        "iat": int(now.timestamp()),
        "jti": hashlib.md5(f"{user_id}{now.timestamp()}".encode()).hexdigest()[:12],
        "user_id": user_id,
    }

    header_b64 = _base64url_encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = _base64url_encode(json.dumps(payload, separators=(",", ":")).encode())

    signing_input = f"{header_b64}.{payload_b64}"
    signature = hmac.new(secret_key.encode(), signing_input.encode(), hashlib.sha256).digest()
    signature_b64 = _base64url_encode(signature)

    return f"Bearer {signing_input}.{signature_b64}"


def _resolve_user_id(environment_name: str) -> int | None:
    """从环境名称匹配 user_id。支持精确匹配和模糊匹配（子串包含）。"""
    name = (environment_name or "").strip()
    if not name:
        return None
    # 精确匹配
    if name in _ENV_USER_ID_MAP:
        return _ENV_USER_ID_MAP[name]
    # 模糊匹配：环境名称包含关键字
    for key, uid in _ENV_USER_ID_MAP.items():
        if key in name:
            return uid
    return None


def get_jwt_authorization(environment_name: str) -> str | None:
    """获取内网 API WS 的 HTTP_AUTHORIZATION 值。

    如果环境名称匹配到已知的 user_id 映射，则生成/返回缓存的 JWT token；
    否则返回 None（调用方应使用环境配置的 auth_token）。
    """
    user_id = _resolve_user_id(environment_name)
    if user_id is None:
        return None

    now = _time.time()
    with _lock:
        cached = _cache.get(user_id)
        if cached is not None:
            token, expiry = cached
            if now < expiry:
                return token

        # 生成新 token
        try:
            token = _generate_jwt(user_id, _SECRET_KEY, expire_days=5)
            _cache[user_id] = (token, now + _CACHE_TTL)
            logger.info("JWT auth token 已刷新: environment=%s user_id=%s", environment_name, user_id)
            return token
        except Exception as exc:
            logger.warning("JWT auth token 生成失败: %s", exc)
            return None