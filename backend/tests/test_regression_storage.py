"""strip_raw_messages 裁剪单测：debug_result 落库前剔除超大 raw_messages 帧。"""
import pytest

from app.modules.regression.services.storage import strip_raw_messages


def test_strip_removes_top_level_raw_messages():
    data = {
        "request": {"question": "你好"},
        "final_response": {"code": "000000", "data": {"answer": "好的"}},
        "raw_messages": [{"code": "000000", "data": {"answer": "好"}}] * 1000,
    }
    result = strip_raw_messages(data)
    assert "raw_messages" not in result
    assert result["request"] == {"question": "你好"}
    assert result["final_response"]["data"]["answer"] == "好的"


def test_strip_removes_nested_raw_messages_in_questions():
    data = {
        "questions": [
            {
                "index": 1,
                "passed": True,
                "result": {
                    "request": {"question": "Q1"},
                    "final_response": {"code": "000000", "data": {"answer": "A1"}},
                    "raw_messages": [{"code": "000000"}],
                    "auto_continue_requests": [
                        {"question": "auto", "raw_messages": [{"code": "400000"}]},
                    ],
                },
            }
        ]
    }
    result = strip_raw_messages(data)
    q = result["questions"][0]
    assert "raw_messages" not in q["result"]
    assert q["result"]["request"]["question"] == "Q1"
    assert q["result"]["final_response"]["data"]["answer"] == "A1"
    assert "raw_messages" not in q["result"]["auto_continue_requests"][0]


def test_strip_is_non_mutating_and_returns_same_type():
    original = {"raw_messages": [1, 2, 3], "keep": {"raw_messages": "x", "ok": True}}
    result = strip_raw_messages(original)
    # 不改原对象
    assert original == {"raw_messages": [1, 2, 3], "keep": {"raw_messages": "x", "ok": True}}
    assert result == {"keep": {"ok": True}}


def test_strip_removes_init_messages_too():
    data = {
        "init_request": {"question": ""},
        "init_final_response": {"code": "000000", "answer": "ok"},
        "init_messages": [{"code": "400000", "data": {"task_id": "t"}}] * 500,
    }
    result = strip_raw_messages(data)
    assert "init_messages" not in result
    assert result["init_final_response"]["answer"] == "ok"


def test_strip_handles_non_dict_top_level():
    assert strip_raw_messages("just a string") == "just a string"
    assert strip_raw_messages([{"raw_messages": 1, "a": 2}]) == [{"a": 2}]
    assert strip_raw_messages(None) is None
