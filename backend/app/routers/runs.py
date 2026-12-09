"""PipelineRun / RunResult HTTP API（Task 3.2 + Task 4.2 画布触发）。

设计要点（对齐 Design Doc §8 runs、§7 画布、test-evaluation spec、RBAC spec）：

  - **prefix**：``/api/projects/{pid}/runs``（run 资源挂在 project 作用域下）。
  - **鉴权**：所有路由 ``Depends(require_project_member())``（member+）。抗枚举 403：
    非成员 / 跨项目 / 项目不存在 / 资源不存在 → 同一 ``HTTPException(403, "禁止访问")``，
    与 suites / projects / configs 现有行为一致，不泄露 run / suite / config 存在性。
  - **两种触发形态互斥**（Task 4.2）：
      * inline：``{suite_id, model_config_ids}``——直接指定；
      * 画布：``{pipeline_id}``——从画布图解析出 suite/model_config_ids/matcher。
    二选一（``model_validator`` 校验，违例 → 422）。inline 形态保持向后兼容
    （Task 3.2 既有测试不破）。
  - **inline 触发**：suite / 各 model_config 须属本 project（跨项目 → 403 抗枚举，
    不区分「不存在」与「属他项目」）；空 model_config_ids → 422（Pydantic min_length=1）。
    建 ``PipelineRun(status=pending)`` commit → ``asyncio.create_task(execute_run(...))``
    派发后台协程 → **立即返回** ``{run_id, status:"pending"}``。
  - **画布触发**（Task 4.2）：``pipeline_id`` → ``get_pipeline`` 取 graph →
    ``validate_graph``（不通过 → 400 + reasons，不启动 run）→ ``parse_graph``（跨项目
    ref → 抗枚举 403；非法 default_matcher → 400）→ 建 PipelineRun(pipeline_id, suite_id,
    model_config_ids) commit → ``asyncio.create_task(execute_run(..., default_matcher))``
    → 返回 ``{run_id, status:"pending"}``。rule 节点 default_matcher 透传 execute_run，
    用例显式 matcher 优先（execute_run 内部已实现优先级）。
  - **后台执行**：``execute_run`` 自带独立 DB session（延迟导入 SessionLocal），
    逐格 provider.complete + evaluator.judge，写 RunResult + summary，置 done。
    本路由只负责派发，不在请求内 await 整个 run。
  - **轮询**：``GET /runs/{rid}`` 返回 ``{id, status, suite_id, model_config_ids,
    pipeline_id, started_at, finished_at, summary, results}``；前端 ~1.5s 轮询。
  - **列表轻量**：``GET /runs`` 仅 ``[{id, status, started_at, finished_at}]``，
    不回 results / summary（避免大矩阵撑大列表响应）。
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.core import AgentCore
from app.config import settings
from app.db import session as db_session
from app.db.models import Message, PipelineRun, Project, ProjectMember, RunResult, RunStage, Session
from app.db.session import get_session
from app.deps import require_project_member
from app.services import model_repository as model_repo
from app.services import pipeline_repository as pipeline_repo
from app.services import requirement_repository as req_repo
from app.services import requirement_workflow_service as workflow_service
from app.services import run_repository as run_repo
from app.services import session_repository as srepo
from app.services import suite_repository as suite_repo
from app.services.canvas import parse_graph, validate_graph
from app.services.provider import get_client
from app.services.run_executor import execute_run
from app.services.skill_engine import discover_skills
from app.services.skill_usage_service import (
    SkillInvocationContext,
    finish_cancelled,
    finish_failure,
    finish_success,
    next_attempt_no,
    start_invocation,
)
from app.services.workflow_executor import execute_workflow

# 对话型节点类型 — 与 pipelines.py CONVERSATION_NODE_TYPES 保持一致
_CONVERSATION_TYPES = {
    "analyze", "design", "execute", "evaluate", "archive",
    "review", "notify", "handoff",
    "requirement-analysis", "plan-design", "case-design",
    "architecture-diagram", "test-scope-analysis", "test-plan-generation",
    "case-deduplication", "case-generation", "adoption-statistics", "upload-rongzhi-chain",
    "code-analysis", "test-execution", "regression-test",
    "defect-submit", "report-gen",
}


def _is_conversation_graph(graph: dict | None) -> bool:
    """检测 graph 是否包含对话型节点。"""
    if not graph or not isinstance(graph, dict):
        return False
    nodes = graph.get("nodes", [])
    if not isinstance(nodes, list):
        return False
    return any(
        isinstance(n, dict) and n.get("type") in _CONVERSATION_TYPES
        for n in nodes
    )

router = APIRouter(prefix="/api/projects/{pid}/runs", tags=["runs"])


# ============================ Pydantic 模型 ============================


class RunTriggerIn(BaseModel):
    """触发 run 的 body：inline 形态或画布形态（二选一互斥）。

    - inline：``suite_id`` + ``model_config_ids``（≥1 个），向后兼容 Task 3.2；
    - 画布：``pipeline_id``，从画布图解析出 suite/model_config_ids/default_matcher。

    ``model_validator`` 保证两种形态互斥且至少给一种：违例 → 422。
    """

    suite_id: int | None = None
    model_config_ids: list[int] | None = Field(default=None, min_length=1)
    pipeline_id: int | None = None
    requirement_id: int | None = None

    @model_validator(mode="after")
    def _mutually_exclusive_form(self) -> "RunTriggerIn":
        has_inline = self.suite_id is not None or self.model_config_ids is not None
        has_canvas = self.pipeline_id is not None
        has_requirement = self.requirement_id is not None
        if has_requirement and not has_inline and not has_canvas:
            return self
        if has_requirement and has_canvas and not has_inline:
            return self
        if has_requirement and (has_inline or (has_inline and has_canvas)):
            raise ValueError("需求触发与直接指定测试集/画布不能同时使用")
        if has_inline and has_canvas:
            raise ValueError("画布触发和直接触发只能二选一")
        if not has_inline and not has_canvas and not has_requirement:
            raise ValueError("请选择从画布触发、直接指定测试集与模型、或从需求触发")
        if has_inline and (self.suite_id is None or self.model_config_ids is None):
            raise ValueError("直接触发需要同时指定测试集与模型")
        return self


class RunTriggerOut(BaseModel):
    run_id: int
    status: str


class ResultOut(BaseModel):
    """单格 RunResult 序列化。自包含快照（case + model_label + 状态）。"""

    id: int
    case_name: str
    prompt: str
    expected: str
    matcher: str
    matcher_params: dict
    model_label: str
    status: str
    output: str
    duration_ms: int
    error: str | None

    @classmethod
    def from_model(cls, r: RunResult) -> "ResultOut":
        return cls(
            id=r.id, case_name=r.case_name, prompt=r.prompt, expected=r.expected,
            matcher=r.matcher, matcher_params=r.matcher_params or {},
            model_label=r.model_label, status=r.status, output=r.output,
            duration_ms=r.duration_ms, error=r.error,
        )


class RunDetailOut(BaseModel):
    """GET /runs/{rid} 详情：状态 + 结果矩阵 + summary。"""

    id: int
    status: str
    suite_id: int
    model_config_ids: list[int]
    pipeline_id: int | None
    requirement_id: int | None = None
    started_at: datetime
    finished_at: datetime | None
    summary: dict
    results: list[ResultOut]

    @classmethod
    def from_model(cls, run, results: list[RunResult]) -> "RunDetailOut":
        return cls(
            id=run.id, status=run.status, suite_id=run.suite_id,
            model_config_ids=list(run.model_config_ids or []),
            pipeline_id=run.pipeline_id,
            requirement_id=run.requirement_id,
            started_at=run.started_at, finished_at=run.finished_at,
            summary=dict(run.summary or {}),
            results=[ResultOut.from_model(r) for r in results],
        )


class RunListItemOut(BaseModel):
    """GET /runs 列表项：轻量摘要，不含 results/summary。"""

    id: int
    status: str
    suite_id: int
    started_at: datetime
    finished_at: datetime | None

    @classmethod
    def from_model(cls, run) -> "RunListItemOut":
        return cls(
            id=run.id, status=run.status, suite_id=run.suite_id,
            started_at=run.started_at, finished_at=run.finished_at,
        )


class RunStageOut(BaseModel):
    """单条阶段记录序列化：id, stage_name, status, started_at, finished_at, log, artifacts。"""

    id: int
    stage_name: str
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    log: str | None
    artifacts: dict

    @classmethod
    def from_model(cls, s) -> "RunStageOut":
        return cls(
            id=s.id, stage_name=s.stage_name, status=s.status,
            started_at=s.started_at, finished_at=s.finished_at,
            log=s.log, artifacts=dict(s.artifacts or {}),
        )


class RunStagesOut(BaseModel):
    """GET /runs/{rid}/stages 响应：run_id + 阶段列表。"""

    run_id: int
    stages: list[RunStageOut]


# ============================ 内部辅助 ============================


def _forbidden() -> None:
    """统一抗枚举 403：非成员/跨项目/不存在不可区分。"""
    raise HTTPException(403, "禁止访问")


# ============================ 路由 ============================


@router.post("", status_code=201, response_model=RunTriggerOut)
async def trigger_run(
    payload: RunTriggerIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """触发 run：inline ``{suite_id, model_config_ids}`` 或画布 ``{pipeline_id}``。

    **两种形态经 ``RunTriggerIn.model_validator`` 互斥校验**（违例 → 422）。

    **inline 形态**（向后兼容 Task 3.2）：
      - suite_id 属本 project（``suite_repo.get_suite`` None → 403）；
      - 每个 model_config_id 属本 project（任一 None → 403）。

    **画布形态**（Task 4.2）：
      - ``get_pipeline`` None → 403 抗枚举（不区分「不存在」与「属他项目」）；
      - ``validate_graph`` 不通过 → 400 + reasons（画布结构错误，客户端可修）；
      - ``parse_graph`` 跨项目 ref → 抗枚举 403（ValueError 转 403，与 inline 一致）；
        非法 default_matcher → 400（ValueError 转 400，属客户端输入错误）。

    两种形态都建 ``PipelineRun(status=pending)`` commit →
    ``asyncio.create_task(execute_run(...))`` 后台派发 → 立即返回
    ``{run_id, status:"pending"}``。画布形态把 default_matcher 透传 execute_run
    （用例显式 matcher 优先，execute_run 内部已实现 ``c.matcher or default_matcher or "exact"``）。
    """
    project, _member = ctx

    # ---- 需求触发路径：从 Requirement 解析 pipeline_id ----
    if payload.requirement_id is not None:
        req = await req_repo.get_requirement(db, project.id, payload.requirement_id)
        if req is None:
            _forbidden()  # 需求不存在/属他项目 → 403 抗枚举

        if payload.pipeline_id is not None:
            # 显式传入 pipeline_id（需求方指定覆盖），验证归属后使用
            pl = await pipeline_repo.get_pipeline(db, payload.pipeline_id, project.id)
            if pl is None:
                _forbidden()
            pipeline_id = payload.pipeline_id
        else:
            # 从 Requirement 读取绑定
            if req.pipeline_id is None:
                raise HTTPException(400, "该需求未绑定流水线，请先绑定")
            pipeline_id = req.pipeline_id

        # 解析 pipeline graph
        pl = await pipeline_repo.get_pipeline(db, pipeline_id, project.id)
        if pl is None:
            _forbidden()

        ok, reasons = validate_graph(pl.graph)
        if not ok:
            raise HTTPException(400, "画布校验失败：" + "；".join(reasons))

        try:
            parsed = await parse_graph(pl.graph, db, project.id)
        except ValueError as e:
            msg = str(e)
            if msg.startswith("非法 default_matcher"):
                raise HTTPException(400, msg)
            _forbidden()

        suite_id = parsed["suite_id"]
        model_config_ids = parsed["model_config_ids"]
        default_matcher = parsed["default_matcher"]

        # 建 run，传入 requirement_id
        run = await run_repo.create_run(
            db,
            project_id=project.id,
            pipeline_id=pipeline_id,
            suite_id=suite_id,
            model_config_ids=model_config_ids,
            requirement_id=req.id,
        )

        # 创建阶段记录（对话型按 graph nodes → 评测型按默认 5 阶段）
        await run_repo.create_run_stages(db, run.id, pl.graph if pl else None)

        asyncio.create_task(
            execute_run(
                run_id=run.id,
                project_id=project.id,
                suite_id=suite_id,
                model_config_ids=model_config_ids,
                default_matcher=default_matcher,
            )
        )

        return RunTriggerOut(run_id=run.id, status="pending")

    # ---- 原有画布/inline 形态（不变） ----
    default_matcher: str | None = None
    pipeline_id: int | None = None
    pipeline_graph: dict | None = None  # 对话型流水线 stage 创建用

    if payload.pipeline_id is not None:
        # 画布形态
        pipeline_id = payload.pipeline_id
        pl = await pipeline_repo.get_pipeline(db, pipeline_id, project.id)
        if pl is None:
            _forbidden()  # 抗枚举：不存在 / 属他项目 / 非成员不可区分

        pipeline_graph = pl.graph  # 保存 graph 用于 stage 创建
        is_conversation = _is_conversation_graph(pl.graph)

        if is_conversation:
            # ---- 对话型流水线：跳过画布校验，创建占位 suite ----
            suite = await suite_repo.get_or_create_placeholder(db, project.id)
            suite_id = suite.id
            model_config_ids = []
            default_matcher = None
        else:
            # 画布结构校验（不查 DB，纯图拓扑）→ 不通过 400，不启动 run
            ok, reasons = validate_graph(pl.graph)
            if not ok:
                raise HTTPException(400, "画布校验失败：" + "；".join(reasons))

            # 解析图 + 跨项目 ref 归属校验（查 DB）→ ValueError 转抗枚举 403 / 400
            try:
                parsed = await parse_graph(pl.graph, db, project.id)
            except ValueError as e:
                msg = str(e)
                if msg.startswith("非法 default_matcher"):
                    # 客户端输入错误（rule 节点配了非法 matcher）→ 400
                    raise HTTPException(400, msg)
                # 跨项目/不存在 ref → 抗枚举 403（不区分「不存在」与「属他项目」）
                _forbidden()
            suite_id = parsed["suite_id"]
            model_config_ids = parsed["model_config_ids"]
            default_matcher = parsed["default_matcher"]
    else:
        # inline 形态（payload.model_validator 已保证 suite_id + model_config_ids 都在）
        is_conversation = False
        suite_id = payload.suite_id
        model_config_ids = payload.model_config_ids

        # suite project 作用域校验（抗枚举，None 与「属他项目」不可区分）
        suite = await suite_repo.get_suite(db, suite_id, project.id)
        if suite is None:
            _forbidden()
        suite_id = suite.id

        # 逐个 model_config project 作用域校验：任一不属于本 project → 403 抗枚举
        # （不区分「不存在」与「属他项目」，避免泄露他项目 config 存在性）
        for cid in model_config_ids:
            cfg = await model_repo.get_config(db, cid, project.id)
            if cfg is None:
                _forbidden()

    # ---- 建 run（pending）commit；run_executor 内部用独立 session 接管状态流转 ----
    run = await run_repo.create_run(
        db,
        project_id=project.id,
        pipeline_id=pipeline_id,
        suite_id=suite_id,
        model_config_ids=model_config_ids,
    )

    # 创建阶段记录（对话型按 graph nodes → 评测型按默认 5 阶段）
    await run_repo.create_run_stages(db, run.id, pipeline_graph)

    # 对话型流水线不启动后台执行（交互驱动）；评测型才派发 execute_run
    if not is_conversation:
        asyncio.create_task(
            execute_run(
                run_id=run.id,
                project_id=project.id,
                suite_id=suite_id,
                model_config_ids=model_config_ids,
                default_matcher=default_matcher,
            )
        )

    return RunTriggerOut(run_id=run.id, status="pending")


@router.get("/{rid}", response_model=RunDetailOut)
async def get_run(
    rid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """取 run 详情：status + 结果矩阵（RunResult 列表）+ summary。

    run 不属本 project（或不存在）→ 403 抗枚举。前端轮询此端点直到 status=done。
    """
    project, _member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()
    results = await run_repo.list_results(db, run.id)
    return RunDetailOut.from_model(run, results)


@router.get("", response_model=list[RunListItemOut])
async def list_runs(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """列本项目全部 run（轻量摘要，不含 results/summary）。按 id 倒序（最新在前）。"""
    project, _member = ctx
    runs = await run_repo.list_runs(db, project.id)
    return [RunListItemOut.from_model(r) for r in runs]


@router.get("/{rid}/stages", response_model=RunStagesOut)
async def get_run_stages(
    rid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """取 run 阶段列表：run_id + 5 阶段记录（analyze → design → execute → evaluate → archive）。

    run 不属本 project（或不存在）→ 403 抗枚举。
    """
    project, _member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()
    stages = await run_repo.list_stages(db, run.id)
    return RunStagesOut(
        run_id=run.id,
        stages=[RunStageOut.from_model(s) for s in stages],
    )


# ============================ 阶段对话 API ============================


class StageChatIn(BaseModel):
    content: str
    node_id: str | None = None
    attachments: list[str] | None = None


class StageMessageOut(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime


def _sse(event_type: str, data: dict) -> str:
    """格式化 SSE 帧。"""
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _serialize_event(ev) -> dict:
    """将 AgentEvent 转为可 JSON 序列化的 dict。"""
    if ev.kind == "token":
        return {"delta": ev.delta}
    if ev.kind == "tool":
        return {"name": ev.tool_name, "args": ev.tool_args,
                "status": ev.tool_status, "detail": ev.detail}
    if ev.kind == "error":
        return {"detail": ev.detail, "retryable": ev.retryable}
    return {"prompt_version_changed": ev.prompt_version_changed, "detail": ev.detail}


async def _get_stage(db: AsyncSession, run: PipelineRun, stage_name: str) -> RunStage:
    """按 run + stage_name 查找 RunStage；不存在 → 404。"""
    result = await db.execute(
        select(RunStage).where(
            RunStage.run_id == run.id, RunStage.stage_name == stage_name,
        )
    )
    stage = result.scalars().first()
    if stage is None:
        raise HTTPException(404, f"阶段 '{stage_name}' 不存在")
    return stage


async def _require_conversation_pipeline(
    db: AsyncSession, run: PipelineRun,
) -> None:
    """校验 run 关联的 pipeline 为对话型；非对话型 → 400。"""
    if run.pipeline_id is None:
        raise HTTPException(400, "该运行无关联流水线，不支持阶段对话操作")
    pipeline = await pipeline_repo.get_pipeline(db, run.pipeline_id, run.project_id)
    if pipeline is None:
        raise HTTPException(400, "关联的流水线不存在")
    if not run_repo._is_conversation_pipeline(pipeline.graph):
        raise HTTPException(400, "该流水线为评测型，不支持阶段对话操作")


async def _get_or_create_session(
    db: AsyncSession, stage: RunStage, project_id: int,
) -> Session:
    """从 stage.artifacts 取 session_id；无则创建新 Session 并回写。

    幂等：如果并发请求同时创建，commit 后重新读取 stage.artifacts，
    使用已绑定的 session（最后写入者胜出，不会孤儿 session）。
    """
    sid = (stage.artifacts or {}).get("session_id")
    if sid:
        session = await srepo.get_session(db, int(sid), project_id)
        if session:
            return session
    # 创建新 session
    session = Session(project_id=project_id, title=f"阶段: {stage.stage_name}")
    db.add(session)
    await db.commit()
    await db.refresh(session)
    # 回写到 stage.artifacts（commit 后重读 stage 以检测并发写入）
    await db.refresh(stage)
    arts = dict(stage.artifacts or {})
    existing_sid = arts.get("session_id")
    if existing_sid and int(existing_sid) != session.id:
        # 并发请求已创建并回写了另一个 session，使用已绑定的
        existing = await srepo.get_session(db, int(existing_sid), project_id)
        if existing:
            return existing
    arts["session_id"] = session.id
    stage.artifacts = arts
    await db.commit()
    return session


@router.post("/{rid}/stages/{stage_name}/start")
async def start_stage(
    rid: int,
    stage_name: str,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """启动阶段：pending → active。创建关联 Session 供后续 chat 使用。"""
    project, _member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()
    await _require_conversation_pipeline(db, run)
    stage = await _get_stage(db, run, stage_name)

    if stage.status != "pending":
        raise HTTPException(400, f"阶段状态为 '{stage.status}'，无法启动")

    # 全链前置校验：阶段 0..N-1 必须全部 done
    all_stages = await run_repo.list_stages(db, run.id)
    stage_idx = next(
        (i for i, s in enumerate(all_stages) if s.stage_name == stage_name),
        None,
    )
    if stage_idx is not None:
        for i in range(stage_idx):
            if all_stages[i].status != "done":
                raise HTTPException(
                    400,
                    f"请先完成阶段 '{all_stages[i].stage_name}'",
                )

    # 原子更新：用 UPDATE ... WHERE status='pending' 防止并发重复启动
    from sqlalchemy import update as sql_update
    result = await db.execute(
        sql_update(RunStage)
        .where(RunStage.id == stage.id, RunStage.status == "pending")
        .values(status="active", started_at=datetime.utcnow())
    )
    if result.rowcount == 0:
        await db.refresh(stage)
        raise HTTPException(400, f"阶段状态已变更（当前: '{stage.status}'），请刷新后重试")

    await db.refresh(stage)
    await _get_or_create_session(db, stage, project.id)

    return {"stage_name": stage_name, "status": "active"}


@router.post("/{rid}/stages/{stage_name}/chat")
async def stage_chat(
    rid: int,
    stage_name: str,
    payload: StageChatIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """阶段对话 SSE 流式端点。复用 session chat 基础设施。"""
    project, _member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()
    await _require_conversation_pipeline(db, run)
    stage = await _get_stage(db, run, stage_name)

    if stage.status != "active":
        raise HTTPException(400, f"阶段状态为 '{stage.status}'，无法对话")

    config = await model_repo.get_default(db, project.id)
    if config is None:
        raise HTTPException(400, "未配置模型，请先在配置页添加并设为默认")

    session = await _get_or_create_session(db, stage, project.id)

    # 取历史消息
    prior = await srepo.list_messages(db, session.id)
    history = [{"role": m.role, "content": m.content} for m in prior]

    # 持久化当前 user 消息
    await srepo.add_message(db, session.id, "user", payload.content)
    await db.commit()

    # 从 pipeline graph 解析阶段对应的 skill
    pipeline = None
    stage_skill = None
    if run.pipeline_id:
        pipeline = await pipeline_repo.get_pipeline(db, run.pipeline_id, project.id)
    if pipeline and pipeline.graph:
        nodes = (pipeline.graph or {}).get("nodes", [])
        for n in nodes:
            if isinstance(n, dict):
                nid = n.get("id")
                nlabel = (n.get("data") or {}).get("label")
                if nid == stage_name or nlabel == stage_name:
                    stage_skill = (n.get("data") or {}).get("skill")
                    break

    client = get_client(config)
    skills = discover_skills(settings.skills_dir)
    core = AgentCore(workspace=settings.workspace_dir, client=client,
                     skills=skills, provider=config.provider)

    async def event_stream():
        full: list[str] = []
        try:
            # 如果阶段关联了 skill 且为首次对话，自动激活 skill
            user_content = payload.content
            if stage_skill and not prior:
                user_content = f"/{stage_skill} {payload.content}"

            async for ev in core.run(history, user_content,
                                     attachments=payload.attachments):
                if ev.kind == "token":
                    full.append(ev.delta)
                elif ev.kind == "done":
                    async with db_session.SessionLocal() as sdb:
                        msg = await srepo.add_message(sdb, session.id, "assistant", "".join(full))
                        await sdb.commit()
                    data = _serialize_event(ev)
                    data["message_id"] = msg.id
                    yield _sse("done", data)
                    continue
                yield _sse(ev.kind, _serialize_event(ev))
        except Exception:
            # 持久化已生成的部分内容，防止用户工作丢失
            if full:
                try:
                    async with db_session.SessionLocal() as sdb:
                        partial = "".join(full) + "\n\n[对话中断，内容不完整]"
                        await srepo.add_message(sdb, session.id, "assistant", partial)
                        await sdb.commit()
                except Exception:
                    pass  # 尽力持久化，失败不影响错误响应
            yield _sse("error", {"detail": "对话生成失败，请重试", "retryable": False})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/{rid}/stages/{stage_name}/messages", response_model=list[StageMessageOut])
async def get_stage_messages(
    rid: int,
    stage_name: str,
    node_id: str | None = None,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """获取阶段对话历史消息。"""
    project, _member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()
    await _require_conversation_pipeline(db, run)
    stage = await _get_stage(db, run, stage_name)

    session = await _get_or_create_session(db, stage, project.id)
    msgs = await srepo.list_messages(db, session.id)
    return [
        StageMessageOut(id=m.id, role=m.role, content=m.content, created_at=m.created_at)
        for m in msgs
    ]


@router.post("/{rid}/stages/{stage_name}/submit-review")
async def submit_stage_review(
    rid: int,
    stage_name: str,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """提交阶段评审：active → review。"""
    project, _member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()
    await _require_conversation_pipeline(db, run)
    stage = await _get_stage(db, run, stage_name)

    if stage.status != "active":
        raise HTTPException(400, f"阶段状态为 '{stage.status}'，无法提交评审")

    stage.status = "review"
    await db.commit()
    return {"stage_name": stage_name, "status": "review"}


@router.post("/{rid}/stages/{stage_name}/complete")
async def complete_stage(
    rid: int,
    stage_name: str,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """完成阶段：review → done。"""
    project, _member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()
    await _require_conversation_pipeline(db, run)
    stage = await _get_stage(db, run, stage_name)

    if stage.status != "review":
        raise HTTPException(400, f"阶段状态为 '{stage.status}'，无法完成")

    stage.status = "done"
    stage.finished_at = datetime.utcnow()
    await db.commit()
    return {"stage_name": stage_name, "status": "done"}


@router.post("/{rid}/stages/{stage_name}/reject")
async def reject_stage(
    rid: int,
    stage_name: str,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """打回阶段：review → active（继续修改）。"""
    project, _member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()
    await _require_conversation_pipeline(db, run)
    stage = await _get_stage(db, run, stage_name)

    if stage.status != "review":
        raise HTTPException(400, f"阶段状态为 '{stage.status}'，无法打回")

    stage.status = "active"
    await db.commit()
    return {"stage_name": stage_name, "status": "active"}


@router.post("/{rid}/stages/{stage_name}/upload")
async def upload_stage_file(
    rid: int,
    stage_name: str,
    file: UploadFile,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """上传文件到阶段工作区。"""
    from app.agent.tools.paths import resolve_workspace_path

    project, _member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()
    await _require_conversation_pipeline(db, run)
    stage = await _get_stage(db, run, stage_name)

    filename = Path(file.filename or "upload").name  # 去目录组件
    if not filename or filename.startswith("."):
        raise HTTPException(400, "文件名不合法")

    rel_dir = f"projects/{project.id}/runs/{rid}/stages/{stage_name}"
    dest = resolve_workspace_path(settings.workspace_dir, str(Path(rel_dir) / filename))
    dest.parent.mkdir(parents=True, exist_ok=True)
    content = await file.read()
    dest.write_bytes(content)

    # 记录到 artifacts
    arts = dict(stage.artifacts or {})
    files: list[str] = arts.get("files", [])
    files.append(str(dest.relative_to(settings.workspace_dir)))
    arts["files"] = files
    stage.artifacts = arts
    await db.commit()

    return {"filename": filename, "path": str(dest.relative_to(settings.workspace_dir))}


class WorkflowExecuteIn(BaseModel):
    """工作流执行请求。"""
    content: str
    nodes: list[dict] = Field(default_factory=list)
    edges: list[dict] = Field(default_factory=list)
    attachments: list[str] | None = None


@router.post("/{rid}/workflow-execute")
async def workflow_execute(
    rid: int,
    payload: WorkflowExecuteIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """按拓扑顺序执行画布工作流，逐节点运行绑定的 skill。"""
    project, member = ctx
    run = await run_repo.get_run(db, rid, project.id)
    if run is None:
        _forbidden()

    config = await model_repo.get_default(db, project.id)
    if config is None:
        raise HTTPException(400, "未配置模型，请先在配置页添加并设为默认")

    node_skills = {
        node.get("id"): (node.get("data") or {}).get("skill")
        for node in payload.nodes or []
        if node.get("id")
    }

    async def event_stream():
        try:
            project_workspace = (
                settings.workspace_dir
                / workflow_service.project_directory_for(project)
            )
            current_invocation_id: str | None = None
            async for ev in execute_workflow(
                content=payload.content,
                nodes=payload.nodes,
                edges=payload.edges,
                attachments=payload.attachments,
                model_config=config,
                workspace=project_workspace,
                skills_dir=project_workspace / "Skills",
            ):
                kind = ev["kind"]
                if kind == "node_start":
                    node_id = ev.get("node_id")
                    skill_name = node_skills.get(node_id)
                    if skill_name:
                        business_key = f"workflow:{rid}:node:{node_id}"
                        attempt_no = await next_attempt_no(project.id, business_key)
                        current_invocation_id = await start_invocation(
                            SkillInvocationContext(
                                project_id=project.id,
                                skill_name=skill_name,
                                skill_source="project",
                                caller_type="user",
                                invocation_kind="workflow",
                                source_module="pipeline",
                                user_id=member.user_id,
                                pipeline_run_id=rid,
                                business_key=business_key,
                                attempt_no=attempt_no,
                            )
                        )
                elif kind == "node_end":
                    if current_invocation_id is not None:
                        await finish_success(current_invocation_id)
                    current_invocation_id = None
                elif kind == "error":
                    if current_invocation_id is not None:
                        await finish_failure(
                            current_invocation_id,
                            RuntimeError(ev.get("detail") or "工作流执行失败"),
                        )
                    current_invocation_id = None
                yield _sse(kind, ev)
        except asyncio.CancelledError as exc:
            if current_invocation_id is not None:
                await finish_cancelled(
                    current_invocation_id,
                    str(exc) or "workflow cancelled",
                )
            raise
        except Exception as e:
            if current_invocation_id is not None:
                await finish_failure(current_invocation_id, e)
            yield _sse("error", {"detail": str(e)})

    return StreamingResponse(event_stream(), media_type="text/event-stream")
