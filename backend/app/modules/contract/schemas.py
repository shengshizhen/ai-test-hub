"""接口契约模块的 Pydantic 请求模型。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SyncRequest(BaseModel):
    """从元平台同步契约数据。source_project_id 省略时自动选择唯一/首个项目。"""

    source_project_id: int | None = None


class OperationEdit(BaseModel):
    """契约配置编辑负载。

    字段语义与元平台 operationReq 一致：summary / description 可直接清空；
    domain / auth / pagination_style 空串视为“不修改”；response_shape 传 null
    表示清除；未提交的字段保持原值（由路由层 exclude_unset 判定）。
    """

    summary: str | None = None
    description: str | None = None
    domain: str | None = None
    auth: str | None = None
    auth_headers: list[str] | None = None
    params: list[dict[str, Any]] | None = None
    errors: list[dict[str, Any]] | None = None
    pagination_style: str | None = None
    response_shape: Any = None
    body_declared: bool | None = None
    method: str | None = None
    raw_path: str | None = None


class ExecuteRequest(BaseModel):
    """单接口探测（调试运行）负载，字段对齐元平台 executeReq。"""

    environment_id: int | None = None
    args: dict[str, Any] = Field(default_factory=dict)
    query: dict[str, Any] = Field(default_factory=dict)
    header: dict[str, Any] = Field(default_factory=dict)
    body: dict[str, Any] = Field(default_factory=dict)
    form: dict[str, Any] = Field(default_factory=dict)
    auth_override: str | None = None
    assertions: list[dict[str, Any]] = Field(default_factory=list)
    timeout_ms: int | None = None
    trigger: str = "ui"
