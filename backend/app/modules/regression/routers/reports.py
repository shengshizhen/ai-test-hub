"""Regression report endpoints."""

from app.modules.regression.routers._legacy_group import legacy_group

router = legacy_group("/reports")
