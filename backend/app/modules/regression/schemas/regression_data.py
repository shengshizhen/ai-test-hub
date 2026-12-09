"""Regression data request schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _RequestModel(BaseModel):
    """请求模型基类：忽略已废弃字段的传入，避免老客户端/存量表单 422。

    business_type 已从模型与表中移除，但历史前端可能仍会带上它；
    静默忽略比直接 422 更友好。
    """

    model_config = ConfigDict(extra="ignore")


class DataIn(_RequestModel):
    environment_id: int
    name: str = ""
    data_type: Literal["agent", "workflow", "share_page"]
    verification_method: Literal["query_input", "upload_image"]
    file_format: str = ""
    agent: str = Field(min_length=1, max_length=200)
    workflow_name: str = ""
    username: str = ""
    robot_id: str = ""
    robot_key: str = ""
    robot_token: str = ""
    questions: list[str] = Field(default_factory=list)
    expected_answers: list[str] = Field(default_factory=list)
    flow_uuid: str = ""
    tenant_name: str = ""
    is_enabled: bool = True


class DataPatch(_RequestModel):
    environment_id: int | None = None
    name: str | None = None
    data_type: Literal["agent", "workflow", "share_page"] | None = None
    verification_method: Literal["query_input", "upload_image"] | None = None
    file_format: str | None = None
    agent: str | None = Field(default=None, min_length=1, max_length=200)
    workflow_name: str | None = None
    username: str | None = None
    robot_id: str | None = None
    robot_key: str | None = None
    robot_token: str | None = None
    questions: list[str] | None = None
    expected_answers: list[str] | None = None
    flow_uuid: str | None = None
    tenant_name: str | None = None
    is_enabled: bool | None = None


class DataBatchIn(BaseModel):
    ids: list[int] = Field(default_factory=list, min_length=1)
    action: Literal["enable", "disable", "delete"]


class ShareLinkParseIn(BaseModel):
    share_link: str = Field(min_length=1)
