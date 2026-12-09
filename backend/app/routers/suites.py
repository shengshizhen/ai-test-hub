"""TestSuite/TestCase CRUD + 批量导入 API（Task 2.2）。

设计要点（对齐 Design Doc §8 suites、test-evaluation spec、RBAC spec）：

  - **prefix**：``/api/projects/{pid}/suites``（suite/case 资源树）。cases 子资源
    挂在 suite 下（创建/列表/批量）；单条 case 的 PATCH/DELETE 走 sibling 前缀
    ``/api/projects/{pid}/cases/{cid}``（同一文件用第二个 APIRouter，参考
    main.py secrets ``as secret_router`` 的多 router 避名冲突模式）。
  - **鉴权**：所有路由 ``Depends(require_project_member())``（member+）。
    抗枚举：非成员 / 跨项目 / 项目不存在 → 同一 ``HTTPException(403, "禁止访问")``，
    与 projects/configs 现有行为一致，不泄露资源存在性。
  - **matcher 校验**：枚举集合来自 ``app.services.evaluator.MATCHERS``（不在 DB
    加 CHECK，避免跨方言问题，models.py 注释已说明）。逐条非法 → 422「matcher 非法」；
    批量内任一非法 → 400「批量导入格式非法」整体拒绝（不创建部分）。
  - **批量解析在 router 层**（不污染 repository）：``json.loads`` / ``csv.DictReader``，
    无 eval/shell；非法整体拒绝并给出原因。
  - **级联删除**：删 suite 直接调 ``delete_suite``，cases 经
    ``test_suites.id ondelete=CASCADE`` 自动清（1.1 接好）。
"""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Project, ProjectMember
from app.db.session import get_session
from app.deps import require_project_member
from app.services import suite_repository as repo
from app.services.evaluator import MATCHERS

# 主 router：suite 树（含 cases 子资源）
router = APIRouter(prefix="/api/projects/{pid}/suites", tags=["suites"])
# sibling router：单条 case 的 PATCH/DELETE（与 suites 同 pid 前缀，不同末段）
cases_router = APIRouter(prefix="/api/projects/{pid}/cases", tags=["suites"])


# ============================ Pydantic 模型 ============================


class SuiteIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class SuiteOut(BaseModel):
    id: int
    project_id: int
    name: str
    created_at: datetime

    @classmethod
    def from_model(cls, s) -> "SuiteOut":
        return cls(id=s.id, project_id=s.project_id, name=s.name, created_at=s.created_at)


class CaseIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    prompt: str
    expected: str
    matcher: str
    matcher_params: dict | None = None


class CaseOut(BaseModel):
    id: int
    suite_id: int
    name: str
    prompt: str
    expected: str
    matcher: str
    matcher_params: dict
    position: int

    @classmethod
    def from_model(cls, c) -> "CaseOut":
        return cls(
            id=c.id, suite_id=c.suite_id, name=c.name, prompt=c.prompt,
            expected=c.expected, matcher=c.matcher,
            matcher_params=c.matcher_params or {}, position=c.position,
        )


class CasePatch(BaseModel):
    """PATCH 部分更新：所有字段可选。matcher 若提供须仍在枚举内。"""
    name: str | None = Field(default=None, min_length=1, max_length=200)
    prompt: str | None = None
    expected: str | None = None
    matcher: str | None = None
    matcher_params: dict | None = None


class BulkIn(BaseModel):
    format: Literal["json", "csv"]
    data: str


# ============================ 内部辅助 ============================


async def _own_suite(
    db: AsyncSession, sid: int, pid: int
):
    """加载当前 project 的 suite；不存在/属他项目 → 403（抗枚举）。"""
    suite = await repo.get_suite(db, sid, pid)
    if suite is None:
        raise HTTPException(403, "禁止访问")
    return suite


def _validate_matcher(matcher: str) -> None:
    """matcher 不在枚举内 → 422「matcher 非法」。逐条用。"""
    if matcher not in MATCHERS:
        raise HTTPException(422, f"匹配方式不支持，可用值为：{', '.join(sorted(MATCHERS))}")


def _parse_bulk_json(data: str) -> list[dict]:
    """解析 JSON 批量导入。返回规整后的 dict 列表；非法 → raise ValueError(msg)。"""
    try:
        parsed = json.loads(data)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 格式有误，请检查粘贴内容") from e
    if not isinstance(parsed, list):
        raise ValueError("顶层必须是数组")
    items: list[dict] = []
    for i, el in enumerate(parsed):
        if not isinstance(el, dict):
            raise ValueError(f"第 {i + 1} 条不是对象")
        missing = [k for k in ("name", "prompt", "expected", "matcher") if k not in el]
        if missing:
            raise ValueError(f"第 {i + 1} 条缺字段: {','.join(missing)}")
        if el["matcher"] not in MATCHERS:
            raise ValueError(f"第 {i + 1} 条匹配方式不支持: {el['matcher']!r}，可用值为：{', '.join(sorted(MATCHERS))}")
        items.append({
            "name": str(el["name"]),
            "prompt": str(el["prompt"]),
            "expected": str(el["expected"]),
            "matcher": str(el["matcher"]),
            "matcher_params": el.get("matcher_params") or {},
        })
    return items


def _parse_bulk_csv(data: str) -> list[dict]:
    """解析 CSV 批量导入（首行表头）。返回规整后的 dict 列表；非法 → ValueError。"""
    reader = csv.DictReader(io.StringIO(data))
    required = {"name", "prompt", "expected", "matcher"}
    if reader.fieldnames is None or not required.issubset(reader.fieldnames):
        raise ValueError(f"CSV 表头缺列，须包含: {','.join(sorted(required))}")
    items: list[dict] = []
    for i, row in enumerate(reader):
        # DictReader 对缺列填 None；空行 row 全为 None
        if row.get("name") is None:
            raise ValueError(f"第 {i + 1} 行缺 name")
        for k in ("name", "prompt", "expected", "matcher"):
            if row.get(k) is None or row[k] == "":
                raise ValueError(f"第 {i + 1} 行缺 {k}")
        if row["matcher"] not in MATCHERS:
            raise ValueError(f"第 {i + 1} 行匹配方式不支持: {row['matcher']!r}，可用值为：{', '.join(sorted(MATCHERS))}")
        items.append({
            "name": row["name"],
            "prompt": row["prompt"],
            "expected": row["expected"],
            "matcher": row["matcher"],
            "matcher_params": {},  # CSV 不承载 matcher_params
        })
    return items


# ============================ TestSuite 路由 ============================


@router.post("", status_code=201, response_model=SuiteOut)
async def create_suite(
    payload: SuiteIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """创建测试集（归属当前 project）。"""
    project, _member = ctx
    suite = await repo.create_suite(db, project_id=project.id, name=payload.name)
    return SuiteOut.from_model(suite)


@router.get("", response_model=list[SuiteOut])
async def list_suites(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """列出当前 project 的全部测试集。"""
    project, _member = ctx
    return [SuiteOut.from_model(s) for s in await repo.list_suites(db, project.id)]


@router.delete("/{sid}", status_code=204)
async def delete_suite(
    sid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """删 suite（member+）。cases 经 ondelete=CASCADE 自动清。

    不存在/属他项目 → 403（抗枚举，与项目级非成员不可区分）。
    """
    project, _member = ctx
    ok = await repo.delete_suite(db, sid, project.id)
    if not ok:
        raise HTTPException(403, "禁止访问")
    return None


# ============================ TestCase 路由（suite 子树） ============================


@router.post("/{sid}/cases", status_code=201, response_model=CaseOut)
async def create_case(
    payload: CaseIn,
    sid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """逐条新增用例。matcher 不在枚举 → 422；suite 不属当前 project → 403。"""
    project, _member = ctx
    suite = await _own_suite(db, sid, project.id)
    _validate_matcher(payload.matcher)
    case = await repo.add_case(
        db, suite_id=suite.id, name=payload.name, prompt=payload.prompt,
        expected=payload.expected, matcher=payload.matcher,
        matcher_params=payload.matcher_params,
    )
    return CaseOut.from_model(case)


@router.get("/{sid}/cases", response_model=list[CaseOut])
async def list_cases(
    sid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """列出 suite 内全部用例（按 position 排序）。suite 不属当前 project → 403。"""
    project, _member = ctx
    suite = await _own_suite(db, sid, project.id)
    return [CaseOut.from_model(c) for c in await repo.list_cases(db, suite.id)]


@router.post("/{sid}/cases/bulk")
async def bulk_add_cases(
    payload: BulkIn,
    sid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """批量粘贴导入用例（JSON/CSV）。格式非法整体拒绝（不创建部分）→ 400。

    成功 → 200 ``{created: N}``。
    """
    project, _member = ctx
    suite = await _own_suite(db, sid, project.id)
    try:
        items = _parse_bulk_json(payload.data) if payload.format == "json" \
            else _parse_bulk_csv(payload.data)
    except ValueError as e:
        raise HTTPException(400, f"批量导入数据格式有误：{e}") from e
    cases = await repo.bulk_add_cases(db, suite.id, items)
    return {"created": len(cases)}


# ============================ 单条 TestCase 路由（sibling prefix） ============================


@cases_router.patch("/{cid}", response_model=CaseOut)
async def patch_case(
    cid: int,
    payload: CasePatch,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """部分更新用例。matcher 若提供须在枚举内（否则 422）；跨 project → 403。"""
    project, _member = ctx
    # project 隔离在 SQL 层（join test_suites），不访问 case.suite 关系
    if await repo.get_case_with_project(db, cid, project.id) is None:
        raise HTTPException(403, "禁止访问")
    fields = payload.model_dump(exclude_unset=True)
    if "matcher" in fields and fields["matcher"] is not None:
        _validate_matcher(fields["matcher"])
    updated = await repo.update_case(db, cid, fields)
    return CaseOut.from_model(updated)


@cases_router.delete("/{cid}", status_code=204)
async def delete_case(
    cid: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """删用例。不存在/属他项目 → 403（抗枚举）。"""
    project, _member = ctx
    # project 隔离在 SQL 层（join test_suites），不访问 case.suite 关系
    if await repo.get_case_with_project(db, cid, project.id) is None:
        raise HTTPException(403, "禁止访问")
    await repo.delete_case(db, cid)
    return None
