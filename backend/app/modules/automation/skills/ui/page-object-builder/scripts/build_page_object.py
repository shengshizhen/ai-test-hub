#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional


ACTIONABLE_TAGS = {"input", "textarea", "select", "button", "a"}
ACTIONABLE_ROLES = {
    "button",
    "link",
    "tab",
    "menuitem",
    "menuitemcheckbox",
    "option",
    "radio",
    "switch",
    "checkbox",
    "textbox",
    "searchbox",
    "combobox",
}
SENSITIVE_RE = re.compile(r"(password|passwd|pwd|token|secret|验证码|密码)", re.I)


def safe_identifier(value: str, fallback: str = "item") -> str:
    value = (value or "").strip()
    translations = {
        "请输入邮箱/手机号": "username",
        "请输入图形验证码": "captcha",
        "请输入密码": "password",
        "账号密码|短信验证": "login_tabs",
        "账号密码": "account_password",
        "短信验证": "sms_login",
        "忘记密码?": "forgot_password",
        "忘记密码": "forgot_password",
        "没有账号?去注册": "register",
        "没有账号": "",
        "去注册": "register",
        "京公网安备": "beian",
        "请输入": "",
        "图形": "",
        "账号": "username",
        "用户名": "username",
        "邮箱": "email",
        "手机号": "phone",
        "手机": "phone",
        "密码": "password",
        "验证码": "captcha",
        "图形验证码": "captcha",
        "登录": "login",
        "注册": "register",
        "搜索": "search",
        "提交": "submit",
        "确定": "confirm",
        "取消": "cancel",
        "用户协议": "agreement",
        "隐私政策": "privacy_policy",
        "忘记密码": "forgot_password",
    }
    for text, replacement in translations.items():
        value = value.replace(text, f"_{replacement}_")
    value = re.sub(r"[^a-zA-Z0-9_]+", "_", value).strip("_").lower()
    if not value:
        value = fallback
    if value[0].isdigit():
        value = f"{fallback}_{value}"
    return value


def classify_element_type(item: Mapping[str, Any]) -> str:
    tag = (item.get("tag") or "").lower()
    input_type = (item.get("type") or "").lower()
    role = (item.get("role") or "").lower()
    action = (item.get("action") or "").lower()
    declared_type = str(item.get("element_type") or "").upper()
    is_content_editable = bool(item.get("isContentEditable")) or str(item.get("contentEditable") or "").lower() == "true"
    if input_type == "checkbox" or role == "checkbox":
        return "CHECKBOX"
    if input_type == "radio" or role == "radio":
        return "RADIO"
    if is_content_editable or tag in {"input", "textarea"} or action == "fill" or role in {"textbox", "searchbox"}:
        return "INPUT"
    if tag == "select" or action in {"selectoption", "select"} or role in {"listbox", "combobox"}:
        return "DROPDOWN"
    if tag == "a" or role == "link":
        return "LINK"
    if tag in {"img", "canvas"} or role == "img":
        return "IMAGE"
    if tag == "table" or role in {"table", "grid"}:
        return "TABLE"
    if tag == "form":
        return "FORM"
    if declared_type:
        return declared_type
    return "BUTTON"


def normalize_action(action: str, element_type: str) -> str:
    action = (action or "").strip()
    aliases = {
        "selectOption": "select",
        "setInputFiles": "upload",
        "check": "check",
        "fill": "fill",
        "click": "click",
        "screenshot": "screenshot",
    }
    if action in aliases:
        return aliases[action]
    if element_type == "INPUT":
        return "fill"
    if element_type in {"DROPDOWN"}:
        return "select"
    if element_type in {"CHECKBOX", "RADIO"}:
        return "check"
    if element_type == "IMAGE":
        return "screenshot"
    return "click"


def infer_page_key(data: Mapping[str, Any], page_hint: str = "") -> str:
    if page_hint:
        return safe_identifier(page_hint, "page")
    page_info = data.get("pageInfo") or {}
    page_type = page_info.get("pageType") or page_info.get("type")
    if page_type:
        return safe_identifier(str(page_type), "page")
    source = data.get("source") or {}
    url = source.get("url") or data.get("url") or ""
    if "login" in url.lower():
        return "login"
    title = source.get("title") or (data.get("analysis") or {}).get("title") or ""
    return safe_identifier(title, "page")


def infer_page_name(page_key: str, data: Mapping[str, Any]) -> str:
    labels = {
        "login": "登录页",
        "search": "搜索页",
        "form": "表单页",
        "data_table": "数据列表页",
        "table_view": "数据列表页",
        "dashboard": "仪表盘页",
    }
    if page_key in labels:
        return labels[page_key]
    title = (data.get("source") or {}).get("title") or (data.get("analysis") or {}).get("title")
    return f"{title}页面" if title else f"{page_key}页面"


def class_name_from_page_key(page_key: str) -> str:
    return "".join(part.capitalize() for part in page_key.split("_") if part) + "Page"


def infer_component(page_key: str, item: Mapping[str, Any]) -> str:
    text = " ".join(str(item.get(key) or "") for key in ("placeholder", "text", "className", "name", "id")).lower()
    if page_key == "login" or "login" in text:
        return "login_form"
    if "search" in text or "搜索" in text:
        return "search_panel"
    if "table" in text or "grid" in text:
        return "table_area"
    if "modal" in text or "dialog" in text:
        return "dialog"
    return "main"


def derive_display_name(item: Mapping[str, Any]) -> str:
    for key in ("label", "display_name", "displayName", "placeholder", "ariaLabel", "text", "name", "id"):
        value = str(item.get(key) or "").strip()
        if value:
            return value[:80]
    tag = item.get("tag") or "element"
    return f"{tag}元素"


def derive_element_name(item: Mapping[str, Any], element_type: str, used: set[str]) -> str:
    display = derive_display_name(item)
    base = safe_identifier(display, "element")
    suffix = {
        "INPUT": "input",
        "DROPDOWN": "select",
        "CHECKBOX": "checkbox",
        "RADIO": "radio",
        "LINK": "link",
        "BUTTON": "button",
    }.get(element_type, "element")
    if not base.endswith(suffix):
        base = f"{base}_{suffix}"
    candidate = base
    index = 2
    while candidate in used:
        candidate = f"{base}_{index}"
        index += 1
    used.add(candidate)
    return candidate


def is_actionable(item: Mapping[str, Any]) -> bool:
    tag = (item.get("tag") or "").lower()
    role = (item.get("role") or "").lower()
    action = item.get("action") or ""
    class_name = str(item.get("className") or "").lower()
    text = str(item.get("text") or "").strip()
    display = text or str(item.get("name") or item.get("label") or item.get("id") or "").strip()
    locator = item.get("recommendedLocator") or item.get("locator") or item.get("selector_value") or ""
    if tag in ACTIONABLE_TAGS or tag in {"img", "canvas"} or role in ACTIONABLE_ROLES:
        return True
    if action in {"fill", "check", "selectOption", "setInputFiles", "screenshot"}:
        return True
    if action == "click" and display and locator:
        return True
    clickable_class_tokens = ("tab-item", "menu-item", "btn", "button", "link")
    if action == "click" and text and len(text) <= 40 and any(key in class_name for key in clickable_class_tokens):
        return True
    return False


def locator_strategy(locator: str) -> str:
    if locator.startswith("page.") or locator.startswith("frameLocator("):
        return "playwright"
    if locator.startswith("xpath=") or locator.startswith("//"):
        return "xpath"
    if locator.startswith("text=") or locator.startswith('text="'):
        return "text"
    if locator.startswith("#"):
        return "css"
    if locator.startswith("[placeholder="):
        return "css"
    if locator.startswith("[data-testid="):
        return "css"
    return "css"


def normalize_locator_value(strategy: str, value: str) -> str:
    if strategy == "playwright":
        return value
    if strategy == "text" and value.startswith("text="):
        return value[5:].strip('"')
    return value


def _editable_locator(item: Mapping[str, Any]) -> str:
    attributes = (
        ("dataTestid", "data-testid"),
        ("ariaLabel", "aria-label"),
        ("placeholder", "placeholder"),
        ("name", "name"),
    )
    if item.get("id"):
        return f"#{item['id']}"
    for key, attribute in attributes:
        value = str(item.get(key) or "").strip()
        if value:
            return f"[{attribute}={json.dumps(value, ensure_ascii=False)}]"
    role = str(item.get("role") or "").lower()
    if role in {"textbox", "searchbox"}:
        return f'[role="{role}"]'
    if bool(item.get("isContentEditable")) or str(item.get("contentEditable") or "").lower() == "true":
        return '[contenteditable="true"]'
    return ""


def normalize_editable_item(item: Mapping[str, Any]) -> Dict[str, Any]:
    descendant = item.get("editableDescendant")
    if not item.get("isEditorContainer") or not isinstance(descendant, Mapping):
        return dict(item)

    normalized = dict(item)
    container_context = {
        key: item.get(key)
        for key in ("tag", "id", "className", "text", "role", "ariaLabel")
        if item.get(key) not in (None, "")
    }
    for key, value in descendant.items():
        if value not in (None, ""):
            normalized[key] = value
    normalized["action"] = "fill"
    normalized["isEditorContainer"] = False
    normalized["editorContainer"] = container_context
    normalized["recommendedLocator"] = (
        descendant.get("recommendedLocator")
        or descendant.get("locator")
        or _editable_locator(descendant)
    )
    descendant_locators = descendant.get("allLocators") or descendant.get("locatorCandidates") or []
    normalized["allLocators"] = descendant_locators
    return normalized


def collect_raw_elements(data: Mapping[str, Any]) -> List[Mapping[str, Any]]:
    testable = data.get("testableElements") or data.get("testable") or []
    if testable:
        return list(testable)
    return list(data.get("elements") or [])


def normalize_elements(data: Mapping[str, Any], page_key: str) -> List[Dict[str, Any]]:
    used: set[str] = set()
    seen_display_actions: set[tuple[str, str]] = set()
    normalized = []
    for raw_item in collect_raw_elements(data):
        item = normalize_editable_item(raw_item)
        if not is_actionable(item):
            continue
        element_type = classify_element_type(item)
        action = normalize_action(str(item.get("action") or ""), element_type)
        display_name = derive_display_name(item)
        locator = item.get("recommendedLocator") or item.get("locator") or item.get("selector_value") or ""
        if not locator:
            continue
        locator_identity = (
            json.dumps(locator, ensure_ascii=False, sort_keys=True)
            if isinstance(locator, Mapping)
            else str(locator)
        )
        display_action_key = (display_name, action, locator_identity)
        if display_action_key in seen_display_actions:
            continue
        seen_display_actions.add(display_action_key)
        name = derive_element_name(item, element_type, used)
        if isinstance(locator, Mapping):
            strategy = locator.get("strategy") or item.get("locator_strategy") or item.get("selector_type") or "css"
            raw_locator_value = str(locator.get("value") or locator.get("selector") or "")
        else:
            strategy = item.get("locator_strategy") or item.get("selector_type") or locator_strategy(locator)
            raw_locator_value = str(locator)
        locator_value = normalize_locator_value(strategy, raw_locator_value)
        alternatives = (
            item.get("allLocators")
            or item.get("alternativeLocators")
            or item.get("locatorCandidates")
            or item.get("backup_locators")
            or item.get("backupLocators")
            or []
        )
        backup_locators = []
        for alt in alternatives:
            alt_value = alt.get("value") if isinstance(alt, Mapping) else str(alt)
            if not alt_value or alt_value == raw_locator_value:
                continue
            alt_strategy = alt.get("strategy") if isinstance(alt, Mapping) else locator_strategy(alt_value)
            backup_locators.append({"strategy": alt_strategy, "value": normalize_locator_value(alt_strategy, alt_value)})
        normalized.append(
            {
                "name": name,
                "display_name": display_name,
                "description": display_name,
                "element_type": element_type,
                "page": page_key,
                "component_name": infer_component(page_key, item),
                "locator_strategy": strategy,
                "locator_value": locator_value,
                "backup_locators": backup_locators,
                "action_type": action,
                "is_unique": bool(item.get("isUnique", False)),
                "match_count": item.get("matchCount"),
                "source": sanitize_source(item),
            }
        )
    return normalized


def sanitize_source(item: Mapping[str, Any]) -> Dict[str, Any]:
    result = dict(item)
    value = str(result.get("value") or "")
    fingerprint = " ".join(str(result.get(key) or "") for key in ("type", "placeholder", "name", "id", "text"))
    if value and SENSITIVE_RE.search(fingerprint):
        result["value"] = "***"
    elif "value" in result:
        result["value"] = ""
    return result


def _semantic_element(
    elements: Iterable[Dict[str, Any]],
    keywords: Iterable[str],
    element_type: Optional[str] = None,
    action: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    for item in elements:
        if not _matches_filters(item, element_type, action):
            continue
        haystack = " ".join(
            str(value or "")
            for value in (
                item.get("name"),
                item.get("display_name"),
                item.get("description"),
                (item.get("source") or {}).get("placeholder"),
                (item.get("source") or {}).get("text"),
            )
        ).lower()
        if any(keyword.lower() in haystack for keyword in keywords):
            return item
    return None


def build_capabilities(page_key: str, elements: List[Dict[str, Any]]) -> Dict[str, Any]:
    is_login_page = page_key == "login" or any(
        item.get("element_type") == "INPUT" and "password" in item.get("name", "")
        for item in elements
    )
    if not is_login_page:
        return {}
    required = {
        "username_input": _semantic_element(
            elements, ["username", "email", "phone", "account", "账号", "用户名"], "INPUT"
        ),
        "password_input": _semantic_element(elements, ["password", "密码"], "INPUT"),
        "login_button": _semantic_element(elements, ["login", "登录"], action="click"),
    }
    optional = {
        "captcha_image": _semantic_element(elements, ["captcha", "验证码"], "IMAGE"),
        "captcha_input": _semantic_element(elements, ["captcha", "验证码"], "INPUT"),
        "agreement_checkbox": _semantic_element(
            elements, ["agreement", "protocol", "privacy", "协议", "同意"], "CHECKBOX"
        ),
    }
    missing = [name for name, element in required.items() if element is None]
    if bool(optional["captcha_image"]) != bool(optional["captcha_input"]):
        missing.extend(
            name for name in ("captcha_image", "captcha_input") if optional[name] is None
        )
    return {
        "login": {
            "status": "ready" if not missing else "blocked",
            "required_elements": [name for name, element in required.items() if element],
            "optional_elements": [name for name, element in optional.items() if element],
            "missing_elements": missing,
            "parameters": ["username", "password"],
        }
    }


def public_methods(
    page_key: str,
    elements: List[Dict[str, Any]],
    capabilities: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    methods = []
    login_capability = capabilities.get("login") or {}
    login_button = _semantic_element(elements, ["login", "登录"], action="click")
    if login_capability.get("status") == "ready":
        username = _semantic_element(
            elements, ["username", "email", "phone", "account", "账号", "用户名"], "INPUT"
        )
        password = _semantic_element(elements, ["password", "密码"], "INPUT")
        methods.append(
            {
                "name": "login",
                "description": "输入登录信息并点击登录",
                "parameters": ["username", "password"],
                "steps": [
                    {"action": "fill", "element": username["name"], "value": "{{username}}"},
                    {"action": "fill", "element": password["name"], "value": "{{password}}"},
                    {"action": "click", "element": login_button["name"]},
                ],
            }
        )
    if login_button:
        methods.append(
            {
                "name": "assert_login_ready",
                "description": "断言登录按钮可见",
                "parameters": [],
                "steps": [
                    {"action": "assert", "element": login_button["name"], "assert_type": "isVisible"}
                ],
            }
        )
    if any("search" in item["name"] for item in elements):
        search_input = find_first(elements, ["search_input", "search"], element_type="INPUT")
        search_button = find_first(elements, ["search_button", "search"], action="click")
        if search_input:
            steps = [{"action": "fill", "element": search_input["name"], "value": "{{keyword}}"}]
            if search_button and search_button["name"] != search_input["name"]:
                steps.append({"action": "click", "element": search_button["name"]})
            methods.append({"name": "search", "description": "输入关键词并执行搜索", "parameters": ["keyword"], "steps": steps})
    return methods

def find_first(
    elements: Iterable[Dict[str, Any]],
    keywords: Iterable[str],
    element_type: Optional[str] = None,
    action: Optional[str] = None,
    exact_names: Optional[Iterable[str]] = None,
    display_names: Optional[Iterable[str]] = None,
) -> Optional[Dict[str, Any]]:
    element_list = list(elements)
    for exact_name in exact_names or []:
        for item in element_list:
            if item["name"] == exact_name and _matches_filters(item, element_type, action):
                return item
    for display_name in display_names or []:
        for item in element_list:
            if item.get("display_name") == display_name and _matches_filters(item, element_type, action):
                return item
    for keyword in keywords:
        for item in element_list:
            if keyword in item["name"] and _matches_filters(item, element_type, action):
                return item
    return None


def _matches_filters(item: Mapping[str, Any], element_type: Optional[str], action: Optional[str]) -> bool:
    if element_type and item.get("element_type") != element_type:
        return False
    if action and item.get("action_type") != action:
        return False
    return True


def render_page_object(page: Mapping[str, Any], elements: List[Dict[str, Any]], methods: List[Dict[str, Any]]) -> str:
    lines = [
        "from app.modules.automation.framework import UIElement",
        "",
        "",
        f"class {page['class_name']}:",
        f"    \"\"\"PageObject for {page['page_name']}.\"\"\"",
        "",
        "    def __init__(self, runtime):",
        "        self.runtime = runtime",
        f"        runtime.register_page_state({page['page_key']!r}, page_name={page['page_name']!r}, url_pattern={page.get('url_pattern', '')!r}, ready_locators={page.get('ready_locators', [])!r}, ready_timeout_ms={page.get('ready_timeout_ms', 15000)!r})",
    ]
    for item in elements:
        mapping = {
            "name": item["display_name"],
            "key": item["name"],
            "description": item["description"],
            "element_type": item["element_type"],
            "page": item["page"],
            "force_action": False,
            "locators": [
                {"strategy": item["locator_strategy"], "value": item["locator_value"], "is_primary": True},
                *[{**locator, "is_primary": False} for locator in item["backup_locators"]],
            ],
            "metadata": {"component_name": item["component_name"], "action_type": item["action_type"]},
        }
        lines.append(f"        self.{item['name']} = UIElement.from_mapping({mapping!r})")
    lines.append("")
    lines.extend(
        [
            "    def locator(self, element):",
            "        return self.runtime.locator_for(element)",
            "",
        ]
    )
    for item in elements:
        lines.extend(
            [
                f"    def {item['name']}_locator(self):",
                f"        return self.locator(self.{item['name']})",
                "",
            ]
        )
    for method in methods:
        params = ["self", *method.get("parameters", [])]
        lines.append(f"    def {method['name']}({', '.join(params)}):")
        if not method.get("steps"):
            lines.append("        pass")
        for index, step in enumerate(method.get("steps", []), start=1):
            element_name = step.get("element")
            action = step.get("action")
            value = step.get("value")
            assertion = {"type": step.get("assert_type", "isVisible"), "value": step.get("assert_value", "")}
            if value and isinstance(value, str):
                for param in method.get("parameters", []):
                    value = value.replace(f"{{{{{param}}}}}", f"{{{param}}}")
                value_expr = f"f'{value}'" if "{" in value else repr(value)
            else:
                value_expr = "None"
            lines.append(
                f"        self.runtime.run_step({index}, {action!r}, {step.get('description') or action!r}, "
                f"element=self.{element_name}, value={value_expr}, assertion={assertion!r})"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build(data: Mapping[str, Any], output_dir: Path, page_hint: str = "") -> Dict[str, Any]:
    page_key = infer_page_key(data, page_hint)
    elements = normalize_elements(data, page_key)
    page_info = data.get("pageInfo") or {}
    page = {
        "page_key": page_key,
        "page_name": infer_page_name(page_key, data),
        "class_name": class_name_from_page_key(page_key),
        "url_pattern": infer_url_pattern(data),
        "ready_locators": infer_ready_locators(data, elements),
        "ready_timeout_ms": int(page_info.get("readyTimeoutMs") or page_info.get("ready_timeout_ms") or 15000),
        "description": page_info.get("purpose") or "",
    }
    capabilities = build_capabilities(page_key, elements)
    methods = public_methods(page_key, elements, capabilities)
    page_code = render_page_object(page, elements, methods)

    page_dir = output_dir / page_key
    page_dir.mkdir(parents=True, exist_ok=True)
    page_object_path = page_dir / f"{page_key}_page.py"
    elements_path = page_dir / "elements.json"
    payload_path = page_dir / "db_payload.json"

    payload = {
        "page_object": {**page, "name": page["page_name"], "template_code": page_code},
        "elements": elements,
        "capabilities": capabilities,
        "page_object_elements": [
            {"element_name": item["name"], "method_name": item["name"], "is_property": True, "order": index}
            for index, item in enumerate(elements, start=1)
        ],
        "public_methods": methods,
    }

    page_object_path.write_text(page_code, encoding="utf-8")
    elements_path.write_text(json.dumps(elements, ensure_ascii=False, indent=2), encoding="utf-8")
    payload_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = {
        "schemaVersion": "1.0.0",
        "source": data.get("source") or {"url": (data.get("analysis") or {}).get("url", ""), "title": (data.get("analysis") or {}).get("title", "")},
        "pages": [
            {
                **page,
                "element_count": len(elements),
                "method_count": len(methods),
                "files": {
                    "page_object": str(page_object_path),
                    "elements": str(elements_path),
                    "db_payload": str(payload_path),
                },
                "elements": elements,
            }
        ],
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def infer_ready_locators(data: Mapping[str, Any], elements: List[Mapping[str, Any]]) -> List[Dict[str, str]]:
    page_info = data.get("pageInfo") or {}
    state = page_info.get("state") or data.get("state") or {}
    configured = page_info.get("readyLocators") or page_info.get("ready_locators") or state.get("readyLocators") or state.get("ready_locators") or []
    if isinstance(configured, Mapping) or isinstance(configured, str):
        configured = [configured]

    ready_locators = []
    for locator in configured:
        if isinstance(locator, Mapping):
            value = str(locator.get("value") or locator.get("selector") or "").strip()
            strategy = str(locator.get("strategy") or locator_strategy(value))
        else:
            value = str(locator or "").strip()
            strategy = locator_strategy(value)
        if value:
            ready_locators.append({"strategy": strategy, "value": normalize_locator_value(strategy, value)})
    if ready_locators:
        return ready_locators

    for element in elements:
        if element.get("is_unique") and element.get("locator_value"):
            return [{
                "strategy": str(element.get("locator_strategy") or "css"),
                "value": str(element.get("locator_value")),
            }]
    return []


def infer_url_pattern(data: Mapping[str, Any]) -> str:
    candidates = [
        (data.get("analysis") or {}).get("baseUrl"),
        (data.get("source") or {}).get("url"),
        data.get("url"),
    ]
    for candidate in candidates:
        value = str(candidate or "").strip()
        if value and value not in {"null", "nullblank", "about:blank"}:
            return value
    return ""


def _extract_json_from_markdown(text: str) -> Dict[str, Any]:
    fenced = re.search(r"```(?:json|JSON)\s*(\{.*?\})\s*```", text, flags=re.S)
    if not fenced:
        raise ValueError("Markdown input does not contain a fenced JSON object")
    return json.loads(fenced.group(1))


def load_input_from_path(path: Path, input_format: str = "auto") -> Dict[str, Any]:
    fmt = (input_format or "auto").lower()
    if fmt == "auto":
        fmt = "md" if path.suffix.lower() in {".md", ".markdown"} else "json"
    text = path.read_text(encoding="utf-8-sig")
    if fmt == "md":
        return _extract_json_from_markdown(text)
    if fmt == "json":
        return json.loads(text)
    raise ValueError(f"Unsupported input format: {input_format}")


def load_input(args: argparse.Namespace) -> Dict[str, Any]:
    if args.stdin:
        if args.input_format == "md":
            return _extract_json_from_markdown(sys.stdin.read())
        return json.loads(sys.stdin.read())
    if not args.input:
        raise SystemExit("--input is required unless --stdin is used")
    return load_input_from_path(Path(args.input), input_format=args.input_format)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build PageObject wrappers from web-page-extractor JSON.")
    parser.add_argument("--input", help="Path to web-page-extractor JSON result.")
    parser.add_argument("--stdin", action="store_true", help="Read extractor JSON from stdin.")
    parser.add_argument("--input-format", choices=["auto", "json", "md"], default="auto", help="Input format.")
    parser.add_argument("--output", default="backend/app/modules/automation/ui_automation/page_objects", help="Output directory.")
    parser.add_argument("--page", default="", help="Optional page key/name override.")
    args = parser.parse_args()
    data = load_input(args)
    manifest = build(data, Path(args.output), args.page)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
