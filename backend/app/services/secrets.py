"""api_key 安全工具：掩码显示。

api_key 永不落盘明文——配置经 ModelConfig.secret_id 引用 ProjectSecret，
真实值在调用时由 provider 内存解密（见 services/provider.py + services/crypto.py）。
"""
from __future__ import annotations


class SecretKeyError(KeyError):
    """api_key 解析失败（保留供 configs router test 端点 catch 兼容，4.1 再清理）。"""


def mask_key(key: str) -> str:
    """掩码：仅显末 4 位。空 key 返回 '****'；≤4 位原样返回（无多余可掩）。"""
    if not key:
        return "****"
    if len(key) <= 4:
        return key
    return "*" * (len(key) - 4) + key[-4:]
