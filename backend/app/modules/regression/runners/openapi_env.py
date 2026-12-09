"""OpenAPI 环境差异化配置（亦庄环境用 open_flow_* 参数，其它环境保留 message_source）。"""
from __future__ import annotations

from typing import Any

from .constants import (
    MESSAGE_SOURCE,
    OPENAPI_YIZHUANG_FLOW_DEBUG,
    OPENAPI_YIZHUANG_FLOW_TRIGGER,
    YIZHUANG_ENV_NAME_KEYWORD,
)


def get_regression_environment_name(data_row) -> str:
    return ((getattr(data_row, 'environment_name', None) or '').strip())


def is_yizhuang_environment(data_row) -> bool:
    return YIZHUANG_ENV_NAME_KEYWORD in get_regression_environment_name(data_row)


def is_yizhuang_first_multi_question(
    data_row,
    *,
    question_index: int,
    question_count: int,
) -> bool:
    return (
        is_yizhuang_environment(data_row)
        and question_count > 1
        and question_index == 1
    )


def build_openapi_extra_fields(data_row) -> dict[str, Any]:
    """亦庄环境用 open_flow_* 参数，其它环境保留 message_source。"""
    if is_yizhuang_environment(data_row):
        return {
            'open_flow_trigger': OPENAPI_YIZHUANG_FLOW_TRIGGER,
            'open_flow_node_uuid': '',
            'open_flow_node_inputs': {},
            'open_flow_debug': OPENAPI_YIZHUANG_FLOW_DEBUG,
        }
    return {'message_source': MESSAGE_SOURCE}
