"""TestSuite/TestCase 的异步 CRUD（per-project）。

设计要点（对齐 test-evaluation spec、Design Doc §8）：

  - **project 作用域过滤是隔离关键**：``get_suite(db, sid, project_id)`` 与
    ``delete_suite`` 都按 ``(id, project_id)`` 双键查询——非成员拿到他项目 sid
    时直接返 None，由 router 统一转 403「禁止访问」，不暴露存在性。
  - **级联删除**：TestCase 经 ``test_suites.id ondelete=CASCADE``（models.py
    1.1 接好）自动清理；``delete_suite`` 只删 suite 一行。
  - **bulk 一次事务**：``bulk_add_cases`` 在 router 全量校验 matcher 后调用，
    一次性 add+commit；不在此处做 matcher 校验（YAGNI，校验集中在 router）。
  - **position 排序**：``list_cases`` 按 ``(position, id)`` 稳定排序；批量导入
    按输入顺序赋 position（0,1,2,...）。
"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import TestCase, TestSuite


# ============================ TestSuite ============================


async def create_suite(db: AsyncSession, *, project_id: int, name: str) -> TestSuite:
    """创建测试集（归属当前 project）。commit + refresh 后返回。"""
    suite = TestSuite(project_id=project_id, name=name)
    db.add(suite)
    await db.commit()
    await db.refresh(suite)
    return suite


async def list_suites(db: AsyncSession, project_id: int) -> list[TestSuite]:
    """列出当前 project 的全部测试集，按 created_at 稳定排序。"""
    result = await db.execute(
        select(TestSuite)
        .where(TestSuite.project_id == project_id)
        .order_by(TestSuite.created_at, TestSuite.id)
    )
    return list(result.scalars().all())


async def get_or_create_placeholder(db: AsyncSession, project_id: int) -> TestSuite:
    """获取或创建占位测试集（供对话型流水线 run 使用）。

    对话型流水线不需要测试集，但 PipelineRun.suite_id 有 NOT NULL 约束，
    故为每个 project 创建一个名为 "__conversation__" 的占位测试集。
    幂等：已存在时直接返回。
    """
    result = await db.execute(
        select(TestSuite).where(
            TestSuite.project_id == project_id,
            TestSuite.name == "__conversation__",
        )
    )
    suite = result.scalars().first()
    if suite is not None:
        return suite
    suite = TestSuite(project_id=project_id, name="__conversation__")
    db.add(suite)
    await db.commit()
    await db.refresh(suite)
    return suite


async def get_suite(
    db: AsyncSession, suite_id: int, project_id: int
) -> TestSuite | None:
    """按 (suite_id, project_id) 双键查；不存在或属他项目都返回 None。

    project 作用域过滤是隔离关键：非成员持他项目 sid 走此路径得 None，
    由 router 统一 403（抗枚举，不暴露存在性）。
    """
    result = await db.execute(
        select(TestSuite).where(
            TestSuite.id == suite_id, TestSuite.project_id == project_id
        )
    )
    return result.scalars().first()


async def delete_suite(db: AsyncSession, suite_id: int, project_id: int) -> bool:
    """删 suite；cases 经 ondelete=CASCADE 自动清。返回是否真删了一行。"""
    suite = await get_suite(db, suite_id, project_id)
    if suite is None:
        return False
    await db.delete(suite)
    await db.commit()
    return True


# ============================ TestCase ============================


async def add_case(
    db: AsyncSession,
    *,
    suite_id: int,
    name: str,
    prompt: str,
    expected: str,
    matcher: str,
    matcher_params: dict | None = None,
) -> TestCase:
    """逐条新增用例；position 取当前 suite 内最大 position + 1（首条 = 0）。"""
    position = await _next_position(db, suite_id)
    case = TestCase(
        suite_id=suite_id,
        name=name,
        prompt=prompt,
        expected=expected,
        matcher=matcher,
        matcher_params=matcher_params or {},
        position=position,
    )
    db.add(case)
    await db.commit()
    await db.refresh(case)
    return case


async def list_cases(db: AsyncSession, suite_id: int) -> list[TestCase]:
    """列出 suite 内全部用例，按 (position, id) 稳定排序。"""
    result = await db.execute(
        select(TestCase)
        .where(TestCase.suite_id == suite_id)
        .order_by(TestCase.position, TestCase.id)
    )
    return list(result.scalars().all())


async def get_case_with_project(
    db: AsyncSession, case_id: int, project_id: int
) -> TestCase | None:
    """按 case_id 取用例并校验其归属 project（join test_suites）。

    用于单条 case 的 PATCH/DELETE：project 隔离必须在 SQL 层完成，避免
    同步访问 ``case.suite`` 关系触发 greenlet 错误，也不暴露跨项目存在性。
    不属当前 project / 不存在 → None（router 统一 403）。
    """
    result = await db.execute(
        select(TestCase)
        .join(TestSuite, TestSuite.id == TestCase.suite_id)
        .where(TestCase.id == case_id, TestSuite.project_id == project_id)
    )
    return result.scalars().first()


async def update_case(
    db: AsyncSession, case_id: int, fields: dict
) -> TestCase | None:
    """部分更新用例（仅更新 fields 中出现的列）。返回更新后对象；找不到返回 None。"""
    case = await db.get(TestCase, case_id)
    if case is None:
        return None
    for key, value in fields.items():
        setattr(case, key, value)
    await db.commit()
    await db.refresh(case)
    return case


async def delete_case(db: AsyncSession, case_id: int) -> bool:
    """删用例；返回是否真删了一行。"""
    case = await db.get(TestCase, case_id)
    if case is None:
        return False
    await db.delete(case)
    await db.commit()
    return True


async def bulk_add_cases(
    db: AsyncSession, suite_id: int, items: list[dict]
) -> list[TestCase]:
    """批量新增用例，一次事务 add + commit。**调用方须先全量校验 matcher**。

    position 按输入顺序赋值（0,1,2,... 起始于当前 suite 已有数量）。
    任一插入失败会回滚整批（SQLAlchemy 默认事务语义），保证不创建部分。
    """
    base = await _next_position(db, suite_id)
    cases = []
    for offset, item in enumerate(items):
        case = TestCase(
            suite_id=suite_id,
            name=item["name"],
            prompt=item["prompt"],
            expected=item["expected"],
            matcher=item["matcher"],
            matcher_params=item.get("matcher_params") or {},
            position=base + offset,
        )
        db.add(case)
        cases.append(case)
    await db.commit()
    for c in cases:
        await db.refresh(c)
    return cases


async def _next_position(db: AsyncSession, suite_id: int) -> int:
    """返回 suite 内下一个可用 position（当前最大 + 1，空 suite 返 0）。"""
    result = await db.execute(
        select(TestCase.position)
        .where(TestCase.suite_id == suite_id)
        .order_by(TestCase.position.desc())
        .limit(1)
    )
    row = result.first()
    return (row[0] + 1) if row is not None else 0
