"""回归测试模块：枚举常量与中文展示映射。"""
from __future__ import annotations

DATA_TYPE_AGENT = "agent"
DATA_TYPE_WORKFLOW = "workflow"
DATA_TYPE_SHARE_PAGE = "share_page"

VERIFICATION_METHOD_QUERY_INPUT = "query_input"
VERIFICATION_METHOD_UPLOAD_IMAGE = "upload_image"

FILE_FORMAT_IMAGE = "image"
FILE_FORMAT_AUDIO = "audio"

API_TYPE_OPENAPI = "openapi"
API_TYPE_OFFLINE_TASK = "offline_task"
API_TYPE_INTERNAL_API = "internal_api"
API_TYPE_SHARE_PAGE = "share_page"

DATA_TYPE_DISPLAY = {
    DATA_TYPE_AGENT: "智能体",
    DATA_TYPE_WORKFLOW: "对话流",
    DATA_TYPE_SHARE_PAGE: "分享页",
}
VERIFICATION_METHOD_DISPLAY = {
    VERIFICATION_METHOD_QUERY_INPUT: "query输入",
    VERIFICATION_METHOD_UPLOAD_IMAGE: "上传文件",
}
FILE_FORMAT_DISPLAY = {
    FILE_FORMAT_IMAGE: "图片",
    FILE_FORMAT_AUDIO: "音频",
}
API_TYPE_DISPLAY = {
    API_TYPE_OPENAPI: "OpenAPI",
    API_TYPE_OFFLINE_TASK: "离线任务",
    API_TYPE_INTERNAL_API: "内网API",
    API_TYPE_SHARE_PAGE: "分享页",
}


def data_type_display(value: str | None) -> str:
    return DATA_TYPE_DISPLAY.get((value or "").strip()) or (value or "")


def verification_method_display(value: str | None) -> str:
    return VERIFICATION_METHOD_DISPLAY.get((value or "").strip()) or (value or "")


def file_format_display(value: str | None) -> str:
    return FILE_FORMAT_DISPLAY.get((value or "").strip()) or (value or "")


def api_type_display(value: str | None) -> str:
    return API_TYPE_DISPLAY.get((value or "").strip()) or (value or "")


def is_workflow_upload_config(*, data_type: str, verification_method: str) -> bool:
    """对话流 + 上传文件：走离线任务（内网 API 已下线）。"""
    return (
        (data_type or "").strip() == DATA_TYPE_WORKFLOW
        and (verification_method or "").strip() == VERIFICATION_METHOD_UPLOAD_IMAGE
    )


def resolve_api_types(*, data_type: str, verification_method: str) -> list[str]:
    """按数据类型与输入方式解析执行接口类型列表。

    Question 不是必填项：对话流 + query 输入的数据允许不配 Question，
    此时走「连接 dialog_v1 做初始化验证」的 query-only 链路，不逐条发问。

    ┌─ 类型 ───┬─ 输入方式 ──┬─ 执行接口 ──────────────────────────┐
    │ 智能体    │ query输入   │ OpenAPI                       │
    │ 对话流    │ query输入   │ OpenAPI（不配 Question 时仅验证初始化）│
    │ 对话流    │ 上传文件    │ 离线任务                        │
    │ 分享页    │ query输入   │ 分享页                         │
    └───────────┴────────────┴────────────────────────────────────┘
    """
    dt = (data_type or "").strip()
    vm = (verification_method or "").strip()

    # 分享页：独立路径
    if dt == DATA_TYPE_SHARE_PAGE:
        return [API_TYPE_SHARE_PAGE]

    # 对话流 + 上传文件：只跑离线任务
    if dt == DATA_TYPE_WORKFLOW and vm == VERIFICATION_METHOD_UPLOAD_IMAGE:
        return [API_TYPE_OFFLINE_TASK]

    # 默认：OpenAPI（智能体 + query输入 / 对话流 + query输入）
    return [API_TYPE_OPENAPI]
