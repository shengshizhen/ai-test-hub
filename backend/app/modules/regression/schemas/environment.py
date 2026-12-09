"""Environment request schemas."""

from pydantic import BaseModel, Field


class EnvironmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = ""
    http_address: str = ""
    ws_address: str = ""
    auth_token: str = ""


class EnvironmentPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    http_address: str | None = None
    ws_address: str | None = None
    auth_token: str | None = None
    status: str | None = None
