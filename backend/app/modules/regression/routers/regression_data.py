"""Regression data endpoints excluding Excel import endpoints."""

from app.modules.regression.routers._legacy_group import legacy_group

router = legacy_group("/data")
router.routes = [
    route
    for route in router.routes
    if "/data/import" not in route.path
]
