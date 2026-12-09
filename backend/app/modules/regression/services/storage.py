"""回归 debug_result / result_data 落库前的体积控制。

LLM 流式回答会把原始 WS 帧列表(逐字分片 + 遥测 headers)塞进结果:
- ``raw_messages``(share_page / ws_query / ws_workflow runner 每题逐字帧)
- ``init_messages``(internal_upload runner 的 WS 初始化流式帧)

这些原始帧落库后无任何后端/前端逻辑消费(报告、断言、期望答案、调试抽屉都只读
request / final_response;runner 内部的 flow_uuid 提取发生在落库前)。
不剔除时单条 debug_result 可膨胀到 MB 级,拖垮 ORM 全列加载的列表查询。
"""
from __future__ import annotations

from typing import Any

# 落库前剔除的原始 WS 帧键:纯排障明细、体积大头、无持久化后消费者。
_VERBOSE_MESSAGE_KEYS = frozenset({"raw_messages", "init_messages"})


def strip_raw_messages(value: Any) -> Any:
    """递归剔除原始 WS 帧键(``raw_messages`` / ``init_messages``),返回新结构(不改原对象)。

    - dict: 跳过这些键,其余值递归处理
    - list: 逐项递归
    - 其余类型原样返回
    """
    if isinstance(value, dict):
        return {
            key: strip_raw_messages(item)
            for key, item in value.items()
            if key not in _VERBOSE_MESSAGE_KEYS
        }
    if isinstance(value, list):
        return [strip_raw_messages(item) for item in value]
    if isinstance(value, tuple):
        return tuple(strip_raw_messages(item) for item in value)
    return value
