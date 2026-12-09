"""read 工具：读 workspace 文件文本。

txt/md 直读；docx 用 python-docx、pdf 用 pypdf 抽取；不支持格式/加密/扫描版
返回"暂不支持"的友好错误。路径经 resolve_workspace_path 沙箱化。
"""
from __future__ import annotations

from pathlib import Path

from app.agent.tools.paths import resolve_workspace_path


class UnsupportedFormatError(Exception):
    """文件格式不支持，或抽取失败（加密/扫描版/损坏）。"""


class ReadError(Exception):
    """读取失败（文件不存在等）。"""


def _iter_docx_blocks(document):
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, document)
        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


def _docx_cell_text(cell) -> str:
    return " ".join(
        paragraph.text.strip()
        for paragraph in cell.paragraphs
        if paragraph.text.strip()
    )


def _extract_docx(path: Path) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(str(path))
    blocks: list[str] = []

    for block in _iter_docx_blocks(document):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if text:
                blocks.append(text)
            continue

        if isinstance(block, Table):
            for row in block.rows:
                cells = [_docx_cell_text(cell) for cell in row.cells]
                if any(cells):
                    blocks.append(" | ".join(cells))

    return "\n".join(blocks)


def _extract_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    # 加密 PDF（无密码）→ reader.pages 访问/抽取会抛或返回空
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages).strip()


_TEXT_EXT = {".txt", ".md"}


def read_file(workspace: Path, rel: str) -> str:
    """读 workspace 内 rel 指向的文件，返回文本。"""
    path = resolve_workspace_path(workspace, rel)
    if not path.exists():
        raise ReadError(f"文件不存在: {rel}")

    ext = path.suffix.lower()
    try:
        if ext in _TEXT_EXT:
            return path.read_text(encoding="utf-8", errors="replace")
        if ext == ".docx":
            return _extract_docx(path)
        if ext == ".pdf":
            return _extract_pdf(path)
    except UnsupportedFormatError:
        raise
    except Exception as e:  # 抽取异常（加密/损坏/空内容）统一友好提示
        raise UnsupportedFormatError(f"暂不支持读取此文件（可能加密或为扫描版）: {rel}") from e

    raise UnsupportedFormatError(f"暂不支持读取此格式: {ext or '(无扩展名)'}")
