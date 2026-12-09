"""Regression task request schemas."""

from pydantic import BaseModel, Field


class TaskIn(BaseModel):
    environment_id: int
    name: str = ""
    version: str = ""
    data_ids: list[int] = Field(default_factory=list)
