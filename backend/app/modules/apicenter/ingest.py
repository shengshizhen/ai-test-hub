"""Swagger / OpenAPI 摄取：把 swagger.json(yaml) 解析为接口契约。

支持 OpenAPI 3.x 与 2.0(swagger)。对 (method, normalized_path) 去重，
已存在的契约跳过（保留手工编辑）。
"""
from __future__ import annotations

import json
from typing import Any

import yaml
from sqlalchemy import select

from app.modules.apicenter.models import ACOperation
from app.modules.apicenter.services import normalize_path


def parse_spec(text: str) -> dict:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return yaml.safe_load(text)


def _collect_parameters(params: list[dict], inherited: list[dict]) -> list[dict]:
    out = []
    seen = set()
    for p in list(inherited) + list(params):
        name = p.get("name")
        if name in seen:
            continue
        seen.add(name)
        out.append({
            "name": name,
            "in": p.get("in", "query"),
            "required": bool(p.get("required", False)),
            "type": (p.get("type") or (p.get("schema") or {}).get("type") or "string"),
            "description": p.get("description", ""),
            "example": (p.get("example") or (p.get("schema") or {}).get("example")),
        })
    return out


def extract_operations(spec: dict, project_id: int, source: str = "swagger") -> list[ACOperation]:
    paths: dict = spec.get("paths", {}) or {}
    security_global = spec.get("security")
    ops: list[ACOperation] = []
    for raw_path, methods in paths.items():
        if not isinstance(methods, dict):
            continue
        inherited_params = methods.get("parameters", []) or []
        for method, op in methods.items():
            if method.lower() not in ("get", "post", "put", "patch", "delete", "head", "options"):
                continue
            if not isinstance(op, dict):
                continue
            summary = op.get("summary") or op.get("operationId") or ""
            description = op.get("description", "") or ""
            domain = (raw_path.strip("/").split("/")[0] if raw_path.strip("/") else "") or "default"
            params = _collect_parameters(op.get("parameters", []) or [], inherited_params)
            request_body = {}
            body_declared = False
            rb = op.get("requestBody") or op.get("body")
            if rb:
                body_declared = True
                content = rb.get("content", {}) or {}
                if "application/json" in content:
                    request_body = content["application/json"].get("schema", {})
            headers = []
            for sec in (op.get("security") or security_global or []):
                for scheme in sec:
                    headers.append(scheme)
            ops.append(ACOperation(
                project_id=project_id,
                method=method.upper(),
                raw_path=raw_path,
                normalized_path=normalize_path(raw_path),
                summary=summary,
                description=description,
                domain=domain,
                auth=";".join(headers) if headers else "",
                params=params,
                body_declared=body_declared,
                request_body=request_body,
                source=source,
            ))
    return ops


async def ingest_spec(db, project_id: int, text: str, source: str = "swagger") -> dict:
    spec = parse_spec(text)
    if not isinstance(spec, dict) or "paths" not in spec:
        raise ValueError("无法识别的 swagger/openapi 内容（缺少 paths）")
    candidate = extract_operations(spec, project_id, source)
    created = 0
    skipped = 0
    for op in candidate:
        dup = await db.scalar(
            select(ACOperation.id).where(
                ACOperation.project_id == project_id,
                ACOperation.method == op.method,
                ACOperation.normalized_path == op.normalized_path,
            ).limit(1)
        )
        if dup is not None:
            skipped += 1
            continue
        db.add(op)
        created += 1
    await db.commit()
    return {"created": created, "skipped": skipped, "total": len(candidate),
            "message": f"已创建 {created} 个接口，跳过 {skipped} 个已存在接口"}
