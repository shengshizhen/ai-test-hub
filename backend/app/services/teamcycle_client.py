"""Client for the server-side TeamCycle MCP endpoint."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


class TeamCycleUnavailable(RuntimeError):
    """TeamCycle cannot be reached or has not been configured."""


class TeamCycleBadGateway(RuntimeError):
    """TeamCycle returned an unsuccessful or malformed response."""


@dataclass(frozen=True)
class TeamCycleRequirementPage:
    records: list[dict]
    total: int


class TeamCycleClient:
    def __init__(
        self,
        token: str | None,
        url: str,
        client: httpx.AsyncClient | None = None,
    ):
        self._token = token
        self._url = url
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=15.0)

    async def aclose(self) -> None:
        """Close the HTTP client only when this instance created it."""
        if self._owns_client:
            await self._client.aclose()

    async def list_projects(self) -> list[dict]:
        return await self._run_tool("project_list", {})

    async def list_requirements(
        self, project_id: int, *, page: int, page_size: int = 10
    ) -> TeamCycleRequirementPage:
        if type(page) is not int or page < 1:
            raise ValueError("页码必须大于等于 1")
        if type(page_size) is not int or page_size != 10:
            raise ValueError("每页条数固定为 10")
        envelope = await self._post_tool(
            "requirement_list_page",
            {"projectId": project_id, "pageSize": page_size, "pageNo": page},
        )
        result = envelope.get("result")
        if not isinstance(result, dict):
            raise TeamCycleBadGateway("TeamCycle 上游响应格式异常")
        records = result.get("records")
        total = result.get("total")
        if (
            not isinstance(records, list)
            or not all(isinstance(item, dict) for item in records)
            or type(total) is not int
            or total < 0
        ):
            raise TeamCycleBadGateway("TeamCycle 上游响应格式异常")
        return TeamCycleRequirementPage(records=records, total=total)

    async def _run_tool(self, tool_id: str, payload: dict[str, Any]) -> list[dict]:
        envelope = await self._post_tool(tool_id, payload)
        result = envelope.get("result")
        if (
            not isinstance(result, list)
            or not all(isinstance(item, dict) for item in result)
        ):
            raise TeamCycleBadGateway("TeamCycle 上游响应格式异常")
        return result

    async def _post_tool(
        self, tool_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        if not self._token:
            raise TeamCycleUnavailable("服务端尚未配置 TeamCycle Token")

        try:
            response = await self._client.post(
                self._url,
                headers={"token": self._token, "Content-Type": "application/json"},
                json={"toolId": tool_id, "arguments": {"payload": payload}},
            )
        except httpx.RequestError as exc:
            raise TeamCycleUnavailable("TeamCycle 暂时不可用，请稍后重试") from exc

        if not response.is_success:
            raise TeamCycleBadGateway("TeamCycle 上游服务返回异常")

        try:
            envelope = response.json()
        except ValueError as exc:
            raise TeamCycleBadGateway("TeamCycle 上游响应格式异常") from exc

        if (
            not isinstance(envelope, dict)
            or envelope.get("tool_id") != tool_id
        ):
            raise TeamCycleBadGateway("TeamCycle 上游响应格式异常")
        return envelope
