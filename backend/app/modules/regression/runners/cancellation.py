"""Cooperative cancellation checks for regression task execution."""

from __future__ import annotations

from sqlalchemy import select

from app.db import session as db_session
from app.db.models import AutomationRegressionTask


class RegressionCancelledError(RuntimeError):
    """Raised when a regression task has requested cooperative cancellation."""

    def __init__(self, message: str, *, attempt_no: int = 0):
        super().__init__(message)
        self.attempt_no = attempt_no


async def raise_if_task_cancelled(task_id: int) -> None:
    """Read cancellation state in a short independent database session."""
    async with db_session.SessionLocal() as db:
        cancel_requested = await db.scalar(
            select(AutomationRegressionTask.cancel_requested).where(
                AutomationRegressionTask.id == task_id
            )
        )
    if cancel_requested:
        raise RegressionCancelledError("regression task cancelled")
