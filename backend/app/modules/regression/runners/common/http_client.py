"""Shared HTTP client construction for regression runners."""

from __future__ import annotations

import httpx


def build_http_client(*, timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout)
