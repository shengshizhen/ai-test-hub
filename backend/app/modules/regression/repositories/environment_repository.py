"""Persistence operations for regression environments."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationRegressionEnvironment


async def get_by_id(
    db: AsyncSession,
    project_id: int,
    environment_id: int,
) -> AutomationRegressionEnvironment | None:
    return await db.scalar(
        select(AutomationRegressionEnvironment).where(
            AutomationRegressionEnvironment.id == environment_id,
            AutomationRegressionEnvironment.project_id == project_id,
        )
    )
