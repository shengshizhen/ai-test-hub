"""需求管理 API Router（Task 4）。

  - ``GET /api/projects/{pid}/requirements``              列表（query params: status, q）
  - ``POST /api/projects/{pid}/requirements``             新建 → 201
  - ``GET /api/projects/{pid}/requirements/stats``        统计
  - ``GET /api/projects/{pid}/requirements/{rid}``        详情
  - ``PATCH /api/projects/{pid}/requirements/{rid}``      部分更新
  - ``DELETE /api/projects/{pid}/requirements/{rid}``     删除 → 204

鉴权：所有端点统一使用 ``require_project_member()`` 依赖，抗枚举 403。
"""

import asyncio
import json
from datetime import datetime
from io import BytesIO
import mimetypes
from pathlib import Path
import re
import shutil
from typing import Literal, Optional
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Pipeline, PipelineRun, Project, RequirementChatMessage, RunResult, User, WorkflowNodeDocument, WorkflowNodeMessage, WorkflowNodeRun
from app.db.session import SessionLocal, get_session
from app.config import settings
from app.auth import get_current_user
from app.deps import require_project_member
from app.agent.tools.paths import WorkspacePathError, resolve_workspace_path
from app.agent.tools.read import ReadError, UnsupportedFormatError, read_file
from app.services import pipeline_repository as pipeline_repo
from app.services import model_repository as model_repo
from app.services import requirement_repository as repo
from app.services import requirement_chat_service as chat_service
from app.services import run_repository as run_repo
from app.services import suite_repository as suite_repo
from app.services.canvas import parse_graph, validate_graph
from app.services.run_executor import execute_run
from app.services.skill_usage_service import (
    SkillInvocationContext,
    finish_cancelled,
    finish_failure,
    finish_success,
    next_attempt_no,
    start_invocation,
)
from app.services.workflow_executor import execute_workflow
from app.services import requirement_workflow_service as workflow_service
from app.services.workflow_xmind_export import markdown_to_xmind
from app.services import teamcycle_sync
from app.services.teamcycle_client import (
    TeamCycleBadGateway,
    TeamCycleClient,
    TeamCycleUnavailable,
)
from app.routers.projects import get_teamcycle_client

router = APIRouter(
    prefix="/api/projects/{pid}/requirements",
    tags=["requirements"],
)

# ── Pydantic Schemas ────────────────────────────────────────────────


PIPELINE_STAGE_DEFS = [
    ("analyze", "分析阶段"),
    ("design", "设计阶段"),
    ("execute", "执行阶段"),
    ("evaluate", "评估阶段"),
    ("archive", "归档阶段"),
]
PIPELINE_STAGE_IDS = {stage_id for stage_id, _name in PIPELINE_STAGE_DEFS}
PIPELINE_STAGE_NAMES = dict(PIPELINE_STAGE_DEFS)


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _normalize_materials(
    requirement_type: str,
    prd_filename: str | None,
    commit_id: str | None,
    *,
    require_material: bool,
) -> tuple[str | None, str | None]:
    prd_filename = _clean_text(prd_filename)
    commit_id = _clean_text(commit_id)
    if requirement_type == "功能需求":
        if require_material and not prd_filename:
            raise ValueError("功能需求必须上传 PRD 文档")
        return prd_filename, None
    if require_material and not commit_id:
        raise ValueError("接口需求必须填写 commit ID")
    return None, commit_id


class RequirementIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    priority: str = Field(default="中", pattern=r"^(高|中|低)$")
    status: str = Field(default="待处理", pattern=r"^(待处理|测试中|已完成)$")
    manager: str = Field(default="", max_length=64)
    type: str = Field(default="功能需求", pattern=r"^(功能需求|接口需求)$")
    prd_filename: Optional[str] = Field(None, max_length=255)
    commit_id: Optional[str] = Field(None, max_length=128)

    @model_validator(mode="after")
    def validate_type_material(self) -> "RequirementIn":
        explicit_type = "type" in self.model_fields_set
        prd_filename, commit_id = _normalize_materials(
            self.type,
            self.prd_filename,
            self.commit_id,
            require_material=explicit_type,
        )
        self.prd_filename = prd_filename
        self.commit_id = commit_id
        return self


class RequirementUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    priority: Optional[str] = Field(None, pattern=r"^(高|中|低)$")
    status: Optional[str] = Field(None, pattern=r"^(待处理|测试中|已完成)$")
    manager: Optional[str] = Field(None, max_length=64)
    type: Optional[str] = Field(None, pattern=r"^(功能需求|接口需求)$")
    prd_filename: Optional[str] = Field(None, max_length=255)
    commit_id: Optional[str] = Field(None, max_length=128)


class RequirementBindPipeline(BaseModel):
    pipeline_id: int = Field(..., gt=0)


class RequirementExecutionModeIn(BaseModel):
    mode: Literal["chat", "workflow"]
    confirm: bool = False


class RequirementStagePipelinesIn(BaseModel):
    stage_pipeline_ids: dict[str, int] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_stage_pipeline_ids(self) -> "RequirementStagePipelinesIn":
        unknown = sorted(set(self.stage_pipeline_ids) - PIPELINE_STAGE_IDS)
        if unknown:
            raise ValueError("未知阶段：" + "、".join(unknown))
        invalid = [
            stage_id
            for stage_id, pipeline_id in self.stage_pipeline_ids.items()
            if pipeline_id <= 0
        ]
        if invalid:
            raise ValueError("流水线 ID 必须大于 0：" + "、".join(invalid))
        return self


class RequirementExecuteIn(BaseModel):
    skip_missing: bool = False


class RequirementExecuteOut(BaseModel):
    run_ids: list[int]
    executed_stages: list[str]
    skipped_stages: list[str]
    status: str


class RequirementOut(BaseModel):
    id: int
    display_id: str
    project_id: int
    source: str
    title: str
    priority: str
    status: str
    manager: str
    test_manager: str | None = None
    create_date: str
    type: str = "功能需求"
    prd_filename: str | None = None
    commit_id: str | None = None
    stage_pipeline_ids: dict[str, int] = Field(default_factory=dict)
    stage_pipeline_names: dict[str, str] = Field(default_factory=dict)
    stage_outputs: dict[str, str] = Field(default_factory=dict)
    pipeline_status: str = "未配置"
    pipeline_id: int | None = None          # NEW
    execution_mode: Literal["chat", "workflow"] | None = None
    pipeline_name: str | None = None        # NEW
    latest_workflow_run_id: int | None = None
    latest_workflow_status: str | None = None
    latest_workflow_pipeline_id: int | None = None
    teamcycle_requirement_id: int | None = None
    teamcycle_project_id: int | None = None
    version_id: int | None = None
    requirement_state: str | None = None
    status_name: str | None = None
    project_name: str | None = None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    async def from_model(cls, req, db=None) -> "RequirementOut":
        if not hasattr(req, "display_id") or req.display_id is None:
            req.display_id = f"RZ-{req.id:05d}"
        pipeline_name = None
        if req.pipeline_id is not None and db is not None:
            pl = await db.get(Pipeline, req.pipeline_id)
            pipeline_name = pl.name if pl is not None else None
        stage_pipeline_ids = dict(getattr(req, "stage_pipeline_ids", None) or {})
        stage_pipeline_names = {}
        stage_outputs = {}
        pipeline_status = "未配置"
        latest_workflow_run = None
        project = None
        if db is not None:
            project = await db.get(Project, req.project_id)
            stage_pipeline_names = await _stage_pipeline_names(db, stage_pipeline_ids)
            stage_outputs = await _stage_outputs(db, req.id)
            pipeline_status = await _pipeline_status(db, req)
            latest_workflow_run = await _latest_workflow_run(db, req.id)
            if latest_workflow_run is not None:
                pipeline_status = {
                    "running": "执行中",
                    "ready_to_archive": "待归档",
                    "archived": "已归档",
                    "failed": "失败",
                }.get(latest_workflow_run.workflow_status, "执行中")
        return cls(
            id=req.id,
            display_id=req.display_id,
            project_id=req.project_id,
            source=req.source,
            title=req.title,
            priority=req.priority,
            status=req.status,
            manager=req.manager,
            test_manager=req.external_test_manager,
            create_date=req.create_date.isoformat(),
            type=getattr(req, "type", None) or "功能需求",
            prd_filename=getattr(req, "prd_filename", None),
            commit_id=getattr(req, "commit_id", None),
            stage_pipeline_ids=stage_pipeline_ids,
            stage_pipeline_names=stage_pipeline_names,
            stage_outputs=stage_outputs,
            pipeline_status=pipeline_status,
            pipeline_id=req.pipeline_id,
            execution_mode=getattr(req, "execution_mode", None),
            pipeline_name=pipeline_name,
            latest_workflow_run_id=(latest_workflow_run.id if latest_workflow_run else None),
            latest_workflow_status=(latest_workflow_run.workflow_status if latest_workflow_run else None),
            latest_workflow_pipeline_id=(latest_workflow_run.pipeline_id if latest_workflow_run else None),
            teamcycle_requirement_id=(
                int(req.external_requirement_id)
                if req.source == "teamcycle"
                and req.external_requirement_id is not None
                else None
            ),
            teamcycle_project_id=(
                int(req.external_project_id)
                if req.source == "teamcycle" and req.external_project_id is not None
                else None
            ),
            version_id=(
                int(req.external_version_id)
                if req.source == "teamcycle" and req.external_version_id is not None
                else None
            ),
            requirement_state=req.external_state,
            status_name=req.external_status_name,
            project_name=(project.name if project is not None else None),
        )


class RequirementStats(BaseModel):
    total: int
    pending: int
    testing: int
    completed: int


class TeamCycleRequirementStats(BaseModel):
    total: int
    by_status: dict[str, int]


class RequirementPageOut(BaseModel):
    records: list[RequirementOut]
    total: int
    page: int
    page_size: Literal[10]
    total_pages: int


def reject_external_requirement_write(req) -> None:
    if req.source == "teamcycle":
        raise HTTPException(409, "TeamCycle 需求为只读数据")


def _reject_external_requirement_create(project: Project) -> None:
    if project.source == "teamcycle":
        raise HTTPException(409, "TeamCycle 需求为只读数据")


async def _refresh_teamcycle_requirements(
    db: AsyncSession,
    project: Project,
    teamcycle: TeamCycleClient,
    *,
    page: int = 1,
    page_size: int = 10,
):
    try:
        result = await teamcycle.list_requirements(
            int(project.external_project_id),
            page=page,
            page_size=page_size,
        )
        records = await teamcycle_sync.sync_requirements(
            db, project, result.records
        )
        return records, result.total
    except TeamCycleUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except TeamCycleBadGateway as exc:
        raise HTTPException(502, str(exc)) from exc
    except teamcycle_sync.TeamCycleSyncConflict as exc:
        raise HTTPException(503, str(exc)) from exc
    except (TypeError, ValueError) as exc:
        raise HTTPException(502, "TeamCycle 上游响应格式异常") from exc


class WorkflowNodeExecuteIn(BaseModel):
    source_refs: list[str] = Field(min_length=1)


class WorkflowReportUpdateIn(BaseModel):
    content: str = Field(min_length=1)


class WorkflowNodeMessageIn(BaseModel):
    content: str = Field(min_length=1)


class WorkflowArchiveIn(BaseModel):
    complete_requirement: bool = False


class RequirementChatMessageIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    content: str = Field(min_length=1, max_length=20_000)
    references: list[str] = Field(default_factory=list, max_length=20)


class RequirementChatMessageOut(BaseModel):
    id: int
    project_id: int
    requirement_id: int
    user_id: int | None
    role: str
    content: str
    skill_key: str | None
    references: list[str] = Field(default_factory=list)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ── Endpoints ───────────────────────────────────────────────────────


@router.get("", response_model=RequirementPageOut)
async def list_requirements(
    pid: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1),
    status: Optional[str] = Query(None),
    q: Optional[str] = Query(None, description="标题模糊搜索关键词"),
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
    teamcycle: TeamCycleClient = Depends(get_teamcycle_client),
):
    """列出项目下需求，支持按状态筛选与标题模糊搜索。"""
    if page_size != 10:
        raise HTTPException(422, "每页条数固定为 10")
    project, _member = ctx
    if project.source == "teamcycle":
        reqs, total = await _refresh_teamcycle_requirements(
            db, project, teamcycle, page=page, page_size=page_size
        )
        if status:
            reqs = [req for req in reqs if req.external_status_name == status]
        if q:
            reqs = [req for req in reqs if q in req.title]
    else:
        reqs, total = await repo.list_requirements_page(
            db,
            project.id,
            page=page,
            page_size=page_size,
            status=status,
            search=q,
        )
    records = [await RequirementOut.from_model(r, db) for r in reqs]
    total_pages = (total + page_size - 1) // page_size if total else 0
    return RequirementPageOut(
        records=records,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("", status_code=201, response_model=RequirementOut)
async def create_requirement(
    pid: int,
    payload: RequirementIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """新建需求。"""
    project, _member = ctx
    _reject_external_requirement_create(project)
    req = await repo.create_requirement(
        db,
        project_id=project.id,
        title=payload.title,
        priority=payload.priority,
        status=payload.status,
        manager=payload.manager,
        type=payload.type,
        prd_filename=payload.prd_filename,
        commit_id=payload.commit_id,
        commit=False,
    )
    await db.refresh(req, attribute_names=["create_date"])
    try:
        workflow_service.ensure_requirement_directory(project, req)
    except (WorkspacePathError, OSError) as exc:
        await db.rollback()
        raise HTTPException(400, str(exc)) from exc
    await db.commit()
    await db.refresh(req)
    return await RequirementOut.from_model(req, db)


@router.get(
    "/stats",
    response_model=RequirementStats | TeamCycleRequirementStats,
)
async def get_stats(
    pid: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
    teamcycle: TeamCycleClient = Depends(get_teamcycle_client),
):
    """需求统计：total / pending / testing / completed。"""
    project, _member = ctx
    if project.source == "teamcycle":
        requirements, _total = await _refresh_teamcycle_requirements(
            db, project, teamcycle
        )
        by_status: dict[str, int] = {}
        for requirement in requirements:
            status_name = requirement.external_status_name or ""
            by_status[status_name] = by_status.get(status_name, 0) + 1
        return TeamCycleRequirementStats(total=len(requirements), by_status=by_status)
    stats = await repo.get_stats(db, project.id)
    return RequirementStats(**stats)


@router.get("/{rid}", response_model=RequirementOut)
async def get_requirement(
    pid: int,
    rid: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """需求详情。rid 不存在返回 404。"""
    project, _member = ctx
    req = await repo.get_requirement(db, project.id, rid)
    if req is None:
        raise HTTPException(404, "需求不存在或已被删除")
    return await RequirementOut.from_model(req, db)


@router.put("/{rid}/execution-mode", response_model=RequirementOut)
async def set_requirement_execution_mode(
    pid: int,
    rid: int,
    payload: RequirementExecutionModeIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        raise HTTPException(404, "需求不存在或已被删除")

    current = requirement.execution_mode
    if current == payload.mode:
        return await RequirementOut.from_model(requirement, db)
    if current is not None and not payload.confirm:
        raise HTTPException(
            409,
            "切换执行方式将删除原执行方式产生的全部数据",
        )

    task_root = resolve_workspace_path(
        settings.workspace_dir,
        workflow_service.requirement_directory_for(project, requirement),
    )
    try:
        if current is not None:
            await db.execute(
                delete(RequirementChatMessage).where(
                    RequirementChatMessage.requirement_id == requirement.id
                )
            )
            runs = list(
                (
                    await db.execute(
                        select(PipelineRun).where(
                            PipelineRun.requirement_id == requirement.id
                        )
                    )
                ).scalars().all()
            )
            for run in runs:
                await db.delete(run)
            requirement.pipeline_id = None
            requirement.stage_pipeline_ids = {}
            requirement.prd_filename = None
            if task_root.exists():
                shutil.rmtree(task_root)
        requirement.execution_mode = payload.mode
        workflow_service.ensure_requirement_directory(project, requirement)
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    await db.refresh(requirement)
    return await RequirementOut.from_model(requirement, db)


@router.get(
    "/{rid}/chat/messages",
    response_model=list[RequirementChatMessageOut],
)
async def get_requirement_chat_messages(
    pid: int,
    rid: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        raise HTTPException(404, "需求不存在或已被删除")
    return await chat_service.list_messages(db, project, requirement)


@router.post(
    "/{rid}/chat/messages",
    status_code=201,
    response_model=list[RequirementChatMessageOut],
)
async def send_requirement_chat_message(
    pid: int,
    rid: int,
    payload: RequirementChatMessageIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        raise HTTPException(404, "需求不存在或已被删除")
    if requirement.execution_mode == "workflow":
        raise HTTPException(
            409,
            "该需求正在使用编排任务流，请先确认切换执行方式",
        )
    if requirement.execution_mode is None:
        requirement.execution_mode = "chat"
    try:
        return list(
            await chat_service.send_message(
                db,
                project,
                requirement,
                member,
                payload.content,
            )
        )
    except chat_service.RequirementChatModelNotConfigured as exc:
        raise HTTPException(400, str(exc)) from exc


def _requirement_chat_sse(event: str, payload: dict) -> str:
    return (
        f"event: {event}\n"
        f"data: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"
    )


@router.post("/{rid}/chat/stream")
async def stream_requirement_chat_message(
    pid: int,
    rid: int,
    payload: RequirementChatMessageIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        raise HTTPException(404, "需求不存在或已被删除")
    if requirement.execution_mode == "workflow":
        raise HTTPException(
            409,
            "该需求正在使用编排任务流，请先确认切换执行方式",
        )
    if await model_repo.get_default(db, project.id) is None:
        raise HTTPException(400, chat_service.NO_DEFAULT_MODEL_DETAIL)

    async def events():
        yield _requirement_chat_sse("start", {"status": "started"})
        try:
            async for event, data in chat_service.stream_message(
                db,
                project,
                requirement,
                member,
                payload.content,
                payload.references,
            ):
                yield _requirement_chat_sse(event, data)
        except (
            WorkspacePathError,
            ReadError,
            UnsupportedFormatError,
            ValueError,
        ) as exc:
            yield _requirement_chat_sse(
                "error", {"detail": str(exc), "retryable": False}
            )
        except Exception:
            yield _requirement_chat_sse(
                "error",
                {"detail": "对话生成失败，请重试", "retryable": True},
            )

    return StreamingResponse(events(), media_type="text/event-stream")


@router.post("/{rid}/chat/upload", status_code=201)
async def upload_requirement_chat_file(
    pid: int,
    rid: int,
    file: UploadFile,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        raise HTTPException(404, "需求不存在或已被删除")
    safe_name = Path(file.filename or "").name
    if not safe_name or safe_name in {".", ".."} or safe_name.startswith("."):
        raise HTTPException(400, "文件名不合法，请重新上传")
    directory = workflow_service.ensure_requirement_directory(project, requirement)
    rel_path = f"{directory}/attachments/{safe_name}"
    destination = resolve_workspace_path(settings.workspace_dir, rel_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(await file.read())
    project_root = (
        settings.workspace_dir
        / workflow_service.project_directory_for(project)
    )
    return {
        "name": safe_name,
        "path": destination.relative_to(project_root).as_posix(),
    }


@router.get("/{rid}/chat/sources")
async def list_requirement_chat_sources(
    pid: int,
    rid: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        raise HTTPException(404, "需求不存在或已被删除")
    return chat_service.list_reference_sources(project, requirement)


@router.get("/{rid}/chat/sources/preview")
async def preview_requirement_chat_source(
    pid: int,
    rid: int,
    path: str = Query(min_length=1),
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        raise HTTPException(404, "需求不存在或已被删除")
    try:
        return chat_service.preview_reference_source(project, requirement, path)
    except (ValueError, WorkspacePathError) as exc:
        raise HTTPException(400, str(exc)) from exc
    except (ReadError, UnsupportedFormatError) as exc:
        raise HTTPException(415, str(exc)) from exc


@router.patch("/{rid}", response_model=RequirementOut)
async def update_requirement(
    pid: int,
    rid: int,
    payload: RequirementUpdate,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """部分更新需求。rid 不存在返回 404。"""
    project, _member = ctx
    existing = await repo.get_requirement(db, project.id, rid)
    if existing is None:
        raise HTTPException(404, "需求不存在或已被删除")
    reject_external_requirement_write(existing)

    next_type = payload.type if payload.type is not None else existing.type
    next_prd = (
        payload.prd_filename
        if "prd_filename" in payload.model_fields_set
        else existing.prd_filename
    )
    next_commit = (
        payload.commit_id
        if "commit_id" in payload.model_fields_set
        else existing.commit_id
    )
    touching_material = bool(
        {"type", "prd_filename", "commit_id"} & payload.model_fields_set
    )
    try:
        normalized_prd, normalized_commit = _normalize_materials(
            next_type,
            next_prd,
            next_commit,
            require_material=touching_material,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    fields = {}
    for name in ("title", "priority", "status", "manager"):
        value = getattr(payload, name)
        if value is not None:
            fields[name] = value
    if touching_material:
        fields["type"] = next_type
        fields["prd_filename"] = normalized_prd
        fields["commit_id"] = normalized_commit

    req = await repo.update_requirement(
        db,
        project.id,
        rid,
        **fields,
    )
    return await RequirementOut.from_model(req, db)


@router.delete("/{rid}", status_code=204)
async def delete_requirement(
    pid: int,
    rid: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """删除需求。rid 不存在也返回 204（幂等，不暴露存在性）。"""
    project, _member = ctx
    existing = await repo.get_requirement(db, project.id, rid)
    if existing is not None:
        reject_external_requirement_write(existing)
    await repo.delete_requirement(db, project.id, rid)
    return None


@router.post("/{rid}/material/upload", status_code=201)
async def upload_requirement_material(
    pid: int,
    rid: int,
    file: UploadFile,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """Store a requirement PRD in its project-isolated workspace directory."""
    project, _member = ctx
    req = await repo.get_requirement(db, project.id, rid)
    if req is None:
        _forbidden()

    safe_name = Path(file.filename or "").name
    if not safe_name or safe_name in {".", ".."} or safe_name.startswith("."):
        raise HTTPException(400, "文件名不合法，请重新上传")
    if Path(safe_name).suffix.lower() not in {".txt", ".md", ".docx", ".pdf"}:
        raise HTTPException(400, "仅支持上传 txt、md、docx、pdf 文档")
    directory = workflow_service.requirement_directory_for(project, req)
    rel_path = f"{directory}/input/{safe_name}"
    try:
        destination = resolve_workspace_path(settings.workspace_dir, rel_path)
    except WorkspacePathError as exc:
        raise HTTPException(400, str(exc)) from exc
    previous_path = req.prd_filename
    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = destination.with_name(f".{destination.name}.{uuid4().hex}.upload")
    staged.write_bytes(await file.read())

    req.prd_filename = rel_path
    try:
        await db.commit()
    except Exception:
        staged.unlink(missing_ok=True)
        await db.rollback()
        raise
    try:
        staged.replace(destination)
    except OSError as exc:
        staged.unlink(missing_ok=True)
        req.prd_filename = previous_path
        await db.commit()
        raise HTTPException(500, "主需求文档替换失败，原文档已保留") from exc
    if previous_path and previous_path != rel_path:
        try:
            previous_file = resolve_workspace_path(
                settings.workspace_dir, previous_path
            )
            previous_file.unlink(missing_ok=True)
        except (WorkspacePathError, OSError) as exc:
            raise HTTPException(
                500,
                "主需求文档已替换，但旧文档清理失败，请联系管理员",
            ) from exc
    return {"filename": safe_name, "path": rel_path}


# ── Helpers ───────────────────────────────────────────────────────────


def _forbidden() -> None:
    raise HTTPException(403, "禁止访问")


async def _stage_pipeline_names(
    db: AsyncSession, stage_pipeline_ids: dict[str, int]
) -> dict[str, str]:
    names: dict[str, str] = {}
    for stage_id, pipeline_id in stage_pipeline_ids.items():
        pl = await db.get(Pipeline, pipeline_id)
        if pl is not None:
            names[stage_id] = pl.name
    return names


async def _stage_outputs(db: AsyncSession, requirement_id: int) -> dict[str, str]:
    result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.requirement_id == requirement_id)
        .order_by(PipelineRun.id.desc())
    )
    runs = list(result.scalars().all())
    if not runs:
        return {}

    latest_batch_id = (runs[0].trigger_context or {}).get("execution_batch_id")
    outputs: dict[str, str] = {}
    for run in runs:
        context = run.trigger_context or {}
        if latest_batch_id and context.get("execution_batch_id") != latest_batch_id:
            continue
        stage_id = context.get("stage_id")
        if not stage_id or stage_id in outputs:
            continue
        output = (run.summary or {}).get("last_node_output")
        if output is None:
            row = await db.execute(
                select(RunResult.output)
                .where(RunResult.run_id == run.id)
                .order_by(RunResult.id.desc())
                .limit(1)
            )
            output = row.scalar_one_or_none()
        if output:
            outputs[stage_id] = output
    return outputs


def _requirement_material(req) -> tuple[str, str | None]:
    if (getattr(req, "type", None) or "功能需求") == "接口需求":
        return "commit_id", getattr(req, "commit_id", None)
    return "prd", getattr(req, "prd_filename", None)


def _resolve_requirement_prd_material(
    *, project_id: int, requirement_id: int, prd_filename: str | None
) -> str | None:
    """Return the workspace path for a PRD, including legacy filename-only rows.

    New uploads already store a project-relative path. Older requirements may
    only contain the original filename, so resolve that name inside the
    requirement's isolated upload directory when the file exists there.
    """
    if not prd_filename:
        return None
    if "/" in prd_filename or "\\" in prd_filename:
        return prd_filename

    legacy_rel = f"projects/{project_id}/requirements/{requirement_id}/{Path(prd_filename).name}"
    try:
        candidate = resolve_workspace_path(settings.workspace_dir, legacy_rel)
    except WorkspacePathError:
        return prd_filename
    return legacy_rel if candidate.is_file() else prd_filename


def _build_requirement_workflow_content(
    *, material_type: str | None, material_value: str | None
) -> str:
    """Build deterministic workflow input from requirement material."""
    if not material_value:
        return ""
    if material_type != "prd":
        return material_value

    try:
        document_text = read_file(settings.workspace_dir, material_value).strip()
    except (ReadError, UnsupportedFormatError, WorkspacePathError, OSError):
        return f"需求文档路径: {material_value}\n文档正文抽取失败，请使用 read 工具读取该路径。"

    return (
        f"需求文档路径: {material_value}\n\n"
        f"以下是需求文档的完整正文：\n\n{document_text}"
    )


async def _pipeline_status(db: AsyncSession, req) -> str:
    stage_pipeline_ids = dict(getattr(req, "stage_pipeline_ids", None) or {})
    if not stage_pipeline_ids:
        return "未配置"

    result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.requirement_id == req.id)
        .order_by(PipelineRun.id.desc())
    )
    runs = list(result.scalars().all())
    if not runs:
        return "待执行"

    latest = runs[0]
    batch_id = (latest.trigger_context or {}).get("execution_batch_id")
    if batch_id:
        relevant = [
            run for run in runs
            if (run.trigger_context or {}).get("execution_batch_id") == batch_id
        ]
    else:
        relevant = [latest]

    if any(run.status in {"pending", "running"} for run in relevant):
        return "执行中"
    for run in relevant:
        totals = (run.summary or {}).get("totals", {})
        if totals.get("fail", 0) or totals.get("error", 0):
            return "失败"
    if all(run.status == "done" for run in relevant):
        return "已完成"
    return "执行中"


async def _latest_workflow_run(
    db: AsyncSession, requirement_id: int
) -> PipelineRun | None:
    result = await db.execute(
        select(PipelineRun)
        .where(
            PipelineRun.requirement_id == requirement_id,
            PipelineRun.workflow_status.is_not(None),
        )
        .order_by(PipelineRun.id.desc())
        .limit(1)
    )
    return result.scalars().first()


async def _build_run_from_pipeline(
    db: AsyncSession,
    *,
    project_id: int,
    requirement_id: int,
    pipeline_id: int,
    trigger_context: dict,
    user_id: int | None = None,
) -> int:
    pl = await pipeline_repo.get_pipeline(db, pipeline_id, project_id)
    if pl is None:
        raise HTTPException(404, "阶段关联的流水线不存在")

    is_conversation = run_repo._is_conversation_pipeline(pl.graph)
    if is_conversation:
        suite = await suite_repo.get_or_create_placeholder(db, project_id)
        suite_id = suite.id
        model_config_ids: list[int] = []
        default_matcher = None
        pipeline_graph = pl.graph
    else:
        ok, reasons = validate_graph(pl.graph)
        if not ok:
            raise HTTPException(400, "画布校验失败：" + "；".join(reasons))
        try:
            parsed = await parse_graph(pl.graph, db, project_id)
        except ValueError as exc:
            msg = str(exc)
            if msg.startswith("非法 default_matcher"):
                raise HTTPException(400, msg) from exc
            _forbidden()
        suite_id = parsed["suite_id"]
        model_config_ids = parsed["model_config_ids"]
        default_matcher = parsed["default_matcher"]
        pipeline_graph = pl.graph

    run = await run_repo.create_run(
        db,
        project_id=project_id,
        pipeline_id=pipeline_id,
        suite_id=suite_id,
        model_config_ids=model_config_ids,
        requirement_id=requirement_id,
        trigger_context=trigger_context,
    )
    await run_repo.create_run_stages(db, run.id, pipeline_graph)

    if not is_conversation:
        asyncio.create_task(
            execute_run(
                run_id=run.id,
                project_id=project_id,
                suite_id=suite_id,
                model_config_ids=model_config_ids,
                default_matcher=default_matcher,
            )
        )
    else:
        asyncio.create_task(
            _execute_requirement_workflow(
                run_id=run.id,
                project_id=project_id,
                graph=pipeline_graph,
                content=_build_requirement_workflow_content(
                    material_type=trigger_context.get("material_type"),
                    material_value=trigger_context.get("material_value"),
                ),
                attachments=(
                    [trigger_context["material_value"]]
                    if trigger_context.get("material_type") == "prd"
                    and trigger_context.get("material_value")
                    else []
                ),
                user_id=user_id,
            )
        )

    return run.id


async def _execute_requirement_workflow(
    *, run_id: int, project_id: int, graph: dict, content: str,
    attachments: list[str] | None = None, user_id: int | None = None,
) -> None:
    """Execute a requirement-bound conversation workflow and persist its last output."""
    async with SessionLocal() as db:
        await run_repo.mark_running(db, run_id)
        config = await model_repo.get_default(db, project_id)
        if config is None:
            await run_repo.mark_done(
                db,
                run_id,
                {"totals": {"pass": 0, "fail": 0, "error": 1, "total": 1},
                 "error": "未配置默认模型"},
            )
            return
        run_row = await db.get(PipelineRun, run_id)
        requirement_id = run_row.requirement_id if run_row is not None else None

        last_output = ""
        error = None
        project = await db.get(Project, project_id)
        if project is None:
            await run_repo.mark_done(
                db,
                run_id,
                {"totals": {"pass": 0, "fail": 0, "error": 1, "total": 1},
                 "error": "项目不存在"},
            )
            return
        project_workspace = (
            settings.workspace_dir
            / workflow_service.project_directory_for(project)
        )
        scoped_attachments: list[str] = []
        for attachment in attachments or []:
            try:
                scoped_attachments.append(
                    resolve_workspace_path(settings.workspace_dir, attachment)
                    .relative_to(project_workspace.resolve())
                    .as_posix()
                )
            except (WorkspacePathError, ValueError):
                continue
        node_skills = {
            node.get("id"): (node.get("data") or {}).get("skill")
            for node in (graph.get("nodes") or [])
            if node.get("id")
        }
        current_invocation_id: str | None = None
        try:
            async for event in execute_workflow(
                content=content,
                nodes=graph.get("nodes") or [],
                edges=graph.get("edges") or [],
                attachments=scoped_attachments,
                model_config=config,
                workspace=project_workspace,
                skills_dir=project_workspace / "Skills",
            ):
                kind = event["kind"]
                if kind == "node_start":
                    node_id = event.get("node_id")
                    skill_name = node_skills.get(node_id)
                    if skill_name:
                        business_key = f"workflow:{run_id}:node:{node_id}"
                        attempt_no = await next_attempt_no(project_id, business_key)
                        current_invocation_id = await start_invocation(
                            SkillInvocationContext(
                                project_id=project_id,
                                skill_name=skill_name,
                                skill_source="project",
                                caller_type="user",
                                invocation_kind="workflow",
                                source_module="requirement_workflow",
                                user_id=user_id,
                                requirement_id=requirement_id,
                                pipeline_run_id=run_id,
                                business_key=business_key,
                                attempt_no=attempt_no,
                            )
                        )
                elif kind == "node_end":
                    if current_invocation_id is not None:
                        await finish_success(current_invocation_id)
                    current_invocation_id = None
                    last_output = event.get("output") or ""
                elif kind == "error":
                    if current_invocation_id is not None:
                        await finish_failure(
                            current_invocation_id,
                            RuntimeError(event.get("detail") or "工作流执行失败"),
                        )
                    current_invocation_id = None
                    error = event.get("detail") or "工作流执行失败"
                    break
        except asyncio.CancelledError as exc:
            if current_invocation_id is not None:
                await finish_cancelled(
                    current_invocation_id,
                    str(exc) or "workflow cancelled",
                )
            raise
        except Exception as exc:
            if current_invocation_id is not None:
                await finish_failure(current_invocation_id, exc)
            error = str(exc)

        await run_repo.mark_done(
            db,
            run_id,
            {
                "last_node_output": last_output,
                "totals": {
                    "pass": 0 if error else 1,
                    "fail": 0,
                    "error": 1 if error else 0,
                    "total": 1,
                },
                **({"error": error} if error else {}),
            },
        )


# ── Single-workflow node execution ───────────────────────────────────


async def _get_scoped_workflow_run(
    db: AsyncSession, *, project_id: int, requirement_id: int, run_id: int,
):
    run = await workflow_service.get_workflow_run(
        db,
        run_id=run_id,
        project_id=project_id,
        requirement_id=requirement_id,
    )
    if run is None:
        _forbidden()
    return run


@router.post("/{rid}/workflow-runs", status_code=201)
async def create_requirement_workflow_run(
    rid: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        _forbidden()
    if requirement.execution_mode == "chat":
        raise HTTPException(
            409,
            "该需求正在使用对话任务流，请先确认切换执行方式",
        )
    if requirement.execution_mode is None:
        requirement.execution_mode = "workflow"
    if requirement.pipeline_id is None:
        raise HTTPException(400, "该需求尚未绑定工作流")
    pipeline = await pipeline_repo.get_pipeline(db, requirement.pipeline_id, project.id)
    if pipeline is None:
        raise HTTPException(400, "绑定的工作流不存在，请重新绑定")
    try:
        run = await workflow_service.create_workflow_run(
            db,
            project_id=project.id,
            requirement=requirement,
            pipeline=pipeline,
            current_username=current_user.username,
        )
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"run_id": run.id, "status": run.workflow_status}


@router.get("/{rid}/workflow-runs/{run_id}")
async def get_requirement_workflow_run(
    rid: int,
    run_id: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    return await workflow_service.serialize_workflow_run(db, run)


@router.post("/{rid}/workflow-runs/{run_id}/start")
async def start_requirement_workflow_run(
    rid: int,
    run_id: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    try:
        await workflow_service.start_workflow_run(db, run=run, current_username=current_user.username)
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc
    return await workflow_service.serialize_workflow_run(db, run)


@router.get("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/messages")
async def list_requirement_workflow_node_messages(
    rid: int,
    run_id: int,
    node_id: str,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    return await workflow_service.list_node_messages(db, node)


@router.post("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/messages")
async def create_requirement_workflow_node_message(
    rid: int,
    run_id: int,
    node_id: str,
    payload: WorkflowNodeMessageIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    try:
        await workflow_service.send_node_message(
            db, run=run, node=node, content=payload.content
        )
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc
    return await workflow_service.serialize_workflow_run(db, run)


@router.post("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/messages/stream")
async def stream_requirement_workflow_node_message(
    rid: int,
    run_id: int,
    node_id: str,
    payload: WorkflowNodeMessageIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    try:
        event_queue = await workflow_service.send_node_message(
            db, run=run, node=node, content=payload.content, stream=True
        )
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc

    async def events():
        yield _requirement_chat_sse("start", {"status": "started"})
        while True:
            event = await event_queue.get()
            kind = event.pop("kind")
            if kind == "terminal":
                break
            yield _requirement_chat_sse(kind, event)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{rid}/workflow-runs/{run_id}/messages/{message_id}/accept")
async def accept_requirement_workflow_node_message(
    rid: int,
    run_id: int,
    message_id: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    message = await db.get(WorkflowNodeMessage, message_id)
    if message is None:
        raise HTTPException(404, "待采纳的节点回复不存在")
    node = await db.get(WorkflowNodeRun, message.node_run_id)
    if node is None or node.run_id != run.id:
        _forbidden()
    try:
        await workflow_service.accept_node_message(
            db, node=node, message_id=message_id
        )
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc
    return await workflow_service.serialize_workflow_run(db, run)


@router.post("/{rid}/workflow-runs/{run_id}/messages/{message_id}/regenerate")
async def regenerate_requirement_workflow_node_message(
    rid: int,
    run_id: int,
    message_id: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    message = await db.get(WorkflowNodeMessage, message_id)
    if message is None:
        _forbidden()
    node = await db.get(WorkflowNodeRun, message.node_run_id)
    if node is None or node.run_id != run.id:
        _forbidden()
    try:
        await workflow_service.regenerate_node_message(
            db, run=run, node=node, message_id=message_id
        )
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc
    return await workflow_service.serialize_workflow_run(db, run)


@router.post("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/execute")
async def execute_requirement_workflow_node(
    rid: int,
    run_id: int,
    node_id: str,
    payload: WorkflowNodeExecuteIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    try:
        await workflow_service.start_node(
            db, run=run, node=node, source_refs=payload.source_refs,
            current_username=current_user.username,
        )
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc
    return await workflow_service.serialize_workflow_run(db, run)


async def _get_workflow_node_document(
    db: AsyncSession, *, node: WorkflowNodeRun, document_id: int,
) -> WorkflowNodeDocument:
    document = await db.get(WorkflowNodeDocument, document_id)
    if document is None or document.node_run_id != node.id:
        _forbidden()
    return document


@router.get("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/documents")
async def list_requirement_workflow_node_documents(
    rid: int,
    run_id: int,
    node_id: str,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    return await workflow_service.list_node_documents(db, run=run, node=node)


@router.get("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/documents/{document_id}/preview")
async def preview_requirement_workflow_node_document(
    rid: int,
    run_id: int,
    node_id: str,
    document_id: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    document = await _get_workflow_node_document(db, node=node, document_id=document_id)
    if Path(document.filename).suffix.lower() not in {".md", ".markdown", ".txt", ".json", ".csv", ".log", ".yaml", ".yml"}:
        raise HTTPException(415, "该文件格式暂不支持在线预览")
    try:
        source = resolve_workspace_path(settings.workspace_dir, document.path)
        content = source.read_text(encoding="utf-8")
    except (WorkspacePathError, OSError, UnicodeDecodeError) as exc:
        raise HTTPException(404, "关联文档不存在或无法读取") from exc
    return {"id": document.id, "filename": document.filename, "content": content}


@router.get("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/documents/{document_id}/download")
async def download_requirement_workflow_node_document(
    rid: int,
    run_id: int,
    node_id: str,
    document_id: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    document = await _get_workflow_node_document(db, node=node, document_id=document_id)
    try:
        source = resolve_workspace_path(settings.workspace_dir, document.path)
        body = source.read_bytes()
    except (WorkspacePathError, OSError) as exc:
        raise HTTPException(404, "关联文档不存在") from exc
    quoted_filename = quote(document.filename)
    media_type = mimetypes.guess_type(document.filename)[0] or "application/octet-stream"
    return StreamingResponse(
        BytesIO(body),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quoted_filename}"},
    )


@router.patch("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/report")
async def update_requirement_workflow_report(
    rid: int,
    run_id: int,
    node_id: str,
    payload: WorkflowReportUpdateIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    try:
        await workflow_service.save_report(db, node, payload.content)
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc
    await db.refresh(run)
    return await workflow_service.serialize_workflow_run(db, run)


@router.post("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/approve")
async def approve_requirement_workflow_node(
    rid: int,
    run_id: int,
    node_id: str,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    try:
        await workflow_service.approve_node(db, run=run, node=node)
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc
    await db.refresh(run)
    return await workflow_service.serialize_workflow_run(db, run)


@router.post("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/regenerate")
async def regenerate_requirement_workflow_node(
    rid: int,
    run_id: int,
    node_id: str,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    try:
        await workflow_service.regenerate_node(db, run=run, node=node)
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc
    await db.refresh(run)
    return await workflow_service.serialize_workflow_run(db, run)


def _report_download_filename(title: str, node_name: str, run_id: int, ext: str) -> str:
    raw = f"{title}-{node_name}-运行{run_id}"
    safe = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", raw).strip(" .-")
    return f"{safe or '工作流报告'}.{ext}"


def _report_docx(title: str, node_name: str, content: str) -> BytesIO:
    from docx import Document

    document = Document()
    document.add_heading(title, level=1)
    document.add_heading(node_name, level=2)
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("### "):
            document.add_heading(stripped[4:], level=3)
        elif stripped.startswith("## "):
            document.add_heading(stripped[3:], level=2)
        elif stripped.startswith("# "):
            document.add_heading(stripped[2:], level=1)
        elif stripped.startswith(("- ", "* ")):
            document.add_paragraph(stripped[2:], style="List Bullet")
        else:
            document.add_paragraph(line)
    buffer = BytesIO()
    document.save(buffer)
    buffer.seek(0)
    return buffer


async def _downloadable_report_content(
    db: AsyncSession, node: WorkflowNodeRun,
) -> str:
    content = (node.report_content or "").strip()
    if content:
        return content
    result = await db.execute(select(WorkflowNodeDocument).where(
        WorkflowNodeDocument.node_run_id == node.id,
        WorkflowNodeDocument.category == "report",
    ).order_by(WorkflowNodeDocument.id.desc()))
    for document in result.scalars().all():
        suffix = Path(document.filename).suffix.lower()
        if suffix not in {".md", ".markdown", ".txt"}:
            continue
        try:
            return read_file(settings.workspace_dir, document.path).strip()
        except (ReadError, UnsupportedFormatError, WorkspacePathError, OSError):
            continue
    return ""


@router.get("/{rid}/workflow-runs/{run_id}/nodes/{node_id}/download")
async def download_requirement_workflow_report(
    rid: int,
    run_id: int,
    node_id: str,
    format: str = Query("md", pattern="^(md|txt|docx|xmind)$"),
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, _member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        _forbidden()
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    node = await workflow_service.get_workflow_node(db, run.id, node_id)
    if node is None:
        raise HTTPException(404, "工作流节点不存在")
    content = await _downloadable_report_content(db, node)
    if not content:
        raise HTTPException(409, "当前节点尚未生成可下载的报告")

    display = await workflow_service.serialize_workflow_run(db, run)
    display_node = next(
        item for item in display["nodes"] if item["node_id"] == node_id
    )
    filename = _report_download_filename(
        requirement.title, display_node["node_name"], run.id, format
    )
    disposition = (
        f"attachment; filename=\"workflow-report.{format}\"; "
        f"filename*=UTF-8''{quote(filename)}"
    )
    headers = {"Content-Disposition": disposition}
    if format == "docx":
        body = _report_docx(requirement.title, display_node["node_name"], content)
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif format == "xmind":
        body = BytesIO(markdown_to_xmind(content, title=display_node["node_name"]))
        media_type = "application/vnd.xmind.workbook"
    else:
        body = BytesIO(content.encode("utf-8"))
        media_type = "text/markdown; charset=utf-8" if format == "md" else "text/plain; charset=utf-8"
    return StreamingResponse(body, media_type=media_type, headers=headers)


@router.post("/{rid}/workflow-runs/{run_id}/archive")
async def archive_requirement_workflow_run(
    rid: int,
    run_id: int,
    payload: WorkflowArchiveIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    project, member = ctx
    requirement = await repo.get_requirement(db, project.id, rid)
    if requirement is None:
        _forbidden()
    user = await db.get(User, member.user_id)
    if user is None:
        _forbidden()
    run = await _get_scoped_workflow_run(
        db, project_id=project.id, requirement_id=rid, run_id=run_id
    )
    try:
        await workflow_service.archive_run(
            db,
            run=run,
            requirement=requirement,
            project=project,
            user=user,
            complete_requirement=payload.complete_requirement,
        )
    except workflow_service.WorkflowStateError as exc:
        raise HTTPException(409, str(exc)) from exc
    except workflow_service.GitArchiveError as exc:
        raise HTTPException(409, str(exc)) from exc
    await db.refresh(run)
    return await workflow_service.serialize_workflow_run(db, run)


# ── Pipeline 绑定 / 解绑 ──────────────────────────────────────────────


@router.put("/{rid}/pipeline", response_model=RequirementOut)
async def bind_requirement_pipeline(
    pid: int,
    rid: int,
    payload: RequirementBindPipeline,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """绑定/更换 Requirement 的 Pipeline。

    - Pipeline 必须属同一 project（跨项目 → 403 抗枚举）
    - Pipeline 不存在 → 404
    - Requirement 不存在/属他项目 → 403（repo 层 project 过滤）
    """
    project, _member = ctx
    req = await repo.get_requirement(db, project.id, rid)
    if req is None:
        _forbidden()
    if req.execution_mode == "chat":
        raise HTTPException(
            409,
            "该需求正在使用对话任务流，请先确认切换执行方式",
        )

    pl = await pipeline_repo.get_pipeline(db, payload.pipeline_id, project.id)
    if pl is None:
        raise HTTPException(404, "流水线不存在")

    req.pipeline_id = payload.pipeline_id
    req.execution_mode = "workflow"
    try:
        workflow_service.ensure_requirement_flow_directories(project, req)
        workflow_service.ensure_bound_pipeline_node_directories(project, req, pl)
    except workflow_service.WorkflowStateError as exc:
        await db.rollback()
        raise HTTPException(409, str(exc)) from exc
    except (WorkspacePathError, OSError) as exc:
        await db.rollback()
        raise HTTPException(500, "需求工作流目录创建失败") from exc
    await db.commit()
    await db.refresh(req)
    return await RequirementOut.from_model(req, db=db)


@router.delete("/{rid}/pipeline", status_code=204)
async def unbind_requirement_pipeline(
    pid: int,
    rid: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """解绑 Requirement 的 Pipeline（幂等：已解绑也返回 204）。"""
    project, _member = ctx
    req = await repo.get_requirement(db, project.id, rid)
    if req is None:
        _forbidden()

    req.pipeline_id = None
    await db.commit()
    return None


# ── 阶段 Pipeline 关联 / 执行 ─────────────────────────────────────────


@router.put("/{rid}/stage-pipelines", response_model=RequirementOut)
async def save_requirement_stage_pipelines(
    pid: int,
    rid: int,
    payload: RequirementStagePipelinesIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """保存 Requirement 的五阶段 Pipeline 关联。"""
    project, _member = ctx
    req = await repo.get_requirement(db, project.id, rid)
    if req is None:
        _forbidden()
    if req.execution_mode == "chat":
        raise HTTPException(
            409,
            "该需求正在使用对话任务流，请先确认切换执行方式",
        )

    for pipeline_id in payload.stage_pipeline_ids.values():
        pl = await pipeline_repo.get_pipeline(db, pipeline_id, project.id)
        if pl is None:
            raise HTTPException(404, "流水线不存在")

    req.stage_pipeline_ids = dict(payload.stage_pipeline_ids)
    req.execution_mode = "workflow"
    await db.commit()
    await db.refresh(req)
    return await RequirementOut.from_model(req, db=db)


@router.post("/{rid}/execute", status_code=201, response_model=RequirementExecuteOut)
async def execute_requirement_stage_pipelines(
    pid: int,
    rid: int,
    payload: RequirementExecuteIn,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """执行需求已关联阶段的流水线；未关联阶段可在确认后跳过。"""
    project, _member = ctx
    req = await repo.get_requirement(db, project.id, rid)
    if req is None:
        _forbidden()
    if req.execution_mode == "chat":
        raise HTTPException(
            409,
            "该需求正在使用对话任务流，请先确认切换执行方式",
        )
    if req.execution_mode is None:
        req.execution_mode = "workflow"

    stage_pipeline_ids = dict(req.stage_pipeline_ids or {})
    if not stage_pipeline_ids:
        raise HTTPException(400, "该需求没有关联任何阶段流水线")

    missing = [
        stage_id
        for stage_id, _name in PIPELINE_STAGE_DEFS
        if stage_id not in stage_pipeline_ids
    ]
    if missing and not payload.skip_missing:
        missing_names = "、".join(PIPELINE_STAGE_NAMES[s] for s in missing)
        raise HTTPException(400, f"以下阶段未关联流水线：{missing_names}")

    material_type, material_value = _requirement_material(req)
    if material_type == "prd":
        material_value = _resolve_requirement_prd_material(
            project_id=project.id,
            requirement_id=req.id,
            prd_filename=material_value,
        )
    execution_batch_id = uuid4().hex
    run_ids: list[int] = []
    executed_stages: list[str] = []

    for stage_id, stage_name in PIPELINE_STAGE_DEFS:
        pipeline_id = stage_pipeline_ids.get(stage_id)
        if pipeline_id is None:
            continue
        trigger_context = {
            "source": "requirement",
            "requirement_id": req.id,
            "execution_batch_id": execution_batch_id,
            "stage_id": stage_id,
            "stage_name": stage_name,
            "material_type": material_type,
            "material_value": material_value,
        }
        run_id = await _build_run_from_pipeline(
            db,
            project_id=project.id,
            requirement_id=req.id,
            pipeline_id=pipeline_id,
            trigger_context=trigger_context,
            user_id=_member.user_id,
        )
        run_ids.append(run_id)
        executed_stages.append(stage_id)

    if not run_ids:
        raise HTTPException(400, "没有可执行的阶段流水线")

    return RequirementExecuteOut(
        run_ids=run_ids,
        executed_stages=executed_stages,
        skipped_stages=missing,
        status="pending",
    )


# ── 需求 Run 历史 ──────────────────────────────────────────────────────


class RequirementRunOut(BaseModel):
    id: int
    status: str
    workflow_status: str | None
    summary: dict | None
    pipeline_name: str | None
    started_at: datetime | None
    finished_at: datetime | None

    @classmethod
    async def from_model(cls, run: PipelineRun, db) -> "RequirementRunOut":
        pipeline_name = None
        if run.pipeline_id is not None:
            pl = await db.get(Pipeline, run.pipeline_id)
            pipeline_name = pl.name if pl is not None else None
        return cls(
            id=run.id,
            status=run.status,
            workflow_status=run.workflow_status,
            summary=dict(run.summary or {}),
            pipeline_name=pipeline_name,
            started_at=run.started_at,
            finished_at=run.finished_at,
        )


class RequirementStageReportOut(BaseModel):
    run_id: int
    stage_id: str
    stage_name: str
    pipeline_id: int | None
    pipeline_name: str | None
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    summary: dict
    output: str | None
    results: list[dict]


class RequirementRunBatchOut(BaseModel):
    batch_id: str
    started_at: datetime | None
    status: str
    stages: dict[str, RequirementStageReportOut]


@router.get("/{rid}/run-batches", response_model=list[RequirementRunBatchOut])
async def get_requirement_run_batches(
    pid: int,
    rid: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """Return all requirement executions grouped into overall execution batches."""
    project, _member = ctx
    req = await repo.get_requirement(db, project.id, rid)
    if req is None:
        _forbidden()

    rows = await db.execute(
        select(PipelineRun)
        .where(
            PipelineRun.requirement_id == rid,
            PipelineRun.project_id == project.id,
            PipelineRun.workflow_status.is_(None),
        )
        .order_by(PipelineRun.id.desc())
    )
    grouped: dict[str, list[PipelineRun]] = {}
    for run in rows.scalars().all():
        context = run.trigger_context or {}
        batch_id = context.get("execution_batch_id") or f"legacy-{run.id}"
        grouped.setdefault(batch_id, []).append(run)

    batches: list[RequirementRunBatchOut] = []
    for batch_id, runs in grouped.items():
        stages: dict[str, RequirementStageReportOut] = {}
        for run in runs:
            context = run.trigger_context or {}
            stage_id = context.get("stage_id") or "execute"
            if stage_id in stages:
                continue
            pipeline = await db.get(Pipeline, run.pipeline_id) if run.pipeline_id else None
            result_rows = await run_repo.list_results(db, run.id)
            result_items = [
                {
                    "id": item.id,
                    "case_name": item.case_name,
                    "model_label": item.model_label,
                    "status": item.status,
                    "output": item.output,
                    "error": item.error,
                }
                for item in result_rows
            ]
            output = (run.summary or {}).get("last_node_output")
            if output is None and result_items:
                output = result_items[-1]["output"]
            stages[stage_id] = RequirementStageReportOut(
                run_id=run.id,
                stage_id=stage_id,
                stage_name=context.get("stage_name") or PIPELINE_STAGE_NAMES.get(stage_id, stage_id),
                pipeline_id=run.pipeline_id,
                pipeline_name=pipeline.name if pipeline else None,
                status=run.status,
                started_at=run.started_at,
                finished_at=run.finished_at,
                summary=dict(run.summary or {}),
                output=output,
                results=result_items,
            )
        statuses = [stage.status for stage in stages.values()]
        batch_status = "done"
        if any(status in {"pending", "running"} for status in statuses):
            batch_status = "running"
        elif any((stage.summary.get("totals") or {}).get("error", 0) for stage in stages.values()):
            batch_status = "failed"
        batches.append(
            RequirementRunBatchOut(
                batch_id=batch_id,
                started_at=max((run.started_at for run in runs if run.started_at), default=None),
                status=batch_status,
                stages=stages,
            )
        )
    return batches


@router.get("/{rid}/runs", response_model=list[RequirementRunOut])
async def get_requirement_runs(
    pid: int,
    rid: int,
    ctx: tuple[Project, object] = Depends(require_project_member()),
    db: AsyncSession = Depends(get_session),
):
    """列出需求关联的所有 PipelineRun，按 started_at 倒序（最新在前）。"""
    project, _member = ctx
    req = await repo.get_requirement(db, project.id, rid)
    if req is None:
        _forbidden()

    result = await db.execute(
        select(PipelineRun)
        .where(
            PipelineRun.requirement_id == rid,
            PipelineRun.project_id == project.id,
        )
        .order_by(PipelineRun.started_at.desc())
    )
    runs = list(result.scalars().all())
    return [await RequirementRunOut.from_model(r, db=db) for r in runs]
