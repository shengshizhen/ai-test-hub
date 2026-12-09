"""segment_code 生成工具。"""
from __future__ import annotations

import secrets


def generate_random_segment_code(length: int = 22) -> str:
    """生成随机 Base64URL 字符串作为 segment_code。"""
    return secrets.token_urlsafe(length)
