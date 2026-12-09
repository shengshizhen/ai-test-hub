"""接口契约模块路由：契约列表 / 契约配置编辑 / 调试运行。

本地镜像 + 只读元平台：

- 列表与编辑读写本地镜像（api_contract_operations）；编辑只落本地，元平台始终只读。
- 同步 / 环境 / 调试运行通过元平台只读接口获取；execute 强制 record=false，
  不会在元平台留下任何记录。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.deps import require_project_member
from app.modules.contract import services
from app.modules.contract.client import ContractPlatformError, build_client
from app.modules.contract.schemas import ExecuteRequest, OperationEdit, SyncRequest

router = APIRouter(
    prefix="/api/projects/{pid}/automation/api/contracts",
    tags=["automation-api-contract"],
)


def _platform_error(exc: ContractPlatformError) -> HTTPException:
    return HTTPException(502, f"元平台调用失败：{exc}")


@router.get("/meta")
async def get_meta(
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    """本地镜像概况 + 元平台可达性与可选项目，供页面初始化/自动同步判断。"""
    project, _member = ctx
    summary = await services.contract_summary(db, project.id)
    client = build_client()
    source_projects: list[dict] = []
    error: str | None = None
    try:
        source_projects = await client.list_projects()
    except ContractPlatformError as exc:
        error = str(exc)
    return {
        "platform_base_url": client.base_url,
        "configured": bool(client.base_url),
        "source_platform_error": error,
        "source_projects": [
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "slug": item.get("slug"),
                "operations": (item.get("counts") or {}).get("operations"),
            }
            for item in source_projects
        ],
        **summary,
    }


@router.post("/sync")
async def sync(
    payload: SyncRequest | None = None,
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    """从元平台（只读）拉取契约并落到本地镜像。"""
    project, _member = ctx
    requested = payload.source_project_id if payload else None
    client = build_client()
    try:
        source_project_id = await services.resolve_source_project_id(
            db, project.id, requested, client
        )
        stats = await services.sync_operations(db, project.id, source_project_id, client)
    except ContractPlatformError as exc:
        raise _platform_error(exc)
    except services.ContractInvalid as exc:
        raise HTTPException(400, str(exc))
    return {"source_project_id": source_project_id, **stats}


@router.get("/operations")
async def list_operations(
    domain: str = "",
    keyword: str = "",
    source: str = "",
    covered: bool | None = Query(default=None),
    stale: bool | None = Query(default=None),
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    project, _member = ctx
    rows, total = await services.list_operations(
        db,
        project.id,
        domain=domain,
        keyword=keyword,
        source=source,
        covered=covered,
        stale=stale,
        page=page,
        page_size=page_size,
    )
    return {
        "list": [services.operation_out(row) for row in rows],
        "total": total,
        "page": max(int(page or 1), 1),
        "page_size": min(max(int(page_size or 20), 1), services.PAGE_SIZE_MAX),
    }


@router.get("/domains")
async def list_domains(
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    project, _member = ctx
    return await services.domain_counts(db, project.id)


@router.get("/operations/{op_id}")
async def get_operation(
    op_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    project, _member = ctx
    try:
        row = await services.get_operation(db, project.id, op_id)
    except services.ContractNotFound as exc:
        raise HTTPException(404, str(exc))
    return services.operation_out(row)


@router.put("/operations/{op_id}")
async def update_operation(
    op_id: int,
    payload: OperationEdit,
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    project, _member = ctx
    data = payload.model_dump(exclude_unset=True)
    try:
        row, meta = await services.update_operation(db, project.id, op_id, data)
    except services.ContractNotFound as exc:
        raise HTTPException(404, str(exc))
    except services.ContractInvalid as exc:
        raise HTTPException(400, str(exc))
    except services.ContractConflict as exc:
        raise HTTPException(409, str(exc))
    return {"operation": services.operation_out(row), **meta}


@router.get("/environments")
async def list_environments(
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    """元平台环境列表（只读），用于调试运行的运行目标选择。"""
    project, _member = ctx
    client = build_client()
    try:
        source_project_id = await services.resolve_source_project_id(
            db, project.id, None, client
        )
        environments = await client.list_environments(source_project_id)
    except ContractPlatformError as exc:
        raise _platform_error(exc)
    except services.ContractInvalid as exc:
        raise HTTPException(400, str(exc))
    return {"list": environments, "source_project_id": source_project_id}


@router.post("/operations/{op_id}/execute")
async def execute_operation(
    op_id: int,
    payload: ExecuteRequest,
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    """调试运行：把探测转发给元平台执行引擎（record=false），结论落本地历史。"""
    project, _member = ctx
    try:
        row = await services.get_operation(db, project.id, op_id)
    except services.ContractNotFound as exc:
        raise HTTPException(404, str(exc))
    if row.source_operation_id is None:
        raise HTTPException(400, "该契约没有对应的元平台接口，无法调试运行")

    client = build_client()
    try:
        source_project_id = await services.resolve_source_project_id(
            db, project.id, row.source_project_id, client
        )
        body = payload.model_dump(exclude_none=True)
        body["record"] = False  # 元平台只读：绝不生成历史记录
        result = await client.execute_operation(
            source_project_id, row.source_operation_id, body
        )
    except ContractPlatformError as exc:
        raise _platform_error(exc)
    except services.ContractInvalid as exc:
        raise HTTPException(400, str(exc))

    environment_id = payload.environment_id
    environment_name = ""
    base_url = ""
    try:
        environments = await client.list_environments(source_project_id)
        chosen = None
        if environment_id:
            chosen = next(
                (e for e in environments if e.get("id") == environment_id), None
            )
        if chosen is None:
            chosen = next((e for e in environments if e.get("is_default")), None)
        if chosen is None and environments:
            chosen = environments[0]
        if chosen:
            environment_id = chosen.get("id")
            environment_name = chosen.get("name") or ""
            base_url = chosen.get("base_url") or ""
    except ContractPlatformError:
        pass

    run = await services.record_run(
        db,
        project.id,
        row,
        result,
        environment_id=environment_id,
        environment_name=environment_name,
        base_url=base_url,
        trigger=payload.trigger,
    )
    return {**result, "run_id": run.id}


@router.get("/runs")
async def list_runs(
    operation_id: int | None = Query(default=None),
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    project, _member = ctx
    rows, total = await services.list_runs(
        db, project.id, operation_id=operation_id, page=page, page_size=page_size
    )
    return {
        "list": [services.run_out(row) for row in rows],
        "total": total,
        "page": max(int(page or 1), 1),
        "page_size": min(max(int(page_size or 20), 1), services.PAGE_SIZE_MAX),
    }


@router.get("/runs/{run_id}")
async def get_run(
    run_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    project, _member = ctx
    try:
        row = await services.get_run(db, project.id, run_id)
    except services.ContractNotFound as exc:
        raise HTTPException(404, str(exc))
    return services.run_out(row)


@router.delete("/runs/{run_id}", status_code=204)
async def delete_run(
    run_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple = Depends(require_project_member()),
):
    project, _member = ctx
    try:
        row = await services.get_run(db, project.id, run_id)
    except services.ContractNotFound as exc:
        raise HTTPException(404, str(exc))
    await db.delete(row)
    await db.commit()
    return None
