"""Persistence operations for regression tasks."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationRegressionTask


async def get_by_id(
    db: AsyncSession,
    project_id: int,
    task_id: int,
) -> AutomationRegressionTask | None:
    return await db.scalar(
        select(AutomationRegressionTask).where(
            AutomationRegressionTask.id == task_id,
            AutomationRegressionTask.project_id == project_id,
        )
    )
