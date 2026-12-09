"""workspace 路径规范化与穿越防护（read/write/edit 共用）。

相对路径解析到 workspace 内；绝对路径与越界相对路径（../）一律拒绝。
错误信息只含用户输入的路径，不回显绝对真实路径（避免泄露服务器结构）。
"""
from __future__ import annotations

from pathlib import Path


class WorkspacePathError(Exception):
    """路径越出 workspace 或为绝对路径。"""


def resolve_workspace_path(workspace: Path, rel: str) -> Path:
    """把 rel 解析到 workspace 内的绝对路径，越界/绝对路径抛 WorkspacePathError。

    - 绝对路径直接拒（含 / 和盘符）。
    - 用 Path.resolve(strict=False) 规范化 `..`/`.`/符号链接，再校验前缀。
    - 不要求目标文件已存在（read 可读、write 可新建）。
    """
    workspace = workspace.resolve()
    rel = (rel or "").strip()

    candidate = Path(rel)
    if candidate.is_absolute():
        raise WorkspacePathError(f"路径越出 workspace: {rel}")

    resolved = (workspace / rel).resolve(strict=False)
    try:
        resolved.relative_to(workspace)
    except ValueError:
        raise WorkspacePathError(f"路径越出 workspace: {rel}")
    return resolved
