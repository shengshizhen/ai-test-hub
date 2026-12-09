"""认证三件套：bcrypt 密码哈希 + JWT 签发/校验 + FastAPI get_current_user 依赖。

cookie 优先、兼容 Authorization: Bearer（供测试/编程客户端）。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import User
from app.db.session import get_session

ALGORITHM = "HS256"

# bcrypt 上下文。bcrypt 自带盐、抗彩虹表、不可逆。
# 优先 passlib CryptContext（brief 要求）；但 passlib 1.7.4 与 bcrypt>=5 在
# Python 3.13+ 上后端探测会抛 AttributeError 后回退到不可用路径，故探测失败时
# 退化为直接调用 bcrypt（产物同样是 $2b$ 哈希，verify 语义一致）。
_pwd: CryptContext | None
try:
    _pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
    # 探测一次：passlib 1.7.4 + bcrypt 5 会在 verify/hash 时炸
    _probe = _pwd.hash("aitesthub-probe")
    assert _pwd.verify("aitesthub-probe", _probe)
except Exception:  # noqa: BLE001 — 后端不可用，回退
    _pwd = None


def hash_password(password: str) -> str:
    if _pwd is not None:
        return _pwd.hash(password)
    import bcrypt
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    if _pwd is not None:
        return _pwd.verify(password, password_hash)
    import bcrypt
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# 抗用户名枚举：用户名不存在时对此固定 hash 做 verify，对齐耗时。
# 这是一个真实随机密码的 bcrypt 哈希，verify 永远返回 False，但耗时与真用户一致。
DUMMY_HASH = hash_password("aitesthub-dummy-do-not-match-9f8a7c6b")


def create_access_token(*, user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=settings.jwt_ttl_seconds)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    except JWTError:
        return None


# auto_error=False：让依赖内自行统一返回 401（避免 OAuth2 默认 401 + WWW-Authenticate 噪声）
_oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


async def get_current_user(
    request: Request,
    token: str | None = Depends(_oauth2),
    db: AsyncSession = Depends(get_session),
) -> User:
    """优先读 cookie，其次读 Authorization: Bearer。无/无效/过期 → 401。"""
    if token is None:
        token = request.cookies.get(settings.jwt_cookie_name)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "请先登录")
    payload = decode_access_token(token)
    if payload is None or "sub" not in payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "请先登录")
    try:
        uid = int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "请先登录")
    user = await db.get(User, uid)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "请先登录")
    return user
