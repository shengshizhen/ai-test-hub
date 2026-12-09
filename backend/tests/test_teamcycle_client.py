import importlib.util
import json

import httpx
import pytest

from app.config import Settings
from app.services import teamcycle_client


def test_teamcycle_client_module_is_available():
    assert importlib.util.find_spec("app.services.teamcycle_client") is not None


def test_settings_read_teamcycle_environment(monkeypatch):
    monkeypatch.setenv("TEAMCYCLE_TOKEN", "server-token")
    monkeypatch.setenv("TEAMCYCLE_URL", "https://teamcycle.example.test/tools/run")

    configured = Settings(_env_file=None)

    assert getattr(configured, "teamcycle_token", None) == "server-token"
    assert getattr(configured, "teamcycle_url", None) == "https://teamcycle.example.test/tools/run"


def test_teamcycle_client_class_is_available():
    assert getattr(teamcycle_client, "TeamCycleClient", None) is not None


def test_teamcycle_client_exposes_listing_methods():
    client_type = teamcycle_client.TeamCycleClient

    assert callable(getattr(client_type, "list_projects", None))
    assert callable(getattr(client_type, "list_requirements", None))


def _unavailable_error_type():
    error_type = getattr(teamcycle_client, "TeamCycleUnavailable", None)
    assert isinstance(error_type, type)
    assert issubclass(error_type, RuntimeError)
    return error_type


def _bad_gateway_error_type():
    error_type = getattr(teamcycle_client, "TeamCycleBadGateway", None)
    assert isinstance(error_type, type)
    assert issubclass(error_type, RuntimeError)
    return error_type


def _request_json(request: httpx.Request):
    return json.loads(request.content)


@pytest.mark.asyncio
async def test_list_projects_posts_the_teamcycle_envelope():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={"tool_id": "project_list", "result": [{"id": 68, "name": "Alpha"}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        result = await teamcycle_client.TeamCycleClient(
            token="server-token",
            url="https://teamcycle.example.test/api/mcp/tools/run",
            client=http_client,
        ).list_projects()

    assert result == [{"id": 68, "name": "Alpha"}]
    assert len(requests) == 1
    request = requests[0]
    assert request.method == "POST"
    assert str(request.url) == "https://teamcycle.example.test/api/mcp/tools/run"
    assert request.headers["token"] == "server-token"
    assert request.headers["Content-Type"] == "application/json"
    assert _request_json(request) == {
        "toolId": "project_list",
        "arguments": {"payload": {}},
    }


@pytest.mark.asyncio
async def test_list_requirements_posts_paginated_payload_and_returns_page():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "tool_id": "requirement_list_page",
                "result": {"records": [{"id": 26606}], "total": 708},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        result = await teamcycle_client.TeamCycleClient(
            token="server-token",
            url="https://teamcycle.example.test/api/mcp/tools/run",
            client=http_client,
        ).list_requirements(68, page=2)

    assert result.records == [{"id": 26606}]
    assert result.total == 708
    assert len(requests) == 1
    requirement_request = requests[0]
    assert _request_json(requirement_request) == {
        "toolId": "requirement_list_page",
        "arguments": {
            "payload": {"projectId": 68, "pageSize": 10, "pageNo": 2}
        },
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "result",
    [
        [],
        {"records": {}, "total": 1},
        {"records": [], "total": -1},
        {"records": [], "total": True},
    ],
)
async def test_invalid_requirement_page_is_bad_gateway(result):
    response = httpx.Response(
        200,
        json={"tool_id": "requirement_list_page", "result": result},
    )
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: response)
    ) as http_client:
        with pytest.raises(_bad_gateway_error_type(), match="响应格式异常"):
            await teamcycle_client.TeamCycleClient(
                token="server-token",
                url="https://teamcycle.example.test/api/mcp/tools/run",
                client=http_client,
            ).list_requirements(68, page=1)


@pytest.mark.asyncio
@pytest.mark.parametrize(("page", "page_size"), [(0, 10), (1, 20)])
async def test_requirement_page_parameters_are_fixed(page, page_size):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: pytest.fail("invalid pagination must not perform HTTP")
        )
    ) as http_client:
        with pytest.raises(ValueError):
            await teamcycle_client.TeamCycleClient(
                token="server-token",
                url="https://teamcycle.example.test/api/mcp/tools/run",
                client=http_client,
            ).list_requirements(68, page=page, page_size=page_size)


@pytest.mark.asyncio
async def test_missing_token_is_unavailable_without_making_a_request():
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200))
    ) as http_client:
        with pytest.raises(_unavailable_error_type(), match="Token"):
            await teamcycle_client.TeamCycleClient(
                token=None,
                url="https://teamcycle.example.test/api/mcp/tools/run",
                client=http_client,
            ).list_projects()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [httpx.ConnectError("offline"), httpx.TimeoutException("slow")])
async def test_connection_failures_are_unavailable(failure):
    def handler(request: httpx.Request) -> httpx.Response:
        raise failure

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        with pytest.raises(_unavailable_error_type(), match="暂时不可用"):
            await teamcycle_client.TeamCycleClient(
                token="server-token",
                url="https://teamcycle.example.test/api/mcp/tools/run",
                client=http_client,
            ).list_projects()


@pytest.mark.asyncio
async def test_non_success_response_is_bad_gateway_without_exposing_body():
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(502, text="upstream-secret"))
    ) as http_client:
        with pytest.raises(_bad_gateway_error_type()) as exc_info:
            await teamcycle_client.TeamCycleClient(
                token="server-token",
                url="https://teamcycle.example.test/api/mcp/tools/run",
                client=http_client,
            ).list_projects()

    assert "upstream-secret" not in str(exc_info.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"not-json"),
        httpx.Response(200, json={"tool_id": "other_tool", "result": []}),
        httpx.Response(200, json={"tool_id": "project_list", "result": {}}),
        httpx.Response(200, json={"tool_id": "project_list", "result": ["not-an-object"]}),
    ],
)
async def test_invalid_upstream_envelopes_are_bad_gateway(response):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: response)
    ) as http_client:
        with pytest.raises(_bad_gateway_error_type(), match="响应格式异常"):
            await teamcycle_client.TeamCycleClient(
                token="server-token",
                url="https://teamcycle.example.test/api/mcp/tools/run",
                client=http_client,
            ).list_projects()


@pytest.mark.asyncio
async def test_default_client_uses_a_fifteen_second_timeout():
    client = teamcycle_client.TeamCycleClient(
        token="server-token",
        url="https://teamcycle.example.test/api/mcp/tools/run",
    )

    try:
        assert getattr(
            getattr(client, "_client", None), "timeout", None
        ) == httpx.Timeout(15.0)
    finally:
        await client.aclose()
    assert client._client.is_closed


@pytest.mark.asyncio
async def test_aclose_closes_only_the_internally_created_client():
    owned_client = teamcycle_client.TeamCycleClient(
        token="server-token",
        url="https://teamcycle.example.test/api/mcp/tools/run",
    )
    injected_http_client = httpx.AsyncClient()
    injected_client = teamcycle_client.TeamCycleClient(
        token="server-token",
        url="https://teamcycle.example.test/api/mcp/tools/run",
        client=injected_http_client,
    )

    try:
        await owned_client.aclose()
        await injected_client.aclose()

        assert owned_client._client.is_closed
        assert not injected_http_client.is_closed
    finally:
        if not owned_client._client.is_closed:
            await owned_client._client.aclose()
        if not injected_http_client.is_closed:
            await injected_http_client.aclose()
