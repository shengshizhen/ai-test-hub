"""Build a domain router from the legacy-compatible endpoint definitions."""

from fastapi import APIRouter

from app.modules.regression import api_router


def legacy_group(*suffixes: str) -> APIRouter:
    """Return an isolated router containing the requested endpoint suffixes."""
    router = APIRouter()
    for route in api_router.router.routes:
        path = route.path
        if any(path.endswith(suffix) or suffix in path for suffix in suffixes):
            router.routes.append(route)
    return router
