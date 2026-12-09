"""Router composition contracts for the regression module."""

from app.main import app
from app.modules.regression import api_router
from app.modules.regression import router as regression_router


def test_compatibility_router_and_composed_router_expose_same_routes():
    legacy_routes = {
        (method, route.path)
        for route in api_router.router.routes
        for method in route.methods
    }
    composed_routes = {
        (method, route.path)
        for route in regression_router.router.routes
        for method in route.methods
    }

    assert composed_routes == legacy_routes


def test_application_registers_composed_router_without_duplicates():
    app_routes = {
        (method, route.path)
        for route in app.routes
        if route.path.startswith("/api/projects/{pid}/automation/regression")
        for method in route.methods
    }
    composed_routes = {
        (method, route.path)
        for route in regression_router.router.routes
        for method in route.methods
    }

    assert app_routes == composed_routes
