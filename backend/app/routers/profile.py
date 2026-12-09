"""Authenticated profile endpoints."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.db.models import User
from app.db.session import get_session
from app.services.user_git_credentials import get_masked_for_user, save_for_user

router = APIRouter(prefix="/api/profile", tags=["profile"])


class GitTokenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=2048)

    @field_validator("token", mode="before")
    @classmethod
    def strip_outer_whitespace(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class GitTokenOut(BaseModel):
    configured: bool
    masked_token: str | None
    updated_at: datetime | None


@router.get("/git-token", response_model=GitTokenOut)
async def get_git_token(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    return await get_masked_for_user(db, current_user.id)


@router.put("/git-token", response_model=GitTokenOut)
async def put_git_token(
    payload: GitTokenIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    await save_for_user(db, current_user.id, payload.token)
    return await get_masked_for_user(db, current_user.id)
