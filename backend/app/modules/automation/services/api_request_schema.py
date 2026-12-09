from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any
from urllib.parse import parse_qsl, urlsplit, urlunsplit


BODY_TYPES = {
    "none",
    "json",
    "form-data",
    "x-www-form-urlencoded",
    "raw",
    "binary",
}
PATH_PARAMETER_PATTERN = re.compile(r"\{([A-Za-z_][\w.-]*)\}")


@dataclass(frozen=True)
class NormalizedApiRequest:
    method: str
    path: str
    url: str
    request_schema: dict[str, Any]


def path_parameter_names(path: str) -> list[str]:
    return list(dict.fromkeys(PATH_PARAMETER_PATTERN.findall(path or "")))


def _split_address(value: str, *, path_value: bool) -> tuple[str, list[tuple[str, str]]]:
    text = str(value or "").strip()
    if not text:
        return "", []
    parsed = urlsplit(text)
    pairs = parse_qsl(parsed.query, keep_blank_values=True)
    internal_protocol = parsed.scheme.lower() == "mock"
    if internal_protocol:
        clean = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
    elif parsed.scheme and parsed.netloc:
        clean = parsed.path or "/" if path_value else urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", "", ""))
    else:
        clean = text.split("?", 1)[0].split("#", 1)[0]
    if path_value and not internal_protocol:
        clean = clean or "/"
        if not clean.startswith("/"):
            clean = f"/{clean}"
    return clean, pairs


def split_request_address(path: str, url: str) -> tuple[str, str, list[dict[str, Any]]]:
    clean_path, path_pairs = _split_address(path, path_value=True)
    clean_url, url_pairs = _split_address(url, path_value=False)
    if not clean_path and clean_url:
        clean_path, _pairs = _split_address(clean_url, path_value=True)
    rows = [_parameter_row(name, value) for name, value in [*path_pairs, *url_pairs]]
    return clean_path, clean_url, rows


def _parameter_row(name: Any, value: Any = "", source: dict[str, Any] | None = None) -> dict[str, Any]:
    source = source or {}
    return {
        "name": str(name or ""),
        "value": source.get("value", value),
        "data_type": str(source.get("data_type") or "string"),
        "required": bool(source.get("required", False)),
        "enabled": bool(source.get("enabled", True)),
        "description": str(source.get("description") or ""),
    }


def _parameter_rows(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        return [_parameter_row(name, item) for name, item in value.items()]
    if not isinstance(value, list):
        return []
    rows: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        rows.append(_parameter_row(item.get("name"), item.get("value", ""), item))
    return rows


def _deduplicate_query(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for row in rows:
        key = (str(row.get("name") or ""), repr(row.get("value")))
        if not key[0] or key in seen:
            continue
        seen.add(key)
        result.append(row)
    return result


def _normalize_path_rows(path: str, value: Any) -> list[dict[str, Any]]:
    existing = {row["name"]: row for row in _parameter_rows(value)}
    rows: list[dict[str, Any]] = []
    for name in path_parameter_names(path):
        source = existing.get(name) or {}
        row = _parameter_row(name, source.get("value", ""), source)
        row["required"] = True
        row["enabled"] = True
        rows.append(row)
    return rows


def _normalize_body(value: Any) -> dict[str, Any]:
    if value is None or value == {} or value == "":
        return {"type": "none"}
    if not isinstance(value, dict) or "type" not in value:
        return {"type": "json", "content": value}

    raw_type = str(value.get("type") or "none").strip().lower()
    aliases = {
        "form": "form-data",
        "multipart/form-data": "form-data",
        "application/x-www-form-urlencoded": "x-www-form-urlencoded",
        "application/json": "json",
        "text": "raw",
    }
    body_type = aliases.get(raw_type, raw_type)
    if body_type not in BODY_TYPES:
        raise ValueError(f"Unsupported body type: {raw_type}")
    if body_type == "none":
        return {"type": "none"}
    if body_type == "json":
        return {"type": "json", "content": value.get("content")}
    if body_type in {"form-data", "x-www-form-urlencoded"}:
        raw_fields = value.get("fields", value.get("params", []))
        fields: list[dict[str, Any]] = []
        for item in _parameter_rows(raw_fields):
            if body_type == "form-data":
                source = next(
                    (row for row in raw_fields if isinstance(row, dict) and row.get("name") == item["name"]),
                    {},
                ) if isinstance(raw_fields, list) else {}
                item["value_type"] = str(source.get("value_type") or source.get("type") or "text")
            fields.append(item)
        return {"type": body_type, "fields": fields}
    if body_type == "raw":
        return {
            "type": "raw",
            "content_type": str(value.get("content_type") or value.get("mimeType") or "text/plain"),
            "content": value.get("content", ""),
        }
    result = {
        "type": "binary",
        "file": str(value.get("file") or value.get("content") or ""),
        "content_type": str(value.get("content_type") or value.get("mimeType") or "application/octet-stream"),
    }
    if value.get("migration_review_required"):
        result["migration_review_required"] = True
    return result


def normalize_request_schema(
    method: str,
    path: str,
    request_schema: dict[str, Any] | None,
    address_query: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    schema = request_schema if isinstance(request_schema, dict) else {}
    query = _deduplicate_query([*(address_query or []), *_parameter_rows(schema.get("query"))])
    return {
        "schema_version": 2,
        "path": _normalize_path_rows(path, schema.get("path")),
        "query": query,
        "headers": _parameter_rows(schema.get("headers")),
        "body": _normalize_body(schema.get("body")),
    }


def normalize_api_request(
    method: str,
    path: str,
    url: str,
    request_schema: dict[str, Any] | None,
) -> NormalizedApiRequest:
    normalized_method = str(method or "").strip().upper()
    if not normalized_method:
        raise ValueError("HTTP method is required")
    normalized_path, normalized_url, address_query = split_request_address(path, url)
    if not normalized_path:
        raise ValueError("API path is required")
    schema = normalize_request_schema(normalized_method, normalized_path, request_schema, address_query)
    return NormalizedApiRequest(
        method=normalized_method,
        path=normalized_path,
        url=normalized_url,
        request_schema=schema,
    )