"""接口中心业务逻辑层。

所有资源按 project_id 隔离；执行编排（单接口运行 / 场景运行 / 数据驱动 / 依赖跳过）
在此层调用 executor。CRUD 返回 SQLAlchemy ORM 对象，由 router 负责序列化。
"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import re
from datetime import datetime
from types import SimpleNamespace
from typing import Any

from sqlalchemy import String, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import lazyload, load_only, selectinload

from app.modules.apicenter import executor
from app.modules.apicenter.models import (
    ACEnvironment,
    ACExecution,
    ACExecutionStep,
    ACFixture,
    ACVariableSet,
    ACVariableEntry,
    ACDataset,
    ACOperation,
    ACProject,
    ACScenario,
    ACScenarioStep,
    ACTask,
)

_PARAM_RE = re.compile(r"\{[^}]+\}")


def normalize_path(raw: str) -> str:
    trimmed = (raw or "").rstrip("/")
    return _PARAM_RE.sub("{}", trimmed) or "/"


def slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]", "-", (name or "").lower()).strip("-")
    return s or "proj"


# ───────────────────────────── 项目 ─────────────────────────────
async def get_project(db: AsyncSession, pid: int) -> ACProject:
    proj = await db.get(ACProject, pid)
    if proj is None:
        raise NotFound("项目不存在")
    return proj


async def list_projects(db: AsyncSession) -> list[ACProject]:
    res = await db.execute(select(ACProject).order_by(ACProject.id.desc()))
    return list(res.scalars().all())


async def create_project(db: AsyncSession, data: dict) -> ACProject:
    slug = data.get("slug") or slugify(data["name"])
    exists = await db.scalar(select(ACProject).where(ACProject.slug == slug))
    if exists:
        raise Conflict(f"slug 已存在：{slug}")
    proj = ACProject(name=data["name"], slug=slug, description=data.get("description", ""))
    db.add(proj)
    await db.commit()
    await db.refresh(proj)
    return proj


async def update_project(db: AsyncSession, pid: int, data: dict) -> ACProject:
    proj = await get_project(db, pid)
    if data.get("name") is not None:
        proj.name = data["name"]
    if data.get("description") is not None:
        proj.description = data["description"]
    await db.commit()
    await db.refresh(proj)
    return proj


async def delete_project(db: AsyncSession, pid: int) -> None:
    proj = await get_project(db, pid)
    await db.delete(proj)
    await db.commit()


async def project_counts(db: AsyncSession, pid: int) -> dict:
    async def _c(model, col=ACProject.id):
        return await db.scalar(select(func.count()).select_from(model).where(model.project_id == pid))

    return {
        "operations": await _c(ACOperation),
        "scenarios": await _c(ACScenario),
        "active_scenarios": await db.scalar(
            select(func.count()).select_from(ACScenario).where(ACScenario.project_id == pid, ACScenario.status == "active")
        ),
        "environments": await _c(ACEnvironment),
        "variable_sets": await _c(ACVariableSet),
        "datasets": await _c(ACDataset),
        "fixtures": await _c(ACFixture),
        "executions": await _c(ACExecution),
        "tasks": await _c(ACTask),
    }


# ───────────────────────────── 环境 ─────────────────────────────
async def list_environments(db: AsyncSession, pid: int) -> list[ACEnvironment]:
    res = await db.execute(select(ACEnvironment).where(ACEnvironment.project_id == pid).order_by(ACEnvironment.id))
    return list(res.scalars().all())


async def create_environment(db: AsyncSession, pid: int, data: dict) -> ACEnvironment:
    env = ACEnvironment(
        project_id=pid, name=data["name"], base_url=data.get("base_url", ""),
        login_config=data.get("login_config") or {}, secrets=data.get("secrets") or {},
    )
    db.add(env)
    await db.commit()
    await db.refresh(env)
    return env


async def update_environment(db: AsyncSession, eid: int, data: dict) -> ACEnvironment:
    env = await db.get(ACEnvironment, eid)
    if env is None:
        raise NotFound("环境不存在")
    if data.get("name") is not None:
        env.name = data["name"]
    if data.get("base_url") is not None:
        env.base_url = data["base_url"]
    if data.get("login_config") is not None:
        env.login_config = data["login_config"]
    if data.get("secrets") is not None:
        env.secrets = data["secrets"]
    await db.commit()
    await db.refresh(env)
    return env


async def delete_environment(db: AsyncSession, eid: int) -> None:
    env = await db.get(ACEnvironment, eid)
    if env is None:
        raise NotFound("环境不存在")
    await db.delete(env)
    await db.commit()


async def environment_task_count(db: AsyncSession, eid: int) -> int:
    return await db.scalar(select(func.count()).select_from(ACTask).where(ACTask.environment_id == eid)) or 0


# ───────────────────────────── 变量集 ─────────────────────────────
async def list_variable_sets(db: AsyncSession, pid: int) -> list[ACVariableSet]:
    res = await db.execute(select(ACVariableSet).where(ACVariableSet.project_id == pid).order_by(ACVariableSet.id))
    return list(res.scalars().all())


async def create_variable_set(db: AsyncSession, pid: int, data: dict) -> ACVariableSet:
    vs = ACVariableSet(project_id=pid, name=data["name"], scope=data.get("scope", "project"))
    for e in data.get("entries", []):
        vs.entries.append(ACVariableEntry(name=e["name"], value=e.get("value", ""), value_type=e.get("value_type", "text")))
    db.add(vs)
    await db.commit()
    await db.refresh(vs)
    return vs


async def update_variable_set(db: AsyncSession, vid: int, data: dict) -> ACVariableSet:
    vs = await db.get(ACVariableSet, vid)
    if vs is None:
        raise NotFound("变量集不存在")
    if data.get("name") is not None:
        vs.name = data["name"]
    if data.get("scope") is not None:
        vs.scope = data["scope"]
    await db.commit()
    await db.refresh(vs)
    return vs


async def delete_variable_set(db: AsyncSession, vid: int) -> None:
    vs = await db.get(ACVariableSet, vid)
    if vs is None:
        raise NotFound("变量集不存在")
    await db.delete(vs)
    await db.commit()


async def put_variable_entry(db: AsyncSession, vid: int, name: str, value: str, value_type: str) -> ACVariableEntry:
    vs = await db.get(ACVariableSet, vid)
    if vs is None:
        raise NotFound("变量集不存在")
    entry = await db.scalar(select(ACVariableEntry).where(ACVariableEntry.variable_set_id == vid, ACVariableEntry.name == name))
    if entry is None:
        entry = ACVariableEntry(variable_set_id=vid, name=name, value=value, value_type=value_type)
        db.add(entry)
    else:
        entry.value = value
        entry.value_type = value_type
    await db.commit()
    await db.refresh(entry)
    return entry


async def delete_variable_entry(db: AsyncSession, vid: int, name: str) -> None:
    entry = await db.scalar(select(ACVariableEntry).where(ACVariableEntry.variable_set_id == vid, ACVariableEntry.name == name))
    if entry is None:
        raise NotFound("变量条目不存在")
    await db.delete(entry)
    await db.commit()


# ───────────────────────────── 接口契约 ─────────────────────────────
def _operation_from_data(op: ACOperation, data: dict):
    op.method = data.get("method", op.method)
    op.raw_path = data.get("raw_path", op.raw_path)
    op.normalized_path = normalize_path(op.raw_path)
    for f in ("summary", "description", "domain", "auth", "source"):
        if data.get(f) is not None:
            setattr(op, f, data[f])
    for f in ("auth_headers", "params", "headers"):
        if data.get(f) is not None:
            setattr(op, f, data[f])
    if data.get("body_declared") is not None:
        op.body_declared = data["body_declared"]
    if data.get("request_body") is not None:
        op.request_body = data["request_body"]
    if "response_shape" in data:
        op.response_shape = data["response_shape"]
    return op


async def list_operations(db: AsyncSession, pid: int, filters: dict) -> tuple[list[ACOperation], int]:
    stmt = select(ACOperation).where(ACOperation.project_id == pid)
    if filters.get("method"):
        stmt = stmt.where(ACOperation.method == filters["method"])
    if filters.get("domain"):
        stmt = stmt.where(ACOperation.domain == filters["domain"])
    if filters.get("search"):
        like = f"%{filters['search']}%"
        stmt = stmt.where(ACOperation.summary.ilike(like) | ACOperation.raw_path.ilike(like))
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    page = max(1, filters.get("page", 1))
    size = min(200, max(1, filters.get("page_size", 50)))
    stmt = stmt.order_by(ACOperation.id.desc()).offset((page - 1) * size).limit(size)
    res = await db.execute(stmt)
    return list(res.scalars().all()), total


async def create_operation(db: AsyncSession, pid: int, data: dict) -> ACOperation:
    op = ACOperation(project_id=pid, normalized_path=normalize_path(data.get("raw_path", "/")))
    _operation_from_data(op, data)
    db.add(op)
    await db.commit()
    await db.refresh(op)
    return op


async def get_operation(db: AsyncSession, oid: int) -> ACOperation:
    op = await db.get(ACOperation, oid)
    if op is None:
        raise NotFound("接口不存在")
    return op


async def update_operation(db: AsyncSession, oid: int, data: dict) -> ACOperation:
    op = await get_operation(db, oid)
    _operation_from_data(op, data)
    await db.commit()
    await db.refresh(op)
    return op


async def delete_operation(db: AsyncSession, oid: int) -> None:
    op = await get_operation(db, oid)
    await db.delete(op)
    await db.commit()


async def operations_using_scenario(db: AsyncSession, oid: int) -> int:
    # 统计引用该接口的场景步骤数
    res = await db.execute(select(ACScenarioStep).where(ACScenarioStep.operation_id == oid))
    return len(res.scalars().all())


async def scenarios_referencing_operation(db: AsyncSession, oid: int) -> list[ACScenario]:
    """返回引用了该接口（operation）的所有场景（不内联 steps）。"""
    res = await db.execute(
        select(ACScenarioStep.scenario_id).where(ACScenarioStep.operation_id == oid).distinct()
    )
    sids = [r[0] for r in res.all()]
    if not sids:
        return []
    res = await db.execute(
        select(ACScenario).where(ACScenario.id.in_(sids))
        .options(lazyload(ACScenario.steps)).order_by(ACScenario.id.desc())
    )
    return list(res.scalars().all())


async def operation_runs(db: AsyncSession, pid: int, oid: int, limit: int = 50) -> list[ACExecution]:
    """返回执行过该接口的执行记录（kind=operation，步骤中包含该 operation_id）。"""
    res = await db.execute(
        select(ACExecutionStep.execution_id).where(ACExecutionStep.operation_id == oid)
    )
    eids = [r[0] for r in res.all()]
    if not eids:
        return []
    res = await db.execute(
        select(ACExecution).where(ACExecution.id.in_(eids), ACExecution.project_id == pid)
        .order_by(ACExecution.id.desc()).limit(limit)
    )
    return list(res.scalars().all())


async def list_domains(db: AsyncSession, pid: int) -> list[dict]:
    res = await db.execute(
        select(ACOperation.domain, func.count())
        .where(ACOperation.project_id == pid)
        .group_by(ACOperation.domain)
        .order_by(func.count().desc())
    )
    return [{"domain": d or "(未分组)", "count": c} for d, c in res.all()]


# ───────────────────────────── 场景 ─────────────────────────────
async def list_scenarios(db: AsyncSession, pid: int) -> list[ACScenario]:
    # 列表不内联 steps（场景步骤可能极多），延迟加载以避免一次性拉取上万行拖垮列表接口
    res = await db.execute(
        select(ACScenario).where(ACScenario.project_id == pid)
        .options(lazyload(ACScenario.steps))
        .order_by(ACScenario.id.desc())
    )
    return list(res.scalars().all())


async def scenario_step_counts(db: AsyncSession, scenario_ids: list[int]) -> dict[int, int]:
    """一次性按 scenario 分组统计步骤数，避免 N+1 与内联步骤。"""
    if not scenario_ids:
        return {}
    res = await db.execute(
        select(ACScenarioStep.scenario_id, func.count())
        .where(ACScenarioStep.scenario_id.in_(scenario_ids))
        .group_by(ACScenarioStep.scenario_id)
    )
    return {sid: c for sid, c in res.all()}


async def create_scenario(db: AsyncSession, pid: int, data: dict) -> ACScenario:
    sc = ACScenario(project_id=pid, name=data["name"], description=data.get("description", ""),
                    variable_set_id=data.get("variable_set_id"), status="draft")
    for s in data.get("steps", []):
        sc.steps.append(_step_from_data(ACScenarioStep(), s))
    db.add(sc)
    await db.commit()
    await db.refresh(sc)
    return sc


def _step_from_data(step: ACScenarioStep, s: dict) -> ACScenarioStep:
    step.order = s.get("order", step.order)
    step.kind = s.get("kind", "operation")
    step.operation_id = s.get("operation_id")
    step.name = s.get("name", "")
    step.enabled = s.get("enabled", True)
    step.args = s.get("args", {}) or {}
    step.query = s.get("query", {}) or {}
    step.header = s.get("header", {}) or {}
    step.body = s.get("body")
    step.form = s.get("form", {}) or {}
    step.auth_override = s.get("auth_override", "")
    step.assertions = s.get("assertions", []) or []
    step.extract = s.get("extract", []) or []
    step.depends_on = s.get("depends_on", []) or []
    step.dataset_id = s.get("dataset_id")
    return step


# 步骤列表视图只需轻量字段；运行期覆盖（body/query/header/form/args/assertions…）
# 可能很大，仅在展开单个步骤或进入编辑态时按需加载，避免一次性序列化上万行拖垮接口。
_STEP_LIGHT_COLS = (
    ACScenarioStep.id,
    ACScenarioStep.scenario_id,
    ACScenarioStep.order,
    ACScenarioStep.kind,
    ACScenarioStep.operation_id,
    ACScenarioStep.name,
    ACScenarioStep.enabled,
    ACScenarioStep.dataset_id,
)


async def get_scenario(db: AsyncSession, sid: int, full: bool = False) -> ACScenario:
    options = (
        [selectinload(ACScenario.steps)]
        if full
        else [selectinload(ACScenario.steps).load_only(*_STEP_LIGHT_COLS)]
    )
    sc = await db.get(ACScenario, sid, options=options)
    if sc is None:
        raise NotFound("场景不存在")
    return sc


async def get_step(db: AsyncSession, sid: int, order: int) -> ACScenarioStep:
    """按需加载单个步骤的完整定义（含 body/query/header/assertions 等）。"""
    res = await db.execute(
        select(ACScenarioStep).where(
            ACScenarioStep.scenario_id == sid, ACScenarioStep.order == order
        )
    )
    st = res.scalar_one_or_none()
    if st is None:
        raise NotFound("步骤不存在")
    return st


async def update_scenario(db: AsyncSession, sid: int, data: dict) -> ACScenario:
    sc = await get_scenario(db, sid, full=True)
    if sc.status != "draft":
        # 非草稿允许改步骤但保持状态；这里允许编辑（与平台语义：draft 可改）
        pass
    if data.get("name") is not None:
        sc.name = data["name"]
    if data.get("description") is not None:
        sc.description = data["description"]
    if data.get("variable_set_id") is not None:
        sc.variable_set_id = data["variable_set_id"]
    if data.get("steps") is not None:
        # 替换步骤
        for st in list(sc.steps):
            await db.delete(st)
        await db.flush()
        for s in data["steps"]:
            sc.steps.append(_step_from_data(ACScenarioStep(), s))
    await db.commit()
    await db.refresh(sc)
    return sc


async def set_scenario_status(db: AsyncSession, sid: int, status: str) -> ACScenario:
    sc = await get_scenario(db, sid, full=True)
    sc.status = status
    await db.commit()
    await db.refresh(sc)
    return sc


async def delete_scenario(db: AsyncSession, sid: int) -> None:
    sc = await get_scenario(db, sid)
    await db.delete(sc)
    await db.commit()


async def copy_scenario(db: AsyncSession, sid: int, target_pid: int | None) -> ACScenario:
    sc = await get_scenario(db, sid, full=True)
    pid = target_pid or sc.project_id
    new = ACScenario(project_id=pid, name=f"{sc.name}-副本", description=sc.description,
                     variable_set_id=sc.variable_set_id, status="draft")
    for st in sc.steps:
        new.steps.append(_step_from_data(ACScenarioStep(), {
            "order": st.order, "kind": st.kind, "operation_id": st.operation_id, "name": st.name,
            "enabled": st.enabled, "args": st.args, "query": st.query, "header": st.header,
            "body": st.body, "form": st.form, "auth_override": st.auth_override,
            "assertions": st.assertions, "extract": st.extract, "depends_on": st.depends_on,
            "dataset_id": st.dataset_id,
        }))
    db.add(new)
    await db.commit()
    await db.refresh(new)
    return new


def export_scenario_bundle(sc: ACScenario) -> dict:
    return {
        "version": 1,
        "scenario": {"name": sc.name, "description": sc.description, "variable_set_id": sc.variable_set_id},
        "steps": [{
            "order": st.order, "kind": st.kind, "operation_id": st.operation_id, "name": st.name,
            "enabled": st.enabled, "args": st.args, "query": st.query, "header": st.header,
            "body": st.body, "form": st.form, "auth_override": st.auth_override,
            "assertions": st.assertions, "extract": st.extract, "depends_on": st.depends_on,
            "dataset_id": st.dataset_id,
        } for st in sc.steps],
    }


async def import_scenario_bundle(db: AsyncSession, pid: int, bundle: dict, apply: bool) -> dict:
    if not apply:
        return {"plan": True, "scenario": bundle.get("scenario"), "step_count": len(bundle.get("steps", []))}
    sc_data = bundle.get("scenario", {})
    sc = ACScenario(project_id=pid, name=sc_data.get("name", "导入场景"), description=sc_data.get("description", ""),
                    variable_set_id=sc_data.get("variable_set_id"), status="draft")
    for s in bundle.get("steps", []):
        sc.steps.append(_step_from_data(ACScenarioStep(), s))
    db.add(sc)
    await db.commit()
    await db.refresh(sc)
    return {"plan": False, "id": sc.id}


async def generate_skeleton(db: AsyncSession, pid: int, domain: str | None = None) -> ACScenario:
    stmt = select(ACOperation).where(ACOperation.project_id == pid)
    if domain:
        stmt = stmt.where(ACOperation.domain == domain)
    stmt = stmt.order_by(ACOperation.id).limit(50)
    res = await db.execute(stmt)
    ops = res.scalars().all()
    sc = ACScenario(project_id=pid, name=f"骨架-{domain or '全部'}-{datetime.now():%m%d%H%M}",
                    description="由接口契约自动生成的骨架场景", status="draft")
    for i, op in enumerate(ops, 1):
        sc.steps.append(_step_from_data(ACScenarioStep(), {
            "order": i, "operation_id": op.id, "name": op.summary or f"{op.method} {op.raw_path}",
            "enabled": True,
        }))
    db.add(sc)
    await db.commit()
    await db.refresh(sc)
    return sc


async def scenario_used_by(db: AsyncSession, sid: int) -> int:
    # 当前无跨场景引用，返回 0（占位，保持与平台关系语义一致）
    return 0


# ───────────────────────────── 数据集 ─────────────────────────────
async def list_datasets(db: AsyncSession, pid: int) -> list[ACDataset]:
    res = await db.execute(select(ACDataset).where(ACDataset.project_id == pid).order_by(ACDataset.id.desc()))
    return list(res.scalars().all())


async def create_dataset(db: AsyncSession, pid: int, data: dict) -> ACDataset:
    ds = ACDataset(project_id=pid, name=data["name"], columns=data.get("columns", []), rows=data.get("rows", []))
    db.add(ds)
    await db.commit()
    await db.refresh(ds)
    return ds


async def get_dataset(db: AsyncSession, did: int) -> ACDataset:
    ds = await db.get(ACDataset, did)
    if ds is None:
        raise NotFound("数据集不存在")
    return ds


async def update_dataset(db: AsyncSession, did: int, data: dict) -> ACDataset:
    ds = await get_dataset(db, did)
    if data.get("name") is not None:
        ds.name = data["name"]
    if data.get("columns") is not None:
        ds.columns = data["columns"]
    if data.get("rows") is not None:
        ds.rows = data["rows"]
    await db.commit()
    await db.refresh(ds)
    return ds


async def delete_dataset(db: AsyncSession, did: int) -> None:
    ds = await get_dataset(db, did)
    await db.delete(ds)
    await db.commit()


async def dataset_import_csv(db: AsyncSession, did: int, text: str) -> ACDataset:
    ds = await get_dataset(db, did)
    reader = list(csv.reader(io.StringIO(text)))
    if not reader:
        raise Conflict("CSV 为空")
    columns = [c.strip() for c in reader[0]]
    rows = []
    for r in reader[1:]:
        if not any(c.strip() for c in r):
            continue
        row = {columns[i]: (r[i] if i < len(r) else "") for i in range(len(columns))}
        rows.append(row)
    ds.columns = columns
    ds.rows = rows
    await db.commit()
    await db.refresh(ds)
    return ds


def dataset_export_csv(ds: ACDataset) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(ds.columns)
    for row in ds.rows:
        writer.writerow([row.get(c, "") for c in ds.columns])
    return buf.getvalue()


async def dataset_used_by(db: AsyncSession, did: int) -> int:
    res = await db.execute(select(ACScenarioStep).where(ACScenarioStep.dataset_id == did))
    return len(res.scalars().all())


# ───────────────────────────── 夹具 ─────────────────────────────
async def list_fixtures(db: AsyncSession, pid: int) -> list[ACFixture]:
    res = await db.execute(select(ACFixture).where(ACFixture.project_id == pid).order_by(ACFixture.id.desc()))
    return list(res.scalars().all())


async def create_fixture(db: AsyncSession, pid: int, name: str, filename: str, content_type: str, data: bytes) -> ACFixture:
    fx = ACFixture(project_id=pid, name=name, filename=filename, content_type=content_type,
                   size=len(data), data=data)
    db.add(fx)
    await db.commit()
    await db.refresh(fx)
    return fx


async def get_fixture(db: AsyncSession, fid: int) -> ACFixture:
    fx = await db.get(ACFixture, fid)
    if fx is None:
        raise NotFound("夹具不存在")
    return fx


async def delete_fixture(db: AsyncSession, fid: int) -> None:
    fx = await get_fixture(db, fid)
    await db.delete(fx)
    await db.commit()


# ───────────────────────────── 执行编排 ─────────────────────────────
def _op_view(op: ACOperation) -> SimpleNamespace:
    """把 ORM 操作对象适配为执行引擎期望的形状。

    执行引擎 ``execute_one`` 直接读取 ``query/header/body/form/auth`` 等属性，
    而领域模型 ``ACOperation`` 只持有 ``headers``(列表) / ``request_body``(schema) / ``params``。
    这里做桥接：运行期实际请求体由步骤/单次运行的 overrides 提供，
    因此 operation 级 ``body`` 取 ``None``（避免把 schema 当作请求体发出）。
    """
    header: dict = {}
    raw_headers = getattr(op, "headers", None)
    if isinstance(raw_headers, dict):
        header = dict(raw_headers)
    elif isinstance(raw_headers, list):
        for h in raw_headers:
            if isinstance(h, dict):
                name = h.get("name") or h.get("key")
                if name is not None:
                    header[name] = h.get("value", "")
    return SimpleNamespace(
        id=op.id,
        method=op.method,
        raw_path=op.raw_path,
        summary=op.summary,
        params=op.params or [],
        query={},
        header=header,
        body=None,
        form={},
        auth=op.auth or "",
    )


def _entry_value(entry) -> Any:
    """按变量条目声明的类型还原值（原平台变量可带 number/bool 类型）。"""
    v = entry.value
    t = (getattr(entry, "value_type", None) or "text").lower()
    if v is None or t in ("", "text", "secret", "string"):
        return v
    if t in ("number", "int", "integer", "float", "decimal"):
        try:
            f = float(v)
            return int(f) if f.is_integer() else f
        except (TypeError, ValueError):
            return v
    if t in ("bool", "boolean"):
        return str(v).strip().lower() in ("true", "1", "yes", "y")
    if t in ("json", "object", "array"):
        try:
            return json.loads(v)
        except (TypeError, ValueError):
            return v
    return v


async def _build_scope(db: AsyncSession, varset_id: int | None, env: ACEnvironment | None) -> dict:
    scope: dict = {}
    # 环境自身绑定的变量集（通常承载鉴权 token）优先并入；显式指定的变量集覆盖其上
    env_vs = getattr(env, "variable_set_id", None) if env else None
    for vid in (env_vs, varset_id):
        if vid:
            vs = await db.get(ACVariableSet, vid)
            if vs:
                for e in vs.entries:
                    scope[e.name] = _entry_value(e)
    if env and env.secrets:
        scope.update(env.secrets)
    # 内置变量：environment（对齐原平台 resolver 内置变量）
    scope.setdefault("environment", getattr(env, "name", "") or "")
    return scope


async def _finalize_execution(db: AsyncSession, exec_obj: ACExecution, steps: list[dict]):
    total = len(steps)
    passed = sum(1 for s in steps if s["status"] == "passed")
    failed = sum(1 for s in steps if s["status"] == "failed")
    errored = sum(1 for s in steps if s["status"] == "error")
    skipped = sum(1 for s in steps if s["status"] == "skipped")
    exec_obj.stats = {"total": total, "passed": passed, "failed": failed, "error": errored, "skipped": skipped}
    exec_obj.status = "failed" if (failed or errored) else "passed"
    exec_obj.finished_at = datetime.now()
    await db.commit()


async def run_single_operation(db: AsyncSession, pid: int, oid: int, payload: dict) -> ACExecution:
    op = await get_operation(db, oid)
    env = await db.get(ACEnvironment, payload.get("environment_id")) if payload.get("environment_id") else None
    base_url = (env.base_url if env else "") or ""
    login_cfg = env.login_config if env else {}
    scope = await _build_scope(db, payload.get("variable_set_id"), env)
    ctx = executor.RunContext(base_url, scope, login_cfg)
    overrides = payload.get("overrides", {})
    label = op.summary or f"{op.method} {op.raw_path}"
    exec_obj = ACExecution(project_id=pid, kind="operation", label=label,
                           environment_id=env.id if env else None,
                           variable_set_id=payload.get("variable_set_id"), trigger=payload.get("trigger", "ui"),
                           status="running")
    db.add(exec_obj)
    await db.commit()
    await db.refresh(exec_obj)
    try:
        run_op = _op_view(op)
        step = await executor.execute_one(ctx, run_op, overrides, label,
                                          assertions=overrides.get("assertions"), extract=[], auth_override="")
        estep = ACExecutionStep(execution_id=exec_obj.id, scenario_id=None, operation_id=op.id,
                                step_order=1, name=step["name"], status=step["status"],
                                request=step["request"], response=step["response"],
                                duration_ms=step["duration_ms"], error=step["error"],
                                assertions_result=step["assertions_result"], extracted=step["extracted"])
        db.add(estep)
        await db.commit()
        await _finalize_execution(db, exec_obj, [step])
    finally:
        await ctx.close()
    await db.refresh(exec_obj)
    return exec_obj


async def _run_non_operation_step(st: ACScenarioStep, kind: str) -> dict:
    """执行非接口类步骤（wait / ws / script / extract）。

    - ``wait``：按 args 里的秒数等待（默认 3s，上限 30s），视为通过；
    - 其他类型（ws / script / 独立 extract）：暂不支持，标记 skipped 并说明，
      避免误记为“接口不存在”错误。
    """
    name = st.name or f"步骤{st.order}"
    base: dict = {"name": name, "operation_id": None, "request": {}, "response": {},
                  "duration_ms": 0, "error": "", "assertions_result": [], "extracted": {}}
    if kind == "wait":
        seconds = 3.0
        args = st.args if isinstance(st.args, dict) else {}
        for key in ("seconds", "duration", "timeout", "wait", "delay"):
            if key in args:
                try:
                    seconds = float(args[key])
                    break
                except (TypeError, ValueError):
                    continue
        seconds = max(0.0, min(seconds, 30.0))
        await asyncio.sleep(seconds)
        base["status"] = "passed"
        base["duration_ms"] = int(seconds * 1000)
        base["assertions_result"] = [{
            "target": "wait", "op": "gte", "expect": seconds, "actual": seconds,
            "passed": True, "label": f"等待 {seconds:g}s",
        }]
        return base
    base["status"] = "skipped"
    base["error"] = f"该步骤类型（{kind}）暂不支持执行，已跳过"
    return base


async def run_scenario(db: AsyncSession, pid: int, sid: int, payload: dict) -> ACExecution:
    sc = await get_scenario(db, sid, full=True)
    env = await db.get(ACEnvironment, payload.get("environment_id")) if payload.get("environment_id") else None
    base_url = (env.base_url if env else "") or ""
    login_cfg = env.login_config if env else {}
    scope = await _build_scope(db, payload.get("variable_set_id") or sc.variable_set_id, env)
    if payload.get("data_row"):
        scope.update(payload["data_row"])
    ctx = executor.RunContext(base_url, scope, login_cfg)
    exec_obj = ACExecution(project_id=pid, kind="scenario", label=sc.name,
                           environment_id=env.id if env else None,
                           variable_set_id=payload.get("variable_set_id") or sc.variable_set_id,
                           trigger=payload.get("trigger", "ui"), status="running")
    db.add(exec_obj)
    await db.commit()
    await db.refresh(exec_obj)

    results: list[dict] = []
    status_by_order: dict[int, str] = {}
    file_offsets: dict[int, int] = {}  # 分片上传：同一夹具已发送的字节偏移
    try:
        for st in sorted(sc.steps, key=lambda x: x.order):
            if not st.enabled:
                continue
            # 依赖跳过
            deps = st.depends_on or []
            if deps and any(status_by_order.get(d) in ("failed", "error", "skipped") for d in deps):
                r = {"name": st.name or f"步骤{st.order}", "operation_id": st.operation_id, "status": "skipped",
                     "request": {}, "response": {}, "duration_ms": 0, "error": "依赖步骤未通过", "assertions_result": [], "extracted": {}}
                results.append(r)
                status_by_order[st.order] = "skipped"
                continue
            op = await db.get(ACOperation, st.operation_id) if st.operation_id else None
            if op is None:
                kind = (st.kind or "operation").lower()
                if kind != "operation":
                    r = await _run_non_operation_step(st, kind)
                else:
                    r = {"name": st.name or f"步骤{st.order}", "operation_id": st.operation_id, "status": "error",
                         "request": {}, "response": {}, "duration_ms": 0, "error": "接口不存在", "assertions_result": [], "extracted": {}}
                results.append(r)
                status_by_order[st.order] = r["status"]
                continue
            run_op = _op_view(op)
            overrides = {"args": st.args, "query": st.query, "header": st.header, "body": st.body,
                         "form": st.form, "auth_override": st.auth_override, "assertions": st.assertions}
            # 文件上传部件：把夹具二进制解析成 multipart 需要的 bytes
            step_files = getattr(st, "files", None) or {}
            if isinstance(step_files, dict) and step_files:
                files_upload: dict[str, tuple] = {}
                for field_name, spec in step_files.items():
                    fid = spec.get("fixture_id") if isinstance(spec, dict) else None
                    if not fid:
                        continue
                    fx = await db.get(ACFixture, fid)
                    if fx is not None and fx.data is not None:
                        data = fx.data
                        length = spec.get("length") if isinstance(spec, dict) else None
                        # 分片上传：source 用 files[field].length 表示本次分片长度，
                        # 同一夹具连续出现时按累计偏移切片（如 1MB + 尾片）
                        if isinstance(length, int) and length > 0 and length != len(data):
                            off = file_offsets.get(fid, 0)
                            chunk = data[off:off + length]
                            if chunk:
                                file_offsets[fid] = off + len(chunk)
                                data = chunk
                        files_upload[field_name] = (
                            (spec.get("filename") if isinstance(spec, dict) else None)
                            or fx.filename or fx.name or "file",
                            data,
                            fx.content_type or "application/octet-stream",
                        )
                if files_upload:
                    overrides["files_upload"] = files_upload
            if st.dataset_id:
                ds = await db.get(ACDataset, st.dataset_id)
                if ds and ds.rows:
                    for ri, row in enumerate(ds.rows, 1):
                        row_scope = dict(scope)
                        row_scope.update(row)
                        ctx.scope.update(row_scope)
                        step = await executor.execute_one(ctx, run_op, overrides, f"{st.name or op.summary} #[行{ri}]",
                                                         assertions=st.assertions, extract=st.extract, auth_override=st.auth_override)
                        results.append(step)
                        status_by_order[st.order] = step["status"]
                        continue
            step = await executor.execute_one(ctx, run_op, overrides, st.name or op.summary,
                                             assertions=st.assertions, extract=st.extract, auth_override=st.auth_override)
            results.append(step)
            status_by_order[st.order] = step["status"]
        # 落库步骤
        for i, r in enumerate(results, 1):
            db.add(ACExecutionStep(execution_id=exec_obj.id, scenario_id=sid, operation_id=r.get("operation_id"),
                                   step_order=i, name=r["name"], status=r["status"], request=r["request"],
                                   response=r["response"], duration_ms=r["duration_ms"], error=r["error"],
                                   assertions_result=r["assertions_result"], extracted=r["extracted"]))
        await db.commit()
        await _finalize_execution(db, exec_obj, results)
    finally:
        await ctx.close()
    await db.refresh(exec_obj)
    return exec_obj


async def run_batch(db: AsyncSession, pid: int, operation_ids: list[int], payload: dict) -> ACExecution:
    env = await db.get(ACEnvironment, payload.get("environment_id")) if payload.get("environment_id") else None
    base_url = (env.base_url if env else "") or ""
    login_cfg = env.login_config if env else {}
    scope = await _build_scope(db, payload.get("variable_set_id"), env)
    ctx = executor.RunContext(base_url, scope, login_cfg)
    exec_obj = ACExecution(project_id=pid, kind="batch", label=f"批量执行 {len(operation_ids)} 个接口",
                           environment_id=env.id if env else None,
                           variable_set_id=payload.get("variable_set_id"), trigger=payload.get("trigger", "ui"),
                           status="running")
    db.add(exec_obj)
    await db.commit()
    await db.refresh(exec_obj)
    results: list[dict] = []
    try:
        for oid in operation_ids:
            op = await db.get(ACOperation, oid)
            if not op:
                continue
            run_op = _op_view(op)
            step = await executor.execute_one(ctx, run_op, payload.get("overrides", {}), op.summary or f"{op.method} {op.raw_path}")
            results.append(step)
        for i, r in enumerate(results, 1):
            db.add(ACExecutionStep(execution_id=exec_obj.id, scenario_id=None, operation_id=r.get("operation_id"),
                                   step_order=i, name=r["name"], status=r["status"], request=r["request"],
                                   response=r["response"], duration_ms=r["duration_ms"], error=r["error"],
                                   assertions_result=r["assertions_result"], extracted=r["extracted"]))
        await db.commit()
        await _finalize_execution(db, exec_obj, results)
    finally:
        await ctx.close()
    await db.refresh(exec_obj)
    return exec_obj


# ───────────────────────────── 执行记录 / 任务 ─────────────────────────────
async def list_executions(db: AsyncSession, pid: int, filters: dict) -> list[ACExecution]:
    stmt = select(ACExecution).where(ACExecution.project_id == pid)
    if filters.get("kind"):
        stmt = stmt.where(ACExecution.kind == filters["kind"])
    if filters.get("status"):
        stmt = stmt.where(ACExecution.status == filters["status"])
    stmt = stmt.order_by(ACExecution.id.desc()).limit(filters.get("limit", 100))
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def get_execution(db: AsyncSession, eid: int) -> ACExecution:
    ex = await db.get(ACExecution, eid)
    if ex is None:
        raise NotFound("执行记录不存在")
    res = await db.execute(select(ACExecutionStep).where(ACExecutionStep.execution_id == eid).order_by(ACExecutionStep.step_order))
    ex.steps = list(res.scalars().all())
    return ex


async def delete_execution(db: AsyncSession, eid: int) -> None:
    ex = await get_execution(db, eid)
    await db.delete(ex)
    await db.commit()


async def list_tasks(db: AsyncSession, pid: int) -> list[ACTask]:
    res = await db.execute(select(ACTask).where(ACTask.project_id == pid).order_by(ACTask.id.desc()))
    return list(res.scalars().all())


async def create_task(db: AsyncSession, pid: int, data: dict) -> ACTask:
    task = ACTask(project_id=pid, name=data["name"], environment_id=data.get("environment_id"),
                  variable_set_id=data.get("variable_set_id"), targets=data.get("targets", []), status="pending")
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


async def get_task(db: AsyncSession, tid: int) -> ACTask:
    t = await db.get(ACTask, tid)
    if t is None:
        raise NotFound("任务不存在")
    return t


async def run_task(db: AsyncSession, tid: int) -> ACTask:
    task = await get_task(db, tid)
    task.status = "running"
    await db.commit()
    targets = task.targets or []
    results: list[dict] = []
    env = await db.get(ACEnvironment, task.environment_id) if task.environment_id else None
    base_url = (env.base_url if env else "") or ""
    login_cfg = env.login_config if env else {}
    scope = await _build_scope(db, task.variable_set_id, env)
    ctx = executor.RunContext(base_url, scope, login_cfg)
    exec_obj = ACExecution(project_id=task.project_id, kind="task", label=task.name,
                           environment_id=task.environment_id, variable_set_id=task.variable_set_id,
                           trigger="task", status="running", task_id=task.id)
    db.add(exec_obj)
    await db.commit()
    await db.refresh(exec_obj)
    try:
        for sid in targets:
            sc = await db.get(ACScenario, sid)
            if not sc:
                continue
            status_by_order: dict[int, str] = {}
            for st in sorted(sc.steps, key=lambda x: x.order):
                if not st.enabled:
                    continue
                op = await db.get(ACOperation, st.operation_id) if st.operation_id else None
                if op is None:
                    continue
                run_op = _op_view(op)
                overrides = {"args": st.args, "query": st.query, "header": st.header, "body": st.body,
                             "form": st.form, "auth_override": st.auth_override, "assertions": st.assertions}
                step_files = getattr(st, "files", None) or {}
                if isinstance(step_files, dict) and step_files:
                    files_upload: dict[str, tuple] = {}
                    for field_name, spec in step_files.items():
                        fid = spec.get("fixture_id") if isinstance(spec, dict) else None
                        if not fid:
                            continue
                        fx = await db.get(ACFixture, fid)
                        if fx is not None and fx.data is not None:
                            files_upload[field_name] = (
                                (spec.get("filename") if isinstance(spec, dict) else None)
                                or fx.filename or fx.name or "file",
                                fx.data,
                                fx.content_type or "application/octet-stream",
                            )
                    if files_upload:
                        overrides["files_upload"] = files_upload
                step = await executor.execute_one(ctx, run_op, overrides, f"[{sc.name}] {st.name or op.summary}",
                                                 assertions=st.assertions, extract=st.extract, auth_override=st.auth_override)
                results.append(step)
                status_by_order[st.order] = step["status"]
        for i, r in enumerate(results, 1):
            db.add(ACExecutionStep(execution_id=exec_obj.id, scenario_id=None, operation_id=r.get("operation_id"),
                                   step_order=i, name=r["name"], status=r["status"], request=r["request"],
                                   response=r["response"], duration_ms=r["duration_ms"], error=r["error"],
                                   assertions_result=r["assertions_result"], extracted=r["extracted"]))
        await db.commit()
        await _finalize_execution(db, exec_obj, results)
        task.execution_id = exec_obj.id
        task.status = exec_obj.status
        task.finished_at = exec_obj.finished_at
        task.stats = exec_obj.stats
        await db.commit()
    finally:
        await ctx.close()
    await db.refresh(task)
    return task


async def abort_task(db: AsyncSession, tid: int) -> ACTask:
    task = await get_task(db, tid)
    task.status = "aborted"
    task.finished_at = datetime.now()
    await db.commit()
    await db.refresh(task)
    return task


async def delete_task(db: AsyncSession, tid: int) -> None:
    task = await get_task(db, tid)
    await db.delete(task)
    await db.commit()


async def task_report(db: AsyncSession, tid: int) -> dict:
    task = await get_task(db, tid)
    exec_obj = await get_execution(db, task.execution_id) if task.execution_id else None
    failed = []
    if exec_obj:
        for s in exec_obj.steps:
            if s.status in ("failed", "error"):
                failed.append({"name": s.name, "status": s.status, "error": s.error,
                               "assertions": s.assertions_result})
    return {"task": {"id": task.id, "name": task.name, "status": task.status, "stats": task.stats},
            "failed": failed}


# ───────────────────────────── 覆盖率 ─────────────────────────────
async def coverage(db: AsyncSession, pid: int) -> dict:
    ops = await db.scalar(select(func.count()).select_from(ACOperation).where(ACOperation.project_id == pid))
    active = await db.scalars(select(ACScenario.id).where(ACScenario.project_id == pid, ACScenario.status == "active"))
    active_ids = list(active)
    covered = set()
    for sid in active_ids:
        sc = await db.get(ACScenario, sid)
        if sc:
            for st in sc.steps:
                if st.operation_id:
                    covered.add(st.operation_id)
    ops = ops or 0
    gaps = []
    if covered:
        res = await db.execute(select(ACOperation).where(ACOperation.project_id == pid, ACOperation.id.notin_(covered)))
        for op in res.scalars().all():
            gaps.append({"id": op.id, "method": op.method, "raw_path": op.raw_path, "summary": op.summary, "domain": op.domain})
    pct = round(len(covered) / ops * 100, 1) if ops else 0.0
    return {"operations_total": ops, "scenarios_active": len(active_ids), "covered_operations": len(covered),
            "coverage_pct": pct, "gaps": gaps}


async def contract_digest(db: AsyncSession, pid: int) -> dict:
    async def _c(model, **where):
        stmt = select(func.count()).select_from(model).where(model.project_id == pid)
        for k, v in where.items():
            stmt = stmt.where(getattr(model, k) == v)
        return await db.scalar(stmt) or 0

    return {
        "operations": await _c(ACOperation),
        "scenarios": await _c(ACScenario),
        "active_scenarios": await _c(ACScenario, status="active"),
        "environments": await _c(ACEnvironment),
        "variable_sets": await _c(ACVariableSet),
        "datasets": await _c(ACDataset),
    }


# ───────────────────────────── 异常 ─────────────────────────────
class NotFound(Exception):
    pass


class Conflict(Exception):
    pass
