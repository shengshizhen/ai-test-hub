from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile


_MARKDOWN_BLOCK_RE = re.compile(r"```(?:markdown|md)?\s*([\s\S]*?)```", re.I)
_HEADING_RE = re.compile(r"^(#{1,6})\s*(.+?)\s*$")


def _split_markdown_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(cell.strip().strip(":").strip("-") == "" for cell in cells)


def _markdown_table(content: str) -> tuple[list[str], list[list[str]]] | None:
    lines = content.splitlines()
    for index, line in enumerate(lines[:-1]):
        if not line.strip().startswith("|"):
            continue
        next_cells = _split_markdown_row(lines[index + 1])
        if not _is_separator(next_cells):
            continue
        headers = _split_markdown_row(line)
        rows: list[list[str]] = []
        for row_line in lines[index + 2:]:
            if not row_line.strip().startswith("|"):
                break
            rows.append(_split_markdown_row(row_line))
        if rows:
            return headers, rows
    return None


def _topic_title(headers: list[str], row: list[str]) -> str:
    number = ""
    title = ""
    for index, header in enumerate(headers):
        value = row[index].strip() if index < len(row) else ""
        if not number and any(token in header for token in ("编号", "ID", "序号")):
            number = value
        if not title and any(token in header for token in ("标题", "名称", "场景")):
            title = value
    return " ".join(part for part in (number, title) if part).strip() or (row[0] if row else "未命名用例")


def _heading_tree(content: str) -> tuple[str, list[dict]] | None:
    source = content
    for match in _MARKDOWN_BLOCK_RE.finditer(content):
        candidate = match.group(1)
        if re.search(r"^#\s*测试用例\s*$", candidate, re.I | re.M):
            source = candidate
            break
    root_title = None
    root_node: dict | None = None
    roots: list[dict] = []
    stack: list[tuple[int, dict]] = []
    for line in source.splitlines():
        match = _HEADING_RE.match(line.strip())
        if not match:
            continue
        level = len(match.group(1))
        title = match.group(2).strip()
        node = {"title": title}
        if level == 1 and root_title is None:
            root_title = title
            root_node = node
            stack = [(level, node)]
            continue
        while stack and stack[-1][0] >= level:
            stack.pop()
        if stack:
            parent = stack[-1][1]
            parent.setdefault("children", {}).setdefault("attached", []).append(node)
        else:
            roots.append(node)
        stack.append((level, node))
    if root_title is None:
        return None
    root_children = (
        root_node.get("children", {}).get("attached", [])
        if root_node is not None else roots
    )
    return root_title, root_children


def markdown_to_xmind(content: str, *, title: str) -> bytes:
    root_title = title or "用例生成"
    heading_tree = _heading_tree(content)
    if heading_tree is not None:
        root_title, root_children = heading_tree
    else:
        table = _markdown_table(content)
        if table is not None:
            headers, rows = table
            root_children = []
            for row in rows:
                details = []
                for index, header in enumerate(headers):
                    value = row[index].strip() if index < len(row) else ""
                    if value:
                        details.append({"title": f"{header}: {value}"})
                root_children.append({
                    "title": _topic_title(headers, row),
                    "children": {"attached": details},
                })
        else:
            root_children = [
                {"title": line.strip().lstrip("#").strip()}
                for line in content.splitlines()
                if line.strip()
            ]

    sheet = {
        "id": "sheet-1",
        "class": "sheet",
        "title": root_title,
        "rootTopic": {
            "id": "root",
            "class": "topic",
            "title": root_title,
            "children": {"attached": root_children},
        },
    }
    now = datetime.now(timezone.utc).isoformat()
    metadata = {
        "creator": {"name": "ai-test-hub"},
        "created": now,
        "modified": now,
    }
    manifest = {
        "file-entries": {
            "content.json": {},
            "metadata.json": {},
        }
    }
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("content.json", json.dumps([sheet], ensure_ascii=False))
        archive.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False))
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
    return buffer.getvalue()
