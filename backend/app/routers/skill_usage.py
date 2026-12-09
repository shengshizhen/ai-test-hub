from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.db.models import User
from app.db.session import get_session
from app.services import skill_usage_query_service as query_service


router = APIRouter(prefix="/api/skill-usage", tags=["skill-usage"])


class SummaryOut(BaseModel):
    total_invocations: int
    success_rate: float
    failure_count: int
    average_duration_ms: int
    active_skill_count: int
    user_invocations: int
    system_invocations: int
    logical_task_count: int
    retry_count: int


class TrendPointOut(BaseModel):
    bucket: str
    total: int
    succeeded: int
    failed: int
    user_invocations: int
    system_invocations: int
    average_duration_ms: int


class SkillRankingOut(BaseModel):
    skill_name: str
    total_invocations: int
    user_invocations: int
    system_invocations: int
    success_rate: float
    average_duration_ms: int
    last_invoked_at: datetime


class ProjectRankingOut(BaseModel):
    project_id: int
    project_name: str
    total_invocations: int
    active_skill_count: int
    success_rate: float
    average_duration_ms: int


class InvocationOut(BaseModel):
    id: int
    invocation_id: str
    project_id: int
    project_name: str
    skill_name: str
    skill_version: str | None
    skill_source: str
    caller_type: str
    invocation_kind: str
    source_module: str
    user_id: int | None
    username: str | None
    session_id: int | None
    requirement_id: int | None
    pipeline_run_id: int | None
    node_run_id: int | None
    business_key: str | None
    attempt_no: int
    parent_invocation_id: str | None
    status: str
    started_at: datetime
    finished_at: datetime | None
    duration_ms: int | None
    error_type: str | None
    error_message: str | None
    metadata: dict[str, Any]


class InvocationDetailOut(InvocationOut):
    retries: list[InvocationOut]


class InvocationPageOut(BaseModel):
    items: list[InvocationOut]
    page: int
    page_size: int
    total: int


async def resolve_filters(
    project_ids: list[int] | None = Query(default=None),
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    started_from: datetime | None = Query(default=None),
    started_to: datetime | None = Query(default=None),
    skill_names: list[str] | None = Query(default=None),
    caller_types: list[str] | None = Query(default=None),
    invocation_kinds: list[str] | None = Query(default=None),
    source_modules: list[str] | None = Query(default=None),
    statuses: list[str] | None = Query(default=None),
    user_ids: list[int] | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> query_service.SkillUsageFilters:
    return await query_service.SkillUsageFilters.create(
        db,
        current_user.id,
        project_ids=project_ids,
        start=start or started_from,
        end=end or started_to,
        skill_names=skill_names,
        caller_types=caller_types,
        invocation_kinds=invocation_kinds,
        source_modules=source_modules,
        statuses=statuses,
        user_ids=user_ids,
    )


@router.get("/summary", response_model=SummaryOut)
async def summary(
    filters: query_service.SkillUsageFilters = Depends(resolve_filters),
    db: AsyncSession = Depends(get_session),
):
    return await query_service.get_summary(db, filters)


@router.get("/trend", response_model=list[TrendPointOut])
async def trend(
    filters: query_service.SkillUsageFilters = Depends(resolve_filters),
    db: AsyncSession = Depends(get_session),
):
    return await query_service.get_trend(db, filters)


@router.get("/skill-ranking", response_model=list[SkillRankingOut])
async def skill_ranking(
    filters: query_service.SkillUsageFilters = Depends(resolve_filters),
    db: AsyncSession = Depends(get_session),
):
    return await query_service.get_skill_ranking(db, filters)


@router.get("/project-ranking", response_model=list[ProjectRankingOut])
async def project_ranking(
    filters: query_service.SkillUsageFilters = Depends(resolve_filters),
    db: AsyncSession = Depends(get_session),
):
    return await query_service.get_project_ranking(db, filters)


@router.get("/invocations", response_model=InvocationPageOut)
async def invocations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    filters: query_service.SkillUsageFilters = Depends(resolve_filters),
    db: AsyncSession = Depends(get_session),
):
    return await query_service.list_invocations(
        db,
        filters,
        page=page,
        page_size=page_size,
    )


@router.get("/invocations/{invocation_id}", response_model=InvocationDetailOut)
async def invocation_detail(
    invocation_id: str,
    filters: query_service.SkillUsageFilters = Depends(resolve_filters),
    db: AsyncSession = Depends(get_session),
):
    return await query_service.get_invocation_detail(db, filters, invocation_id)


_EXPORT_FIELDS = [
    "invocation_id",
    "project_id",
    "project_name",
    "skill_name",
    "skill_version",
    "skill_source",
    "caller_type",
    "invocation_kind",
    "source_module",
    "user_id",
    "username",
    "session_id",
    "requirement_id",
    "pipeline_run_id",
    "node_run_id",
    "business_key",
    "attempt_no",
    "parent_invocation_id",
    "status",
    "started_at",
    "finished_at",
    "duration_ms",
    "error_type",
    "error_message",
    "metadata",
]


@router.get(
    "/export",
    response_model=str,
    response_class=Response,
    responses={
        200: {
            "content": {
                "text/csv": {"schema": {"type": "string"}},
            },
            "description": "UTF-8 BOM CSV export",
        }
    },
)
async def export(
    filters: query_service.SkillUsageFilters = Depends(resolve_filters),
    db: AsyncSession = Depends(get_session),
):
    async def content():
        try:
            output = io.StringIO(newline="")
            writer = csv.DictWriter(output, fieldnames=_EXPORT_FIELDS, extrasaction="ignore")
            writer.writeheader()
            yield "\ufeff" + output.getvalue()
            output.seek(0)
            output.truncate(0)
            async for row in query_service.iter_export_rows(db, filters):
                writer.writerow(row)
                yield output.getvalue()
                output.seek(0)
                output.truncate(0)
        finally:
            await db.close()

    return StreamingResponse(
        content(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="skill-usage.csv"'
        },
    )
