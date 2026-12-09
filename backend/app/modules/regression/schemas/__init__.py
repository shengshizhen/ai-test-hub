"""Request schemas for the regression testing API."""

from app.modules.regression.schemas.environment import EnvironmentIn, EnvironmentPatch
from app.modules.regression.schemas.operation import ScheduleIn, SchedulePatch
from app.modules.regression.schemas.regression_data import (
    DataBatchIn,
    DataIn,
    DataPatch,
    ShareLinkParseIn,
)
from app.modules.regression.schemas.task import TaskIn

__all__ = [
    "DataBatchIn",
    "DataIn",
    "DataPatch",
    "EnvironmentIn",
    "EnvironmentPatch",
    "ScheduleIn",
    "SchedulePatch",
    "ShareLinkParseIn",
    "TaskIn",
]
