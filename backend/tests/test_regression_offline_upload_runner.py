"""Regression tests for offline task file uploads."""

import httpx
import pytest

from app.modules.regression.runners.file_info import get_file_info
from app.modules.regression.runners.offline_upload_runner import upload_file


class UploadClientStub:
    def __init__(self):
        self.uploaded_content = b""

    async def post(self, url, *, data, files, headers):
        self.uploaded_content = files["file_data"][1].read()
        return httpx.Response(
            200,
            json={"code": "000000", "data": {"file_uid": "file-1"}},
            request=httpx.Request("POST", url),
        )


@pytest.mark.asyncio
async def test_upload_file_uses_a_regular_file_context_for_async_http_client(tmp_path):
    file_path = tmp_path / "invoice.png"
    file_path.write_bytes(b"image-content")
    file_info = get_file_info(file_path)
    client = UploadClientStub()

    passed, reason, result = await upload_file(
        "https://example.test",
        "robot-key",
        "robot-token",
        file_info,
        client=client,
    )

    assert passed is True
    assert reason == ""
    assert result["file_uuid"] == "file-1"
    assert client.uploaded_content == b"image-content"
