"""Pipeline 的异步 CRUD（per-project）。

设计要点（对齐 Design Doc §7、§8 pipelines、pipeline-canvas spec）：

  - **project 作用域过滤是隔离关键**：``get_pipeline`` / ``update_pipeline`` /
    ``delete_pipeline`` 都按 ``(id, project_id)`` 双键查询——非成员持他项目 plid
    直接得 None，由 router 统一转 403「禁止访问」，不暴露存在性。
  - **graph 直接存 React Flow ``{nodes, edges}`` JSON**：后端零转换，前端序列化
    形态原样落库；节点引用归属校验（dataset→TestSuite、model→ModelConfig 属本
    project）集中在 router 层，本模块只承载存储。
  - **updated_at 自动刷新**：``onupdate=func.now()`` 由 DB 触发，``update_pipeline``
    无需手工赋值。``list_pipelines`` 按 ``updated_at`` 倒序（最近编辑在前）。
  - **级联**：``pipelines.id`` 被 ``pipeline_runs.pipeline_id`` 以 ``ondelete=SET NULL``
    引用——删 pipeline 不会动 run（run 仍可读，仅 pipeline_id 置空）。
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Pipeline


async def create_pipeline(
    db: AsyncSession, *, project_id: int, name: str, graph: dict,
    pipeline_type: str | None = None, description: str = "",
) -> Pipeline:
    """创建 pipeline（graph 原样落库），commit + refresh 后返回。"""
    pl = Pipeline(project_id=project_id, name=name, graph=graph,
                  type=pipeline_type, description=description or "")
    db.add(pl)
    await db.commit()
    await db.refresh(pl)
    return pl


async def list_pipelines(db: AsyncSession, project_id: int) -> list[Pipeline]:
    """列出当前 project 全部 pipeline，按 updated_at 倒序（最近编辑在前）。"""
    result = await db.execute(
        select(Pipeline)
        .where(Pipeline.project_id == project_id)
        .order_by(Pipeline.updated_at.desc(), Pipeline.id.desc())
    )
    return list(result.scalars().all())


async def get_pipeline(
    db: AsyncSession, pipeline_id: int, project_id: int
) -> Pipeline | None:
    """按 (pipeline_id, project_id) 双键查；不存在或属他项目都返回 None。

    project 作用域过滤是隔离关键：非成员持他项目 plid 走此路径得 None，
    由 router 统一 403（抗枚举，不暴露存在性）。
    """
    result = await db.execute(
        select(Pipeline).where(
            Pipeline.id == pipeline_id, Pipeline.project_id == project_id
        )
    )
    return result.scalars().first()


async def update_pipeline(
    db: AsyncSession,
    pipeline_id: int,
    project_id: int,
    *,
    name: str | None = None,
    graph: dict | None = None,
    pipeline_type: str | None = None,
    description: str | None = None,
) -> Pipeline | None:
    """部分更新 pipeline（name / graph / pipeline_type / description 任选其一或都给）。
    ``updated_at`` 由 DB ``onupdate`` 自动刷新。返回更新后对象；不存在/属他项目返回 None。"""
    pl = await get_pipeline(db, pipeline_id, project_id)
    if pl is None:
        return None
    if name is not None:
        pl.name = name
    if graph is not None:
        pl.graph = graph
    if pipeline_type is not None:
        pl.type = pipeline_type
    if description is not None:
        pl.description = description
    await db.commit()
    await db.refresh(pl)
    return pl


async def delete_pipeline(
    db: AsyncSession, pipeline_id: int, project_id: int
) -> bool:
    """删 pipeline；返回是否真删了一行。不存在/属他项目返回 False。"""
    pl = await get_pipeline(db, pipeline_id, project_id)
    if pl is None:
        return False
    await db.delete(pl)
    await db.commit()
    return True
