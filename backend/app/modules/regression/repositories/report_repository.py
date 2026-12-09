"""Persistence operations for regression reports."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationRegressionReport


async def get_by_id(
    db: AsyncSession,
    project_id: int,
    report_id: int,
) -> AutomationRegressionReport | None:
    return await db.scalar(
        select(AutomationRegressionReport).where(
            AutomationRegressionReport.id == report_id,
            AutomationRegressionReport.project_id == project_id,
        )
    )
