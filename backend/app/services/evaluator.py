"""matcher 评测器：纯函数，无副作用，永不抛异常（异常一律转 error）。

判定语义（Design Doc §4，逐字对齐）：
  exact          output == expected
  contains       expected ⊆ output（子串）
  regex          re.search(expected, output) 命中（expected 即正则源串）
  json_field     output 解析为 JSON 且 params["path"] 字段存在；
                 若 params 含 "value" 则该字段须等于该值
  numeric_range  float(output) ∈ [params["min"], params["max"]]
  length         len(output) ∈ [params["min"], params["max"]]

error 触发：matcher 未知 / params 非法（非法正则、缺 min/max 等） /
输出不可解析（json_field 但 output 非 JSON、numeric_range 但 output 非数字）。

硬约束：run 执行器对每个 (用例, 模型) 单元格调用本函数判定，单格异常不得
中断整个 run——故本模块对任何输入均返回 ("error", detail)，绝不抛出。
"""
from __future__ import annotations

import json
import re

# 支持的 matcher 集合（YAGNI：仅 brief 指定 6 类，不加 LLM-judge 等）
MATCHERS: frozenset[str] = frozenset(
    {"exact", "contains", "regex", "json_field", "numeric_range", "length"}
)


def judge(
    matcher: str,
    output: str,
    expected: str,
    params: dict | None = None,
) -> tuple[str, str]:
    """返回 (status, detail)；status ∈ {"pass","fail","error"}。永不抛异常。

    params 为 None 时按空 dict 处理。detail 为可读说明字符串（不入库为主因，
    仅用于排障/日志）。
    """
    p: dict = params if params is not None else {}
    try:
        if matcher not in MATCHERS:
            return "error", f"未知 matcher: {matcher!r}"

        if matcher == "exact":
            return ("pass" if output == expected else "fail"), "exact"

        if matcher == "contains":
            # expected 为 None 等异常输入由外层兜底转 error
            return ("pass" if expected in output else "fail"), "contains"

        if matcher == "regex":
            # expected 即正则源串；re.error 由外层 except 捕获转 error
            return ("pass" if re.search(expected, output) else "fail"), "regex"

        if matcher == "json_field":
            return _judge_json_field(output, p)

        if matcher == "numeric_range":
            return _judge_numeric_range(output, p)

        if matcher == "length":
            return _judge_length(output, p)

        # 理论不可达（已在 MATCHERS 校验）；防御性返回
        return "error", f"未实现 matcher: {matcher!r}"

    except re.error as e:
        return "error", f"非法正则: {e}"
    except TypeError as e:
        # 例如 expected=None 做 `in` / output=None 做 len 等
        return "error", f"类型错误: {e}"
    except Exception as e:  # noqa: BLE001 — 评测器硬约束：任何意外转 error，绝不抛出
        return "error", f"判定异常: {e}"


def _get_path(data: object, path: str) -> tuple[bool, object]:
    """点分路径取值。返回 (found, value)；不可达或缺失时 found=False。"""
    cur: object = data
    for seg in path.split("."):
        if not isinstance(cur, dict) or seg not in cur:
            return False, None
        cur = cur[seg]
    return True, cur


def _judge_json_field(output: str, params: dict) -> tuple[str, str]:
    path = params.get("path")
    if not path:
        return "error", "json_field 缺 path 参数"
    try:
        data = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return "error", "输出非合法 JSON"
    found, value = _get_path(data, str(path))
    if not found:
        return "fail", f"json_field 路径 {path} 不存在"
    if "value" in params:
        return (
            "pass" if value == params["value"] else "fail"
        ), f"json_field {path}={'<value>'}"
    return "pass", f"json_field {path} 存在"


def _judge_numeric_range(output: str, params: dict) -> tuple[str, str]:
    lo = params.get("min")
    hi = params.get("max")
    if lo is None or hi is None:
        return "error", "numeric_range 缺 min/max 参数"
    try:
        v = float(output)
    except (TypeError, ValueError):
        return "error", f"输出非数值: {output!r}"
    lo_f = float(lo)
    hi_f = float(hi)
    return ("pass" if lo_f <= v <= hi_f else "fail"), f"numeric_range [{lo},{hi}]"


def _judge_length(output: str, params: dict) -> tuple[str, str]:
    lo = params.get("min")
    hi = params.get("max")
    if lo is None or hi is None:
        return "error", "length 缺 min/max 参数"
    n = len(output)
    lo_i = int(lo)
    hi_i = int(hi)
    return ("pass" if lo_i <= n <= hi_i else "fail"), f"length [{lo},{hi}]"
