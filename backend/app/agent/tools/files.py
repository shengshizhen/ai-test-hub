"""write/edit 工具：限定在 workspace 内的文件写改。

复用 paths.resolve_workspace_path 做沙箱；edit 用唯一性字符串替换
（多处/未匹配均报错，要求调用方提供更具体的上下文）。
"""
from __future__ import annotations

from pathlib import Path

from app.agent.tools.paths import resolve_workspace_path


class WriteError(Exception):
    """写/改失败（文件不存在、匹配不唯一等）。"""


def write_file(workspace: Path, rel: str, content: str) -> str:
    """在 workspace 内新建/覆盖文件（自动建父目录）。"""
    path = resolve_workspace_path(workspace, rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return f"已写入 {rel}（{len(content)} 字符）"


def edit_file(workspace: Path, rel: str, old_string: str, new_string: str) -> str:
    """在 workspace 内对文件做唯一性字符串替换。多处/未匹配报错。"""
    path = resolve_workspace_path(workspace, rel)
    if not path.exists():
        raise WriteError(f"文件不存在: {rel}")
    text = path.read_text(encoding="utf-8")

    count = text.count(old_string)
    if count == 0:
        raise WriteError(f"未找到要替换的文本: {old_string!r}")
    if count > 1:
        raise WriteError(f"要替换的文本不唯一（匹配 {count} 处），请提供更长上下文: {old_string!r}")

    path.write_text(text.replace(old_string, new_string), encoding="utf-8")
    return f"已编辑 {rel}"
