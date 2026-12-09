"""write/edit 工具测试：workspace 沙箱写入、嵌套目录、唯一性编辑、穿越拒绝。"""
import pytest

from app.agent.tools.files import WriteError, edit_file, write_file


class TestWrite:
    def test_write_new_file(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        write_file(ws, "out.md", "# 结果\n内容")
        assert (ws / "out.md").read_text(encoding="utf-8") == "# 结果\n内容"

    def test_write_overwrites(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "a.txt").write_text("old", encoding="utf-8")
        write_file(ws, "a.txt", "new")
        assert (ws / "a.txt").read_text() == "new"

    def test_write_creates_nested_dirs(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        write_file(ws, "reports/2026/cases.md", "用例")
        assert (ws / "reports" / "2026" / "cases.md").read_text(encoding="utf-8") == "用例"

    def test_write_traversal_rejected(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        from app.agent.tools.paths import WorkspacePathError
        with pytest.raises(WorkspacePathError):
            write_file(ws, "../../evil.txt", "x")

    def test_write_absolute_rejected(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        from app.agent.tools.paths import WorkspacePathError
        with pytest.raises(WorkspacePathError):
            write_file(ws, "/tmp/evil.txt", "x")


class TestEdit:
    def test_edit_replaces_unique(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "f.md").write_text("颜色是红色。", encoding="utf-8")
        edit_file(ws, "f.md", "红色", "蓝色")
        assert (ws / "f.md").read_text(encoding="utf-8") == "颜色是蓝色。"

    def test_edit_not_found(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "f.md").write_text("hello", encoding="utf-8")
        with pytest.raises(WriteError) as e:
            edit_file(ws, "f.md", "missing", "x")
        assert "未找到" in str(e.value)

    def test_edit_not_unique(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "f.md").write_text("a a a", encoding="utf-8")
        with pytest.raises(WriteError) as e:
            edit_file(ws, "f.md", "a", "b")
        assert "多处" in str(e.value) or "不唯一" in str(e.value)

    def test_edit_file_missing(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        with pytest.raises(WriteError):
            edit_file(ws, "nope.md", "a", "b")

    def test_edit_traversal_rejected(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        from app.agent.tools.paths import WorkspacePathError
        with pytest.raises(WorkspacePathError):
            edit_file(ws, "../secret.md", "a", "b")
