"""vision 工具：把 workspace 内图片附件构造为 provider 多模态内容块。

vision 由用户附件驱动（非模型 tool-call）。OpenAI 用 image_url(data-uri)，
Anthropic 用 source(base64)。扩展名白名单限定常见图片格式。
"""
from __future__ import annotations

import base64
import mimetypes
from pathlib import Path

from app.agent.tools.paths import resolve_workspace_path


class UnsupportedImageError(Exception):
    """图片不支持（格式不在白名单、文件不存在等）。"""


_EXT_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}


def load_image_block(workspace: Path, rel: str, provider: str) -> dict:
    """读 workspace 内图片，返回 provider 专属内容块。"""
    path = resolve_workspace_path(workspace, rel)
    ext = path.suffix.lower()
    mime = _EXT_MIME.get(ext) or mimetypes.guess_type(str(path))[0]
    if mime not in _EXT_MIME.values():
        raise UnsupportedImageError(f"暂不支持的图片格式: {ext or '(无扩展名)'}")
    if not path.exists():
        raise UnsupportedImageError(f"图片不存在: {rel}")

    data = path.read_bytes()
    b64 = base64.b64encode(data).decode("ascii")

    if provider == "anthropic":
        return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}}
    # openai 及 openai-compatible 统一用 data-uri image_url
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
