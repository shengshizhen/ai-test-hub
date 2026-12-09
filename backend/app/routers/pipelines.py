"""Pipeline HTTP API（Task 4.1）：画布图 CRUD / 列表 / 重打开还原。

设计要点（对齐 Design Doc §7、§8 pipelines、pipeline-canvas spec、RBAC spec）：

  - **prefix**：``/api/projects/{pid}/pipelines``（pipeline 资源挂在 project 作用域下）。
  - **鉴权**：所有路由 ``Depends(require_project_member())``（member+）。抗枚举 403：
    非成员 / 跨项目 / 项目不存在 / pipeline 不存在 → 同一
    ``HTTPException(403, "禁止访问")``，与 suites / runs / projects / configs
    现有行为字节级一致，不泄露 pipeline 存在性。
  - **graph 直接存 React Flow ``{nodes, edges}`` JSON**：后端零转换，前端序列化
    形态原样落库 / 原样取回（重打开还原用）。
  - **节点引用归属校验**（POST/PATCH 共用 ``_validate_graph_refs``）：
      * ``node.type ∈ {dataset, model, rule, run}``——未知 type → 422（spec「不支持
        的控制流被拒」）。
      * dataset 节点 ``data.ref_id`` 必须属本 project 的 TestSuite；model 节点
        ``data.ref_id`` 必须属本 project 的 ModelConfig。跨项目 / 不存在 → 400
        「节点引用的项目资源不存在」，**不区分**两者（抗枚举，不泄露他项目存在性）。
      * rule / run 节点无 ref_id 要求（rule 存 matcher 等本地配置，run 仅占位）。
  - **graph 结构容错**：缺 ``nodes`` / ``edges`` 键、节点缺字段、畸形 JSON 字符串
    都经 Pydantic + helper 友好降级为 422 / 400，不抛未捕获异常。
  - **画布结构校验（dataset→model→run 连通、各 ≥1）与从画布触发 run（解析节点
    →execute_run）是 Task 4.2 的范围**，本路由不实现；4.1 只做 graph 持久化 +
    节点引用归属校验。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Pipeline, Project, ProjectMember, Requirement
from app.db.session import get_session
from app.deps import require_project_member
from app.services import model_repository as model_repo
from app.services import pipeline_repository as repo
from app.services import suite_repository as suite_repo
from app.services.requirement_workflow_service import workflow_node_name

router = APIRouter(prefix="/api/projects/{pid}/pipelines", tags=["pipelines"])


# 合法节点类型：
#   评测型：dataset / model / rule / run + workflow 阶段节点
#   对话型（conversation）：analyze / design / execute / evaluate / archive /
#     review / notify / handoff
# 内置类型和 custom-* 自定义类型合法；其余未知 type 在 Pydantic 层以 422 拒。
BuiltInNodeType = Literal[
    "dataset", "model", "rule", "run",
    "requirement-analysis", "plan-design", "case-design", "code-analysis",
    "architecture-diagram", "test-scope-analysis", "test-plan-generation",
    "case-deduplication", "case-generation", "adoption-statistics", "upload-rongzhi-chain",
    "test-execution", "regression-test", "defect-submit", "report-gen",
    "analyze", "design", "execute", "evaluate", "archive",
    "review", "notify", "handoff",
    "start",
    "end",
]

# 对话型节点类型集合 — 用于判断 pipeline 是否为对话驱动模式
CONVERSATION_NODE_TYPES = {
    "analyze", "design", "execute", "evaluate", "archive",
    "review", "notify", "handoff",
    "requirement-analysis", "plan-design", "case-design",
    "architecture-diagram", "test-scope-analysis", "test-plan-generation",
    "case-deduplication", "case-generation", "adoption-statistics", "upload-rongzhi-chain",
    "code-analysis", "test-execution", "regression-test",
    "defect-submit", "report-gen",
}


# ============================ Pydantic 模型 ============================


class GraphPoint(BaseModel):
    """React Flow 节点 position。宽松校验，仅要求两个数值键。"""

    x: float
    y: float


class GraphNode(BaseModel):
    """画布节点：支持两种坐标格式。``data`` 透传（含 ref_id / matcher / label / skill）。"""

    id: str
    type: str
    position: GraphPoint | None = None
    x: float | None = None
    y: float | None = None
    data: dict[str, Any] = Field(default_factory=dict)

    @field_validator("type")
    @classmethod
    def _validate_type(cls, value: str) -> str:
        built_in_types = BuiltInNodeType.__args__
        if value in built_in_types or value.startswith("custom-"):
            return value
        raise ValueError("不支持的节点类型")


class GraphEdge(BaseModel):
    """画布边：source/target 指向节点 id（字符串）。"""

    id: str
    source: str
    target: str


class CustomNodeType(BaseModel):
    """模板级自定义节点类型定义。"""

    id: str = Field(min_length=8, max_length=160, pattern=r"^custom-")
    name: str = Field(min_length=1, max_length=120)
    icon: str = Field(min_length=1, max_length=32)
    color: str = Field(min_length=1, max_length=32)
    pipeline_type: str = Field(min_length=1, max_length=32)


class Graph(BaseModel):
    """完整画布图：``{nodes, edges}``。``nodes`` / ``edges`` 缺一不可（422）。"""

    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    custom_types: list[CustomNodeType] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _require_keys(cls, v):
        # graph 必须是对象且含 nodes/edges 两个键；缺一返 422 友好错误（不抛 KeyError）
        if not isinstance(v, dict):
            raise ValueError("画布数据格式错误，应为 JSON 对象")
        if "nodes" not in v or "edges" not in v:
            raise ValueError("画布数据缺少节点列表或连线列表")
        return v


class PipelineIn(BaseModel):
    """POST 创建 body：``{name, graph, pipeline_type?, description?}``。graph 可为空画布（nodes/edges 都空数组）。"""

    name: str = Field(min_length=1, max_length=120)
    graph: Graph
    pipeline_type: str | None = Field(default=None, max_length=32)
    description: str = Field(default="", max_length=1000)


class PipelinePatch(BaseModel):
    """PATCH 部分更新：name / graph / pipeline_type / description 均可选，至少给一个。"""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    graph: Graph | None = None
    pipeline_type: str | None = Field(default=None, max_length=32)
    description: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _at_least_one(self):
        if (self.name is None and self.graph is None and self.pipeline_type is None
                and self.description is None):
            raise ValueError("请至少提供名称、画布数据、流程类型或描述")
        return self


class PipelineOut(BaseModel):
    """GET 单条详情：含完整 graph（供前端重打开还原）。"""

    id: int
    project_id: int
    name: str
    graph: dict
    pipeline_type: str | None = None
    description: str = ""
    updated_at: datetime

    @classmethod
    def from_model(cls, p) -> "PipelineOut":
        return cls(
            id=p.id, project_id=p.project_id, name=p.name,
            graph=p.graph or {}, pipeline_type=getattr(p, "type", None),
            description=getattr(p, "description", "") or "",
            updated_at=p.updated_at,
        )


class PipelineListItemOut(BaseModel):
    """GET 列表项：轻量摘要，不含 graph（列表响应不膨胀），但携带 node/edge 计数。"""

    id: int
    project_id: int
    name: str
    pipeline_type: str | None = None
    description: str = ""
    node_count: int = 0
    node_names: list[str] = Field(default_factory=list)
    edge_count: int = 0
    updated_at: datetime

    @classmethod
    def from_model(cls, p) -> "PipelineListItemOut":
        g = p.graph or {}
        nodes = g.get("nodes", []) if isinstance(g, dict) else []
        edges = g.get("edges", []) if isinstance(g, dict) else []
        real_nodes = [n for n in nodes if isinstance(n, dict) and n.get("type") not in ("start", "end")] if isinstance(nodes, list) else []
        return cls(
            id=p.id, project_id=p.project_id, name=p.name,
            pipeline_type=getattr(p, 'type', None),
            description=getattr(p, "description", "") or "",
            node_count=len(real_nodes),
            node_names=["开始", *[workflow_node_name(node) for node in real_nodes], "结束"],
            edge_count=len(edges) if isinstance(edges, list) else 0,
            updated_at=p.updated_at,
        )


# ============================ 内部辅助 ============================


def _forbidden() -> None:
    """统一抗枚举 403：非成员/跨项目/不存在不可区分。"""
    raise HTTPException(403, "禁止访问")


async def _validate_graph_refs(db: AsyncSession, project_id: int, graph: Graph) -> None:
    """校验画布节点引用归属：dataset/model 的 ``data.ref_id`` 必须属当前 project。

    跨项目 / 不存在 / 缺 ref_id → 400「节点引用的项目资源不存在」（不区分三者，
    抗枚举，不泄露他项目资源存在性）。rule/run 节点不校验 ref_id。
    未知 node.type 在 Pydantic 反序列化阶段已以 422 拒，不会进到这里。
    """
    for node in graph.nodes:
        if node.type == "dataset":
            ref = node.data.get("ref_id")
            if ref is None or await suite_repo.get_suite(db, ref, project_id) is None:
                raise HTTPException(400, "节点引用的项目资源不存在")
        elif node.type == "model":
            ref = node.data.get("ref_id")
            if ref is None or await model_repo.get_config(db, ref, project_id) is None:
                raise HTTPException(400, "节点引用的项目资源不存在")


# ============================ 路由 ============================


@router.post("", status_code=201, response_model=PipelineOut)
async def create_pipeline(
    payload: PipelineIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """创建 pipeline。校验 graph 节点引用归属（跨项目 → 400 抗枚举）。"""
    project, _member = ctx
    await _validate_graph_refs(db, project.id, payload.graph)
    pl = await repo.create_pipeline(
        db, project_id=project.id, name=payload.name,
        graph=payload.graph.model_dump(),
        pipeline_type=payload.pipeline_type,
        description=payload.description,
    )
    return PipelineOut.from_model(pl)


@router.get("", response_model=list[PipelineListItemOut])
async def list_pipelines(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """列当前 project 全部 pipeline（轻量摘要，不含 graph），按 updated_at 倒序。"""
    project, _member = ctx
    return [
        PipelineListItemOut.from_model(p)
        for p in await repo.list_pipelines(db, project.id)
    ]


@router.get("/{plid}", response_model=PipelineOut)
async def get_pipeline(
    plid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """取 pipeline 详情（含完整 graph，供前端重打开还原）。

    不存在/属他项目 → 403 抗枚举（与非成员不可区分）。
    """
    project, _member = ctx
    pl = await repo.get_pipeline(db, plid, project.id)
    if pl is None:
        _forbidden()
    return PipelineOut.from_model(pl)


@router.patch("/{plid}", response_model=PipelineOut)
async def update_pipeline(
    plid: int,
    payload: PipelinePatch,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """部分更新 pipeline（name / graph 任选）。graph 给出时同样校验节点引用归属。

    不存在/属他项目 → 403 抗枚举。
    """
    project, _member = ctx
    if payload.graph is not None:
        await _validate_graph_refs(db, project.id, payload.graph)
    updated = await repo.update_pipeline(
        db, plid, project.id,
        name=payload.name,
        graph=payload.graph.model_dump() if payload.graph is not None else None,
        pipeline_type=payload.pipeline_type,
        description=payload.description,
    )
    if updated is None:
        _forbidden()
    return PipelineOut.from_model(updated)


@router.delete("/{plid}", status_code=204)
async def delete_pipeline(
    plid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """删 pipeline。先检查 Requirement 引用，被引用 → 409。

    pipeline_runs.pipeline_id 经 ondelete=SET NULL 置空，不阻塞。
    不存在/属他项目 → 403 抗枚举。
    """
    project, _member = ctx
    pl = await repo.get_pipeline(db, plid, project.id)
    if pl is None:
        _forbidden()

    # 检查是否被 Requirement 引用
    ref_result = await db.execute(
        select(Requirement.title).where(
            Requirement.pipeline_id == plid,
            Requirement.project_id == project.id,
        )
    )
    ref_titles = ref_result.scalars().all()
    if ref_titles:
        names = "\n".join(f"• {t}" for t in ref_titles)
        raise HTTPException(
            409,
            f"该流水线被以下 {len(ref_titles)} 个需求绑定，请先解除关联：\n{names}"
        )

    await db.delete(pl)
    await db.commit()
    return None
