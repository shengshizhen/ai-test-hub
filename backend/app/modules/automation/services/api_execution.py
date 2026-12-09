from __future__ import annotations

import asyncio
import json
from pathlib import Path
import re
import time
from typing import Any
from urllib.parse import quote

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationApiEnvironment, AutomationApiInterface, ModelConfig
from app.services.provider import ProviderError, get_client


TEMPLATE_PATTERN = re.compile(r"{{\s*([A-Za-z_][\w.-]*)\s*}}")


def _lookup_template_variable(name: str, variables: dict[str, Any]) -> tuple[bool, Any]:
    if name in variables:
        return True, variables[name]
    actual: Any = variables
    for part in [item for item in name.split(".") if item]:
        if isinstance(actual, dict) and part in actual:
            actual = actual[part]
        else:
            return False, None
    return True, actual


def render_template(value: Any, variables: dict[str, Any]) -> Any:
    if isinstance(value, str):
        match = TEMPLATE_PATTERN.fullmatch(value.strip())
        if match:
            exists, variable = _lookup_template_variable(match.group(1), variables)
            return variable if exists else value

        def replace(match: re.Match[str]) -> str:
            exists, variable = _lookup_template_variable(match.group(1), variables)
            return str(variable) if exists else match.group(0)

        return TEMPLATE_PATTERN.sub(replace, value)
    if isinstance(value, dict):
        return {key: render_template(val, variables) for key, val in value.items()}
    if isinstance(value, list):
        return [render_template(item, variables) for item in value]
    return value


def normalize_template_variables(variables: dict[str, Any] | None) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for key, value in (variables or {}).items():
        if isinstance(value, dict) and "value" in value:
            normalized[key] = value.get("value")
        else:
            normalized[key] = value
    return normalized


def template_variables_for(
    environment: AutomationApiEnvironment | None,
    variables: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data = {
        **normalize_template_variables(environment.variables if environment else {}),
        **normalize_template_variables(variables or {}),
    }
    base_url = (environment.base_url if environment else "") or ""
    if base_url and not data.get("base_url"):
        data["base_url"] = base_url
    return data


def find_unresolved_template_variables(value: Any, variables: dict[str, Any]) -> list[str]:
    missing: set[str] = set()
    if isinstance(value, str):
        for match in TEMPLATE_PATTERN.finditer(value):
            exists, _variable = _lookup_template_variable(match.group(1), variables)
            if not exists:
                missing.add(match.group(1))
    elif isinstance(value, dict):
        for item in value.values():
            missing.update(find_unresolved_template_variables(item, variables))
    elif isinstance(value, list):
        for item in value:
            missing.update(find_unresolved_template_variables(item, variables))
    return sorted(missing)



_SENSITIVE_KEY_PATTERN = re.compile(
    r"(?:token|secret|password|authorization|cookie|api[_-]?key|credential)",
    re.IGNORECASE,
)


def _is_sensitive_key(key: str | None) -> bool:
    return bool(key and _SENSITIVE_KEY_PATTERN.search(str(key)))


def redact_sensitive(value: Any, key: str | None = None) -> Any:
    if _is_sensitive_key(key):
        if isinstance(value, str) and " " in value:
            scheme = value.split(" ", 1)[0]
            if scheme.lower() in {"bearer", "basic", "digest"}:
                return f"{scheme} ***"
        return "***" if value not in (None, "") else value
    if isinstance(value, dict):
        return {item_key: redact_sensitive(item_value, str(item_key)) for item_key, item_value in value.items()}
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]
    return value


def _variable_sources(
    environment: AutomationApiEnvironment | None,
    variables: dict[str, Any] | None,
) -> dict[str, str]:
    sources = {
        str(key): "environment"
        for key in normalize_template_variables(environment.variables if environment else {})
    }
    sources.update({str(key): "scenario" for key in normalize_template_variables(variables or {})})
    if environment and environment.base_url and "base_url" not in sources:
        sources["base_url"] = "environment"
    return sources


def preview_interface_execution(
    interface: AutomationApiInterface,
    environment: AutomationApiEnvironment | None,
    variables: dict[str, Any] | None = None,
) -> dict:
    resolved_variables = template_variables_for(environment, variables)
    variable_sources = _variable_sources(environment, variables)
    url = render_template(build_url(interface, environment), resolved_variables)
    path_params = getattr(interface, "path_params", []) or []
    url, missing_path_params = _render_path_parameters(url, path_params, resolved_variables)
    headers = sanitize_outbound_headers(_render_headers(interface.headers or {}, resolved_variables))
    params = _render_query(interface.request_params or {}, resolved_variables)
    rendered_body = render_template(interface.body, resolved_variables)
    assertions = render_template(interface.assertions or [], resolved_variables)
    wait_assertion = render_template(interface.wait_assertion or {}, resolved_variables)
    unresolved_variables = sorted(set().union(
        find_unresolved_template_variables(url, resolved_variables),
        find_unresolved_template_variables(headers, resolved_variables),
        find_unresolved_template_variables(params, resolved_variables),
        find_unresolved_template_variables(rendered_body, resolved_variables),
        find_unresolved_template_variables(assertions, resolved_variables),
        find_unresolved_template_variables(wait_assertion, resolved_variables),
        {f"path:{name}" for name in missing_path_params},
    ))
    issues: list[dict[str, Any]] = []
    if unresolved_variables:
        issues.append({
            "code": "unresolved_variables",
            "message": "存在未解析变量",
            "variables": unresolved_variables,
            "retryable": False,
        })
    if not str(url).startswith(("http://", "https://", "mock://")):
        issues.append({
            "code": "invalid_url",
            "message": "URL 缺少有效协议或环境地址",
            "value": str(url),
            "retryable": False,
        })
    request_body = None
    try:
        _body_kwargs, request_body = build_http_request_kwargs(rendered_body)
    except (FileNotFoundError, ValueError, TypeError) as exc:
        issues.append({
            "code": "invalid_body",
            "message": str(exc),
            "retryable": False,
        })
    return {
        "interface_id": interface.id,
        "name": interface.name,
        "method": str(interface.method or "GET").upper(),
        "request": {
            "url": str(url),
            "headers": redact_sensitive(headers),
            "params": redact_sensitive(_request_value(params)),
            "body": redact_sensitive(request_body),
            "assertions": assertions,
        },
        "variables": redact_sensitive(resolved_variables),
        "variable_sources": variable_sources,
        "unresolved_variables": unresolved_variables,
        "issues": issues,
        "blocking": bool(issues),
    }


def preflight_interfaces(
    interfaces: list[AutomationApiInterface],
    environment: AutomationApiEnvironment | None,
    variables: dict[str, Any] | None = None,
) -> dict:
    runtime_variables = template_variables_for(environment, variables)
    previous_extractors: set[str] = set()
    items: list[dict] = []
    blocking_issues: list[dict[str, Any]] = []
    for interface in interfaces:
        preview = preview_interface_execution(interface, environment, runtime_variables)
        for name in previous_extractors:
            if name in preview["variable_sources"] and name not in _variable_sources(environment, variables):
                preview["variable_sources"][name] = "previous_extractor"
        items.append(preview)
        for issue in preview["issues"]:
            blocking_issues.append({
                "interface_id": interface.id,
                "interface_name": interface.name,
                **issue,
            })
        for extractor in interface.parameter_extractors or []:
            name = extractor.get("name") if isinstance(extractor, dict) else None
            if name:
                previous_extractors.add(str(name))
                runtime_variables.setdefault(str(name), f"{{{{{name}}}}}")
    return {
        "status": "blocked" if blocking_issues else "ready",
        "total": len(items),
        "blocking_issues": blocking_issues,
        "items": items,
    }

def build_url(interface: AutomationApiInterface, environment: AutomationApiEnvironment | None) -> str:
    path = interface.path or ""
    if "{{" in path and "}}" in path:
        return path
    if path.startswith(("http://", "https://", "mock://")):
        return path
    base_url = (environment.base_url if environment else "").rstrip("/")
    if not base_url:
        original_url = getattr(interface, "url", "") or ""
        if original_url:
            return original_url
        scheme = getattr(interface, "scheme", "") or ""
        host = getattr(interface, "host", "") or ""
        path_with_query = getattr(interface, "path_with_query", "") or path
        if scheme and host:
            return f"{scheme}://{host}{path_with_query if path_with_query.startswith('/') else '/' + path_with_query}"
        return path
    return f"{base_url}/{path.lstrip('/')}"


def _render_headers(value: Any, variables: dict[str, Any]) -> dict[str, Any]:
    if isinstance(value, dict):
        return render_template(value, variables)
    headers: dict[str, Any] = {}
    if isinstance(value, list):
        for item in value:
            if not isinstance(item, dict) or not item.get("name") or item.get("enabled", True) is False:
                continue
            headers[str(item["name"])] = render_template(item.get("value", ""), variables)
    return headers


_HAR_TRANSPORT_HEADERS = {
    "accept-encoding",
    "connection",
    "content-length",
    "host",
    "proxy-connection",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}


def sanitize_outbound_headers(headers: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in headers.items()
        if str(key).lower() not in _HAR_TRANSPORT_HEADERS and not str(key).startswith(":")
    }


def _render_query(value: Any, variables: dict[str, Any]) -> dict[str, Any] | list[tuple[str, Any]]:
    if isinstance(value, dict):
        return render_template(value, variables)
    pairs: list[tuple[str, Any]] = []
    if isinstance(value, list):
        for item in value:
            if not isinstance(item, dict) or not item.get("name") or item.get("enabled", True) is False:
                continue
            pairs.append((str(item["name"]), render_template(item.get("value", ""), variables)))
    return pairs


_REQUEST_VALUE_LIMIT = 2000


def _slim_value(value: Any, limit: int = _REQUEST_VALUE_LIMIT, depth: int = 0) -> Any:
    """递归截断嵌套值里的长字符串，避免完整 request/response 撑大 debug_result 与 run.logs。"""
    if depth > 6:
        return None if isinstance(value, (dict, list)) else value
    if isinstance(value, str):
        if len(value) <= limit:
            return value
        return value[:limit] + f"…(已截断 {len(value)} 字符)"
    if isinstance(value, dict):
        return {key: _slim_value(item, limit, depth + 1) for key, item in value.items()}
    if isinstance(value, list):
        return [_slim_value(item, limit, depth + 1) for item in value[:200]]
    return value


def _request_value(value: Any) -> Any:
    if isinstance(value, list) and all(isinstance(item, tuple) and len(item) == 2 for item in value):
        return [[name, item_value] for name, item_value in value]
    return value


def _render_path_parameters(url: str, value: Any, variables: dict[str, Any]) -> tuple[str, list[str]]:
    missing: list[str] = []
    rows = value if isinstance(value, list) else []
    for item in rows:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        name = str(item["name"])
        rendered = render_template(item.get("value", ""), variables)
        if rendered in (None, "") or (isinstance(rendered, str) and "{{" in rendered):
            missing.append(name)
            continue
        url = url.replace(f"{{{name}}}", quote(str(rendered), safe=""))
    return url, missing


def build_http_request_kwargs(body: Any) -> tuple[dict[str, Any], Any]:
    if body in (None, "", {}) or (isinstance(body, dict) and body.get("type") == "none"):
        return {}, None
    if not isinstance(body, dict) or "type" not in body:
        if isinstance(body, (dict, list)):
            return {"json": body}, body
        return {"content": body}, body

    body_type = str(body.get("type") or "none")
    if body_type == "none":
        return {}, None
    if body_type == "json":
        content = body.get("content")
        return {"json": content}, content
    if body_type in {"form-data", "x-www-form-urlencoded"}:
        data: list[tuple[str, Any]] = []
        files: list[tuple[str, tuple[str, bytes, str]]] = []
        for item in body.get("fields") or []:
            if not isinstance(item, dict) or not item.get("name") or item.get("enabled", True) is False:
                continue
            name = str(item["name"])
            value = item.get("value", "")
            if body_type == "form-data" and item.get("value_type") == "file":
                file_path = Path(str(value))
                if not file_path.is_file():
                    raise FileNotFoundError(f"Form-data file does not exist: {value}")
                files.append((name, (file_path.name, file_path.read_bytes(), str(item.get("content_type") or "application/octet-stream"))))
            else:
                data.append((name, value))
        kwargs: dict[str, Any] = {"data": data}
        if files:
            kwargs["files"] = files
        return kwargs, _request_value(data)
    if body_type == "raw":
        content = body.get("content", "")
        return {"content": content}, content
    if body_type == "binary":
        file_value = body.get("file", "")
        if isinstance(file_value, bytes):
            content = file_value
        else:
            file_path = Path(str(file_value))
            if not file_path.is_file():
                raise FileNotFoundError(f"Binary file does not exist: {file_value}")
            content = file_path.read_bytes()
        return {"content": content}, str(file_value)
    raise ValueError(f"Unsupported body type: {body_type}")


def json_path_value(json_body: Any, path: str) -> Any:
    actual = json_body
    key = str(path or "").lstrip("$.")
    for part in [part for part in key.split(".") if part]:
        actual = actual.get(part) if isinstance(actual, dict) else None
    return actual


def _assertion_expected(assertion: dict) -> Any:
    if "value" in assertion:
        return assertion.get("value")
    return assertion.get("expected")


def _compare(actual: Any, expected: Any, operator: str = "equals") -> bool:
    if operator in ("equals", "eq"):
        return actual == expected
    if operator in ("not_equals", "ne"):
        return actual != expected
    if operator == "contains":
        return str(expected) in str(actual)
    return actual == expected


def evaluate_assertions(assertions: list[dict], status_code: int, text: str, json_body: Any) -> list[dict]:
    results: list[dict] = []
    for assertion in assertions or []:
        assertion_type = assertion.get("type")
        passed = False
        actual: Any = None
        expected = _assertion_expected(assertion)
        if assertion_type == "status_code":
            actual = status_code
            op = assertion.get("op", "eq")
            passed = actual == int(expected) if op == "eq" else actual != int(expected)
        elif assertion_type == "body_contains":
            actual = text
            passed = str(expected) in text
        elif assertion_type == "json_path":
            actual = json_path_value(json_body, assertion.get("path") or assertion.get("json_path") or "")
            passed = _compare(actual, expected, assertion.get("operator") or assertion.get("op") or "equals")
        results.append({
            "type": assertion_type,
            "expected": expected,
            "actual": actual,
            "passed": passed,
        })
    return results


def evaluate_wait_assertion(wait_assertion: dict, json_body: Any) -> dict | None:
    if not wait_assertion or not wait_assertion.get("enabled"):
        return None
    actual = json_path_value(json_body, wait_assertion.get("json_path") or wait_assertion.get("path") or "")
    expected = _assertion_expected(wait_assertion)
    return {
        "type": "wait_assertion",
        "path": wait_assertion.get("json_path") or wait_assertion.get("path"),
        "expected": expected,
        "actual": actual,
        "passed": _compare(actual, expected, wait_assertion.get("operator") or "equals"),
    }


def extract_variables(extractors: list[dict], json_body: Any) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for extractor in extractors or []:
        if extractor.get("enabled") is False:
            continue
        name = extractor.get("name")
        if not name:
            continue
        values[str(name)] = json_path_value(json_body, extractor.get("json_path") or extractor.get("path") or "")
    return values


def _format_failed_assertions(failed: list[dict]) -> str:
    if not failed:
        return "- \u65e0\u660e\u786e\u5931\u8d25\u65ad\u8a00\uff0c\u8bf7\u4f18\u5148\u67e5\u770b\u72b6\u6001\u7801\u3001\u54cd\u5e94\u5185\u5bb9\u548c\u8bf7\u6c42\u5f02\u5e38\u3002"
    lines = []
    for assertion in failed:
        assertion_type = assertion.get("type") or "unknown"
        expected = assertion.get("expected")
        actual = assertion.get("actual")
        path = assertion.get("path") or assertion.get("json_path") or ""
        path_text = f"\uff0c\u8def\u5f84 `{path}`" if path else ""
        lines.append(f"- `{assertion_type}`{path_text}\uff1a\u671f\u671b `{expected}`\uff0c\u5b9e\u9645 `{actual}`\u3002")
    return "\n".join(lines)


def build_ai_error_analysis(result: dict) -> str:
    failed = [item for item in result.get("assertions", []) if not item.get("passed")]
    if result.get("passed") or not failed:
        return ""
    method = result.get("method") or ""
    name = result.get("name") or "\u672a\u547d\u540d\u63a5\u53e3"
    url = result.get("url") or ""
    status_code = result.get("status_code")
    asset_definition = result.get("asset_definition") if isinstance(result.get("asset_definition"), dict) else {}
    asset_version_text = ""
    if result.get("asset_id"):
        asset_version_text = (
            f"- 关联资产：`#{result.get('asset_id')} {asset_definition.get('method') or method} "
            f"{asset_definition.get('path') or ''}`\n"
            f"- 场景绑定版本：`v{result.get('asset_version') or '-'}`，资产最新版本：`v{result.get('asset_latest_version') or '-'}`\n"
        )
    response_preview = (result.get("response_preview") or "").strip()
    response_text = response_preview[:800] or "\u65e0\u54cd\u5e94\u5185\u5bb9"
    request = result.get("request") or {}
    possible_causes: list[str] = []
    if "{{" in url or "}}" in url:
        possible_causes.append("URL \u4e2d\u4ecd\u5305\u542b\u672a\u66ff\u6362\u53d8\u91cf\uff0c\u4f8b\u5982 `{{base_url}}`\u3002\u53d8\u91cf\u53ef\u80fd\u672a\u5728\u73af\u5883\u4e2d\u914d\u7f6e\uff0c\u6216\u5f53\u524d\u8c03\u8bd5\u9009\u62e9\u4e86\u201c\u65e0\u73af\u5883\u201d\u3002")
    if url and not url.startswith(("http://", "https://", "mock://")):
        possible_causes.append("URL \u7f3a\u5c11\u534f\u8bae\u5934\uff08`http://` \u6216 `https://`\uff09\uff0c\u771f\u5b9e\u8bf7\u6c42\u65e0\u6cd5\u8bc6\u522b\u5b8c\u6574\u8bf7\u6c42\u5730\u5740\u3002")
    if status_code in (0, None):
        possible_causes.append("\u8bf7\u6c42\u672a\u6210\u529f\u53d1\u51fa\u6216\u88ab\u5ba2\u6237\u7aef\u62e6\u622a\uff0c\u901a\u5e38\u4e0e URL\u3001\u7f51\u7edc\u3001\u8bc1\u4e66\u3001\u4ee3\u7406\u6216\u53d8\u91cf\u66ff\u6362\u6709\u5173\u3002")
    elif int(status_code) >= 400:
        possible_causes.append(f"\u670d\u52a1\u7aef\u8fd4\u56de `{status_code}`\uff0c\u9700\u8981\u68c0\u67e5\u63a5\u53e3\u8def\u5f84\u3001\u8bf7\u6c42\u53c2\u6570\u3001\u9274\u6743\u4fe1\u606f\u6216\u670d\u52a1\u7aef\u4e1a\u52a1\u6821\u9a8c\u3002")
    if failed:
        possible_causes.append("\u65ad\u8a00\u7ed3\u679c\u4e0d\u7b26\u5408\u9884\u671f\uff0c\u53ef\u80fd\u662f\u671f\u671b\u503c\u3001JSONPath \u8def\u5f84\u6216\u54cd\u5e94\u7ed3\u6784\u53d1\u751f\u53d8\u5316\u3002")
    if not possible_causes:
        possible_causes.append("\u63a5\u53e3\u6267\u884c\u5931\u8d25\uff0c\u8bf7\u7ed3\u5408\u8bf7\u6c42 URL\u3001\u8bf7\u6c42\u53c2\u6570\u3001\u54cd\u5e94\u5185\u5bb9\u548c\u65ad\u8a00\u7ed3\u679c\u7ee7\u7eed\u5b9a\u4f4d\u3002")

    return (
        "# AI 错误分析\n\n"
        f"### \u63a5\u53e3 1\uff1a{name}\n\n"
        f"- \u8bf7\u6c42\uff1a`{method} {url}`\n"
        f"{asset_version_text}"
        f"- \u72b6\u6001\u7801\uff1a`{status_code}`\n"
        f"- \u8017\u65f6\uff1a`{result.get('elapsed_ms', 0)}ms`\n\n"
        "**1. \u53ef\u80fd\u539f\u56e0**\n"
        + "\n".join(f"- {item}" for item in possible_causes)
        + "\n\n"
        "**2. \u91cd\u70b9\u68c0\u67e5\u53c2\u6570**\n"
        f"- \u8bf7\u6c42\u53c2\u6570\uff1a`{json.dumps(request.get('params') or {}, ensure_ascii=False)}`\n"
        f"- \u8bf7\u6c42\u5934\uff1a`{json.dumps(request.get('headers') or {}, ensure_ascii=False)}`\n"
        f"- \u8bf7\u6c42\u4f53\uff1a`{json.dumps(request.get('body'), ensure_ascii=False)}`\n"
        f"- \u5931\u8d25\u65ad\u8a00\uff1a\n{_format_failed_assertions(failed)}\n\n"
        "**3. \u5efa\u8bae\u5904\u7406\u65b9\u5f0f**\n"
        "- \u786e\u8ba4\u5f53\u524d\u9009\u62e9\u7684\u73af\u5883\u662f\u5426\u6b63\u786e\uff0c\u73af\u5883\u53d8\u91cf\u662f\u5426\u5305\u542b\u5b8c\u6574\u7684\u534f\u8bae\u3001\u57df\u540d\u548c\u7aef\u53e3\u3002\n"
        "- \u5982\u679c\u4f7f\u7528 `{{\u53d8\u91cf}}`\uff0c\u5148\u786e\u8ba4\u53d8\u91cf\u5df2\u88ab\u63d0\u53d6\u5e76\u5199\u5165\u573a\u666f\u53d8\u91cf\uff0c\u518d\u6267\u884c\u540e\u7eed\u63a5\u53e3\u3002\n"
        "- \u5bf9\u7167\u771f\u5b9e\u54cd\u5e94\u8c03\u6574\u65ad\u8a00\u8def\u5f84\u548c\u671f\u671b\u503c\uff0c\u907f\u514d JSONPath \u6216\u72b6\u6001\u7801\u914d\u7f6e\u9519\u8bef\u3002\n"
        "- \u5fc5\u8981\u65f6\u590d\u5236 curl \u5230\u672c\u5730\u9a8c\u8bc1\u771f\u5b9e\u8bf7\u6c42\uff0c\u786e\u8ba4\u95ee\u9898\u53d1\u751f\u5728\u8bf7\u6c42\u62fc\u63a5\u3001\u7f51\u7edc\u94fe\u8def\u8fd8\u662f\u670d\u52a1\u7aef\u54cd\u5e94\u3002\n\n"
        "**4. \u54cd\u5e94\u9884\u89c8**\n"
        f"```text\n{response_text}\n```"
    )


async def generate_ai_error_analysis(db: AsyncSession, project_id: int, result: dict) -> str:
    fallback = build_ai_error_analysis(result)
    config = (
        await db.execute(
            select(ModelConfig)
            .where(ModelConfig.project_id == project_id, ModelConfig.is_default == True)  # noqa: E712
            .order_by(ModelConfig.id.desc())
        )
    ).scalars().first()
    if config is None:
        return fallback

    prompt_lines = [
        "\u8bf7\u5206\u6790\u5f53\u524d\u63a5\u53e3\u8c03\u8bd5\u5931\u8d25\u7684\u539f\u56e0\uff0c\u53ea\u8f93\u51fa Markdown\u3002",
        "\u4e0d\u8981\u751f\u6210\u6d4b\u8bd5\u62a5\u544a\uff0c\u4e0d\u8981\u6c47\u603b\u6574\u4e2a\u573a\u666f\uff0c\u53ea\u9488\u5bf9\u5f53\u524d\u5931\u8d25\u63a5\u53e3\u7ed9\u51fa\uff1a\u53ef\u80fd\u539f\u56e0\u3001\u91cd\u70b9\u68c0\u67e5\u53c2\u6570\u3001\u5efa\u8bae\u5904\u7406\u65b9\u5f0f\u3001\u54cd\u5e94\u9884\u89c8\u3002",
        "\u8f93\u51fa\u683c\u5f0f\u8bf7\u4f7f\u7528\uff1a`### \u63a5\u53e3 1\uff1a<\u63a5\u53e3\u540d\u79f0>`\uff0c\u5e76\u5305\u542b `**1. \u53ef\u80fd\u539f\u56e0**`\u3001`**2. \u91cd\u70b9\u68c0\u67e5\u53c2\u6570**`\u3001`**3. \u5efa\u8bae\u5904\u7406\u65b9\u5f0f**`\u3002",
    ]
    prompt = '\n'.join(prompt_lines) + f'\n\n\u63a5\u53e3\u6267\u884c\u7ed3\u679c\uff1a{json.dumps(result, ensure_ascii=False, default=str)}'
    try:
        content = await get_client(config).complete([{'role': 'user', 'content': prompt}], max_tokens=900)
        return content.strip() or fallback
    except ProviderError:
        return fallback
    except Exception:
        return fallback
async def execute_interface(
    interface: AutomationApiInterface,
    environment: AutomationApiEnvironment | None,
    variables: dict[str, Any] | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict:
    variables = template_variables_for(environment, variables)
    url = render_template(build_url(interface, environment), variables)
    path_params = getattr(interface, "path_params", []) or []
    url, missing_path_params = _render_path_parameters(url, path_params, variables)
    headers = sanitize_outbound_headers(_render_headers(interface.headers or {}, variables))
    params = _render_query(interface.request_params or {}, variables)
    rendered_body = render_template(interface.body, variables)
    assertions = render_template(interface.assertions or [], variables)
    wait_assertion = render_template(interface.wait_assertion or {}, variables)
    unresolved_variables = sorted(set().union(
        find_unresolved_template_variables(url, variables),
        find_unresolved_template_variables(headers, variables),
        find_unresolved_template_variables(params, variables),
        find_unresolved_template_variables(rendered_body, variables),
        find_unresolved_template_variables(assertions, variables),
        find_unresolved_template_variables(wait_assertion, variables),
        {f"path:{name}" for name in missing_path_params},
    ))
    error_type = None
    retryable = False
    try:
        body_kwargs, request_body = build_http_request_kwargs(rendered_body)
        if url.startswith("mock://"):
            response_payload = {
                "ok": True,
                "token": "mock-token",
                "url": url,
                "params": _request_value(params),
                "body": request_body,
            }
            response_text = json.dumps(response_payload, ensure_ascii=False)
            status_code = 200
            elapsed_ms = 1
            response_json = response_payload
        else:
            started = time.perf_counter()
            if client is not None:
                response = await client.request(
                    interface.method.upper(),
                    url,
                    headers=headers,
                    params=params,
                    **body_kwargs,
                )
            else:
                async with httpx.AsyncClient(timeout=30) as local_client:
                    response = await local_client.request(
                        interface.method.upper(),
                        url,
                        headers=headers,
                        params=params,
                        **body_kwargs,
                    )
            status_code = response.status_code
            response_text = response.text
            elapsed_ms = int((response.elapsed.total_seconds() if response.elapsed else time.perf_counter() - started) * 1000)
            try:
                response_json = response.json()
            except Exception:
                response_json = None
    except httpx.TimeoutException as exc:
        status_code = 0
        response_text = str(exc)
        elapsed_ms = 0
        response_json = None
        request_body = rendered_body
        error_type = "timeout"
        retryable = True
    except httpx.RequestError as exc:
        status_code = 0
        response_text = str(exc)
        elapsed_ms = 0
        response_json = None
        request_body = rendered_body
        error_type = "network_error"
        retryable = True
    except (FileNotFoundError, ValueError, TypeError) as exc:
        status_code = 0
        response_text = str(exc)
        elapsed_ms = 0
        response_json = None
        request_body = rendered_body
        error_type = "request_build_error"
    except Exception as exc:
        status_code = 0
        response_text = str(exc)
        elapsed_ms = 0
        response_json = None
        request_body = rendered_body
        error_type = "execution_error"

    assertion_results = evaluate_assertions(
        assertions,
        status_code,
        response_text,
        response_json,
    )
    wait_result = evaluate_wait_assertion(wait_assertion, response_json)
    if wait_result:
        assertion_results.append(wait_result)
    extracted_variables = extract_variables(interface.parameter_extractors or [], response_json)
    passed = all(result["passed"] for result in assertion_results) if assertion_results else 200 <= status_code < 400
    if unresolved_variables:
        passed = False
        error_type = "unresolved_variables"
        retryable = False
    elif error_type is None and not passed:
        if status_code >= 500:
            error_type = "http_5xx"
            retryable = True
        elif status_code >= 400:
            error_type = "http_4xx"
        else:
            error_type = "assertion_failed"
    result = {
        "interface_id": interface.id,
        "name": interface.name,
        "method": interface.method.upper(),
        "url": re.sub(r"//([^:@/]+):[^@/]+@", r"//\1:***@", url),
        "request": {
            "headers": _slim_value(headers),
            "params": _slim_value(_request_value(params)),
            "body": _slim_value(request_body),
        },
        "request_snapshot": redact_sensitive({
            "url": url,
            "headers": _slim_value(headers),
            "params": _slim_value(_request_value(params)),
            "body": _slim_value(request_body),
        }),
        "variable_snapshot": redact_sensitive(variables),
        "error_type": error_type,
        "retryable": retryable,
        "status_code": status_code,
        "elapsed_ms": elapsed_ms,
        "assertions": assertion_results,
        "ai_assertion_params": interface.ai_assertion_params or {},
        "extracted_variables": extracted_variables,
        "unresolved_variables": unresolved_variables,
        "passed": passed,
        "response_preview": response_text[:1000],
    }
    result["ai_error_analysis"] = build_ai_error_analysis(result) if not passed else ""
    return result


async def execute_interface_with_retry(
    interface: AutomationApiInterface,
    environment: AutomationApiEnvironment | None,
    variables: dict[str, Any] | None = None,
    client: httpx.AsyncClient | None = None,
    max_retries: int = 0,
    retry_delay_ms: int = 0,
) -> dict:
    max_retries = max(0, min(int(max_retries or 0), 3))
    retry_delay_ms = max(0, min(int(retry_delay_ms or 0), 2000))
    attempts: list[dict] = []
    for attempt_index in range(max_retries + 1):
        result = await execute_interface(interface, environment, variables, client=client)
        attempts.append({
            "attempt": attempt_index + 1,
            "passed": result.get("passed", False),
            "error_type": result.get("error_type"),
            "retryable": result.get("retryable", False),
            "status_code": result.get("status_code"),
            "elapsed_ms": result.get("elapsed_ms", 0),
        })
        if result.get("passed") or not result.get("retryable") or attempt_index >= max_retries:
            result["attempts"] = attempts
            result["attempt_count"] = len(attempts)
            result["retry_count"] = len(attempts) - 1
            return result
        if retry_delay_ms:
            await asyncio.sleep((retry_delay_ms * (2 ** attempt_index)) / 1000)
    raise RuntimeError("retry execution ended without a result")

def build_api_report(scenario_name: str, results: list[dict], summary: dict) -> str:
    lines = [
        "# API Automation Report",
        "",
        f"- Scenario: {scenario_name}",
        f"- Total: {summary['total']}",
        f"- Passed: {summary['passed']}",
        f"- Failed: {summary['failed']}",
        "",
        "## Interface Results",
        "",
    ]
    for result in results:
        status = "PASS" if result["passed"] else "FAIL"
        lines.extend([
            f"### {result['name']} - {status}",
            "",
            f"- Request: `{result['method']} {result['url']}`",
            f"- Status Code: `{result['status_code']}`",
            f"- Duration: `{result['elapsed_ms']}ms`",
            "",
        ])
    return "\n".join(lines)
