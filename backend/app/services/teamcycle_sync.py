"""Synchronize validated TeamCycle rows into local shadow records."""

from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from sqlalchemy import select, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Project, ProjectMember, Requirement, User

_T = TypeVar("_T")


class TeamCycleSyncConflict(RuntimeError):
    """A bounded local database synchronization retry was exhausted."""


async def _run_snapshot_transaction(
    db: AsyncSession,
    operation: Callable[[], Awaitable[_T]],
    *,
    max_attempts: int = 3,
) -> _T:
    if max_attempts < 1:
        raise ValueError("事务重试次数必须大于 0")
    for attempt in range(max_attempts):
        try:
            result = await operation()
            await db.commit()
            return result
        except Exception as exc:
            await db.rollback()
            retryable = _is_retryable_mysql_transaction_error(db, exc)
            if not retryable:
                raise
            if attempt + 1 >= max_attempts:
                raise TeamCycleSyncConflict(
                    "TeamCycle 同步事务冲突，请稍后重试"
                ) from exc
    raise RuntimeError("事务重试状态异常")


def _is_retryable_mysql_transaction_error(
    db: AsyncSession, exc: Exception
) -> bool:
    if db.get_bind().dialect.name not in {"mysql", "mariadb"}:
        return False
    if not isinstance(exc, DBAPIError):
        return False
    values = (
        *getattr(exc.orig, "args", ()),
        getattr(exc.orig, "errno", None),
        getattr(exc.orig, "sqlstate", None),
        getattr(exc.orig, "sql_state", None),
    )
    return any(
        value in {1205, 1213, "1205", "1213", "40001"}
        for value in values
    )


def _numeric_id(value: Any, label: str) -> str:
    if type(value) is int:
        text = str(value)
    elif isinstance(value, str):
        text = value
        if not text or not text.isascii() or not text.isdecimal():
            raise ValueError(f"{label} 无效")
    else:
        raise ValueError(f"{label} 无效")
    if len(text) > 128:
        raise ValueError(f"{label} 长度不能超过 128")
    try:
        normalized = int(text)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} 无效") from exc
    if normalized <= 0:
        raise ValueError(f"{label} 无效")
    return str(normalized)


def _optional_numeric_id(value: Any, label: str) -> int | None:
    if value is None:
        return None
    return int(_numeric_id(value, label))


def _optional_version_id(value: Any, label: str) -> str | None:
    if type(value) is int and value == -1:
        return None
    return _numeric_id(value, label)


def _optional_identifier_text(value: Any, label: str) -> str | None:
    if value is None:
        return None
    if type(value) is int:
        return _numeric_id(value, label)
    normalized = _text(value, label, max_length=256, optional=True)
    if normalized is None:
        return None
    identifiers = normalized.split(",")
    if any(
        not identifier
        or not identifier.isascii()
        or any(
            not (character.isalnum() or character in "._-")
            for character in identifier
        )
        for identifier in identifiers
    ):
        raise ValueError(f"{label} 无效")
    return normalized


def _boolean_flag(value: Any, label: str) -> bool | None:
    if type(value) is int and value in (0, 1):
        return bool(value)
    return _boolean(value, label)


def _preferred_field(row: dict[str, Any], primary: str, fallback: str) -> Any:
    if primary in row:
        return row[primary]
    return row[fallback]


def _state_text(value: Any, label: str) -> str | None:
    if value is None:
        return None
    if type(value) is int:
        return str(value)
    return _text(value, label, max_length=64, optional=True)


def _text(
    value: Any,
    label: str,
    *,
    max_length: int,
    optional: bool = False,
) -> str | None:
    if value is None and optional:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label} 必须是字符串")
    normalized = value.strip()
    if not normalized and not optional:
        raise ValueError(f"{label} 不能为空")
    if len(normalized) > max_length:
        raise ValueError(f"{label} 长度不能超过 {max_length}")
    return normalized or None


def _boolean(value: Any, label: str) -> bool | None:
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ValueError(f"{label} 必须是布尔值")
    return value


def _project_snapshot_lock():
    return (
        select(Project.id)
        .where(Project.source == "teamcycle")
        .order_by(Project.external_project_id)
        .with_for_update()
    )


def _requirement_snapshot_lock(external_project_id: str):
    return (
        select(Requirement.id)
        .where(
            Requirement.source == "teamcycle",
            Requirement.external_project_id == external_project_id,
        )
        .order_by(Requirement.external_requirement_id)
        .with_for_update()
    )


async def _insert_ignore(
    db: AsyncSession,
    model,
    values: dict[str, Any],
    *,
    conflict_columns: list[str],
) -> None:
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        statement = (
            sqlite_insert(model)
            .values(**values)
            .on_conflict_do_nothing(index_elements=conflict_columns)
        )
    elif dialect in {"mysql", "mariadb"}:
        primary_key = next(iter(model.__table__.primary_key.columns))
        statement = mysql_insert(model).values(**values).on_duplicate_key_update(
            **{primary_key.name: getattr(model, primary_key.name)}
        )
    else:
        raise RuntimeError(f"不支持的数据库方言: {dialect}")
    await db.execute(statement)
    await db.flush()


def _normalize_project_rows(rows: list[dict]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        for row in rows:
            external_id = _numeric_id(row["id"], "TeamCycle 项目 ID")
            if not external_id or external_id in seen:
                raise ValueError("TeamCycle 项目数据包含无效或重复 ID")
            seen.add(external_id)
            normalized.append(
                {
                    "external_id": external_id,
                    "name": _text(
                        row["projectName"], "TeamCycle 项目名称", max_length=120
                    ),
                    "key": _text(
                        row["projectKey"], "TeamCycle 项目 Key", max_length=128
                    ),
                    "metadata": {
                        "manager": _text(
                            row["manager"],
                            "TeamCycle 项目负责人",
                            max_length=256,
                            optional=True,
                        ),
                        "manager_id": _optional_identifier_text(
                            row["managerId"], "TeamCycle 项目负责人 ID"
                        ),
                        "create_name": _text(
                            row["createName"],
                            "TeamCycle 项目创建人",
                            max_length=128,
                            optional=True,
                        ),
                        "create_login_name": _text(
                            row["createLoginName"],
                            "TeamCycle 项目创建账号",
                            max_length=128,
                            optional=True,
                        ),
                        "description": _text(
                            _preferred_field(row, "projectDesc", "description"),
                            "TeamCycle 项目描述",
                            max_length=10_000,
                            optional=True,
                        ),
                        "business": _text(
                            row["business"],
                            "TeamCycle 项目业务线",
                            max_length=256,
                            optional=True,
                        ),
                        "department": _text(
                            row["department"],
                            "TeamCycle 项目部门",
                            max_length=256,
                            optional=True,
                        ),
                        "template_id": _optional_numeric_id(
                            _preferred_field(
                                row, "processTemplateId", "templateId"
                            ),
                            "TeamCycle 项目模板 ID",
                        ),
                        "is_qa": _boolean_flag(
                            _preferred_field(row, "qaStatistics", "isQa"),
                            "TeamCycle 项目 QA 标记",
                        ),
                        "create_time": _text(
                            row["createTime"],
                            "TeamCycle 项目创建时间",
                            max_length=64,
                            optional=True,
                        ),
                    },
                }
            )
    except (KeyError, TypeError) as exc:
        raise ValueError("TeamCycle 项目数据格式无效") from exc
    return sorted(normalized, key=lambda row: row["external_id"])


def _normalize_requirement_rows(
    project: Project, rows: list[dict]
) -> list[dict[str, Any]]:
    if project.source != "teamcycle" or project.external_project_id is None:
        raise ValueError("仅 TeamCycle 影子项目可同步外部需求")
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        for row in rows:
            custom_cols = row.get("customCols") or {}
            if not isinstance(custom_cols, dict):
                raise ValueError("TeamCycle 需求自定义字段格式无效")
            manager_value = (
                custom_cols.get("负责人")
                or row.get("manager")
                or row.get("createPersionName")
            )
            external_id = _numeric_id(row["id"], "TeamCycle 需求 ID")
            external_project_id = _numeric_id(
                row["projectId"], "TeamCycle 需求项目 ID"
            )
            if external_project_id != project.external_project_id:
                raise ValueError("TeamCycle 需求所属项目与当前项目不一致")
            if not external_id or external_id in seen:
                raise ValueError("TeamCycle 需求数据包含无效或重复 ID")
            seen.add(external_id)
            normalized.append(
                {
                    "external_id": external_id,
                    "external_project_id": external_project_id,
                    "version_id": _optional_version_id(
                        row["versionId"], "TeamCycle 需求版本 ID"
                    ),
                    "title": _text(
                        row["requirementTitle"],
                        "TeamCycle 需求标题",
                        max_length=200,
                    ),
                    "state": _state_text(
                        row["requirementState"],
                        "TeamCycle 需求状态",
                    ),
                    "project_name": _text(
                        row["projectName"],
                        "TeamCycle 需求项目名称",
                        max_length=120,
                    ),
                    "manager": _text(
                        manager_value,
                        "TeamCycle 需求负责人",
                        max_length=64,
                        optional=True,
                    )
                    or "",
                    "external_test_manager": _text(
                        custom_cols.get("测试负责人"),
                        "TeamCycle 需求测试负责人",
                        max_length=128,
                        optional=True,
                    ),
                    "status_name": _text(
                        row["statusName"],
                        "TeamCycle 需求状态名称",
                        max_length=128,
                    ),
                }
            )
    except (KeyError, TypeError) as exc:
        raise ValueError("TeamCycle 需求数据格式无效") from exc
    return sorted(normalized, key=lambda row: row["external_id"])


async def sync_projects(
    db: AsyncSession, user: User, rows: list[dict]
) -> list[Project]:
    normalized = _normalize_project_rows(rows)
    external_ids = [row["external_id"] for row in normalized]
    user_id = user.id

    async def synchronize_snapshot() -> list[Project]:
        await db.execute(_project_snapshot_lock())
        synchronized: list[Project] = []
        for row in normalized:
            await _insert_ignore(
                db,
                Project,
                {
                    "name": row["name"],
                    "owner_id": user_id,
                    "source": "teamcycle",
                    "external_project_id": row["external_id"],
                },
                conflict_columns=["source", "external_project_id"],
            )
            project = (
                await db.execute(
                    select(Project).where(
                        Project.source == "teamcycle",
                        Project.external_project_id == row["external_id"],
                    )
                )
            ).scalar_one()
            project.name = row["name"]
            project.external_project_key = row["key"]
            project.external_metadata = row["metadata"]
            project.external_visible = True

            await _insert_ignore(
                db,
                ProjectMember,
                {
                    "project_id": project.id,
                    "user_id": user_id,
                    "role": "owner" if project.owner_id == user_id else "member",
                },
                conflict_columns=["project_id", "user_id"],
            )
            synchronized.append(project)

        missing = (
            update(Project)
            .where(Project.source == "teamcycle")
            .values(external_visible=False)
        )
        if external_ids:
            missing = missing.where(
                Project.external_project_id.not_in(external_ids)
            )
        await db.execute(missing)
        return synchronized

    return await _run_snapshot_transaction(db, synchronize_snapshot)


async def sync_requirements(
    db: AsyncSession, project: Project, rows: list[dict]
) -> list[Requirement]:
    normalized = _normalize_requirement_rows(project, rows)
    project_id = project.id
    external_project_id = project.external_project_id
    if external_project_id is None:
        raise ValueError("TeamCycle 项目 ID 缺失")
    if normalized:
        project_names = {row["project_name"] for row in normalized}
        if len(project_names) != 1:
            raise ValueError("TeamCycle 需求项目名称不一致")

    async def synchronize_snapshot() -> list[Requirement]:
        shadow_project = (
            await db.execute(
                select(Project)
                .where(Project.id == project_id)
                .with_for_update()
            )
        ).scalar_one()
        await db.execute(_requirement_snapshot_lock(external_project_id))
        synchronized: list[Requirement] = []

        if normalized:
            shadow_project.name = normalized[0]["project_name"]

        for row in normalized:
            await _insert_ignore(
                db,
                Requirement,
                {
                    "project_id": project_id,
                    "title": row["title"],
                    "manager": row["manager"],
                    "external_test_manager": row["external_test_manager"],
                    "source": "teamcycle",
                    "external_project_id": row["external_project_id"],
                    "external_requirement_id": row["external_id"],
                },
                conflict_columns=[
                    "source",
                    "external_project_id",
                    "external_requirement_id",
                ],
            )
            requirement = (
                await db.execute(
                    select(Requirement).where(
                        Requirement.source == "teamcycle",
                        Requirement.external_project_id
                        == row["external_project_id"],
                        Requirement.external_requirement_id
                        == row["external_id"],
                    )
                )
            ).scalar_one()
            requirement.project_id = project_id
            requirement.title = row["title"]
            requirement.manager = row["manager"]
            requirement.external_test_manager = row["external_test_manager"]
            requirement.external_version_id = row["version_id"]
            requirement.external_state = row["state"]
            requirement.external_status_name = row["status_name"]
            requirement.external_visible = True
            synchronized.append(requirement)

        return synchronized

    return await _run_snapshot_transaction(db, synchronize_snapshot)
