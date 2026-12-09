"""Composed router for the regression module.

The first architecture pass keeps the legacy endpoint implementation in
``api_router`` and composes its route objects here. This allows callers to
move to the domain router without changing URLs or registering duplicates.
"""

from fastapi import APIRouter

from app.modules.regression.routers import (
    environments,
    imports,
    operations,
    overview,
    regression_data,
    reports,
    tasks,
)

router = APIRouter()
for domain_router in (
    overview.router,
    environments.router,
    regression_data.router,
    imports.router,
    tasks.router,
    reports.router,
    operations.router,
):
    router.routes.extend(domain_router.routes)

__all__ = ["router"]
