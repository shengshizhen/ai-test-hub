"""workspace 路径规范化与穿越防护测试。

read/write/edit 共用此 helper：把相对路径解析到 workspace 内，绝对路径与
越界相对路径（../）一律拒绝。
"""
import pytest

from app.agent.tools.paths import WorkspacePathError, resolve_workspace_path


class TestResolve:
    def test_plain_relative_inside(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        p = resolve_workspace_path(ws, "specs/req.md")
        assert p == (ws / "specs" / "req.md").resolve()

    def test_dot_segments_normalized_inside(self, tmp_path):
        ws = tmp_path / "workspace"
        (ws / "a").mkdir(parents=True)
        p = resolve_workspace_path(ws, "a/../b.md")
        assert p == (ws / "b.md").resolve()

    def test_empty_rel_is_workspace(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        assert resolve_workspace_path(ws, "") == ws.resolve()

    def test_parent_traversal_rejected(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        with pytest.raises(WorkspacePathError):
            resolve_workspace_path(ws, "../../etc/passwd")

    def test_subtle_traversal_rejected(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        with pytest.raises(WorkspacePathError):
            resolve_workspace_path(ws, "a/../../../b")

    def test_absolute_path_rejected(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        with pytest.raises(WorkspacePathError):
            resolve_workspace_path(ws, "/etc/passwd")

    def test_error_message_does_not_leak(self, tmp_path):
        """错误信息只含用户输入的 rel，不含绝对真实路径。"""
        ws = tmp_path / "workspace"
        ws.mkdir()
        try:
            resolve_workspace_path(ws, "../secret")
        except WorkspacePathError as e:
            assert "../secret" in str(e)
            assert str(ws.resolve()) not in str(e)
