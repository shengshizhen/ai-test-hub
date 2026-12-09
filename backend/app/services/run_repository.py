"""PipelineRun / RunResult 的异步 CRUD（per-project）。

设计要点（对齐 Design Doc §5、test-evaluation spec）：

  - **project 作用域过滤**：``get_run`` / ``list_runs`` / ``list_results`` 均带
    ``project_id`` 过滤；非成员持他项目 run_id 直接得 None / 空列表，由 router
    统一转 403，不暴露跨项目存在性。
  - **状态机最小集**：``create_run`` 建 pending；``mark_running`` 置 running +
    记 started_at；``mark_done`` 置 done + finished_at + summary。executor 驱动
    状态流转，本模块不校验转移合法性（YAGNI，原型阶段）。
  - **批量写结果**：``add_results`` 一次性 add + commit，避免逐条事务抖动。
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import PipelineRun, Project, RunResult, RunStage


async def create_run(
    db: AsyncSession,
    *,
    project_id: int,
    pipeline_id: int | None,
    suite_id: int,
    model_config_ids: list[int],
    requirement_id: int | None = None,
    trigger_context: dict | None = None,
) -> PipelineRun:
    """创建 run（status=pending, summary={}），commit + refresh 后返回。"""
    run = PipelineRun(
        project_id=project_id,
        pipeline_id=pipeline_id,
        status="pending",
        suite_id=suite_id,
        model_config_ids=list(model_config_ids),
        requirement_id=requirement_id,
        trigger_context=dict(trigger_context or {}),
        summary={},
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)
    return run


async def mark_running(db: AsyncSession, run_id: int) -> None:
    """置 status=running 并刷新 started_at（后台协程接手时调用）。"""
    run = await db.get(PipelineRun, run_id)
    if run is None:
        return
    run.status = "running"
    run.started_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()


async def mark_done(db: AsyncSession, run_id: int, summary: dict) -> None:
    """置 status=done + finished_at + summary；幂等安全（找不到 run 静默返回）。"""
    run = await db.get(PipelineRun, run_id)
    if run is None:
        return
    run.status = "done"
    run.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
    run.summary = summary

    # 同步更新 Project.progress
    pass_rate = summary.get("totals", {}).get("pass_rate", 0.0)
    project = await db.get(Project, run.project_id)
    if project is not None:
        project.progress = int(pass_rate * 100)

    await db.commit()


async def add_results(
    db: AsyncSession, run_id: int, results: list[RunResult]
) -> None:
    """批量 add RunResult + commit。调用方负责构造自包含快照字段。"""
    for r in results:
        r.run_id = run_id
        db.add(r)
    await db.commit()


async def get_run(
    db: AsyncSession, run_id: int, project_id: int
) -> PipelineRun | None:
    """按 (run_id, project_id) 双键查；不存在或属他项目都返回 None。"""
    result = await db.execute(
        select(PipelineRun).where(
            PipelineRun.id == run_id, PipelineRun.project_id == project_id
        )
    )
    return result.scalars().first()


async def list_runs(db: AsyncSession, project_id: int) -> list[PipelineRun]:
    """列出当前 project 全部 run，按 id 倒序（最新在前）。"""
    result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == project_id)
        .order_by(PipelineRun.id.desc())
    )
    return list(result.scalars().all())


async def list_results(
    db: AsyncSession, run_id: int
) -> list[RunResult]:
    """列出 run 的全部 RunResult，按 id 升序（与 models 关系排序一致）。

    注意：此处不带 project_id 过滤——调用方应先经 ``get_run(run_id, project_id)``
    完成 project 作用域校验，再调本函数取结果。
    """
    result = await db.execute(
        select(RunResult)
        .where(RunResult.run_id == run_id)
        .order_by(RunResult.id)
    )
    return list(result.scalars().all())


# 流水线运行阶段（评测型默认 5 阶段：analyze → design → execute → evaluate → archive）
_FIVE_STAGES = ["analyze", "design", "execute", "evaluate", "archive"]

# 对话型节点类型 — 与 pipelines.py 中 CONVERSATION_NODE_TYPES 保持一致
_CONVERSATION_TYPES = {
    "analyze", "design", "execute", "evaluate", "archive",
    "review", "notify", "handoff",
    "requirement-analysis", "plan-design", "case-design",
    "architecture-diagram", "test-scope-analysis", "test-plan-generation",
    "case-deduplication", "case-generation", "adoption-statistics", "upload-rongzhi-chain",
    "code-analysis", "test-execution", "regression-test",
    "defect-submit", "report-gen",
}


def _is_conversation_pipeline(graph: dict | None) -> bool:
    """判断 graph 是否包含对话型节点（以 node.type 为准）。"""
    if not graph or not isinstance(graph, dict):
        return False
    nodes = graph.get("nodes", [])
    if not isinstance(nodes, list):
        return False
    return any(
        isinstance(n, dict) and n.get("type") in _CONVERSATION_TYPES
        for n in nodes
    )


async def create_run_stages(
    db: AsyncSession, run_id: int, graph: dict | None = None,
) -> list[RunStage]:
    """为指定 run 创建 RunStage 记录（全部 status=pending）。

    - 对话型 pipeline（graph 含 conversation 节点）：按 graph.nodes 顺序创建
    - 评测型 / 无 graph：回退为默认 5 阶段

    调用方应已 commit PipelineRun，run_id 有效。
    """
    if _is_conversation_pipeline(graph):
        nodes = graph["nodes"]
        stage_names = [
            (n.get("data", {}).get("label") or n["id"])
            for n in nodes
            if n.get("type") not in ("start", "end")
        ]
    else:
        stage_names = list(_FIVE_STAGES)

    stages = [
        RunStage(run_id=run_id, stage_name=name, status="pending")
        for name in stage_names
    ]
    for s in stages:
        db.add(s)
    await db.commit()
    return stages


async def list_stages(
    db: AsyncSession, run_id: int
) -> list[RunStage]:
    """列出 run 的全部 RunStage，按 id 升序（即 analyze→design→execute→evaluate→archive）。"""
    result = await db.execute(
        select(RunStage)
        .where(RunStage.run_id == run_id)
        .order_by(RunStage.id)
    )
    return list(result.scalars().all())
