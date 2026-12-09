"""vision 工具测试：图片附件构造 provider 多模态内容块。

vision 由附件驱动（不是模型 tool-call）：把 workspace 内图片读为 base64，
按 provider 类型生成 OpenAI image_url / Anthropic source 块。
"""
import base64

import pytest

from app.agent.tools.vision import UnsupportedImageError, load_image_block


def _png_bytes():
    # 1x1 PNG（合法 PNG 签名 + IHDR/IDAT/IEND）
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M8AAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
    )


class TestVision:
    def test_openai_block(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "img.png").write_bytes(_png_bytes())
        block = load_image_block(ws, "img.png", "openai")
        assert block["type"] == "image_url"
        assert block["image_url"]["url"].startswith("data:image/png;base64,")

    def test_anthropic_block(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "pic.jpg").write_bytes(b"\xff\xd8\xff\xe0fake")
        block = load_image_block(ws, "pic.jpg", "anthropic")
        assert block["type"] == "image"
        assert block["source"]["type"] == "base64"
        assert block["source"]["media_type"] == "image/jpeg"
        assert block["source"]["data"]  # base64 非空

    def test_anthropic_data_is_base64_of_bytes(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        raw = _png_bytes()
        (ws / "img.png").write_bytes(raw)
        block = load_image_block(ws, "img.png", "anthropic")
        assert base64.b64decode(block["source"]["data"]) == raw

    def test_unsupported_ext(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "x.tiff").write_bytes(b"fake")
        with pytest.raises(UnsupportedImageError):
            load_image_block(ws, "x.tiff", "openai")

    def test_not_found(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        with pytest.raises(UnsupportedImageError):
            load_image_block(ws, "missing.png", "openai")

    def test_traversal_rejected(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        from app.agent.tools.paths import WorkspacePathError
        with pytest.raises(WorkspacePathError):
            load_image_block(ws, "../secret.png", "openai")
