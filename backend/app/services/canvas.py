"""画布 graph 解析与结构校验（Task 4.2）。

设计要点（对齐 Design Doc §7、pipeline-canvas spec「运行前结构校验」「从画布触发横评 run」）：

  - **validate_graph(graph) → (ok, reasons)**：纯图结构校验，**不查 DB**。
      * nodes/edges 字段存在且为 list；
      * node.type ∈ {dataset, model, rule, run}（未知 → 失败）；
      * 至少 1 dataset、1 model、1 run 节点；
      * 存在从某 dataset 经 ≥1 model 到达 run 的路径（BFS 邻接表）；
      * 断图/缺节点 → 失败并给可定位原因（如「缺少 dataset 节点」
        「不存在从 dataset 经 model 到达 run 的连通路径」）。
  - **parse_graph(graph, db, project_id) → {suite_id, model_config_ids, default_matcher}**：
    解析校验通过的图，**查 DB 做 ref 归属校验**（抗枚举，跨项目/不存在不可区分）。
      * suite_id：首个 dataset 节点 data.ref_id（v1 单 dataset）；
      * model_config_ids：全部 model 节点 data.ref_id（多 model = 扇出）；
      * default_matcher：rule 节点 data.matcher；须属 ``evaluator.MATCHERS``，否则
        ValueError（防 execute_run 内部把非法 matcher 落成 error 格）。
    跨项目/不存在 ref → ``ValueError("节点引用的项目资源不存在")``，由 router 转
    抗枚举 403（与「不存在」不可区分，不泄露他项目存在性）。
  - **rule 节点 default_matcher 回退语义**：用例 ``case.matcher`` 优先，为空才回退；
    execute_run 内部已实现该优先级（``c.matcher or default_matcher or "exact"``），
    本模块只负责把 default_matcher 透传。
"""
from __future__ import annotations

from collections import defaultdict, deque

from sqlalchemy.ext.asyncio import AsyncSession

from app.services import model_repository as model_repo
from app.services import suite_repository as suite_repo
from app.services.evaluator import MATCHERS

# 合法节点类型（与 pipelines.py NodeType Literal 同源）
NODE_TYPES = {"dataset", "model", "rule", "run"}


def validate_graph(graph: dict) -> tuple[bool, list[str]]:
    """纯图结构校验。返回 ``(ok, reasons)``，``reasons`` 非空时 ``ok=False``。

    **不查 DB**——DB 归属校验在 :func:`parse_graph`。本函数只看图拓扑：
    节点类型合法、各类节点数 ≥ 1、存在从 dataset 经 model 到 run 的路径。
    """
    reasons: list[str] = []
    nodes = graph.get("nodes")
    edges = graph.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return False, ["graph 缺 nodes/edges 或非 list"]

    # 未知节点类型（节点缺 type 也归入此类）
    for n in nodes:
        if not isinstance(n, dict) or n.get("type") not in NODE_TYPES:
            reasons.append(f"未知节点类型: {n.get('type') if isinstance(n, dict) else None}")

    types = [n.get("type") for n in nodes if isinstance(n, dict)]
    if types.count("dataset") < 1:
        reasons.append("缺少 dataset 节点")
    if types.count("model") < 1:
        reasons.append("缺少 model 节点")
    if types.count("run") < 1:
        reasons.append("缺少 run 节点")
    # 类型/数量不达标直接返回（后续连通性检查依赖这些节点存在）
    if reasons:
        return False, reasons

    # 连通性：从任一 dataset BFS，必须经过 ≥1 model 后到达 run。
    # 不带 model 的直连路径（dataset→run）不算合法横评路径。
    adj: dict[str, list[str]] = defaultdict(list)
    for e in edges:
        if isinstance(e, dict) and "source" in e and "target" in e:
            adj[e["source"]].append(e["target"])
    run_ids = {n["id"] for n in nodes if n.get("type") == "run"}
    model_ids = {n["id"] for n in nodes if n.get("type") == "model"}
    dataset_ids = [n["id"] for n in nodes if n.get("type") == "dataset"]

    connected = False
    for ds in dataset_ids:
        q = deque([ds])
        seen = {ds}
        passed_model = False
        while q:
            cur = q.popleft()
            if cur in run_ids and passed_model:
                connected = True
                break
            if cur in model_ids:
                passed_model = True
            for nxt in adj.get(cur, []):
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        if connected:
            break

    if not connected:
        reasons.append("不存在从 dataset 经 model 到达 run 的连通路径")
    return (len(reasons) == 0), reasons


async def parse_graph(
    graph: dict, db: AsyncSession, project_id: int
) -> dict:
    """解析校验通过的图，**查 DB 做 ref 归属校验**。

    返回 ``{suite_id, model_config_ids, default_matcher}``：
      - ``suite_id``：首个 dataset 节点 ``data.ref_id``（v1 单 dataset）；
      - ``model_config_ids``：全部 model 节点 ``data.ref_id`` 列表（多 model 扇出）；
      - ``default_matcher``：rule 节点 ``data.matcher``，须属 ``MATCHERS``；多个 rule
        取首个非空；无 rule 节点则 ``None``（用例 matcher 兜底回退到 "exact"）。

    跨项目/不存在 ref → ``ValueError``（router 转 403 抗枚举）。
    非法 default_matcher → ``ValueError``（router 转 400，属客户端输入错误）。

    **前置条件**：调用方应先经 :func:`validate_graph` 通过结构校验。
    """
    nodes = graph["nodes"]

    # suite_id：首个 dataset 节点
    suite_ref = next(
        n.get("data", {}).get("ref_id")
        for n in nodes
        if isinstance(n, dict) and n.get("type") == "dataset"
    )
    # 跨项目/不存在 suite → 抗枚举拒绝（与「不存在」不可区分）
    if await suite_repo.get_suite(db, suite_ref, project_id) is None:
        raise ValueError("节点引用的项目资源不存在")

    # model_config_ids：全部 model 节点（多 model 扇出）
    model_refs: list[int] = []
    for n in nodes:
        if isinstance(n, dict) and n.get("type") == "model":
            ref = n.get("data", {}).get("ref_id")
            # 跨项目/不存在 model_config → 抗枚举拒绝
            if await model_repo.get_config(db, ref, project_id) is None:
                raise ValueError("节点引用的项目资源不存在")
            model_refs.append(ref)

    # default_matcher：首个 rule 节点的 data.matcher（须属 MATCHERS）
    default_matcher: str | None = None
    for n in nodes:
        if isinstance(n, dict) and n.get("type") == "rule":
            m = n.get("data", {}).get("matcher")
            if m:
                if m not in MATCHERS:
                    raise ValueError(f"非法 default_matcher: {m!r}")
                default_matcher = m
                break

    return {
        "suite_id": suite_ref,
        "model_config_ids": model_refs,
        "default_matcher": default_matcher,
    }
