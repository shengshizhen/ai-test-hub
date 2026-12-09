"""Regression operations request schemas."""

from pydantic import BaseModel, Field


class ScheduleIn(BaseModel):
    environment_id: int
    name: str = ""
    cron: str = Field(min_length=1, max_length=64)
    data_ids: list[int] = Field(default_factory=list)
    is_enabled: bool = True


class SchedulePatch(BaseModel):
    environment_id: int | None = None
    name: str | None = None
    cron: str | None = Field(default=None, min_length=1, max_length=64)
    data_ids: list[int] | None = None
    is_enabled: bool | None = None
