"""read 工具测试：txt/md 直读、docx/pdf 抽取、不支持格式友好报错、不存在友好报错。"""
import pytest

from app.agent.tools.read import ReadError, UnsupportedFormatError, read_file


def _make_text_pdf(path, text):
    """构造一个含可抽取文本的最小合法 PDF（无第三方依赖）。"""
    content = b"BT /F1 12 Tf 72 700 Td (" + text.encode() + b") Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref_pos = len(out)
    out += b"xref\n" + f"0 {len(objects)+1}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (b"trailer\n<< /Size " + str(len(objects) + 1).encode()
            + b" /Root 1 0 R >>\nstartxref\n" + str(xref_pos).encode() + b"\n%%EOF")
    path.write_bytes(out)


class TestRead:
    def test_read_txt(self, tmp_path):
        ws = tmp_path / "workspace"
        (ws).mkdir()
        (ws / "note.txt").write_text("hello text", encoding="utf-8")
        assert read_file(ws, "note.txt") == "hello text"

    def test_read_md(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "doc.md").write_text("# 标题\n正文", encoding="utf-8")
        assert "# 标题" in read_file(ws, "doc.md")

    def test_read_docx(self, tmp_path):
        from docx import Document
        ws = tmp_path / "workspace"
        ws.mkdir()
        doc = Document()
        doc.add_paragraph("需求第一段")
        doc.add_paragraph("需求第二段")
        doc.save(str(ws / "req.docx"))
        text = read_file(ws, "req.docx")
        assert "需求第一段" in text and "需求第二段" in text

    def test_read_docx_preserves_paragraph_table_order(self, tmp_path):
        from docx import Document

        ws = tmp_path / "workspace"
        ws.mkdir()
        doc = Document()
        doc.add_paragraph("需求说明")
        table = doc.add_table(rows=2, cols=3)
        table.cell(0, 0).text = "字段"
        table.cell(0, 1).text = "类型"
        table.cell(0, 2).text = "说明"
        table.cell(1, 0).text = "用户名"
        table.cell(1, 1).text = "string"
        table.cell(1, 2).text = "必填"
        doc.add_paragraph("结束说明")
        doc.save(str(ws / "ordered.docx"))

        text = read_file(ws, "ordered.docx")

        assert text.splitlines() == [
            "需求说明",
            "字段 | 类型 | 说明",
            "用户名 | string | 必填",
            "结束说明",
        ]

    def test_read_docx_normalizes_table_cells(self, tmp_path):
        from docx import Document

        ws = tmp_path / "workspace"
        ws.mkdir()
        doc = Document()
        doc.add_paragraph("")
        table = doc.add_table(rows=2, cols=3)
        first_cell = table.cell(0, 0)
        first_cell.text = "第一段"
        first_cell.add_paragraph("第二段")
        table.cell(0, 1).text = ""
        table.cell(0, 2).text = "说明"
        table.cell(1, 0).text = ""
        table.cell(1, 1).text = ""
        table.cell(1, 2).text = ""
        doc.save(str(ws / "cells.docx"))

        text = read_file(ws, "cells.docx")

        assert text.splitlines() == ["第一段 第二段 |  | 说明"]

    def test_corrupted_docx_friendly(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "broken.docx").write_bytes(b"not a docx archive")

        with pytest.raises(UnsupportedFormatError) as error:
            read_file(ws, "broken.docx")

        assert "broken.docx" in str(error.value)

    def test_read_pdf(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        _make_text_pdf(ws / "scan.pdf", "hello pdf world")
        text = read_file(ws, "scan.pdf")
        assert "hello pdf world" in text

    def test_read_nested_path(self, tmp_path):
        ws = tmp_path / "workspace"
        (ws / "specs").mkdir(parents=True)
        (ws / "specs" / "req.md").write_text("需求", encoding="utf-8")
        assert read_file(ws, "specs/req.md") == "需求"

    def test_unsupported_format(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "data.xlsx").write_bytes(b"fake")
        with pytest.raises(UnsupportedFormatError) as e:
            read_file(ws, "data.xlsx")
        assert "暂不支持" in str(e.value)

    def test_not_found_friendly(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        with pytest.raises(ReadError) as e:
            read_file(ws, "missing.txt")
        assert "missing.txt" in str(e.value)

    def test_traversal_rejected(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (tmp_path / "secret.txt").write_text("nope", encoding="utf-8")
        from app.agent.tools.paths import WorkspacePathError
        with pytest.raises(WorkspacePathError):
            read_file(ws, "../secret.txt")

    def test_encrypted_pdf_friendly(self, tmp_path):
        """加密 PDF 抽取失败 → 不支持的友好提示，不崩溃。"""
        from pypdf import PdfWriter
        ws = tmp_path / "workspace"
        ws.mkdir()
        w = PdfWriter()
        w.add_blank_page(width=200, height=200)
        w.encrypt("password")
        with open(ws / "enc.pdf", "wb") as f:
            w.write(f)
        with pytest.raises(UnsupportedFormatError) as e:
            read_file(ws, "enc.pdf")
        assert "暂不支持" in str(e.value)
