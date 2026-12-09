"""Persistence operations for regression data."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.db.models import AutomationRegressionData


async def get_by_id(
    db: AsyncSession,
    project_id: int,
    data_id: int,
) -> AutomationRegressionData | None:
    return await db.scalar(
        select(AutomationRegressionData).where(
            AutomationRegressionData.id == data_id,
            AutomationRegressionData.project_id == project_id,
        )
    )


async def get_by_id_deferred_debug(
    db: AsyncSession,
    project_id: int,
    data_id: int,
) -> AutomationRegressionData | None:
    """单条读取但不加载 debug_result 大列(可能达 MB 级)，列表/详情序列化用。

    debug_result 仅在 debug_data / get_data_debug 端点需要完整值，
    那两处应改用 ``get_by_id``(全量加载)。
    """
    return await db.scalar(
        select(AutomationRegressionData)
        .options(defer(AutomationRegressionData.debug_result))
        .where(
            AutomationRegressionData.id == data_id,
            AutomationRegressionData.project_id == project_id,
        )
    )
