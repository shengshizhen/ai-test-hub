"""matcher 评测器单测（Task 2.1，对齐 Design Doc §4 与 test-evaluation spec）。

覆盖：6 类 matcher × {pass, fail} + 参数非法/输出不可解析/未知 matcher → error。
硬约束：judge 永不抛异常——所有 error 路径必须返回 ("error", detail)。
"""
import pytest

from app.services.evaluator import judge


# ---------- exact ----------
def test_exact_pass():
    assert judge("exact", "ok", "ok", {}) == ("pass", pytest.approx("")) or \
           judge("exact", "ok", "ok", {})[0] == "pass"


def test_exact_pass_and_fail():
    assert judge("exact", "ok", "ok", {})[0] == "pass"
    assert judge("exact", "ok", "no", {})[0] == "fail"
    # 大小写敏感
    assert judge("exact", "Ok", "ok", {})[0] == "fail"
    # 空串相等
    assert judge("exact", "", "", {})[0] == "pass"


# ---------- contains ----------
def test_contains_pass_and_fail():
    assert judge("contains", "请协助退款", "退款", {})[0] == "pass"
    assert judge("contains", "请协助", "退款", {})[0] == "fail"
    # 边界：子串恰为整串
    assert judge("contains", "abc", "abc", {})[0] == "pass"
    # 空子串恒真
    assert judge("contains", "anything", "", {})[0] == "pass"


# ---------- regex ----------
def test_regex_pass_and_fail():
    assert judge("regex", "order-12345", r"order-\d+", {})[0] == "pass"
    assert judge("regex", "nope", r"order-\d+", {})[0] == "fail"
    # search 而非 match（局部命中即可）
    assert judge("regex", "ref: order-1 done", r"order-\d+", {})[0] == "pass"


def test_regex_invalid_pattern_is_error():
    status, detail = judge("regex", "x", "(", {})
    assert status == "error"
    assert "正则" in detail


# ---------- json_field ----------
def test_json_field_exists():
    assert judge("json_field", '{"a":{"b":1}}', "", {"path": "a.b"})[0] == "pass"


def test_json_field_equals_pass_and_fail():
    assert judge("json_field", '{"a":{"b":1}}', "", {"path": "a.b", "value": 1})[0] == "pass"
    assert judge("json_field", '{"a":{"b":1}}', "", {"path": "a.b", "value": 2})[0] == "fail"


def test_json_field_missing_path_is_fail():
    # 字段不存在 → fail（输出可解析、判定结果为不通过）
    assert judge("json_field", '{"a":{"b":1}}', "", {"path": "a.c"})[0] == "fail"
    assert judge("json_field", '{"a":1}', "", {"path": "z"})[0] == "fail"


def test_json_field_non_json_is_error():
    status, detail = judge("json_field", "not json", "", {"path": "x"})
    assert status == "error"
    assert "JSON" in detail


def test_json_field_missing_path_param_is_error():
    status, detail = judge("json_field", '{"a":1}', "", {})
    assert status == "error"
    assert "path" in detail


def test_json_field_value_type_mismatch_is_fail():
    # 1 (int) vs "1" (str) 不相等 → fail
    assert judge("json_field", '{"a":1}', "", {"path": "a", "value": "1"})[0] == "fail"


# ---------- numeric_range ----------
def test_numeric_range_pass_fail_error():
    assert judge("numeric_range", "42", "", {"min": 0, "max": 100})[0] == "pass"
    assert judge("numeric_range", "999", "", {"min": 0, "max": 100})[0] == "fail"
    assert judge("numeric_range", "abc", "", {"min": 0, "max": 100})[0] == "error"


def test_numeric_range_boundary_inclusive():
    # 闭区间 [0,100]——边界值 0/100 应 pass
    assert judge("numeric_range", "0", "", {"min": 0, "max": 100})[0] == "pass"
    assert judge("numeric_range", "100", "", {"min": 0, "max": 100})[0] == "pass"
    assert judge("numeric_range", "-0.01", "", {"min": 0, "max": 100})[0] == "fail"


def test_numeric_range_missing_param_is_error():
    assert judge("numeric_range", "5", "", {"min": 0})[0] == "error"   # 缺 max
    assert judge("numeric_range", "5", "", {"max": 100})[0] == "error"  # 缺 min


def test_numeric_range_float_output():
    assert judge("numeric_range", "3.14", "", {"min": 3, "max": 4})[0] == "pass"


# ---------- length ----------
def test_length_pass_fail_error():
    assert judge("length", "abc", "", {"min": 1, "max": 5})[0] == "pass"
    assert judge("length", "abcdef", "", {"min": 1, "max": 5})[0] == "fail"


def test_length_boundary_inclusive():
    assert judge("length", "a", "", {"min": 1, "max": 5})[0] == "pass"
    assert judge("length", "abcde", "", {"min": 1, "max": 5})[0] == "pass"
    assert judge("length", "", "", {"min": 1, "max": 5})[0] == "fail"


def test_length_missing_param_is_error():
    assert judge("length", "abc", "", {"min": 1})[0] == "error"
    assert judge("length", "abc", "", {"max": 5})[0] == "error"


# ---------- params=None / 未知 matcher / 永不抛异常 ----------
def test_params_none_treated_as_empty():
    # params=None 应按空 dict 处理（exact 不需要 params）
    assert judge("exact", "ok", "ok", None)[0] == "pass"
    # json_field 缺 path → error（None 与 {} 同效）
    assert judge("json_field", '{"a":1}', "", None)[0] == "error"


def test_unknown_matcher_is_error():
    status, detail = judge("llm", "x", "y", {})
    assert status == "error"
    assert "llm" in detail


def test_judge_never_raises_on_any_input():
    """硬约束：任何输入组合都不得抛异常。"""
    # 非法正则
    assert judge("regex", None, "(", None)[0] == "error"  # type: ignore[arg-type]
    # output None
    assert judge("exact", None, "x", {})[0] in {"fail", "error"}  # type: ignore[arg-type]
    # expected None
    assert judge("contains", "x", None, {})[0] == "error"  # type: ignore[arg-type]
    # params 非法类型
    assert judge("numeric_range", "5", "", "not-a-dict")[0] == "error"  # type: ignore[arg-type]
    # 极端 path 类型
    assert judge("json_field", '{"a":1}', "", {"path": 123})[0] in {"pass", "fail", "error"}
