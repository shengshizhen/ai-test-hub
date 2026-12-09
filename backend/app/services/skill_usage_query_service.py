from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable

from fastapi import HTTPException, status
from sqlalchemy import Integer, String, case, cast, false, func, literal, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Project, ProjectMember, SkillInvocation, User
from app.services.time_utils import beijing_now_naive, to_beijing_naive


@dataclass(frozen=True)
class SkillUsageFilters:
    visible_project_ids: tuple[int, ...]
    start: datetime
    end: datetime
    skill_names: tuple[str, ...] = ()
    caller_types: tuple[str, ...] = ()
    invocation_kinds: tuple[str, ...] = ()
    source_modules: tuple[str, ...] = ()
    statuses: tuple[str, ...] = ()
    user_ids: tuple[int, ...] = ()

    @classmethod
    async def create(
        cls,
        db: AsyncSession,
        user_id: int,
        *,
        project_ids: Iterable[int] | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        skill_names: Iterable[str] | None = None,
        caller_types: Iterable[str] | None = None,
        invocation_kinds: Iterable[str] | None = None,
        source_modules: Iterable[str] | None = None,
        statuses: Iterable[str] | None = None,
        user_ids: Iterable[int] | None = None,
    ) -> "SkillUsageFilters":
        visible = tuple(
            (await db.scalars(
                select(ProjectMember.project_id)
                .where(ProjectMember.user_id == user_id)
                .order_by(ProjectMember.project_id)
            )).all()
        )
        if project_ids is not None:
            requested = set(project_ids)
            visible = tuple(project_id for project_id in visible if project_id in requested)

        normalized_end = _naive_utc(end) if end else await _database_now(db)
        normalized_start = (
            _naive_utc(start) if start else normalized_end - timedelta(days=30)
        )
        if normalized_start > normalized_end:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="start must not be after end",
            )

        return cls(
            visible_project_ids=visible,
            start=normalized_start,
            end=normalized_end,
            skill_names=_stable_unique(skill_names),
            caller_types=_stable_unique(caller_types),
            invocation_kinds=_stable_unique(invocation_kinds),
            source_modules=_stable_unique(source_modules),
            statuses=_stable_unique(statuses),
            user_ids=_stable_unique(user_ids),
        )


def _stable_unique(values: Iterable | None) -> tuple:
    return tuple(dict.fromkeys(values or ()))


def _utcnow() -> datetime:
    return beijing_now_naive()


async def _database_now(db: AsyncSession) -> datetime:
    value = await db.scalar(select(func.now()))
    return value or _utcnow()


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return to_beijing_naive(value)


def _query(
    filters: SkillUsageFilters,
    *entities,
    include_time: bool = True,
):
    selected = entities or (SkillInvocation, Project.name, User.username)
    statement = (
        select(*selected)
        .select_from(SkillInvocation)
        .join(Project, Project.id == SkillInvocation.project_id)
        .outerjoin(User, User.id == SkillInvocation.user_id)
    )
    if filters.visible_project_ids:
        statement = statement.where(
            SkillInvocation.project_id.in_(filters.visible_project_ids)
        )
    else:
        statement = statement.where(false())
    if include_time:
        statement = statement.where(
            SkillInvocation.started_at >= filters.start,
            SkillInvocation.started_at <= filters.end,
        )
    for column, values in (
        (SkillInvocation.skill_name, filters.skill_names),
        (SkillInvocation.caller_type, filters.caller_types),
        (SkillInvocation.invocation_kind, filters.invocation_kinds),
        (SkillInvocation.source_module, filters.source_modules),
        (SkillInvocation.status, filters.statuses),
        (SkillInvocation.user_id, filters.user_ids),
    ):
        if values:
            statement = statement.where(column.in_(values))
    return statement


async def _fetch_rows(
    db: AsyncSession,
    filters: SkillUsageFilters,
) -> list[tuple[SkillInvocation, str, str | None]]:
    result = await db.execute(
        _query(filters).order_by(
            SkillInvocation.started_at.desc(), SkillInvocation.id.desc()
        )
    )
    return list(result.all())


def _success_rate(invocations: Iterable[SkillInvocation]) -> float:
    ended = [
        row for row in invocations
        if row.status in {"succeeded", "failed", "cancelled"}
    ]
    if not ended:
        return 0.0
    return round(
        sum(row.status == "succeeded" for row in ended) * 100 / len(ended),
        2,
    )


def _average_duration(invocations: Iterable[SkillInvocation]) -> int:
    durations = [row.duration_ms for row in invocations if row.duration_ms is not None]
    return round(sum(durations) / len(durations)) if durations else 0


def _count_if(condition):
    return func.sum(case((condition, 1), else_=0))


def _success_rate_from_counts(succeeded: int | None, ended: int | None) -> float:
    if not ended:
        return 0.0
    return round(int(succeeded or 0) * 100 / int(ended), 2)


def _rounded_average(value) -> int:
    return round(float(value)) if value is not None else 0


def _aggregate_columns():
    ended_condition = SkillInvocation.status.in_(("succeeded", "failed", "cancelled"))
    return (
        func.count(SkillInvocation.id).label("total_invocations"),
        _count_if(SkillInvocation.status == "succeeded").label("succeeded_count"),
        _count_if(ended_condition).label("ended_count"),
        _count_if(SkillInvocation.status == "failed").label("failure_count"),
        func.avg(SkillInvocation.duration_ms).label("average_duration_ms"),
        _count_if(SkillInvocation.caller_type == "user").label("user_invocations"),
        _count_if(SkillInvocation.caller_type == "system").label("system_invocations"),
    )


def _serialize(
    invocation: SkillInvocation,
    project_name: str,
    username: str | None,
) -> dict:
    return {
        "id": invocation.id,
        "invocation_id": invocation.invocation_id,
        "project_id": invocation.project_id,
        "project_name": project_name,
        "skill_name": invocation.skill_name,
        "skill_version": invocation.skill_version,
        "skill_source": invocation.skill_source,
        "caller_type": invocation.caller_type,
        "invocation_kind": invocation.invocation_kind,
        "source_module": invocation.source_module,
        "user_id": invocation.user_id,
        "username": username,
        "session_id": invocation.session_id,
        "requirement_id": invocation.requirement_id,
        "pipeline_run_id": invocation.pipeline_run_id,
        "node_run_id": invocation.node_run_id,
        "business_key": invocation.business_key,
        "attempt_no": invocation.attempt_no,
        "parent_invocation_id": invocation.parent_invocation_id,
        "status": invocation.status,
        "started_at": invocation.started_at,
        "finished_at": invocation.finished_at,
        "duration_ms": invocation.duration_ms,
        "error_type": invocation.error_type,
        "error_message": invocation.error_message,
        "metadata": invocation.metadata_json or {},
    }


async def get_summary(db: AsyncSession, filters: SkillUsageFilters) -> dict:
    aggregate = (
        await db.execute(
            _query(
                filters,
                *_aggregate_columns(),
                func.count(func.distinct(SkillInvocation.skill_name)).label("active_skill_count"),
                _count_if(SkillInvocation.attempt_no > 1).label("retry_count"),
            )
        )
    ).mappings().one()
    logical_tasks = _query(
        filters,
        SkillInvocation.project_id.label("project_id"),
        func.coalesce(
            SkillInvocation.business_key,
            SkillInvocation.invocation_id,
        ).label("logical_key"),
    ).group_by(
        SkillInvocation.project_id,
        func.coalesce(SkillInvocation.business_key, SkillInvocation.invocation_id),
    ).subquery()
    logical_task_count = int(
        (await db.scalar(select(func.count()).select_from(logical_tasks))) or 0
    )
    return {
        "total_invocations": int(aggregate["total_invocations"] or 0),
        "success_rate": _success_rate_from_counts(
            aggregate["succeeded_count"], aggregate["ended_count"]
        ),
        "failure_count": int(aggregate["failure_count"] or 0),
        "average_duration_ms": _rounded_average(aggregate["average_duration_ms"]),
        "active_skill_count": int(aggregate["active_skill_count"] or 0),
        "user_invocations": int(aggregate["user_invocations"] or 0),
        "system_invocations": int(aggregate["system_invocations"] or 0),
        "logical_task_count": logical_task_count,
        "retry_count": int(aggregate["retry_count"] or 0),
    }

def _bucket_start(value: datetime, span: timedelta) -> datetime:
    if span <= timedelta(hours=48):
        return value.replace(minute=0, second=0, microsecond=0)
    if span <= timedelta(days=90):
        return value.replace(hour=0, minute=0, second=0, microsecond=0)
    day = value.replace(hour=0, minute=0, second=0, microsecond=0)
    return day - timedelta(days=day.weekday())


async def get_trend(db: AsyncSession, filters: SkillUsageFilters) -> list[dict]:
    span = filters.end - filters.start
    dialect_name = db.get_bind().dialect.name
    if span <= timedelta(hours=48):
        bucket = (
            func.strftime("%Y-%m-%dT%H:00:00", SkillInvocation.started_at)
            if dialect_name == "sqlite"
            else func.date_format(SkillInvocation.started_at, "%Y-%m-%dT%H:00:00")
        )
    elif span <= timedelta(days=90):
        bucket = (
            func.strftime("%Y-%m-%dT00:00:00", SkillInvocation.started_at)
            if dialect_name == "sqlite"
            else func.date_format(SkillInvocation.started_at, "%Y-%m-%dT00:00:00")
        )
    elif dialect_name == "sqlite":
        weekday = (cast(func.strftime("%w", SkillInvocation.started_at), Integer) + 6) % 7
        modifier = literal("-") + cast(weekday, String) + literal(" days")
        bucket = func.strftime(
            "%Y-%m-%dT00:00:00",
            func.datetime(SkillInvocation.started_at, modifier),
        )
    else:
        bucket = func.date_format(
            func.date_sub(
                SkillInvocation.started_at,
                text("INTERVAL WEEKDAY(skill_invocations.started_at) DAY"),
            ),
            "%Y-%m-%dT00:00:00",
        )
    rows = (
        await db.execute(
            _query(filters, bucket.label("bucket"), *_aggregate_columns())
            .group_by(bucket)
            .order_by(bucket)
        )
    ).mappings().all()
    return [
        {
            "bucket": str(row["bucket"]),
            "total": int(row["total_invocations"] or 0),
            "succeeded": int(row["succeeded_count"] or 0),
            "failed": int(row["failure_count"] or 0),
            "user_invocations": int(row["user_invocations"] or 0),
            "system_invocations": int(row["system_invocations"] or 0),
            "average_duration_ms": _rounded_average(row["average_duration_ms"]),
        }
        for row in rows
    ]


async def get_skill_ranking(
    db: AsyncSession,
    filters: SkillUsageFilters,
) -> list[dict]:
    rows = (
        await db.execute(
            _query(
                filters,
                SkillInvocation.skill_name.label("skill_name"),
                *_aggregate_columns(),
                func.max(SkillInvocation.started_at).label("last_invoked_at"),
            )
            .group_by(SkillInvocation.skill_name)
            .order_by(func.count(SkillInvocation.id).desc(), SkillInvocation.skill_name)
        )
    ).mappings().all()
    return [
        {
            "skill_name": row["skill_name"],
            "total_invocations": int(row["total_invocations"] or 0),
            "user_invocations": int(row["user_invocations"] or 0),
            "system_invocations": int(row["system_invocations"] or 0),
            "success_rate": _success_rate_from_counts(row["succeeded_count"], row["ended_count"]),
            "average_duration_ms": _rounded_average(row["average_duration_ms"]),
            "last_invoked_at": row["last_invoked_at"],
        }
        for row in rows
    ]


async def get_project_ranking(
    db: AsyncSession,
    filters: SkillUsageFilters,
) -> list[dict]:
    rows = (
        await db.execute(
            _query(
                filters,
                SkillInvocation.project_id.label("project_id"),
                Project.name.label("project_name"),
                *_aggregate_columns(),
                func.count(func.distinct(SkillInvocation.skill_name)).label("active_skill_count"),
            )
            .group_by(SkillInvocation.project_id, Project.name)
            .order_by(
                func.count(SkillInvocation.id).desc(),
                Project.name,
                SkillInvocation.project_id,
            )
        )
    ).mappings().all()
    return [
        {
            "project_id": row["project_id"],
            "project_name": row["project_name"],
            "total_invocations": int(row["total_invocations"] or 0),
            "active_skill_count": int(row["active_skill_count"] or 0),
            "success_rate": _success_rate_from_counts(row["succeeded_count"], row["ended_count"]),
            "average_duration_ms": _rounded_average(row["average_duration_ms"]),
        }
        for row in rows
    ]


def _invocation_page_statements(
    filters: SkillUsageFilters,
    *,
    page: int,
    page_size: int,
):
    count_statement = _query(filters, func.count(SkillInvocation.id))
    page_statement = (
        _query(filters)
        .order_by(SkillInvocation.started_at.desc(), SkillInvocation.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    return count_statement, page_statement


async def list_invocations(
    db: AsyncSession,
    filters: SkillUsageFilters,
    *,
    page: int,
    page_size: int,
) -> dict:
    count_statement, page_statement = _invocation_page_statements(
        filters,
        page=page,
        page_size=page_size,
    )
    total = int((await db.scalar(count_statement)) or 0)
    rows = (await db.execute(page_statement)).all()
    return {
        "items": [
            _serialize(invocation, project_name, username)
            for invocation, project_name, username in rows
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


async def get_invocation_detail(
    db: AsyncSession,
    filters: SkillUsageFilters,
    invocation_id: str,
) -> dict:
    result = await db.execute(
        _query(filters).where(
            SkillInvocation.invocation_id == invocation_id
        )
    )
    row = result.one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
    invocation, project_name, username = row
    detail = _serialize(invocation, project_name, username)

    retry_statement = _query(filters).where(
        SkillInvocation.project_id == invocation.project_id
    )
    if invocation.business_key:
        retry_statement = retry_statement.where(
            SkillInvocation.business_key == invocation.business_key
        )
    else:
        retry_statement = retry_statement.where(
            SkillInvocation.invocation_id == invocation.invocation_id
        )
    retry_rows = (
        await db.execute(
            retry_statement.order_by(
                SkillInvocation.attempt_no, SkillInvocation.started_at
            )
        )
    ).all()
    detail["retries"] = [
        _serialize(retry, retry_project_name, retry_username)
        for retry, retry_project_name, retry_username in retry_rows
    ]
    return detail


async def iter_export_rows(
    db: AsyncSession,
    filters: SkillUsageFilters,
):
    statement = _query(filters).order_by(
        SkillInvocation.started_at.desc(), SkillInvocation.id.desc()
    ).execution_options(yield_per=200)
    result = await db.stream(statement)
    try:
        async for invocation, project_name, username in result:
            row = _serialize(invocation, project_name, username)
            row["metadata"] = json.dumps(
                row["metadata"], ensure_ascii=False, sort_keys=True
            )
            yield row
    finally:
        await result.close()
