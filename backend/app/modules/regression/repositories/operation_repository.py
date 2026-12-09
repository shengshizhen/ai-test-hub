"""Persistence operations for imports, schedules, and alerts."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AutomationRegressionAlert,
    AutomationRegressionImport,
    AutomationRegressionSchedule,
)


async def get_import_by_id(
    db: AsyncSession,
    project_id: int,
    import_id: int,
) -> AutomationRegressionImport | None:
    return await db.scalar(
        select(AutomationRegressionImport).where(
            AutomationRegressionImport.id == import_id,
            AutomationRegressionImport.project_id == project_id,
        )
    )


async def get_schedule_by_id(
    db: AsyncSession,
    project_id: int,
    schedule_id: int,
) -> AutomationRegressionSchedule | None:
    return await db.scalar(
        select(AutomationRegressionSchedule).where(
            AutomationRegressionSchedule.id == schedule_id,
            AutomationRegressionSchedule.project_id == project_id,
        )
    )


async def get_alert_by_id(
    db: AsyncSession,
    project_id: int,
    alert_id: int,
) -> AutomationRegressionAlert | None:
    return await db.scalar(
        select(AutomationRegressionAlert).where(
            AutomationRegressionAlert.id == alert_id,
            AutomationRegressionAlert.project_id == project_id,
        )
    )
