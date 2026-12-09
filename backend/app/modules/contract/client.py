"""
接口契约模块：元平台（api-test-platform）只读客户端。

元平台通过 HTTP 暴露接口契约数据（operations / environments / execute）。
本模块只读取元平台，从不写入。

响应统一信封 {code, message, data, request_id}；code == "000000" 表示成功。
非成功码或传输异常一律抛 ContractPlatformError，由路由层转换成 HTTP 502。
"""
from __future__ import annotations

from typing import Any

import httpx

SUCCESS_CODE = "000000"


class ContractPlatformError(RuntimeError):
    """元平台调用失败（传输异常或业务码非成功）。"""


def _unwrap(payload: Any) -> Any:
    """校验元平台信封并返回 data；失败抛 ContractPlatformError。"""
    if not isinstance(payload, dict) or "code" not in payload:
        raise ContractPlatformError("元平台返回了无法识别的响应体")
    if payload.get("code") != SUCCESS_CODE:
        message = payload.get("message") or payload.get("code") or "未知错误"
        raise ContractPlatformError(str(message))
    return payload.get("data")


class ContractPlatformClient:
    """元平台（api-test-platform）只读 HTTP 客户端。

    仅封装契约模块需要的读取接口；execute_operation 以 record=false 调用，
    因此不会在元平台留下历史记录——符合“只读取”约束。
    """

    def __init__(self, base_url: str, timeout: float = 15.0) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self.timeout = timeout

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
    ) -> Any:
        if not self.base_url:
            raise ContractPlatformError("未配置元平台地址（CONTRACT_PLATFORM_BASE_URL）")
        url = f"{self.base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.request(method, url, params=params, json=json)
        except httpx.HTTPError as exc:  # 连接/超时/协议错误
            raise ContractPlatformError(f"无法连接元平台 {self.base_url}：{exc}") from exc
        if response.status_code >= 400:
            raise ContractPlatformError(f"元平台返回 HTTP {response.status_code}")
        try:
            payload = response.json()
        except ValueError as exc:
            raise ContractPlatformError("元平台返回了非 JSON 响应") from exc
        return _unwrap(payload)

    async def health(self) -> Any:
        return await self._request("GET", "/api/v1/health")

    async def list_projects(self) -> list[dict]:
        data = await self._request("GET", "/api/v1/projects")
        return list((data or {}).get("list") or [])

    async def list_domains(self, project_id: int) -> list[dict]:
        data = await self._request("GET", "/api/v1/domains", params={"project_id": project_id})
        return list(data or [])

    async def list_operations(self, project_id: int, **filters: Any) -> dict:
        params: dict[str, Any] = {"project_id": project_id}
        for key, value in filters.items():
            if value is None or value == "":
                continue
            if isinstance(value, bool):
                params[key] = "true" if value else "false"
            else:
                params[key] = value
        return await self._request("GET", "/api/v1/operations", params=params)

    async def get_operation(self, project_id: int, operation_id: int) -> dict:
        return await self._request(
            "GET", f"/api/v1/operations/{operation_id}", params={"project_id": project_id}
        )

    async def list_environments(self, project_id: int) -> list[dict]:
        data = await self._request(
            "GET", "/api/v1/environments", params={"project_id": project_id}
        )
        return list((data or {}).get("list") or [])

    async def contract_digest(self, project_id: int) -> dict:
        return await self._request(
            "GET", "/api/v1/contract/digest", params={"project_id": project_id}
        )

    async def execute_operation(
        self, project_id: int, operation_id: int, payload: dict
    ) -> dict:
        return await self._request(
            "POST",
            f"/api/v1/operations/{operation_id}/execute",
            params={"project_id": project_id},
            json=payload,
        )


def build_client() -> ContractPlatformClient:
    """按当前配置构造元平台客户端。"""
    from app.config import settings

    return ContractPlatformClient(
        settings.contract_platform_base_url, settings.contract_platform_timeout
    )
