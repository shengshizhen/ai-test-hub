"""接口中心 REST 路由。

路径约定：``/api/apicenter/projects/{pid}/...``，所有资源按 project_id 隔离。
鉴权复用应用的 cookie/JWT（``get_current_user``），但不与 TeamCycle 项目体系耦合。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import lazyload

from app.auth import get_current_user
from app.db.models import User
from app.db.session import get_session
from app.modules.apicenter import schemas, services
from app.modules.apicenter.ingest import ingest_spec
from app.modules.apicenter.models import (
    ACEnvironment,
    ACExecution,
    ACExecutionStep,
    ACDataset,
    ACFixture,
    ACProject,
    ACScenario,
    ACTask,
    ACVariableSet,
)

router = APIRouter(prefix="/api/apicenter", tags=["apicenter"])


async def _ok(user: User = Depends(get_current_user)) -> None:  # 强制登录
    return None


def _proj(p: ACProject, counts: dict) -> dict:
    return {"id": p.id, "name": p.name, "slug": p.slug, "description": p.description,
            "created_at": p.created_at, "counts": counts}


def _op(o) -> dict:
    return {"id": o.id, "project_id": o.project_id, "method": o.method, "raw_path": o.raw_path,
            "normalized_path": o.normalized_path, "summary": o.summary, "description": o.description,
            "domain": o.domain, "auth": o.auth, "auth_headers": o.auth_headers, "params": o.params,
            "body_declared": o.body_declared, "request_body": o.request_body, "headers": o.headers,
            "response_shape": o.response_shape, "source": o.source, "created_at": o.created_at}


def _op_summary(o) -> dict:
    """接口列表的精简视图：用于下拉/步骤关联展示，去掉 params/body_declared/
    request_body/headers/response_shape 等大字段，显著降低传输体积。"""
    return {"id": o.id, "project_id": o.project_id, "method": o.method, "raw_path": o.raw_path,
            "normalized_path": o.normalized_path, "summary": o.summary, "description": o.description,
            "domain": o.domain, "auth": o.auth, "auth_headers": o.auth_headers,
            "source": o.source, "created_at": o.created_at}


def _env(e, task_count: int) -> dict:
    return {"id": e.id, "project_id": e.project_id, "name": e.name, "base_url": e.base_url,
            "login_config": e.login_config, "secrets": e.secrets,
            "secret_keys": list((e.secrets or {}).keys()), "created_at": e.created_at, "task_count": task_count}


def _vs(v) -> dict:
    return {"id": v.id, "project_id": v.project_id, "name": v.name, "scope": v.scope,
            "created_at": v.created_at,
            "entries": [{"id": en.id, "name": en.name, "value": en.value, "value_type": en.value_type}
                        for en in v.entries]}


def _step(s) -> dict:
    return {"id": s.id, "scenario_id": s.scenario_id, "order": s.order, "kind": s.kind,
            "operation_id": s.operation_id, "name": s.name, "enabled": s.enabled, "args": s.args,
            "query": s.query, "header": s.header, "body": s.body, "form": s.form,
            "auth_override": s.auth_override, "assertions": s.assertions, "extract": s.extract,
            "depends_on": s.depends_on, "dataset_id": s.dataset_id}


def _sc(s, step_count: int, used_by: int) -> dict:
    return {"id": s.id, "project_id": s.project_id, "name": s.name, "status": s.status,
            "description": s.description, "variable_set_id": s.variable_set_id, "created_at": s.created_at,
            "steps": [_step(st) for st in s.steps], "step_count": step_count, "used_by": used_by}


def _step_light(st) -> dict:
    """步骤列表视图用的轻量序列化：不含运行期覆盖（body/query/header/form/args/
    assertions/extract/depends_on/files/auth_override），这些按需展开时再取。"""
    return {"id": st.id, "scenario_id": st.scenario_id, "order": st.order, "kind": st.kind,
            "operation_id": st.operation_id, "name": st.name, "enabled": st.enabled,
            "dataset_id": st.dataset_id}


def _sc_light(s) -> dict:
    return {"id": s.id, "project_id": s.project_id, "name": s.name, "status": s.status,
            "description": s.description, "variable_set_id": s.variable_set_id, "created_at": s.created_at,
            "steps": [_step_light(st) for st in s.steps], "step_count": len(s.steps)}


def _sc_list(s, step_count: int) -> dict:
    """列表视图用的轻量序列化：不内联 steps（场景步骤可能极多），仅返回 step_count。"""
    return {"id": s.id, "project_id": s.project_id, "name": s.name, "status": s.status,
            "description": s.description, "variable_set_id": s.variable_set_id, "created_at": s.created_at,
            "step_count": step_count}


def _ds(d, used_by: int) -> dict:
    return {"id": d.id, "project_id": d.project_id, "name": d.name, "columns": d.columns,
            "rows": d.rows, "created_at": d.created_at, "row_count": len(d.rows), "used_by": used_by}


def _fx(f) -> dict:
    return {"id": f.id, "project_id": f.project_id, "name": f.name, "filename": f.filename,
            "content_type": f.content_type, "size": f.size, "created_at": f.created_at}


def _estep(s) -> dict:
    return {"id": s.id, "execution_id": s.execution_id, "scenario_id": s.scenario_id,
            "operation_id": s.operation_id, "step_order": s.step_order, "name": s.name,
            "status": s.status, "request": s.request, "response": s.response,
            "duration_ms": s.duration_ms, "error": s.error, "assertions_result": s.assertions_result,
            "extracted": s.extracted}


def _exec(e) -> dict:
    return {"id": e.id, "project_id": e.project_id, "kind": e.kind, "label": e.label,
            "environment_id": e.environment_id, "variable_set_id": e.variable_set_id, "status": e.status,
            "trigger": e.trigger, "started_at": e.started_at, "finished_at": e.finished_at,
            "stats": e.stats, "task_id": e.task_id,
            "steps": [_estep(s) for s in getattr(e, "steps", [])]}


def _task(t) -> dict:
    return {"id": t.id, "project_id": t.project_id, "name": t.name, "environment_id": t.environment_id,
            "variable_set_id": t.variable_set_id, "targets": t.targets, "status": t.status,
            "execution_id": t.execution_id, "created_at": t.created_at, "finished_at": t.finished_at,
            "stats": t.stats}


async def _exec_loaded(db: AsyncSession, ex) -> dict:
    """运行类接口返回执行记录时，附带步骤结果（前端直接展示需要）。"""
    ex = await services.get_execution(db, ex.id)
    return _exec(ex)


def _raise(exc):
    if isinstance(exc, services.NotFound):
        raise HTTPException(404, str(exc))
    if isinstance(exc, services.Conflict):
        raise HTTPException(409, str(exc))
    raise


# ═════════════════════════════ 项目 ═════════════════════════════
@router.get("/projects")
async def list_projects(db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    projs = await services.list_projects(db)
    out = []
    for p in projs:
        try:
            counts = await services.project_counts(db, p.id)
        except Exception:
            counts = {}
        out.append(_proj(p, counts))
    return out


@router.post("/projects")
async def create_project(payload: schemas.ProjectCreate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        p = await services.create_project(db, payload.model_dump())
    except Exception as exc:
        return _raise(exc)
    return _proj(p, await services.project_counts(db, p.id))


@router.get("/projects/{pid}")
async def get_project(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        p = await services.get_project(db, pid)
    except Exception as exc:
        return _raise(exc)
    return _proj(p, await services.project_counts(db, pid))


@router.put("/projects/{pid}")
async def update_project(pid: int, payload: schemas.ProjectUpdate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        p = await services.update_project(db, pid, payload.model_dump(exclude_unset=True))
    except Exception as exc:
        return _raise(exc)
    return _proj(p, await services.project_counts(db, pid))


@router.delete("/projects/{pid}")
async def delete_project(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_project(db, pid)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


# ═════════════════════════════ 接口契约 ═════════════════════════════
@router.get("/projects/{pid}/operations")
async def list_operations(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok),
                          method: str | None = None, domain: str | None = None,
                          search: str | None = None, page: int = 1, page_size: int = 50,
                          summary: bool = False):
    await services.get_project(db, pid)  # 校验存在
    ops, total = await services.list_operations(db, pid, {"method": method, "domain": domain,
                                                          "search": search, "page": page, "page_size": page_size})
    serializer = _op_summary if summary else _op
    return {"items": [serializer(o) for o in ops], "total": total,
            "page": page, "page_size": page_size}


@router.post("/projects/{pid}/operations")
async def create_operation(pid: int, payload: schemas.OperationCreate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    try:
        o = await services.create_operation(db, pid, payload.model_dump())
    except Exception as exc:
        return _raise(exc)
    return _op(o)


@router.get("/projects/{pid}/operations/{oid}")
async def get_operation(pid: int, oid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        o = await services.get_operation(db, oid)
    except Exception as exc:
        return _raise(exc)
    return _op(o)


@router.put("/projects/{pid}/operations/{oid}")
async def update_operation(pid: int, oid: int, payload: schemas.OperationUpdate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        o = await services.update_operation(db, oid, payload.model_dump(exclude_unset=True))
    except Exception as exc:
        return _raise(exc)
    return _op(o)


@router.delete("/projects/{pid}/operations/{oid}")
async def delete_operation(pid: int, oid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_operation(db, oid)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


@router.post("/projects/{pid}/operations/{oid}/execute")
async def execute_operation(pid: int, oid: int, payload: schemas.SingleRunRequest, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        ex = await services.run_single_operation(db, pid, oid, payload.model_dump())
    except Exception as exc:
        return _raise(exc)
    return await _exec_loaded(db, ex)


@router.get("/projects/{pid}/operations/{oid}/scenarios")
async def op_scenarios(pid: int, oid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    scs = await services.scenarios_referencing_operation(db, oid)
    counts = await services.scenario_step_counts(db, [s.id for s in scs])
    return [_sc_list(s, counts.get(s.id, 0)) for s in scs]


@router.get("/projects/{pid}/operations/{oid}/runs")
async def op_runs(pid: int, oid: int, limit: int = 50, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    exs = await services.operation_runs(db, pid, oid, limit)
    return [_exec(e) for e in exs]


@router.post("/projects/{pid}/operations/batch-delete")
async def batch_delete_operations(pid: int, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    ids = body.get("ids", [])
    for oid in ids:
        await services.delete_operation(db, oid)
    return {"deleted": len(ids)}


@router.post("/projects/{pid}/operations/batch-execute")
async def batch_execute_operations(pid: int, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    ids = body.get("ids", [])
    payload = {"environment_id": body.get("environment_id"), "variable_set_id": body.get("variable_set_id"),
               "trigger": "batch", "overrides": body.get("overrides", {})}
    try:
        ex = await services.run_batch(db, pid, ids, payload)
    except Exception as exc:
        return _raise(exc)
    return await _exec_loaded(db, ex)


@router.get("/projects/{pid}/domains")
async def list_domains(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    return await services.list_domains(db, pid)


@router.get("/projects/{pid}/contract/digest")
async def contract_digest(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    return await services.contract_digest(db, pid)


# ═════════════════════════════ 摄取 ═════════════════════════════
@router.post("/projects/{pid}/ingestion/specs")
async def ingest_specs(pid: int, file: UploadFile = File(...), db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    text = (await file.read()).decode("utf-8", errors="replace")
    try:
        result = await ingest_spec(db, pid, text, source="swagger")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return result


# ═════════════════════════════ 场景 ═════════════════════════════
@router.get("/projects/{pid}/scenarios")
async def list_scenarios(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    scs = await services.list_scenarios(db, pid)
    counts = await services.scenario_step_counts(db, [s.id for s in scs])
    return [_sc_list(s, counts.get(s.id, 0)) for s in scs]


@router.post("/projects/{pid}/scenarios")
async def create_scenario(pid: int, payload: schemas.ScenarioCreate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    try:
        s = await services.create_scenario(db, pid, payload.model_dump())
    except Exception as exc:
        return _raise(exc)
    return _sc(s, len(s.steps), 0)


@router.get("/projects/{pid}/scenarios/{sid}")
async def get_scenario(pid: int, sid: int, full: bool = False, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        s = await services.get_scenario(db, sid, full=full)
    except Exception as exc:
        return _raise(exc)
    if full:
        return _sc(s, len(s.steps), 0)
    return _sc_light(s)


@router.get("/projects/{pid}/scenarios/{sid}/steps/{order}")
async def get_scenario_step(pid: int, sid: int, order: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    """按需返回单个步骤的完整定义（展开步骤时调用，避免一次性拉取全部步骤大字段）。"""
    try:
        st = await services.get_step(db, sid, order)
    except Exception as exc:
        return _raise(exc)
    return _step(st)


@router.put("/projects/{pid}/scenarios/{sid}")
async def update_scenario(pid: int, sid: int, payload: schemas.ScenarioUpdate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        s = await services.update_scenario(db, sid, payload.model_dump(exclude_unset=True))
    except Exception as exc:
        return _raise(exc)
    return _sc(s, len(s.steps), 0)


@router.delete("/projects/{pid}/scenarios/{sid}")
async def delete_scenario(pid: int, sid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_scenario(db, sid)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


@router.post("/projects/{pid}/scenarios/batch-delete")
async def batch_delete_scenarios(pid: int, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    for sid in body.get("ids", []):
        await services.delete_scenario(db, sid)
    return {"deleted": len(body.get("ids", []))}


@router.post("/projects/{pid}/scenarios/{sid}/review")
async def review_scenario(pid: int, sid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    return _sc(await services.set_scenario_status(db, sid, "reviewed"), 0, 0)


@router.post("/projects/{pid}/scenarios/{sid}/activate")
async def activate_scenario(pid: int, sid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    return _sc(await services.set_scenario_status(db, sid, "active"), 0, 0)


@router.post("/projects/{pid}/scenarios/{sid}/revert")
async def revert_scenario(pid: int, sid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    return _sc(await services.set_scenario_status(db, sid, "draft"), 0, 0)


@router.post("/projects/{pid}/scenarios/{sid}/copy")
async def copy_scenario(pid: int, sid: int, body: dict = {}, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    target_pid = body.get("target_project_id") or pid
    s = await services.copy_scenario(db, sid, target_pid)
    return _sc(s, len(s.steps), 0)


@router.post("/projects/{pid}/scenarios/{sid}/run")
async def run_scenario(pid: int, sid: int, payload: schemas.ScenarioRunRequest, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        ex = await services.run_scenario(db, pid, sid, payload.model_dump())
    except Exception as exc:
        return _raise(exc)
    return await _exec_loaded(db, ex)


@router.post("/projects/{pid}/scenarios/{sid}/dry-run")
async def dry_run_scenario(pid: int, sid: int, payload: schemas.ScenarioRunRequest, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    # 试跑：执行但不落库（返回结果）
    ex = await services.run_scenario(db, pid, sid, payload.model_dump())
    ex = await services.get_execution(db, ex.id)
    # 删除刚落库的执行记录，仅返回结果
    await services.delete_execution(db, ex.id)
    return _exec(ex)


@router.get("/projects/{pid}/scenarios/{sid}/variables")
async def scenario_variables(pid: int, sid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    s = await services.get_scenario(db, sid)
    scope = await services._build_scope(db, s.variable_set_id, None)
    return {"variables": list(scope.keys()), "variable_set_id": s.variable_set_id}


@router.get("/projects/{pid}/scenarios/{sid}/runs")
async def scenario_runs(pid: int, sid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    exs = await services.list_executions(db, pid, {"kind": "scenario"})
    out = []
    for e in exs:
        e = await services.get_execution(db, e.id)
        if any((s.scenario_id == sid) for s in e.steps):
            out.append(_exec(e))
    return out


@router.post("/projects/{pid}/generation/skeleton")
async def generate_skeleton(pid: int, body: dict = {}, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    s = await services.generate_skeleton(db, pid, body.get("domain"))
    return _sc(s, len(s.steps), 0)


@router.get("/projects/{pid}/scenarios/export")
async def export_scenarios(pid: int, ids: str = Query(""), db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    id_list = [int(i) for i in ids.split(",") if i.strip()]
    bundles = []
    for sid in id_list:
        try:
            s = await services.get_scenario(db, sid, full=True)
            bundles.append(services.export_scenario_bundle(s))
        except Exception:
            continue
    return {"version": 1, "bundles": bundles}


@router.post("/projects/{pid}/scenarios/import")
async def import_scenarios(pid: int, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    apply = body.get("apply", True)
    result = await services.import_scenario_bundle(db, pid, body.get("bundle", {}), apply)
    return result


# ═════════════════════════════ 环境 ═════════════════════════════
@router.get("/projects/{pid}/environments")
async def list_environments(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    envs = await services.list_environments(db, pid)
    return [_env(e, await services.environment_task_count(db, e.id)) for e in envs]


@router.post("/projects/{pid}/environments")
async def create_environment(pid: int, payload: schemas.EnvironmentCreate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    e = await services.create_environment(db, pid, payload.model_dump())
    return _env(e, 0)


@router.get("/projects/{pid}/environments/{eid}")
async def get_environment(pid: int, eid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    e = await db.get(ACEnvironment, eid)
    if not e:
        raise HTTPException(404, "环境不存在")
    return _env(e, await services.environment_task_count(db, eid))


@router.put("/projects/{pid}/environments/{eid}")
async def update_environment(pid: int, eid: int, payload: schemas.EnvironmentUpdate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        e = await services.update_environment(db, eid, payload.model_dump(exclude_unset=True))
    except Exception as exc:
        return _raise(exc)
    return _env(e, await services.environment_task_count(db, eid))


@router.delete("/projects/{pid}/environments/{eid}")
async def delete_environment(pid: int, eid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_environment(db, eid)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


@router.post("/projects/{pid}/environments/batch-delete")
async def batch_delete_environments(pid: int, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    for eid in body.get("ids", []):
        await services.delete_environment(db, eid)
    return {"deleted": len(body.get("ids", []))}


@router.get("/projects/{pid}/environments/{eid}/tasks")
async def env_tasks(pid: int, eid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    res = await db.execute(ACTask.__table__.select().where(ACTask.environment_id == eid))  # type: ignore
    rows = res.fetchall()
    return [{"id": r.id, "name": r.name, "status": r.status} for r in rows]


# ═════════════════════════════ 变量集 ═════════════════════════════
@router.get("/projects/{pid}/variable-sets")
async def list_variable_sets(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    return [_vs(v) for v in await services.list_variable_sets(db, pid)]


@router.post("/projects/{pid}/variable-sets")
async def create_variable_set(pid: int, payload: schemas.VariableSetCreate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    v = await services.create_variable_set(db, pid, payload.model_dump())
    return _vs(v)


@router.get("/projects/{pid}/variable-sets/{vid}")
async def get_variable_set(pid: int, vid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    v = await db.get(ACVariableSet, vid)
    if not v:
        raise HTTPException(404, "变量集不存在")
    return _vs(v)


@router.put("/projects/{pid}/variable-sets/{vid}")
async def update_variable_set(pid: int, vid: int, payload: schemas.VariableSetUpdate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        v = await services.update_variable_set(db, vid, payload.model_dump(exclude_unset=True))
    except Exception as exc:
        return _raise(exc)
    return _vs(v)


@router.delete("/projects/{pid}/variable-sets/{vid}")
async def delete_variable_set(pid: int, vid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_variable_set(db, vid)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


@router.put("/projects/{pid}/variable-sets/{vid}/entries/{name}")
async def put_entry(pid: int, vid: int, name: str, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    e = await services.put_variable_entry(db, vid, name, body.get("value", ""), body.get("value_type", "text"))
    return {"id": e.id, "name": e.name, "value": e.value, "value_type": e.value_type}


@router.delete("/projects/{pid}/variable-sets/{vid}/entries/{name}")
async def del_entry(pid: int, vid: int, name: str, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_variable_entry(db, vid, name)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


@router.post("/projects/{pid}/variable-sets/batch-delete")
async def batch_delete_vs(pid: int, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    for vid in body.get("ids", []):
        await services.delete_variable_set(db, vid)
    return {"deleted": len(body.get("ids", []))}


# ═════════════════════════════ 数据集 ═════════════════════════════
@router.get("/projects/{pid}/datasets")
async def list_datasets(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    return [_ds(d, await services.dataset_used_by(db, d.id)) for d in await services.list_datasets(db, pid)]


@router.post("/projects/{pid}/datasets")
async def create_dataset(pid: int, payload: schemas.DatasetCreate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    d = await services.create_dataset(db, pid, payload.model_dump())
    return _ds(d, 0)


@router.get("/projects/{pid}/datasets/{did}")
async def get_dataset(pid: int, did: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        d = await services.get_dataset(db, did)
    except Exception as exc:
        return _raise(exc)
    return _ds(d, await services.dataset_used_by(db, did))


@router.put("/projects/{pid}/datasets/{did}")
async def update_dataset(pid: int, did: int, payload: schemas.DatasetUpdate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        d = await services.update_dataset(db, did, payload.model_dump(exclude_unset=True))
    except Exception as exc:
        return _raise(exc)
    return _ds(d, await services.dataset_used_by(db, did))


@router.delete("/projects/{pid}/datasets/{did}")
async def delete_dataset(pid: int, did: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_dataset(db, did)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


@router.post("/projects/{pid}/datasets/{did}/rows")
async def append_row(pid: int, did: int, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    d = await services.get_dataset(db, did)
    d.rows = d.rows + [body.get("row", {})]
    await db.commit()
    await db.refresh(d)
    return _ds(d, await services.dataset_used_by(db, did))


@router.put("/projects/{pid}/datasets/{did}/rows/{index}")
async def update_row(pid: int, did: int, index: int, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    d = await services.get_dataset(db, did)
    if index < 0 or index >= len(d.rows):
        raise HTTPException(404, "行不存在")
    d.rows[index] = body.get("row", {})
    await db.commit()
    await db.refresh(d)
    return _ds(d, await services.dataset_used_by(db, did))


@router.delete("/projects/{pid}/datasets/{did}/rows/{index}")
async def delete_row(pid: int, did: int, index: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    d = await services.get_dataset(db, did)
    if index < 0 or index >= len(d.rows):
        raise HTTPException(404, "行不存在")
    d.rows = d.rows[:index] + d.rows[index + 1:]
    await db.commit()
    await db.refresh(d)
    return _ds(d, await services.dataset_used_by(db, did))


@router.post("/projects/{pid}/datasets/{did}/import")
async def import_csv(pid: int, did: int, file: UploadFile = File(...), db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    text = (await file.read()).decode("utf-8", errors="replace")
    try:
        d = await services.dataset_import_csv(db, did, text)
    except Exception as exc:
        return _raise(exc)
    return _ds(d, await services.dataset_used_by(db, did))


@router.get("/projects/{pid}/datasets/{did}/export.csv")
async def export_csv(pid: int, did: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    from fastapi.responses import PlainTextResponse
    try:
        d = await services.get_dataset(db, did)
    except Exception as exc:
        return _raise(exc)
    return PlainTextResponse(services.dataset_export_csv(d), media_type="text/csv")


@router.post("/projects/{pid}/datasets/batch-delete")
async def batch_delete_datasets(pid: int, body: dict, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    for did in body.get("ids", []):
        await services.delete_dataset(db, did)
    return {"deleted": len(body.get("ids", []))}


@router.get("/projects/{pid}/datasets/{did}/scenarios")
async def dataset_scenarios(pid: int, did: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    n = await services.dataset_used_by(db, did)
    return {"count": n}


# ═════════════════════════════ 夹具 ═════════════════════════════
@router.get("/projects/{pid}/fixtures")
async def list_fixtures(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    return [_fx(f) for f in await services.list_fixtures(db, pid)]


@router.post("/projects/{pid}/fixtures")
async def upload_fixture(pid: int, file: UploadFile = File(...), name: str | None = None,
                         db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    data = await file.read()
    fx = await services.create_fixture(db, pid, name or file.filename or "fixture",
                                       file.filename or "", file.content_type or "application/octet-stream", data)
    return _fx(fx)


@router.get("/projects/{pid}/fixtures/{fid}")
async def get_fixture(pid: int, fid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        f = await services.get_fixture(db, fid)
    except Exception as exc:
        return _raise(exc)
    return _fx(f)


@router.get("/projects/{pid}/fixtures/{fid}/content")
async def fixture_content(pid: int, fid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    from fastapi.responses import Response
    f = await services.get_fixture(db, fid)
    return Response(content=f.data or b"", media_type=f.content_type or "application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{f.filename}"'})


@router.delete("/projects/{pid}/fixtures/{fid}")
async def delete_fixture(pid: int, fid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_fixture(db, fid)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


# ═════════════════════════════ 执行记录 ═════════════════════════════
@router.get("/projects/{pid}/runs")
async def list_runs(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok),
                    kind: str | None = None, status: str | None = None, limit: int = 100):
    await services.get_project(db, pid)
    exs = await services.list_executions(db, pid, {"kind": kind, "status": status, "limit": limit})
    return [_exec(e) for e in exs]


@router.get("/projects/{pid}/runs/{eid}")
async def get_run(pid: int, eid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        e = await services.get_execution(db, eid)
    except Exception as exc:
        return _raise(exc)
    return _exec(e)


@router.delete("/projects/{pid}/runs/{eid}")
async def delete_run(pid: int, eid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_execution(db, eid)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


# ═════════════════════════════ 任务 ═════════════════════════════
@router.get("/projects/{pid}/tasks")
async def list_tasks(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    return [_task(t) for t in await services.list_tasks(db, pid)]


@router.post("/projects/{pid}/tasks")
async def create_task(pid: int, payload: schemas.TaskCreate, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    await services.get_project(db, pid)
    t = await services.create_task(db, pid, payload.model_dump())
    return _task(t)


@router.get("/projects/{pid}/tasks/{tid}")
async def get_task(pid: int, tid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        t = await services.get_task(db, tid)
    except Exception as exc:
        return _raise(exc)
    return _task(t)


@router.delete("/projects/{pid}/tasks/{tid}")
async def delete_task(pid: int, tid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        await services.delete_task(db, tid)
    except Exception as exc:
        return _raise(exc)
    return {"ok": True}


@router.post("/projects/{pid}/tasks/{tid}/run")
async def run_task(pid: int, tid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        t = await services.run_task(db, tid)
    except Exception as exc:
        return _raise(exc)
    return _task(t)


@router.post("/projects/{pid}/tasks/{tid}/rerun")
async def rerun_task(pid: int, tid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        t = await services.run_task(db, tid)
    except Exception as exc:
        return _raise(exc)
    return _task(t)


@router.post("/projects/{pid}/tasks/{tid}/abort")
async def abort_task(pid: int, tid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        t = await services.abort_task(db, tid)
    except Exception as exc:
        return _raise(exc)
    return _task(t)


@router.get("/projects/{pid}/tasks/{tid}/report")
async def task_report(pid: int, tid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    try:
        return await services.task_report(db, tid)
    except Exception as exc:
        return _raise(exc)


# ═════════════════════════════ 覆盖率 ═════════════════════════════
@router.get("/projects/{pid}/coverage")
async def coverage(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    return await services.coverage(db, pid)


@router.get("/projects/{pid}/coverage/gaps")
async def coverage_gaps(pid: int, db: AsyncSession = Depends(get_session), _: None = Depends(_ok)):
    cov = await services.coverage(db, pid)
    return {"gaps": cov["gaps"]}
