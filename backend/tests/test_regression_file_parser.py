"""Contracts for internal upload file parsing state handling."""

import pytest

from app.modules.regression.runners.internal_upload.file_parser import (
    build_file_content_poll_result,
    classify_file_status,
)


def test_classify_file_status_maps_success_and_failure_states():
    assert classify_file_status(2) == "uploading"
    assert classify_file_status(5) == "ready"
    assert classify_file_status(3) == "upload_failed"
    assert classify_file_status(6) == "parse_failed"
    assert classify_file_status(99) == "processing"


def test_build_file_content_poll_result_preserves_legacy_keys():
    result = build_file_content_poll_result(
        file_id=17,
        status=5,
        response={"code": "000000", "data": [{"status": 5, "content": "ok"}]},
        attempts=3,
        elapsed_seconds=10,
    )

    assert result == {
        "file_id": 17,
        "status": 5,
        "response": {"code": "000000", "data": [{"status": 5, "content": "ok"}]},
        "attempts": 3,
        "elapsed_seconds": 10,
        "state": "ready",
    }
