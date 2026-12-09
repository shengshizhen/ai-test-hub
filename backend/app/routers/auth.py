"""认证端点：register / login / logout / me。

注册不自动登录；登录成功 set httpOnly cookie；登出 delete_cookie。
登录失败统一「用户名或密码错误」，用户名不存在时走 dummy-hash verify 对齐耗时。
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    DUMMY_HASH,
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.config import settings
from app.db.models import User
from app.db.session import get_session

router = APIRouter(prefix="/api/auth", tags=["auth"])

_USERNAME_RE = __import__("re").compile(r"^[A-Za-z0-9_]{3,32}$")


class RegisterIn(BaseModel):
    username: str = Field(
        min_length=3, max_length=32,
        json_schema_extra={"error_msg": "用户名长度须为 3-32 位"},
    )
    password: str = Field(
        min_length=8, max_length=128,
        json_schema_extra={"error_msg": "密码长度须为 8-128 位"},
    )

    @field_validator("username")
    @classmethod
    def _check_username(cls, v: str) -> str:
        if not _USERNAME_RE.match(v):
            raise ValueError("用户名只能包含字母、数字、下划线，长度 3-32")
        return v


class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    created_at: datetime


def _set_token_cookie(resp: Response, token: str) -> None:
    resp.set_cookie(
        key=settings.jwt_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,   # dev 同源 http；prod 经 nginx 同源 https 时改 True
        path="/",
        max_age=settings.jwt_ttl_seconds,
    )


@router.post("/register", response_model=UserOut, status_code=201)
async def register(payload: RegisterIn, db: AsyncSession = Depends(get_session)):
    existing = await db.execute(select(User).where(User.username == payload.username))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(409, "用户名已被占用")
    user = User(username=payload.username, password_hash=hash_password(payload.password))
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return UserOut(id=user.id, username=user.username, created_at=user.created_at)


@router.post("/login", response_model=UserOut)
async def login(payload: LoginIn, resp: Response, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()
    if user is None:
        # 抗枚举：对 dummy hash 跑一次 verify 对齐耗时，但结果必为 False
        verify_password(payload.password, DUMMY_HASH)
        raise HTTPException(401, "用户名或密码错误")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "用户名或密码错误")
    token = create_access_token(user_id=user.id)
    _set_token_cookie(resp, token)
    return UserOut(id=user.id, username=user.username, created_at=user.created_at)


@router.post("/logout")
async def logout(resp: Response):
    resp.delete_cookie(key=settings.jwt_cookie_name, path="/")
    return {"ok": True}


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return UserOut(id=current_user.id, username=current_user.username, created_at=current_user.created_at)
