"""Domain router groups for the regression module."""

from app.modules.regression.routers import (
    environments,
    imports,
    operations,
    overview,
    regression_data,
    reports,
    tasks,
)

__all__ = [
    "environments",
    "imports",
    "operations",
    "overview",
    "regression_data",
    "reports",
    "tasks",
]
