"""回归测试模块 API（Phase 1）：概览、环境、数据、Excel 导入。

统一前缀 /api/projects/{pid}/automation/regression，全部经 require_project_member() 校验。
凭据只存 ProjectSecret 密文、只回显掩码，绝不含明文。
"""
from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.config import settings
from app.db.models import (
    AutomationRegressionData,
    AutomationRegressionEnvironment,
    AutomationRegressionImport,
    AutomationRegressionReport,
    AutomationRegressionTask,
    AutomationRegressionTaskItem,
)
from app.db.session import get_session
from app.deps import require_project_member
from app.modules.regression.repositories import (
    data_repository,
    environment_repository,
    operation_repository,
    report_repository,
    task_repository,
)
from app.modules.regression.runners import share_page_query_runner
from app.modules.regression.services import (
    artifact_service,
    credential_service,
    data_service,
    debug_service,
    environment_service,
    execution,
    import_service,
    ops_service,
    report_service,
    task_service,
)
from app.modules.regression.services.environment_service import environment_out
from app.modules.regression.services.data_service import serialize_data_row
from app.modules.regression.schemas import (
    DataBatchIn,
    DataIn,
    DataPatch,
    EnvironmentIn,
    EnvironmentPatch,
    ScheduleIn,
    SchedulePatch,
    ShareLinkParseIn,
    TaskIn,
)

router = APIRouter(
    prefix="/api/projects/{pid}/automation/regression",
    tags=["automation-regression"],
)


# ── 查询助手 ──────────────────────────────────────────────────────────────────


async def _get_env(db: AsyncSession, project_id: int, env_id: int) -> AutomationRegressionEnvironment:
    env = await environment_repository.get_by_id(db, project_id, env_id)
    if env is None:
        raise HTTPException(403, "禁止访问")
    return env


async def _get_data(db: AsyncSession, project_id: int, data_id: int) -> AutomationRegressionData:
    data = await data_repository.get_by_id(db, project_id, data_id)
    if data is None:
        raise HTTPException(403, "禁止访问")
    return data


async def _get_data_deferred(db: AsyncSession, project_id: int, data_id: int) -> AutomationRegressionData:
    """单条读取但不加载 debug_result 大列；列表/编辑/启停等不展示 debug 的端点用。"""
    data = await data_repository.get_by_id_deferred_debug(db, project_id, data_id)
    if data is None:
        raise HTTPException(403, "禁止访问")
    return data


async def _env_reference_counts(db: AsyncSession, project_id: int, env_id: int) -> dict[str, int]:
    data_count = int(
        await db.scalar(
            select(func.count(AutomationRegressionData.id)).where(
                AutomationRegressionData.project_id == project_id,
                AutomationRegressionData.environment_id == env_id,
            )
        ) or 0
    )
    task_count = int(
        await db.scalar(
            select(func.count(AutomationRegressionTask.id)).where(
                AutomationRegressionTask.project_id == project_id,
                AutomationRegressionTask.environment_id == env_id,
            )
        ) or 0
    )
    return {"data_count": data_count, "task_count": task_count}


async def _env_name_map(db: AsyncSession, project_id: int) -> dict[int, str]:
    rows = (
        await db.execute(
            select(AutomationRegressionEnvironment.id, AutomationRegressionEnvironment.name).where(
                AutomationRegressionEnvironment.project_id == project_id
            )
        )
    ).all()
    return {row.id: row.name or "" for row in rows}


async def _env_http_map(db: AsyncSession, project_id: int) -> dict[int, str]:
    rows = (
        await db.execute(
            select(AutomationRegressionEnvironment.id, AutomationRegressionEnvironment.http_address).where(
                AutomationRegressionEnvironment.project_id == project_id
            )
        )
    ).all()
    return {row.id: row.http_address or "" for row in rows}


def _page(items: list[Any], page: int, page_size: int) -> tuple[list[Any], int]:
    count = len(items)
    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    start = (page - 1) * page_size
    return items[start:start + page_size], count


async def _query_page(
    db: AsyncSession,
    query: Any,
    *,
    page: int,
    page_size: int,
    max_page_size: int = 100,
) -> tuple[list[Any], int]:
    page = max(1, page)
    page_size = max(1, min(page_size, max_page_size))
    count_query = select(func.count()).select_from(query.order_by(None).subquery())
    count = int(await db.scalar(count_query) or 0)
    result = await db.execute(
        query.offset((page - 1) * page_size).limit(page_size)
    )
    return list(result.scalars().all()), count


# ── 概览 ──────────────────────────────────────────────────────────────────────


@router.get("/overview")
async def regression_overview(
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    total_environments = int(
        await db.scalar(
            select(func.count(AutomationRegressionEnvironment.id)).where(
                AutomationRegressionEnvironment.project_id == project_id
            )
        ) or 0
    )
    total_data = int(
        await db.scalar(
            select(func.count(AutomationRegressionData.id)).where(
                AutomationRegressionData.project_id == project_id
            )
        ) or 0
    )
    enabled_data = int(
        await db.scalar(
            select(func.count(AutomationRegressionData.id)).where(
                AutomationRegressionData.project_id == project_id,
                AutomationRegressionData.is_enabled.is_(True),
            )
        ) or 0
    )
    total_tasks = int(
        await db.scalar(
            select(func.count(AutomationRegressionTask.id)).where(
                AutomationRegressionTask.project_id == project_id
            )
        ) or 0
    )
    passed_tasks = int(
        await db.scalar(
            select(func.count(AutomationRegressionTask.id)).where(
                AutomationRegressionTask.project_id == project_id,
                AutomationRegressionTask.status == "passed",
            )
        ) or 0
    )
    trend = await ops_service.overview_trend(db, project_id, days=7)
    return {
        "module": "regression",
        "title": "回归测试",
        "description": "百工回归测试管理",
        "statistics": {
            "total_environments": total_environments,
            "total_data": total_data,
            "enabled_data": enabled_data,
            "total_tasks": total_tasks,
            "passed_tasks": passed_tasks,
            "failed_tasks": total_tasks - passed_tasks,
            "running_tasks": 0,
        },
        "trend": trend["trend"],
        "failure_distribution": trend["failure_distribution"],
    }


# ── 环境管理 ──────────────────────────────────────────────────────────────────


@router.get("/environments")
async def list_environments(
    pid: int,
    search: str = "",
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    query = select(AutomationRegressionEnvironment).where(
        AutomationRegressionEnvironment.project_id == project_id
    )
    keyword = (search or "").strip()
    if keyword:
        like = f"%{keyword}%"
        query = query.where(
            or_(
                AutomationRegressionEnvironment.name.like(like),
                AutomationRegressionEnvironment.http_address.like(like),
                AutomationRegressionEnvironment.ws_address.like(like),
            )
        )
    items, count = await _query_page(
        db, query.order_by(AutomationRegressionEnvironment.id.desc()),
        page=page, page_size=page_size,
    )
    return {
        "results": [await environment_out(db, env) for env in items],
        "count": count,
    }


@router.post("/environments", status_code=201)
async def create_environment(
    pid: int,
    payload: EnvironmentIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    duplicate = await db.scalar(
        select(AutomationRegressionEnvironment.id).where(
            AutomationRegressionEnvironment.project_id == project_id,
            AutomationRegressionEnvironment.name == payload.name.strip(),
        )
    )
    if duplicate is not None:
        raise HTTPException(409, "环境名称已存在")

    env = AutomationRegressionEnvironment(
        project_id=project_id,
        name=payload.name.strip(),
        description=payload.description,
        http_address=payload.http_address,
        ws_address=payload.ws_address,
        status="enabled",
    )
    db.add(env)
    await db.flush()

    if (payload.auth_token or "").strip():
        env.secret_id = await credential_service.upsert_secret_value(
            db,
            project_id=project_id,
            name=credential_service.env_auth_token_secret_name(env.id),
            plaintext=payload.auth_token,
        )
    await db.commit()
    await db.refresh(env)
    return await environment_out(db, env)


@router.get("/environments/{env_id:int}")
async def get_environment(
    env_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    env = await _get_env(db, project.id, env_id)
    return await environment_out(db, env)


@router.patch("/environments/{env_id:int}")
async def patch_environment(
    env_id: int,
    payload: EnvironmentPatch,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    env = await _get_env(db, project_id, env_id)

    fields = payload.model_dump(exclude_unset=True)
    if fields.get("name"):
        duplicate = await db.scalar(
            select(AutomationRegressionEnvironment.id).where(
                AutomationRegressionEnvironment.project_id == project_id,
                AutomationRegressionEnvironment.name == fields["name"].strip(),
                AutomationRegressionEnvironment.id != env.id,
            )
        )
        if duplicate is not None:
            raise HTTPException(409, "环境名称已存在")
    for key in ("name", "description", "http_address", "ws_address", "status"):
        if key in fields:
            setattr(env, key, fields[key])
    token = (fields.get("auth_token") or "").strip()
    if token:
        env.secret_id = await credential_service.upsert_secret_value(
            db,
            project_id=project_id,
            name=credential_service.env_auth_token_secret_name(env.id),
            plaintext=token,
        )
    await db.commit()
    await db.refresh(env)
    return await environment_out(db, env)


@router.delete("/environments/{env_id:int}", status_code=204)
async def delete_environment(
    env_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    env = await _get_env(db, project_id, env_id)
    references = await _env_reference_counts(db, project_id, env_id)
    if references["data_count"] or references["task_count"]:
        raise HTTPException(
            409,
            detail={
                "error_code": "environment_has_dependencies",
                "message": "环境存在引用数据或任务，不能删除",
                **references,
            },
        )
    # 先删除引用行（环境行持有对 secret 的 RESTRICT 外键），再删除凭据
    await db.delete(env)
    await db.flush()
    await credential_service.delete_secret_by_id(db, env.secret_id)
    await db.commit()
    return None


@router.post("/environments/{env_id:int}/check")
async def check_environment(
    env_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    env = await _get_env(db, project.id, env_id)
    result = await environment_service.check_environment_connection(db, env)
    env.last_check_status = result["status"]
    env.last_check_message = result["message"]
    env.last_checked_at = datetime.now(UTC)
    await db.commit()
    return result


@router.get("/environments/{env_id:int}/references")
async def environment_references(
    env_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    await _get_env(db, project.id, env_id)
    return await _env_reference_counts(db, project.id, env_id)


# ── 回归数据 ──────────────────────────────────────────────────────────────────


@router.get("/data")
async def list_data(
    pid: int,
    environment: int | None = None,
    data_type: str = "",
    verification_method: str = "",
    is_enabled: bool | None = None,
    search: str = "",
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    query = (
        select(AutomationRegressionData)
        # debug_result 可能达 MB 级（LLM 流式帧），列表不展示，避免全列加载拖垮查询
        .options(defer(AutomationRegressionData.debug_result))
        .where(AutomationRegressionData.project_id == project_id)
    )
    if environment is not None:
        query = query.where(AutomationRegressionData.environment_id == environment)
    if (data_type or "").strip():
        query = query.where(AutomationRegressionData.data_type == data_type.strip())
    if (verification_method or "").strip():
        query = query.where(
            AutomationRegressionData.verification_method == verification_method.strip()
        )
    if is_enabled is not None:
        query = query.where(AutomationRegressionData.is_enabled.is_(is_enabled))
    keyword = (search or "").strip()
    if keyword:
        like = f"%{keyword}%"
        query = query.where(
            or_(
                AutomationRegressionData.agent.like(like),
                AutomationRegressionData.workflow_name.like(like),
                AutomationRegressionData.name.like(like),
            )
        )
    items, count = await _query_page(
        db, query.order_by(AutomationRegressionData.created_at.desc(), AutomationRegressionData.id.desc()),
        page=page, page_size=page_size,
    )
    env_names = await _env_name_map(db, project_id)
    env_http = await _env_http_map(db, project_id)
    return {
        "results": [
            await serialize_data_row(
                db,
                data,
                environment_name=env_names.get(data.environment_id, ""),
                environment_http_address=env_http.get(data.environment_id, ""),
            )
            for data in items
        ],
        "count": count,
    }


async def _build_data_row(
    db: AsyncSession,
    project_id: int,
    payload: DataIn | dict[str, Any],
    *,
    created_by: int | None,
) -> AutomationRegressionData:
    data = payload if isinstance(payload, dict) else payload.model_dump()
    try:
        data_service.validate_data_payload(data)
    except data_service.DataValidationError as exc:
        raise HTTPException(400, str(exc)) from exc
    env = await environment_repository.get_by_id(db, project_id, data["environment_id"])
    if env is None:
        raise HTTPException(400, "环境不存在或不属于当前项目")

    row = AutomationRegressionData(
        project_id=project_id,
        environment_id=data["environment_id"],
        name=data.get("name") or "",
        data_type=data["data_type"],
        verification_method=data["verification_method"],
        file_format=data.get("file_format") or "",
        agent=data["agent"],
        workflow_name=data.get("workflow_name") or "",
        username=data.get("username") or "",
        robot_id=data.get("robot_id") or "",
        questions=[str(q or "").strip() for q in (data.get("questions") or [])],
        expected_answers=[str(e or "").strip() for e in (data.get("expected_answers") or [])],
        flow_uuid=data.get("flow_uuid") or "",
        tenant_name=data.get("tenant_name") or "",
        is_enabled=bool(data.get("is_enabled", True)),
        created_by=created_by,
    )
    db.add(row)
    await db.flush()

    robot_key = (data.get("robot_key") or "").strip()
    robot_token = (data.get("robot_token") or "").strip()
    if robot_key:
        row.robot_key_secret_id = await credential_service.upsert_secret_value(
            db,
            project_id=project_id,
            name=credential_service.data_robot_key_secret_name(row.id),
            plaintext=robot_key,
        )
    if robot_token:
        row.robot_token_secret_id = await credential_service.upsert_secret_value(
            db,
            project_id=project_id,
            name=credential_service.data_robot_token_secret_name(row.id),
            plaintext=robot_token,
        )
    return row


@router.post("/data/parse-share-link")
async def parse_share_link(
    pid: int,
    payload: ShareLinkParseIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    """解析分享链接：从链接提取 robot_id，并从 get_robot_by_secret_id 取机器人名称（agent）。"""
    _project, _member = ctx
    ok, reason, info = await share_page_query_runner.resolve_share_link(payload.share_link)
    if not ok:
        raise HTTPException(400, reason)
    return {"robot_id": info["robot_id"], "agent": info["agent"]}


@router.post("/data", status_code=201)
async def create_data(
    pid: int,
    payload: DataIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, member = ctx
    row = await _build_data_row(db, project.id, payload, created_by=member.user_id)
    await db.commit()
    await db.refresh(row)
    env = await environment_repository.get_by_id(db, project.id, row.environment_id)
    return await serialize_data_row(
        db,
        row,
        environment_name=env.name if env else "",
        environment_http_address=env.http_address if env else "",
    )


@router.get("/data/{data_id:int}")
async def get_data(
    data_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    row = await _get_data_deferred(db, project.id, data_id)
    env = await environment_repository.get_by_id(db, project.id, row.environment_id)
    return await serialize_data_row(
        db,
        row,
        environment_name=env.name if env else "",
        environment_http_address=env.http_address if env else "",
    )


@router.patch("/data/{data_id:int}")
async def patch_data(
    data_id: int,
    payload: DataPatch,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    row = await _get_data_deferred(db, project_id, data_id)
    fields = payload.model_dump(exclude_unset=True)

    # 合并当前值做条件校验（workflow 需 flow_uuid 等）
    merged = {
        "data_type": fields.get("data_type", row.data_type),
        "verification_method": fields.get("verification_method", row.verification_method),
        "flow_uuid": fields.get("flow_uuid", row.flow_uuid or ""),
        "file_format": fields.get("file_format", row.file_format or ""),
        "questions": fields.get("questions", row.questions or []),
        "robot_id": fields.get("robot_id", row.robot_id or ""),
    }
    try:
        data_service.validate_data_payload(merged)
    except data_service.DataValidationError as exc:
        raise HTTPException(400, str(exc)) from exc

    if "environment_id" in fields:
        env = await environment_repository.get_by_id(db, project_id, fields["environment_id"])
        if env is None:
            raise HTTPException(400, "环境不存在或不属于当前项目")

    for key in (
        "environment_id", "name", "data_type", "verification_method", "file_format",
        "agent", "workflow_name", "username", "robot_id", "questions", "expected_answers",
        "flow_uuid", "tenant_name", "is_enabled",
    ):
        if key in fields:
            setattr(row, key, fields[key])

    robot_key = (fields.get("robot_key") or "").strip()
    robot_token = (fields.get("robot_token") or "").strip()
    if robot_key:
        row.robot_key_secret_id = await credential_service.upsert_secret_value(
            db,
            project_id=project_id,
            name=credential_service.data_robot_key_secret_name(row.id),
            plaintext=robot_key,
        )
    if robot_token:
        row.robot_token_secret_id = await credential_service.upsert_secret_value(
            db,
            project_id=project_id,
            name=credential_service.data_robot_token_secret_name(row.id),
            plaintext=robot_token,
        )
    await db.commit()
    await db.refresh(row)
    env = await environment_repository.get_by_id(db, project_id, row.environment_id)
    return await serialize_data_row(
        db,
        row,
        environment_name=env.name if env else "",
        environment_http_address=env.http_address if env else "",
    )


@router.delete("/data/{data_id:int}", status_code=204)
async def delete_data(
    data_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    row = await _get_data_deferred(db, project.id, data_id)
    # 先删除引用行（数据行持有对 secret 的 RESTRICT 外键），再删除凭据
    await db.delete(row)
    await db.flush()
    await credential_service.delete_secret_by_id(db, row.robot_key_secret_id)
    await credential_service.delete_secret_by_id(db, row.robot_token_secret_id)
    await db.commit()
    return None


@router.post("/data/{data_id:int}/debug")
async def debug_data(
    data_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    row = await _get_data(db, project.id, data_id)
    env = await environment_repository.get_by_id(db, project.id, row.environment_id)
    if env is None:
        raise HTTPException(400, "回归数据未绑定环境")

    # 调试开始：先置 running（调试中），期间可被轮询/列表观察
    row.debug_status = "running"
    row.debug_result = {}
    row.debugged_at = None
    await db.commit()

    try:
        result = await debug_service.execute_regression_data_debug(db, row, env)
    except Exception:
        row.debug_status = "failed"
        row.debugged_at = datetime.now(UTC)
        await db.commit()
        raise

    row.debug_result = result
    row.debug_status = result["status"]
    row.debugged_at = datetime.now(UTC)
    await db.commit()
    return {**result, "debugged_at": row.debugged_at}


@router.get("/data/{data_id:int}/debug")
async def get_data_debug(
    data_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    row = await _get_data(db, project.id, data_id)
    return {
        "regression_data_id": row.id,
        "debug_status": row.debug_status or "",
        "debug_result": row.debug_result or {},
        "debugged_at": row.debugged_at,
    }


@router.post("/data/{data_id:int}/enable")
async def enable_data(
    data_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    row = await _get_data_deferred(db, project.id, data_id)
    row.is_enabled = True
    await db.commit()
    return {"id": row.id, "is_enabled": True}


@router.post("/data/{data_id:int}/disable")
async def disable_data(
    data_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    row = await _get_data_deferred(db, project.id, data_id)
    row.is_enabled = False
    await db.commit()
    return {"id": row.id, "is_enabled": False}


@router.post("/data/{data_id:int}/clone")
async def clone_data(
    data_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, member = ctx
    row = await _get_data_deferred(db, project.id, data_id)
    new_row = await data_service.clone_data_row(db, project.id, row, created_by=member.user_id)
    env = await environment_repository.get_by_id(db, project.id, new_row.environment_id)
    return await serialize_data_row(db, new_row, environment_name=env.name if env else "")


@router.post("/data/batch")
async def batch_data(
    pid: int,
    payload: DataBatchIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    rows = (
        await db.execute(
            select(AutomationRegressionData).where(
                AutomationRegressionData.project_id == project_id,
                AutomationRegressionData.id.in_(payload.ids),
            )
        )
    ).scalars().all()
    row_map = {row.id: row for row in rows}
    failed = [
        {"id": item_id, "code": "not_found", "message": "数据不存在"}
        for item_id in payload.ids
        if item_id not in row_map
    ]
    succeeded: list[int] = []
    for item_id in payload.ids:
        row = row_map.get(item_id)
        if row is None:
            continue
        if payload.action == "enable":
            row.is_enabled = True
        elif payload.action == "disable":
            row.is_enabled = False
        elif payload.action == "delete":
            await db.delete(row)
            await db.flush()
            await credential_service.delete_secret_by_id(db, row.robot_key_secret_id)
            await credential_service.delete_secret_by_id(db, row.robot_token_secret_id)
        succeeded.append(item_id)
    await db.commit()
    return {"succeeded_ids": succeeded, "failed": failed}


@router.post("/data/import", status_code=201)
async def import_data(
    pid: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, member = ctx
    filename = (file.filename or "").strip()
    if not filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(400, "仅支持 .xlsx / .xls 文件")
    file_bytes = await file.read()
    if len(file_bytes) > 20 * 1024 * 1024:
        raise HTTPException(400, "文件不能超过 20MB")
    if not file_bytes:
        raise HTTPException(400, "文件为空")
    record = await import_service.import_regression_data_from_excel(
        db,
        project_id=project.id,
        file_bytes=file_bytes,
        file_name=filename,
        created_by=member.user_id,
    )
    return {
        "id": record.id,
        "file_name": record.file_name,
        "status": record.status,
        "total_count": record.total_count,
        "success_count": record.success_count,
        "failed_count": record.failed_count,
        "skipped_count": record.skipped_count,
        "details": record.details,
        "created_at": record.created_at,
    }


@router.get("/data/import-template")
async def import_template(
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    _project, _member = ctx
    content = import_service.build_import_template_bytes()
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="regression_data_import_template.xlsx"'
        },
    )


@router.get("/data/imports")
async def list_imports(
    pid: int,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    rows = (
        await db.execute(
            select(AutomationRegressionImport)
            .where(AutomationRegressionImport.project_id == project_id)
            .order_by(AutomationRegressionImport.id.desc())
        )
    ).scalars().all()
    items, count = _page(list(rows), page, page_size)
    return {
        "results": [
            {
                "id": record.id,
                "file_name": record.file_name,
                "status": record.status,
                "total_count": record.total_count,
                "success_count": record.success_count,
                "failed_count": record.failed_count,
                "skipped_count": record.skipped_count,
                "created_at": record.created_at,
                "finished_at": record.finished_at,
            }
            for record in items
        ],
        "count": count,
    }


@router.get("/data/imports/{import_id}")
async def get_import(
    import_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    record = await operation_repository.get_import_by_id(db, project.id, import_id)
    if record is None:
        raise HTTPException(403, "禁止访问")
    return {
        "id": record.id,
        "file_name": record.file_name,
        "file_path": record.file_path,
        "status": record.status,
        "total_count": record.total_count,
        "success_count": record.success_count,
        "failed_count": record.failed_count,
        "skipped_count": record.skipped_count,
        "details": record.details or [],
        "created_at": record.created_at,
        "finished_at": record.finished_at,
    }


# ── 回归任务（Phase 2） ────────────────────────────────────────────────────────


async def _get_task(db: AsyncSession, project_id: int, task_id: int) -> AutomationRegressionTask:
    task = await task_repository.get_by_id(db, project_id, task_id)
    if task is None:
        raise HTTPException(403, "禁止访问")
    return task


@router.get("/tasks")
async def list_tasks(
    pid: int,
    environment: int | None = None,
    status: str = "",
    search: str = "",
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    query = select(AutomationRegressionTask).where(
        AutomationRegressionTask.project_id == project_id
    )
    if environment is not None:
        query = query.where(AutomationRegressionTask.environment_id == environment)
    if (status or "").strip():
        query = query.where(AutomationRegressionTask.status == status.strip())
    keyword = (search or "").strip()
    if keyword:
        like = f"%{keyword}%"
        query = query.where(AutomationRegressionTask.name.like(like))
    items, count = await _query_page(
        db, query.order_by(AutomationRegressionTask.created_at.desc(), AutomationRegressionTask.id.desc()),
        page=page, page_size=page_size,
    )
    env_names = await _env_name_map(db, project_id)
    return {
        "results": [
            await task_service.task_out(db, task, environment_name=env_names.get(task.environment_id, ""))
            for task in items
        ],
        "count": count,
    }


@router.post("/tasks", status_code=201)
async def create_task(
    pid: int,
    payload: TaskIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, member = ctx
    try:
        task = await task_service.create_task(
            db,
            project_id=project.id,
            environment_id=payload.environment_id,
            name=payload.name,
            version=payload.version,
            data_ids=payload.data_ids or None,
            created_by=member.user_id,
        )
    except task_service.TaskServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    env = await environment_repository.get_by_id(db, project.id, task.environment_id)
    return await task_service.task_out(db, task, environment_name=env.name if env else "")


@router.get("/tasks/{task_id:int}")
async def get_task(
    task_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_task(db, project.id, task_id)
    env = await environment_repository.get_by_id(db, project.id, task.environment_id)
    return await task_service.task_out(db, task, environment_name=env.name if env else "")


@router.delete("/tasks/{task_id:int}", status_code=204)
async def delete_task(
    task_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_task(db, project.id, task_id)
    if task.status in {"running", "queued"}:
        raise HTTPException(409, "执行中的任务不能删除")
    await db.execute(
        delete(AutomationRegressionTaskItem).where(
            AutomationRegressionTaskItem.task_id == task.id
        )
    )
    await db.delete(task)
    await db.commit()
    return None


@router.post("/tasks/{task_id:int}/cancel")
async def cancel_task(
    task_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_task(db, project.id, task_id)
    if task.status in {"passed", "failed", "cancelled"}:
        raise HTTPException(409, "任务已结束，无法取消")
    task = await task_service.cancel_task(db, task)
    env = await environment_repository.get_by_id(db, project.id, task.environment_id)
    return await task_service.task_out(db, task, environment_name=env.name if env else "")


@router.post("/tasks/{task_id:int}/retry", status_code=201)
async def retry_task(
    task_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, member = ctx
    source = await _get_task(db, project.id, task_id)
    try:
        task = await task_service.create_retry_task(
            db, project_id=project.id, source_task=source, created_by=member.user_id
        )
    except task_service.TaskServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    env = await environment_repository.get_by_id(db, project.id, task.environment_id)
    return await task_service.task_out(db, task, environment_name=env.name if env else "")


@router.post("/tasks/{task_id:int}/items/{item_id:int}/debug")
async def debug_task_item(
    task_id: int,
    item_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    """Execute one task item from its snapshot without updating task state."""
    project, _member = ctx
    task = await _get_task(db, project.id, task_id)
    item = await db.scalar(
        select(AutomationRegressionTaskItem).where(
            AutomationRegressionTaskItem.id == item_id,
            AutomationRegressionTaskItem.task_id == task.id,
        )
    )
    if item is None:
        raise HTTPException(404, "任务明细不存在")

    started_at = datetime.now(UTC)
    started_clock = time.perf_counter()
    item.debug_status = "running"
    item.debug_error_type = ""
    item.debug_error_message = ""
    item.debug_started_at = started_at
    await db.commit()

    try:
        passed, reason, error_type, result_data = await execution.execute_task_item(
            db,
            item,
            [],
            max_attempts_override=1,
        )
    except Exception as exc:
        item.debug_status = "failed"
        item.debug_error_type = "execution_error"
        item.debug_error_message = str(exc)
        item.debug_result_data = {}
        item.debugged_at = datetime.now(UTC)
        item.debug_duration_ms = max(0, round((time.perf_counter() - started_clock) * 1000))
        await db.commit()
        raise

    debug_status = "passed" if passed else "failed"
    debug_error_message = "" if passed else reason
    debug_error_type = "" if passed else error_type
    debug_result_data = result_data or {}
    item.debug_status = debug_status
    item.debug_error_type = debug_error_type
    item.debug_error_message = debug_error_message
    item.debug_result_data = debug_result_data
    item.debugged_at = datetime.now(UTC)
    item.debug_duration_ms = max(0, round((time.perf_counter() - started_clock) * 1000))
    await db.commit()

    return {
        "task_id": task.id,
        "task_item_id": item.id,
        "api_type": item.api_type or "openapi",
        "status": debug_status,
        "error_message": debug_error_message,
        "error_type": debug_error_type,
        "result_data": debug_result_data,
        "debug_status": debug_status,
        "debug_status_display": task_service.debug_status_display(debug_status),
        "debug_error_message": debug_error_message,
        "debug_error_type": debug_error_type,
        "debug_result_data": debug_result_data,
        "debug_started_at": item.debug_started_at,
        "debugged_at": item.debugged_at,
        "debug_duration_ms": item.debug_duration_ms,
        "has_debug_result": True,
    }

@router.get("/tasks/{task_id:int}/items/{item_id:int}")
async def get_task_item(
    task_id: int,
    item_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_task(db, project.id, task_id)
    item = await db.scalar(
        select(AutomationRegressionTaskItem).where(
            AutomationRegressionTaskItem.id == item_id,
            AutomationRegressionTaskItem.task_id == task.id,
        )
    )
    if item is None:
        raise HTTPException(404, "任务明细不存在")
    return await task_service.task_item_out(item)


@router.get("/tasks/{task_id:int}/items")
async def list_task_items(
    task_id: int,
    pid: int,
    status: str = "",
    page: int = 1,
    page_size: int = 100,
    include_result_data: bool = True,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_task(db, project.id, task_id)
    query = select(AutomationRegressionTaskItem).where(
        AutomationRegressionTaskItem.task_id == task.id
    )
    if not include_result_data:
        # result_data/debug_result_data 可能达 MB 级(LLM 流式帧),概要列表不加载
        query = query.options(
            defer(AutomationRegressionTaskItem.result_data),
            defer(AutomationRegressionTaskItem.debug_result_data),
        )
    if (status or "").strip():
        query = query.where(AutomationRegressionTaskItem.status == status.strip())
    items, count = await _query_page(
        db, query.order_by(AutomationRegressionTaskItem.id.desc()),
        page=page, page_size=page_size, max_page_size=500,
    )
    return {
        "results": [
            await task_service.task_item_out(item, include_result_data=include_result_data)
            for item in items
        ],
        "count": count,
    }


@router.get("/tasks/{task_id:int}/progress")
async def task_progress(
    task_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_task(db, project.id, task_id)
    return await task_service.progress_out(task)


# ── 回归报告（Phase 3） ────────────────────────────────────────────────────────


@router.post("/tasks/{task_id:int}/generate-report", status_code=201)
async def generate_report(
    task_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_task(db, project.id, task_id)
    report = await report_service.generate_regression_report(db, task)
    if report is None:
        raise HTTPException(400, "任务尚未结束，无法生成报告")
    return report_service.report_detail_out(report)


@router.get("/reports")
async def list_reports(
    pid: int,
    task_id: int | None = None,
    status: str = "",
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    project_id = project.id
    query = select(AutomationRegressionReport).where(
        AutomationRegressionReport.project_id == project_id
    )
    if task_id is not None:
        query = query.where(AutomationRegressionReport.task_id == task_id)
    if (status or "").strip():
        query = query.where(AutomationRegressionReport.status == status.strip())
    items, count = await _query_page(
        db, query.order_by(AutomationRegressionReport.created_at.desc(), AutomationRegressionReport.id.desc()),
        page=page, page_size=page_size,
    )
    return {
        "results": [report_service.report_summary_out(report) for report in items],
        "count": count,
    }


@router.get("/reports/{report_id:int}")
async def get_report(
    report_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    report = await report_repository.get_by_id(db, project.id, report_id)
    if report is None:
        raise HTTPException(403, "禁止访问")
    return report_service.report_detail_out(report)


@router.get("/reports/{report_id:int}/download")
async def download_report(
    report_id: int,
    pid: int,
    format: str = "md",
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    report = await report_repository.get_by_id(db, project.id, report_id)
    if report is None:
        raise HTTPException(403, "禁止访问")
    path = report.artifact_md_path or ""
    resolved_path = artifact_service.resolve_artifact_path(settings.workspace_dir, path)
    if format == "md" and path and resolved_path.is_file():
        return FileResponse(
            resolved_path,
            media_type="text/markdown; charset=utf-8",
            filename=f"regression_report_{report.id}.md",
        )
    raise HTTPException(404, "报告文件不存在")


async def _report_file_exists(path: str) -> bool:
    return artifact_service.resolve_artifact_path(settings.workspace_dir, path).is_file() if path else False


@router.delete("/reports/{report_id:int}", status_code=204)
async def delete_report(
    report_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    report = await report_repository.get_by_id(db, project.id, report_id)
    if report is None:
        raise HTTPException(403, "禁止访问")
    await db.delete(report)
    await db.commit()
    return None


# ── 运维（Phase 4）：Worker 状态 / 定时调度 / 失败告警 ──────────────────────────


@router.get("/worker/status")
async def get_worker_status(
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    _project, _member = ctx
    return await ops_service.worker_status(db)


@router.get("/schedules")
async def list_schedules(
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    return await ops_service.list_schedules(db, project.id)


@router.post("/schedules", status_code=201)
async def create_schedule(
    pid: int,
    payload: ScheduleIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, member = ctx
    try:
        row = await ops_service.create_schedule(
            db,
            project_id=project.id,
            environment_id=payload.environment_id,
            name=payload.name,
            cron=payload.cron,
            data_ids=payload.data_ids,
            created_by=member.user_id,
        )
    except ops_service.OpsServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    return await ops_service.schedule_out(db, row)


@router.patch("/schedules/{schedule_id:int}")
async def patch_schedule(
    schedule_id: int,
    pid: int,
    payload: SchedulePatch,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    fields = payload.model_dump(exclude_unset=True)
    try:
        row = await ops_service.update_schedule(db, project.id, schedule_id, fields)
    except ops_service.OpsServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    return await ops_service.schedule_out(db, row)


@router.delete("/schedules/{schedule_id:int}", status_code=204)
async def delete_schedule(
    schedule_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    try:
        await ops_service.delete_schedule(db, project.id, schedule_id)
    except ops_service.OpsServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    return None


@router.get("/alerts")
async def list_alerts(
    pid: int,
    unread_only: bool = False,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    return await ops_service.list_alerts(
        db, project.id, unread_only=unread_only, page=page, page_size=page_size
    )


@router.post("/alerts/{alert_id:int}/read")
async def read_alert(
    alert_id: int,
    pid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Any, Any] = Depends(require_project_member()),
):
    project, _member = ctx
    try:
        return await ops_service.mark_alert_read(db, project.id, alert_id)
    except ops_service.OpsServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
