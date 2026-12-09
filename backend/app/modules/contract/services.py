"""接口契约模块：本地镜像存储与元平台同步。

设计要点（与元平台保持一致）：

- 契约以 (project_id, method, normalized_path) 为唯一键。
- normalized_path 去掉尾部斜杠、把模板段 {id} 归一为 {}；实际请求仍使用原始 raw_path。
- sources 记录来源（swagger / frontend / apendoc / manual）；本地编辑会追加 manual，
  再次同步时对含 manual 的行不再覆盖——与元平台 ingestion 的保护语义一致。
- 本地镜像与元平台解耦：编辑只落本地库，元平台始终只读。
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from typing import Any

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApiContractOperation, ApiContractOperationRun

KNOWN_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
MANUAL_SOURCE = "manual"
PAGE_SIZE_MAX = 200


class ContractError(Exception):
    """契约模块业务异常基类。"""


class ContractNotFound(ContractError):
    pass


class ContractInvalid(ContractError):
    pass


class ContractConflict(ContractError):
    pass


_PARAM_RE = re.compile(r"\{[^}]+\}")


def normalize_path(raw: str) -> str:
    """去尾斜杠 + 模板段归一，仅用于匹配/去重；请求仍使用原始 raw_path。"""
    trimmed = (raw or "").rstrip("/")
    if trimmed == "":
        return "/"
    return _PARAM_RE.sub("{}", trimmed)


def domain_of(tag: str, path: str) -> str:
    """由 tag 推导业务域，缺失时回退到首个路径段（对齐元平台 DomainOf）。"""
    if tag:
        return tag
    segments = (path or "").strip("/").split("/")
    if not segments or segments[0] == "":
        return "unknown"
    if segments[0] == "api" and len(segments) > 1:
        if segments[1].startswith("api-"):
            return segments[1][len("api-"):]
        if segments[1] == "v1" and len(segments) > 2:
            return segments[2]
        return segments[1]
    return segments[0]


def compute_digest(op: dict[str, Any]) -> str:
    """对契约字段求稳定指纹（sha256），与元平台同名字段含义一致。"""
    payload = {
        "method": op.get("method") or "",
        "raw_path": op.get("raw_path") or "",
        "auth": op.get("auth") or "none",
        "auth_headers": op.get("auth_headers") or [],
        "params": op.get("params") or [],
        "errors": op.get("errors") or [],
        "pagination_style": op.get("pagination_style") or "none",
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        out.append(value)
    return out


def operation_out(row: ApiContractOperation) -> dict[str, Any]:
    """契约行的对外 JSON，字段与元平台 operation 结构对齐。"""
    return {
        "id": row.id,
        "project_id": row.project_id,
        "source_project_id": row.source_project_id,
        "source_operation_id": row.source_operation_id,
        "method": row.method,
        "raw_path": row.raw_path,
        "normalized_path": row.normalized_path,
        "domain": row.domain or "",
        "summary": row.summary or "",
        "description": row.description or "",
        "auth": row.auth or "none",
        "auth_headers": list(row.auth_headers or []),
        "params": list(row.params or []),
        "errors": list(row.errors or []),
        "response_shape": row.response_shape,
        "sources": list(row.sources or []),
        "pagination_style": row.pagination_style or "none",
        "contract_digest": row.contract_digest or "",
        "body_declared": bool(row.body_declared),
        "covered": bool(row.covered),
        "stale": bool(row.stale),
        "created_at": _iso(row.created_at),
        "updated_at": _iso(row.updated_at),
    }


def run_out(row: ApiContractOperationRun) -> dict[str, Any]:
    """调试运行历史的对外 JSON，字段与元平台 probe 结论对齐。"""
    out = {
        "id": row.id,
        "project_id": row.project_id,
        "operation_id": row.operation_id,
        "operation_ref": row.operation_ref or "",
        "method": row.method or "",
        "environment_id": row.environment_id,
        "environment_name": row.environment_name or "",
        "base_url": row.base_url or "",
        "status": row.status or "",
        "fail_class": row.fail_class or "",
        "http_status": row.http_status,
        "message": row.message or "",
        "duration_ms": row.duration_ms or 0,
        "request_id": row.request_id or "",
        "request_method": row.request_method or "",
        "request_url": row.request_url or "",
        "response_code": row.response_code or "",
        "trigger": row.trigger or "ui",
        "created_at": _iso(row.created_at),
    }
    if row.request_body is not None:
        out["request_body"] = row.request_body
    if row.response_body is not None:
        out["response_body"] = row.response_body
    if row.assertions:
        out["assertions"] = list(row.assertions)
    return out


async def _get_row(db: AsyncSession, project_id: int, op_id: int) -> ApiContractOperation | None:
    return await db.scalar(
        select(ApiContractOperation).where(
            ApiContractOperation.id == op_id,
            ApiContractOperation.project_id == project_id,
        )
    )


async def get_operation(db: AsyncSession, project_id: int, op_id: int) -> ApiContractOperation:
    row = await _get_row(db, project_id, op_id)
    if row is None:
        raise ContractNotFound("接口契约不存在")
    return row


async def list_operations(
    db: AsyncSession,
    project_id: int,
    *,
    domain: str = "",
    keyword: str = "",
    source: str = "",
    covered: bool | None = None,
    stale: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ApiContractOperation], int]:
    stmt = select(ApiContractOperation).where(ApiContractOperation.project_id == project_id)
    if domain:
        stmt = stmt.where(ApiContractOperation.domain == domain)
    if keyword:
        like = f"%{keyword.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(ApiContractOperation.method).like(like),
                func.lower(ApiContractOperation.raw_path).like(like),
                func.lower(ApiContractOperation.domain).like(like),
                func.lower(ApiContractOperation.summary).like(like),
            )
        )
    if covered is not None:
        stmt = stmt.where(ApiContractOperation.covered == bool(covered))
    if stale is not None:
        stmt = stmt.where(ApiContractOperation.stale == bool(stale))
    if source:
        stmt = stmt.where(
            func.lower(cast(ApiContractOperation.sources, String)).like(f"%{source.lower()}%")
        )

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or 20), 1), PAGE_SIZE_MAX)
    stmt = (
        stmt.order_by(
            ApiContractOperation.domain,
            ApiContractOperation.normalized_path,
            ApiContractOperation.method,
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = list((await db.scalars(stmt)).all())
    return rows, int(total)


async def domain_counts(db: AsyncSession, project_id: int) -> list[dict[str, Any]]:
    stmt = (
        select(ApiContractOperation.domain, func.count())
        .where(ApiContractOperation.project_id == project_id)
        .group_by(ApiContractOperation.domain)
    )
    rows = (await db.execute(stmt)).all()
    return sorted(
        ({"domain": domain or "", "total": int(total)} for domain, total in rows),
        key=lambda item: item["domain"],
    )


async def contract_summary(db: AsyncSession, project_id: int) -> dict[str, Any]:
    total = await db.scalar(
        select(func.count()).select_from(ApiContractOperation).where(
            ApiContractOperation.project_id == project_id
        )
    ) or 0
    covered = await db.scalar(
        select(func.count()).select_from(ApiContractOperation).where(
            ApiContractOperation.project_id == project_id,
            ApiContractOperation.covered.is_(True),
        )
    ) or 0
    domain_total = await db.scalar(
        select(func.count(func.distinct(ApiContractOperation.domain))).where(
            ApiContractOperation.project_id == project_id
        )
    ) or 0
    last_sync = await db.scalar(
        select(func.max(ApiContractOperation.updated_at)).where(
            ApiContractOperation.project_id == project_id
        )
    )
    return {
        "total": int(total),
        "covered": int(covered),
        "domains": int(domain_total),
        "last_synced_at": _iso(last_sync),
    }


def _normalize_operation(raw: dict[str, Any], source_project_id: int) -> dict[str, Any]:
    method = (raw.get("method") or "").strip().upper()
    raw_path = raw.get("raw_path") or ""
    return {
        "method": method,
        "raw_path": raw_path,
        "normalized_path": normalize_path(raw_path),
        "domain": raw.get("domain") or domain_of("", raw_path),
        "summary": raw.get("summary") or "",
        "description": raw.get("description") or "",
        "auth": raw.get("auth") or "none",
        "auth_headers": list(raw.get("auth_headers") or []),
        "params": list(raw.get("params") or []),
        "errors": list(raw.get("errors") or []),
        "response_shape": raw.get("response_shape"),
        "sources": list(raw.get("sources") or []),
        "pagination_style": raw.get("pagination_style") or "none",
        "contract_digest": raw.get("contract_digest") or "",
        "body_declared": bool(raw.get("body_declared")),
        "covered": bool(raw.get("covered")),
        "stale": bool(raw.get("stale")),
        "source_project_id": source_project_id,
        "source_operation_id": raw.get("id"),
    }


async def upsert_operations(
    db: AsyncSession,
    project_id: int,
    source_project_id: int,
    operations: list[dict[str, Any]],
) -> dict[str, int]:
    """把元平台 operations 落到本地镜像；含 manual 的本地编辑行不覆盖。"""
    created = updated = skipped = 0
    for raw in operations:
        fields = _normalize_operation(raw, source_project_id)
        existing = await db.scalar(
            select(ApiContractOperation).where(
                ApiContractOperation.project_id == project_id,
                ApiContractOperation.method == fields["method"],
                ApiContractOperation.normalized_path == fields["normalized_path"],
            )
        )
        if existing is not None and MANUAL_SOURCE in (existing.sources or []):
            skipped += 1
            continue
        if existing is None:
            db.add(ApiContractOperation(project_id=project_id, **fields))
            created += 1
        else:
            for key, value in fields.items():
                setattr(existing, key, value)
            updated += 1
    await db.commit()
    return {"created": created, "updated": updated, "skipped": skipped, "total": len(operations)}


def validate_response_shape(shape: Any) -> None:
    if shape is None:
        return
    if not isinstance(shape, (dict, list)):
        raise ContractInvalid(
            "response_shape 必须是 JSON 对象或数组（响应体样例），或 null 表示清除"
        )


def _apply_edit(row: ApiContractOperation, data: dict[str, Any]) -> None:
    if "summary" in data:
        row.summary = (data.get("summary") or "").strip()
    if "description" in data:
        row.description = data.get("description") or ""
    if data.get("domain"):
        row.domain = data["domain"]
    if data.get("auth"):
        row.auth = data["auth"]
    if "auth_headers" in data and data["auth_headers"] is not None:
        row.auth_headers = list(data["auth_headers"])
    if "params" in data and data["params"] is not None:
        row.params = list(data["params"])
    if "errors" in data and data["errors"] is not None:
        row.errors = list(data["errors"])
    if data.get("pagination_style"):
        row.pagination_style = data["pagination_style"]
    if "response_shape" in data:
        validate_response_shape(data["response_shape"])
        row.response_shape = data["response_shape"]
    if "body_declared" in data and data["body_declared"] is not None:
        row.body_declared = bool(data["body_declared"])


async def update_operation(
    db: AsyncSession, project_id: int, op_id: int, data: dict[str, Any]
) -> tuple[ApiContractOperation, dict[str, Any]]:
    """应用本地编辑（只写本地库）。method/raw_path 变更按“重新定键”处理。"""
    row = await get_operation(db, project_id, op_id)

    method = row.method
    if data.get("method"):
        candidate = data["method"].strip().upper()
        if candidate != row.method:
            if candidate not in KNOWN_METHODS:
                raise ContractInvalid(
                    "method 必须是 GET/POST/PUT/PATCH/DELETE/HEAD/OPTIONS 之一"
                )
            method = candidate

    raw_path = row.raw_path
    if data.get("raw_path") is not None and data["raw_path"].strip():
        candidate = data["raw_path"].strip()
        if candidate != row.raw_path:
            if not candidate.startswith("/"):
                raise ContractInvalid("raw_path 必须以 / 开头")
            raw_path = candidate

    normalized = normalize_path(raw_path)
    rekeyed = (method, normalized) != (row.method, row.normalized_path)
    if rekeyed:
        clash = await db.scalar(
            select(ApiContractOperation).where(
                ApiContractOperation.project_id == project_id,
                ApiContractOperation.method == method,
                ApiContractOperation.normalized_path == normalized,
                ApiContractOperation.id != row.id,
            )
        )
        if clash is not None:
            raise ContractConflict(f"{method} {normalized} 已存在，不能重复")

    previous_key = f"{row.method} {row.normalized_path}"
    row.method = method
    row.raw_path = raw_path
    row.normalized_path = normalized
    _apply_edit(row, data)
    row.sources = _dedupe(list(row.sources or []) + [MANUAL_SOURCE])
    row.contract_digest = compute_digest(
        {
            "method": row.method,
            "raw_path": row.raw_path,
            "auth": row.auth,
            "auth_headers": row.auth_headers,
            "params": row.params,
            "errors": row.errors,
            "pagination_style": row.pagination_style,
        }
    )
    await db.commit()
    await db.refresh(row)
    return row, {
        "rekeyed": rekeyed,
        "previous_key": previous_key,
        "key": f"{row.method} {row.normalized_path}",
    }


async def list_runs(
    db: AsyncSession,
    project_id: int,
    *,
    operation_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ApiContractOperationRun], int]:
    stmt = select(ApiContractOperationRun).where(
        ApiContractOperationRun.project_id == project_id
    )
    if operation_id:
        stmt = stmt.where(ApiContractOperationRun.operation_id == operation_id)
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or 20), 1), PAGE_SIZE_MAX)
    stmt = stmt.order_by(ApiContractOperationRun.id.desc()).offset((page - 1) * page_size).limit(page_size)
    rows = list((await db.scalars(stmt)).all())
    return rows, int(total)


async def get_run(db: AsyncSession, project_id: int, run_id: int) -> ApiContractOperationRun:
    row = await db.scalar(
        select(ApiContractOperationRun).where(
            ApiContractOperationRun.id == run_id,
            ApiContractOperationRun.project_id == project_id,
        )
    )
    if row is None:
        raise ContractNotFound("运行记录不存在")
    return row


async def record_run(
    db: AsyncSession,
    project_id: int,
    operation: ApiContractOperation,
    result: dict[str, Any],
    *,
    environment_id: int | None,
    environment_name: str,
    base_url: str,
    trigger: str,
) -> ApiContractOperationRun:
    """把一次探测结论落到本地运行历史。"""
    row = ApiContractOperationRun(
        project_id=project_id,
        operation_id=operation.id,
        operation_ref=f"{operation.method} {operation.normalized_path}",
        method=operation.method,
        environment_id=environment_id,
        environment_name=environment_name or "",
        base_url=base_url or "",
        status=result.get("status") or ("passed" if result.get("response_code") == "000000" else "failed"),
        fail_class=result.get("fail_class") or "",
        http_status=result.get("http_status"),
        message=result.get("message") or "",
        duration_ms=int(result.get("duration_ms") or 0),
        request_id=result.get("request_id") or "",
        request_method=result.get("request_method") or operation.method,
        request_url=result.get("request_url") or "",
        request_body=result.get("request_body"),
        response_code=result.get("response_code") or "",
        response_body=result.get("response_body"),
        assertions=list(result.get("assertions") or []),
        trigger=trigger or "ui",
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def resolve_source_project_id(
    db: AsyncSession, project_id: int, requested: int | None, client
) -> int:
    """确定要同步的元平台项目：显式 > 既有镜像 > 元平台唯一/首个项目。"""
    if requested:
        return int(requested)
    existing = await db.scalar(
        select(ApiContractOperation.source_project_id).where(
            ApiContractOperation.project_id == project_id,
            ApiContractOperation.source_project_id.is_not(None),
        ).limit(1)
    )
    if existing:
        return int(existing)
    projects = await client.list_projects()
    if not projects:
        raise ContractInvalid("元平台没有可用项目，无法同步")
    if len(projects) > 1:
        raise ContractInvalid("元平台存在多个项目，请显式指定 source_project_id")
    return int(projects[0]["id"])


async def sync_operations(
    db: AsyncSession, project_id: int, source_project_id: int, client
) -> dict[str, int]:
    """分页拉取元平台全部 operations 并落到本地镜像。"""
    page = 1
    total_created = total_updated = total_skipped = 0
    seen = 0
    while True:
        data = await client.list_operations(
            source_project_id, page=page, page_size=PAGE_SIZE_MAX
        )
        items = list((data or {}).get("list") or [])
        if not items:
            break
        stats = await upsert_operations(db, project_id, source_project_id, items)
        total_created += stats["created"]
        total_updated += stats["updated"]
        total_skipped += stats["skipped"]
        seen += len(items)
        total = int((data or {}).get("total") or 0)
        if len(items) < PAGE_SIZE_MAX or (total and seen >= total):
            break
        page += 1
    return {
        "created": total_created,
        "updated": total_updated,
        "skipped": total_skipped,
        "total": seen,
    }
