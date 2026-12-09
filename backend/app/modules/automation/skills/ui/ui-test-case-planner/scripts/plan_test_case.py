from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional


BACKEND_ROOT = Path(__file__).resolve().parents[7]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.modules.automation.services.ui_plan_quality import evaluate_plan_quality


SKILL_NAME = "ui-test-case-planner"


def safe_key(value: str, fallback: str = "case") -> str:
    value = (value or "").strip().lower()
    replacements = {
        "登录": "login",
        "成功": "success",
        "失败": "failed",
        "账号": "account",
        "密码": "password",
        "验证码": "captcha",
    }
    for source, target in replacements.items():
        value = value.replace(source, f"_{target}_")
    value = re.sub(r"[^a-z0-9_]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value or fallback


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8-sig") as file_obj:
        return json.load(file_obj)


def write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.tmp")
    with temporary_path.open("w", encoding="utf-8") as file_obj:
        json.dump(payload, file_obj, ensure_ascii=False, indent=2)
        file_obj.write("\n")
    temporary_path.replace(path)


def normalize_path(path: str | Path) -> str:
    return str(path).replace("\\", "/")

def _is_url_like(value: str) -> bool:
    candidate = str(value or "").strip()
    return bool(re.match(r"^(?:https?://|/)[^\s]+$", candidate, re.I))




def import_path_from_file(file_path: str) -> str:
    normalized = normalize_path(file_path)
    marker = "/backend/app/"
    if marker in normalized:
        normalized = "app/" + normalized.split(marker, 1)[1]
    elif normalized.startswith("backend/app/"):
        normalized = normalized[len("backend/"):]
    if normalized.endswith(".py"):
        normalized = normalized[:-3]
    return normalized.replace("/", ".")


def split_steps(text: str) -> List[str]:
    normalized = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    parts = []
    for line in re.split(r"\n|；|;", normalized):
        cleaned = re.sub(r"^\s*\d+[\.、)]\s*", "", line).strip()
        if cleaned:
            parts.append(cleaned)
    return parts


def extract_urls(text: str) -> List[str]:
    pattern = r"https?://[^\s\]\)）>，,；;。]+"
    return list(dict.fromkeys(re.findall(pattern, text or "")))


def extract_username(text: str) -> Optional[str]:
    account_match = re.search(r"(?:账号|用户名|邮箱|手机号)\s*[:：]?\s*([A-Za-z0-9._%+\-@]+)", text or "")
    if account_match:
        value = account_match.group(1).strip()
        if value and not value.lower().startswith(("http", "https")):
            return value
    email_match = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text or "")
    if email_match:
        return email_match.group(0)
    phone_match = re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", text or "")
    if phone_match:
        return phone_match.group(0)
    return None


def extract_password(text: str) -> Optional[str]:
    content = text or ""
    input_sentence = re.search(
        r"[\"“”']?密码[\"“”']?\s*输入框[^\n]*?输入\s*[\"“']([^\"”'\n]+)[\"”']",
        content,
    )
    if input_sentence:
        return input_sentence.group(1).strip()
    quoted = re.search(
        r"密码[^\n]*?[\"“']([^\"”'\n]+)[\"”']",
        content,
    )
    if quoted:
        return quoted.group(1).strip()
    match = re.search(r"(?:密码)\s*[:：]?\s*([^\s，,；;\n]+)", content)
    if match:
        return match.group(1).strip().strip("\"“”'")
    return None

def contains_any(text: str, keywords: Iterable[str]) -> bool:
    lowered = (text or "").lower()
    return any(keyword.lower() in lowered for keyword in keywords)


@dataclass
class PageObjectInfo:
    page_key: str
    page_name: str
    class_name: str
    url_pattern: str = ""
    ready_locators: List[Dict[str, Any]] = field(default_factory=list)
    ready_timeout_ms: int = 15000
    page_object_file: str = ""
    elements_file: str = ""
    db_payload_file: str = ""
    public_methods: List[Dict[str, Any]] = field(default_factory=list)
    elements: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def import_path(self) -> str:
        return import_path_from_file(self.page_object_file)

    def method(self, name: str) -> Optional[Dict[str, Any]]:
        for item in self.public_methods:
            if item.get("name") == name:
                return item
        return None

    def has_element_type(self, element_type: str) -> bool:
        return any(str(item.get("element_type", "")).upper() == element_type.upper() for item in self.elements)

    def matching_elements(self, keywords: Iterable[str]) -> List[Dict[str, Any]]:
        result = []
        for item in self.elements:
            haystack = " ".join(
                str(item.get(key, ""))
                for key in ("name", "display_name", "description", "element_type", "locator_value")
            )
            if contains_any(haystack, keywords):
                result.append(item)
        return result


def load_page_objects(root: Path) -> List[PageObjectInfo]:
    manifest_path = root / "manifest.json"
    if not root.exists():
        return []

    pages = []
    seen_keys = set()

    if manifest_path.exists():
        manifest = load_json(manifest_path)
        for page in manifest.get("pages", []):
            files = page.get("files") or {}
            page_key = page.get("page_key") or ""
            db_payload_path = Path(files.get("db_payload") or root / page_key / "db_payload.json")
            elements_path = Path(files.get("elements") or root / page_key / "elements.json")
            page_object_path = Path(files.get("page_object") or root / page_key / f"{page_key}_page.py")

            db_payload = load_json(db_payload_path) if db_payload_path.exists() else {}
            elements = load_json(elements_path) if elements_path.exists() else db_payload.get("elements", [])

            pages.append(
                PageObjectInfo(
                    page_key=page_key,
                    page_name=page.get("page_name") or "",
                    class_name=page.get("class_name") or "",
                    url_pattern=page.get("url_pattern") or "",
                    ready_locators=list(page.get("ready_locators") or []),
                    ready_timeout_ms=int(page.get("ready_timeout_ms") or 15000),
                    page_object_file=normalize_path(page_object_path),
                    elements_file=normalize_path(elements_path),
                    db_payload_file=normalize_path(db_payload_path),
                    public_methods=list(db_payload.get("public_methods") or []),
                    elements=list(elements or []),
                )
            )
            if page_key:
                seen_keys.add(page_key)

        if pages:
            return pages

    for db_payload_path in sorted(root.glob("*/db_payload.json")):
        db_payload = load_json(db_payload_path)
        page_object = db_payload.get("page_object") or {}
        page_key = page_object.get("page_key") or db_payload_path.parent.name
        if page_key in seen_keys:
            continue
        elements_path = db_payload_path.parent / "elements.json"
        page_object_path = db_payload_path.parent / f"{page_key}_page.py"
        elements = load_json(elements_path) if elements_path.exists() else db_payload.get("elements", [])

        pages.append(
            PageObjectInfo(
                page_key=page_key,
                page_name=page_object.get("page_name") or page_object.get("name") or "",
                class_name=page_object.get("class_name") or "",
                url_pattern=page_object.get("url_pattern") or "",
                ready_locators=list(page_object.get("ready_locators") or []),
                ready_timeout_ms=int(page_object.get("ready_timeout_ms") or 15000),
                page_object_file=normalize_path(page_object_path),
                elements_file=normalize_path(elements_path),
                db_payload_file=normalize_path(db_payload_path),
                public_methods=list(db_payload.get("public_methods") or []),
                elements=list(elements or []),
            )
        )
        seen_keys.add(page_key)

    return pages


def score_page(page: PageObjectInfo, text: str, urls: List[str]) -> int:
    score = 0
    haystack = " ".join(
        [
            page.page_key,
            page.page_name,
            page.class_name,
            page.url_pattern,
            " ".join(method.get("name", "") for method in page.public_methods),
            " ".join(
                " ".join(
                    str(item.get(key, ""))
                    for key in ("name", "display_name", "description", "element_type")
                )
                for item in page.elements
            ),
        ]
    ).lower()

    if contains_any(text, ["登录", "login", "账号", "密码", "验证码"]) and contains_any(haystack, ["login", "登录"]):
        score += 20
    for url in urls:
        if page.url_pattern and page.url_pattern in url:
            score += 10
        if "login" in url.lower() and (
            "login" in page.page_key.lower() or "login" in page.class_name.lower()
        ):
            score += 15
        if "login" in url.lower() and contains_any(haystack, ["login", "登录"]):
            score += 10
    for method in page.public_methods:
        name = str(method.get("name", ""))
        if name and contains_any(text, [name]):
            score += 8
    for element in page.elements:
        for key in ("name", "display_name", "description"):
            value = str(element.get(key, "")).strip().lower()
            if value and value in (text or "").lower():
                score += 12
                break
    return score


def choose_pages(pages: List[PageObjectInfo], text: str, urls: List[str]) -> List[PageObjectInfo]:
    ranked = sorted(pages, key=lambda item: score_page(item, text, urls), reverse=True)
    if not ranked:
        return []
    if score_page(ranked[0], text, urls) <= 0:
        return [ranked[0]]
    return [page for page in ranked if score_page(page, text, urls) > 0]


def detect_case_name(explicit_name: str, text: str) -> str:
    if explicit_name:
        return explicit_name
    if contains_any(text, ["账号", "密码", "登录"]):
        return "账号密码登录成功"
    return "自然语言UI用例"


def build_variables(text: str, prefer_variables: bool = True) -> Dict[str, Dict[str, Any]]:
    variables: Dict[str, Dict[str, Any]] = {}
    username = extract_username(text)
    password = extract_password(text)

    if username:
        variables["username"] = {
            "value": username,
            "source": "natural_language",
            "sensitive": False,
        }
    elif contains_any(text, ["账号", "用户名", "邮箱", "手机号"]):
        variables["username"] = {
            "value": "{{username}}" if prefer_variables else "",
            "source": "environment",
            "sensitive": False,
        }

    if password:
        variables["password"] = {
            "value": password,
            "source": "natural_language",
            "sensitive": True,
        }
    elif contains_any(text, ["密码"]):
        variables["password"] = {
            "value": "{{password}}" if prefer_variables else "",
            "source": "environment",
            "sensitive": True,
        }

    if contains_any(text, ["验证码", "captcha"]):
        concrete_match = re.search(r"(?:验证码)\s*[:：]?\s*([A-Za-z0-9]{4,8})", text)
        if concrete_match:
            variables["captcha"] = {
                "value": concrete_match.group(1),
                "source": "natural_language",
                "dynamic": False,
            }
        else:
            variables["captcha"] = {
                "value": "{{captcha}}",
                "source": "runtime_ocr",
                "dynamic": True,
            }
    return variables


def param_value(name: str, variables: Mapping[str, Any], prefer_variables: bool = True) -> str:
    if prefer_variables and name in variables:
        return "{{" + name + "}}"
    if name in variables:
        return str(variables[name].get("value") or "")
    return "{{" + name + "}}"


def add_method_step(
    steps: List[Dict[str, Any]],
    page: PageObjectInfo,
    method: Mapping[str, Any],
    params: Mapping[str, Any],
    description: str,
) -> None:
    steps.append(
        {
            "step": len(steps) + 1,
            "type": "method",
            "page": page.class_name,
            "page_key": page.page_key,
            "method": method.get("name"),
            "parameters": list(method.get("parameters") or []),
            "params": dict(params),
            "description": description,
            "source": {
                "page_object_file": page.page_object_file,
                "db_payload_file": page.db_payload_file,
            },
        }
    )


def find_element(
    page: PageObjectInfo,
    keywords: Iterable[str],
    allowed_types: Iterable[str] = (),
) -> Optional[Dict[str, Any]]:
    allowed = {item.upper() for item in allowed_types}
    matches = []
    for element in page.elements:
        if allowed and str(element.get("element_type") or "").upper() not in allowed:
            continue
        haystack = element_haystack(element).lower()
        score = sum(10 for keyword in keywords if keyword.lower() in haystack)
        if score:
            matches.append((score, element))
    if not matches:
        return None
    matches.sort(key=lambda item: item[0], reverse=True)
    return matches[0][1]


def add_captcha_login_steps(
    steps: List[Dict[str, Any]],
    unresolved: List[Dict[str, str]],
    page: PageObjectInfo,
    variables: Mapping[str, Any],
    prefer_variables: bool,
    include_agreement: bool = False,
    agreement_after_submit: bool = False,
    success_url_pattern: str = "**",
) -> bool:
    username_element = find_element(
        page,
        ["username", "account", "user", "账号", "用户名"],
        ["INPUT", "TEXTAREA"],
    )
    password_element = find_element(
        page,
        ["password", "passwd", "密码"],
        ["INPUT", "TEXTAREA"],
    )
    captcha_image = find_element(
        page,
        ["captcha_image", "captcha_element", "captcha image", "验证码图片", "图形验证码", "验证码"],
        ["IMAGE", "IMG"],
    )
    captcha_input = find_element(
        page,
        ["captcha_input", "captcha input", "验证码输入", "输入验证码"],
        ["INPUT", "TEXTAREA"],
    )
    login_button = find_element(
        page,
        ["login_button", "login button", "登录按钮", "提交登录"],
        ["BUTTON", "LINK"],
    )
    required = {
        "账号输入框": username_element,
        "密码输入框": password_element,
        "验证码图片": captcha_image,
        "验证码输入框": captcha_input,
        "登录按钮": login_button,
    }
    missing = [name for name, element in required.items() if element is None]
    if missing:
        unresolved.append(
            {
                "text": "验证码登录",
                "reason": "Missing PageObject elements: " + ", ".join(missing),
            }
        )
        return False

    for element, variable_name, description in (
        (username_element, "username", "输入登录账号"),
        (password_element, "password", "输入登录密码"),
    ):
        steps.append(
            {
                "step": len(steps) + 1,
                "type": "element",
                "page": page.class_name,
                "page_key": page.page_key,
                "action": "fill",
                "element": element.get("name"),
                "value": param_value(variable_name, variables, prefer_variables),
                "description": description,
                "source": {
                    "page_object_file": page.page_object_file,
                    "db_payload_file": page.db_payload_file,
                },
            }
        )
    steps.append(
        {
            "step": len(steps) + 1,
            "type": "captcha",
            "page": page.class_name,
            "page_key": page.page_key,
            "image_element": captcha_image.get("name"),
            "input_element": captcha_input.get("name"),
            "mode": "ddddocr",
            "max_attempts": 4,
            "description": "识别并填写图形验证码",
        }
    )
    if include_agreement and agreement_after_submit:
        agreement_element = find_element(
            page,
            ["agreement_continue", "\u540c\u610f\u5e76\u7ee7\u7eed", "\u7ee7\u7eed", "agree and continue"],
            ["BUTTON", "LINK"],
        )
        if agreement_element is None:
            unresolved.append(
                {
                    "text": "\u540c\u610f\u5e76\u7ee7\u7eed",
                    "reason": "No matching agreement modal button was found.",
                }
            )
            return False
        for element, description in (
            (login_button, "\u70b9\u51fb\u767b\u5f55\u6309\u94ae\u6253\u5f00\u534f\u8bae\u5f39\u7a97"),
            (agreement_element, "\u70b9\u51fb\u534f\u8bae\u5f39\u7a97\u4e2d\u7684\u540c\u610f\u5e76\u7ee7\u7eed\u6309\u94ae"),
        ):
            steps.append(
                {
                    "step": len(steps) + 1,
                    "type": "element",
                    "page": page.class_name,
                    "page_key": page.page_key,
                    "action": "click",
                    "element": element.get("name"),
                    "description": description,
                    "source": {
                        "page_object_file": page.page_object_file,
                        "db_payload_file": page.db_payload_file,
                    },
                }
            )
    elif include_agreement:
        agreement_element = find_element(
            page,
            ["agreement_checkbox", "agreement", "protocol", "terms", "\u540c\u610f\u7528\u6237\u534f\u8bae", "\u52fe\u9009\u7528\u6237\u534f\u8bae"],
            ["CHECKBOX", "BUTTON"],
        )
        if agreement_element:
            steps.append(
                {
                    "step": len(steps) + 1,
                    "type": "element",
                    "page": page.class_name,
                    "page_key": page.page_key,
                    "action": "check" if str(agreement_element.get("element_type") or "").upper() == "CHECKBOX" else "click",
                    "element": agreement_element.get("name"),
                    "description": "\u52fe\u9009\u5e76\u540c\u610f\u7528\u6237\u534f\u8bae",
                    "source": {
                        "page_object_file": page.page_object_file,
                        "db_payload_file": page.db_payload_file,
                    },
                }
            )
        else:
            unresolved.append(
                {
                    "text": "\u52fe\u9009\u534f\u8bae",
                    "reason": "No matching PageObject agreement checkbox was found.",
                }
            )
    steps.append(
        {
            "step": len(steps) + 1,
            "type": "element",
            "page": page.class_name,
            "page_key": page.page_key,
            "action": "captchaLogin",
            "element": login_button.get("name"),
            "value": success_url_pattern,
            "description": "点击登录按钮",
            "source": {
                "page_object_file": page.page_object_file,
                "db_payload_file": page.db_payload_file,
            },
        }
    )
    return True

ELEMENT_ACTION_KEYWORDS = {
    "click": ("click", "tap", "press", "\u70b9\u51fb", "\u5355\u51fb", "\u6309\u4e0b"),
    "fill": ("fill", "type", "input", "enter", "\u8f93\u5165", "\u586b\u5199", "\u586b\u5165"),
    "hover": ("hover", "\u60ac\u505c"),
    "select": ("select", "dropdown", "\u9009\u62e9", "\u4e0b\u62c9"),
    "check": ("check", "agree", "tick", "\u52fe\u9009", "\u540c\u610f"),
}

ACTION_COMPATIBLE_TYPES = {
    "click": {"BUTTON", "LINK", "CHECKBOX", "RADIO", "TAB", "MENUITEM"},
    "fill": {"INPUT", "TEXTAREA", "SEARCHBOX"},
    "hover": {"BUTTON", "LINK", "TEXT", "IMAGE", "MENUITEM"},
    "select": {"SELECT", "COMBOBOX"},
    "check": {"CHECKBOX", "RADIO"},
}


def detect_element_actions(text: str) -> List[str]:
    lowered = (text or "").lower()
    actions = [
        action
        for action, keywords in ELEMENT_ACTION_KEYWORDS.items()
        if any(keyword.lower() in lowered for keyword in keywords)
    ]
    if actions:
        return actions
    if contains_any(lowered, ["button", "link", "\u6309\u94ae", "\u94fe\u63a5"]):
        return ["click"]
    return []


def element_haystack(element: Mapping[str, Any]) -> str:
    return " ".join(
        str(element.get(key, ""))
        for key in (
            "name",
            "display_name",
            "description",
            "element_type",
            "action_type",
            "locator_strategy",
            "locator_value",
            "tag",
            "text",
            "role",
        )
    )


SEMANTIC_ALIASES = (
    ("\u786e\u8ba4", "\u786e\u5b9a"),
    ("\u81ea\u52a9\u89c4\u5212", "\u81ea\u4e3b\u89c4\u5212"),
    ("\u5934\u50cf\u540d\u79f0", "\u667a\u80fd\u4f53\u540d\u79f0"),
    ("\u5934\u50cf\u540d\u5b57", "\u667a\u80fd\u4f53\u540d\u79f0"),
    ("\u667a\u80fd\u4f53\u529f\u80fd\u4ecb\u7ecd", "\u667a\u80fd\u4f53\u63cf\u8ff0"),
    ("\u5bf9\u8be5\u667a\u80fd\u4f53\u7684\u63cf\u8ff0", "\u667a\u80fd\u4f53\u63cf\u8ff0"),
    ("\u89d2\u8272\u8bbe\u5b9a", "prompt"),
)

SEMANTIC_NOISE = (
    "\u8bf7\u8f93\u5165",
    "\u518d\u6b21",
    "\u53f3\u4e0a\u89d2\u7684",
    "\u9875\u9762\u5f39\u6846\u4e2d\u7684",
    "\u5f39\u6846\u4e2d\u7684",
    "\u5f39\u6846\u4e2d",
    "\u9875\u9762\u4e2d\u7684",
    "\u9875\u9762\u4e2d",
    "\u8f93\u5165\u6846",
    "\u6587\u672c\u6846",
    "\u6309\u94ae",
    "\u94fe\u63a5",
    "\u70b9\u51fb",
    "\u5355\u51fb",
    "\u6309\u4e0b",
    "\u7684",
)


def normalize_semantic_text(text: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "", (text or "").lower())
    for source, target in SEMANTIC_ALIASES:
        normalized = normalized.replace(source, target)
    for noise in SEMANTIC_NOISE:
        normalized = normalized.replace(noise, "")
    return normalized


def word_tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-zA-Z0-9]{2,}", (text or "").replace("_", " ").lower())
        if token not in {"and", "then", "page", "open", "with", "the", "that", "this", "agent", "button", "input"}
    }


def is_action_compatible(element: Mapping[str, Any], action: str) -> bool:
    action_type = str(element.get("action_type") or element.get("action") or "").lower()
    element_type = str(element.get("element_type") or element.get("type") or "").upper()
    if element_type:
        if action == "check" and element_type in ACTION_COMPATIBLE_TYPES["check"]:
            return action_type in {"", "click", "check"}
        return element_type in ACTION_COMPATIBLE_TYPES.get(action, set())
    if action == "check":
        return action_type in {"click", "check"}
    return action_type == action


def score_element_for_action(element: Mapping[str, Any], text: str, action: str) -> int:
    haystack = element_haystack(element).lower()
    score = 0
    if is_action_compatible(element, action):
        score += 40
    else:
        score -= 30

    tokens = word_tokens(text)
    score += sum(6 for token in tokens if token in haystack)

    normalized_text = normalize_semantic_text(text)
    normalized_haystack = normalize_semantic_text(element_haystack(element))
    normalized_display_name = normalize_semantic_text(str(element.get("display_name") or ""))
    if normalized_text and normalized_display_name == normalized_text:
        score += 60
    elif normalized_text and normalized_text in normalized_display_name:
        score += max(10, 30 - (len(normalized_display_name) - len(normalized_text)))
    elif normalized_text and normalized_text in normalized_haystack:
        score += 20
    elif normalized_text and normalized_haystack and normalized_haystack in normalized_text:
        score += 15

    name = str(element.get("name") or "").replace("_", " ").lower()
    display_name = str(element.get("display_name") or "").lower()
    lowered_text = (text or "").lower()
    if name and name in lowered_text:
        score += 20
    if display_name and display_name in lowered_text:
        score += 20

    action_type = str(element.get("action_type") or element.get("action") or "").lower()
    if action_type == action:
        score += 10
    locator_value = str(element.get("locator_value") or "")
    if locator_value:
        score += 2
    return score


def choose_element_for_action(page: PageObjectInfo, text: str, action: str) -> Optional[Dict[str, Any]]:
    scored = [
        (score_element_for_action(element, text, action), element)
        for element in page.elements
    ]
    scored = [(score, element) for score, element in scored if score > 52]
    if not scored:
        return None
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[0][1]


def element_step_key(step: Mapping[str, Any]) -> tuple[str, str, str]:
    return (
        str(step.get("page_key") or ""),
        str(step.get("action") or ""),
        str(step.get("element") or ""),
    )


def strip_action_token(value: str) -> str:
    return re.sub(r'^["\u201c\u2018\']|["\u201d\u2019\']$', "", (value or "").strip())


def explicit_fill_requests(clause: str) -> List[Dict[str, Any]]:
    label = r'(?P<label>["\u201c\u2018\'][^"\u201d\u2019\']+["\u201d\u2019\']|[\u4e00-\u9fffA-Za-z0-9_ &\-]{1,30}?)'
    value = r'(?P<value>["\u201c\u2018\'][^"\u201d\u2019\']*["\u201d\u2019\']|[^,\uff0c;\uff1b]+)'
    pattern = re.compile(
        label
        + r'\s*(?:\u8f93\u5165\u6846|\u6587\u672c\u6846)\s*(?:\u4e2d)?\s*'
        + r'(?:\u8f93\u5165|\u586b\u5199|\u586b\u5165)\s*'
        + value,
        re.IGNORECASE,
    )
    requests = []
    for match in pattern.finditer(clause or ""):
        target = strip_action_token(match.group("label"))
        target = re.sub(r"^(?:\u5728|\u4e8e)", "", target).strip()
        requests.append(
            {
                "action": "fill",
                "text": target,
                "value": strip_action_token(match.group("value")),
                "position": match.start(),
            }
        )
    return requests


def action_targets(clause: str, action: str) -> List[tuple[str, int]]:
    keyword_pattern = "|".join(
        re.escape(keyword)
        for keyword in ELEMENT_ACTION_KEYWORDS.get(action, ())
    )
    targets = []
    for match in re.finditer(keyword_pattern, clause or "", re.IGNORECASE):
        tail = (clause or "")[match.end():]
        quoted = re.match(r'\s*["\u201c\u2018\']([^"\u201d\u2019\']+)["\u201d\u2019\']', tail)
        if quoted:
            targets.append((quoted.group(1), match.start()))
            continue
        target = re.match(r"\s*([^,\uff0c\u3002;\uff1b]{1,40}?(?:\u6309\u94ae|\u94fe\u63a5))", tail)
        targets.append((target.group(1) if target else clause, match.start()))
    return targets


def clause_action_requests(clause: str) -> List[Dict[str, Any]]:
    requests = explicit_fill_requests(clause)
    explicit_fill = bool(requests)
    for action in detect_element_actions(clause):
        if action == "fill" and explicit_fill:
            continue
        if action == "check" and not contains_any(clause, ["check", "tick", "\u52fe\u9009"]):
            continue
        targets = action_targets(clause, action)
        if action != "click" and targets:
            targets = targets[:1]
        if not targets:
            targets = [(clause, 0)]
        for target, position in targets:
            requests.append({"action": action, "text": target, "value": None, "position": position})

    wait_match = re.search(r"\u7b49\u5f85[^,\uff0c\u3002;\uff1b]*?(?:\u52a0\u8f7d|\u8df3\u8f6c|\u5b8c\u6210)", clause or "")
    if wait_match:
        requests.append(
            {
                "action": "wait",
                "text": wait_match.group(0),
                "value": 1000,
                "position": wait_match.start(),
            }
        )
    requests.sort(key=lambda item: int(item.get("position") or 0))
    return requests


def append_element_step(
    steps: List[Dict[str, Any]],
    page: PageObjectInfo,
    element: Mapping[str, Any],
    action: str,
    description: str,
    value: Any = None,
) -> None:
    step_action = (
        "check"
        if action == "check" and str(element.get("element_type") or "").upper() == "CHECKBOX"
        else "click" if action == "check" else action
    )
    step = {
        "step": len(steps) + 1,
        "type": "element",
        "page": page.class_name,
        "page_key": page.page_key,
        "action": step_action,
        "element": element.get("name"),
        "element_type": element.get("element_type"),
        "description": description,
        "fallback": True,
        "source": {
            "page_object_file": page.page_object_file,
            "db_payload_file": page.db_payload_file,
        },
    }
    if value is not None:
        step["value"] = value
    steps.append(step)


def add_fallback_element_steps(
    steps: List[Dict[str, Any]],
    page: PageObjectInfo,
    natural_language: str,
) -> None:
    existing = {element_step_key(step) for step in steps if step.get("type") == "element"}
    clauses = split_steps(natural_language) or [natural_language]
    for clause in clauses:
        for request in clause_action_requests(clause):
            action = str(request.get("action") or "")
            if action == "wait":
                steps.append(
                    {
                        "step": len(steps) + 1,
                        "type": "runtime",
                        "action": "wait",
                        "value": request.get("value") or 1000,
                        "description": clause,
                    }
                )
                continue
            element = choose_element_for_action(page, str(request.get("text") or clause), action)
            if not element:
                continue
            step_action = "check" if action == "check" and str(element.get("element_type") or "").upper() == "CHECKBOX" else "click" if action == "check" else action
            key = (page.page_key, step_action, str(element.get("name") or ""))
            if key in existing:
                continue
            append_element_step(steps, page, element, action, clause, request.get("value"))
            existing.add(key)


def add_cross_page_fallback_steps(
    steps: List[Dict[str, Any]],
    pages: List[PageObjectInfo],
    natural_language: str,
) -> None:
    existing = {element_step_key(step) for step in steps if step.get("type") == "element"}
    existing_elements = {
        (str(step.get("page_key") or ""), str(step.get("element") or ""))
        for step in steps
        if step.get("type") == "element"
    }
    clauses = split_steps(natural_language) or [natural_language]
    for clause in clauses:
        for request in clause_action_requests(clause):
            action = str(request.get("action") or "")
            if action == "wait":
                if any(
                    step.get("type") == "runtime"
                    and step.get("action") == "wait"
                    and str(step.get("description") or "") == clause
                    for step in steps
                ):
                    continue
                steps.append(
                    {
                        "step": len(steps) + 1,
                        "type": "runtime",
                        "action": "wait",
                        "value": request.get("value") or 1000,
                        "description": clause,
                    }
                )
                continue

            candidates = []
            request_text = str(request.get("text") or clause)
            for page in pages:
                for element in page.elements:
                    score = score_element_for_action(element, request_text, action)
                    if score > 52:
                        candidates.append((score, page, element))
            candidates.sort(key=lambda item: item[0], reverse=True)
            if not candidates:
                continue

            top_score = candidates[0][0]
            selected = None
            for score, page, element in candidates:
                if score != top_score:
                    break
                step_action = (
                    "check"
                    if action == "check" and str(element.get("element_type") or "").upper() == "CHECKBOX"
                    else "click" if action == "check" else action
                )
                key = (page.page_key, step_action, str(element.get("name") or ""))
                element_key = (page.page_key, str(element.get("name") or ""))
                if key in existing or element_key in existing_elements:
                    continue
                selected = (page, element, key, element_key)
                break
            if selected is None:
                continue
            page, element, key, element_key = selected
            append_element_step(steps, page, element, action, clause, request.get("value"))
            existing.add(key)
            existing_elements.add(element_key)




def add_created_entity_transition_steps(
    steps: List[Dict[str, Any]],
    pages: List[PageObjectInfo],
) -> None:
    """Open a newly-created entity before executing steps on its editor page."""
    if any(step.get("type") == "runtime" and step.get("action") == "clickText" for step in steps):
        return

    editor_index = next(
        (
            index
            for index, step in enumerate(steps)
            if step.get("type") == "element"
            and step.get("action") == "fill"
            and contains_any(
                str(step.get("description") or "") + " " + str(step.get("element") or ""),
                ["\u89d2\u8272\u8bbe\u5b9a", "prompt"],
            )
        ),
        None,
    )
    if editor_index is None:
        return

    create_index = next(
        (
            index
            for index in range(editor_index - 1, -1, -1)
            if steps[index].get("type") == "element"
            and steps[index].get("action") == "click"
            and contains_any(str(steps[index].get("description") or ""), ["\u521b\u5efa"])
        ),
        None,
    )
    if create_index is None:
        return

    page_by_key = {page.page_key: page for page in pages}
    name_candidates = []
    for index, step in enumerate(steps[:create_index]):
        if step.get("type") != "element" or step.get("action") != "fill":
            continue
        value = str(step.get("value") or "").strip()
        if not value or value.startswith(("${", "{{")):
            continue
        page = page_by_key.get(str(step.get("page_key") or ""))
        element = next(
            (item for item in (page.elements if page else []) if str(item.get("name") or "") == str(step.get("element") or "")),
            {},
        )
        haystack = element_haystack(element)
        score = score_element_for_action(element, "\u667a\u80fd\u4f53\u540d\u79f0 \u5934\u50cf\u540d\u79f0", "fill")
        if contains_any(haystack, ["\u667a\u80fd\u4f53\u540d\u79f0", "\u5934\u50cf & \u540d\u79f0", "\u540d\u79f0"]):
            score += 50
        name_candidates.append((score, -index, index, value))
    if not name_candidates:
        return
    _, _, name_step_index, name_value = max(name_candidates)
    if "${run.unique}" not in name_value:
        name_value = f"{name_value}_${{run.unique}}"
        steps[name_step_index]["value"] = name_value

    workbench_page = next(
        (page for page in pages if choose_element_for_action(page, "\u5de5\u4f5c\u53f0", "click")),
        None,
    )
    if workbench_page is None:
        return
    workbench_element = choose_element_for_action(workbench_page, "\u5de5\u4f5c\u53f0", "click")
    if workbench_element is None:
        return

    transition_steps = [
        {
            "type": "element",
            "page": workbench_page.class_name,
            "page_key": workbench_page.page_key,
            "action": "click",
            "element": workbench_element.get("name"),
            "description": "\u8fd4\u56de\u5de5\u4f5c\u53f0\u67e5\u770b\u521a\u521b\u5efa\u7684\u667a\u80fd\u4f53",
            "fallback": True,
        },
        {
            "type": "runtime",
            "action": "reload",
            "description": "\u5237\u65b0\u5de5\u4f5c\u53f0\u5217\u8868",
            "fallback": True,
        },
        {
            "type": "runtime",
            "action": "wait",
            "value": 2000,
            "description": "\u7b49\u5f85\u65b0\u5efa\u667a\u80fd\u4f53\u51fa\u73b0\u5728\u5de5\u4f5c\u53f0",
            "fallback": True,
        },
        {
            "type": "runtime",
            "action": "openCard",
            "value": name_value,
            "description": f"\u6253\u5f00\u521a\u521b\u5efa\u7684\u667a\u80fd\u4f53{name_value}",
            "fallback": True,
        },
        {
            "type": "runtime",
            "action": "wait",
            "value": 1000,
            "description": "\u7b49\u5f85\u65b0\u5efa\u667a\u80fd\u4f53\u7f16\u8f91\u9875\u52a0\u8f7d\u5b8c\u6210",
            "fallback": True,
        },
    ]
    steps[editor_index:editor_index] = transition_steps
    for index, step in enumerate(steps, start=1):
        step["step"] = index


def normalize_release_page_steps(
    steps: List[Dict[str, Any]],
    pages: List[PageObjectInfo],
) -> None:
    """Bind release-page actions to the release PageObject after version fields."""
    version_index = next(
        (
            index
            for index, step in enumerate(steps)
            if step.get("type") == "element"
            and step.get("action") == "fill"
            and contains_any(str(step.get("description") or ""), ["\u7248\u672c\u53f7", "\u53d1\u5e03\u65e5\u5fd7"])
        ),
        None,
    )
    if version_index is None:
        return

    candidates = []
    for page in pages:
        element = choose_element_for_action(page, "\u53d1\u5e03", "click")
        if element is None:
            continue
        haystack = element_haystack(element) + " " + " ".join(element_haystack(item) for item in page.elements)
        score = score_element_for_action(element, "\u53d1\u5e03", "click")
        if contains_any(haystack, ["\u7248\u672c\u53f7", "\u53d1\u5e03\u65e5\u5fd7", "agent-release", "release"]):
            score += 100
        candidates.append((score, page, element))
    if not candidates:
        return
    _, release_page, release_element = max(candidates, key=lambda item: item[0])

    for step in steps[version_index + 1 :]:
        if step.get("type") != "element" or step.get("action") != "click":
            continue
        if not contains_any(str(step.get("description") or ""), ["\u53d1\u5e03"]):
            continue
        step["page"] = release_page.class_name
        step["page_key"] = release_page.page_key
        step["element"] = release_element.get("name")
        step["source"] = {
            "page_object_file": release_page.page_object_file,
            "db_payload_file": release_page.db_payload_file,
        }

def requirement_matches_step(clause: str, step: Mapping[str, Any]) -> bool:
    lowered = (clause or "").strip().lower()
    step_type = str(step.get("type") or "").lower()
    action = str(step.get("action") or "").lower()
    method = str(step.get("method") or "").lower()
    description = str(step.get("description") or "").lower()

    if any(token in lowered for token in ("\u6253\u5f00", "\u8bbf\u95ee", "\u8fdb\u5165", "open", "navigate", "visit")):
        if (step_type in {"runtime", "navigate"} and action == "navigate") or step_type == "navigate":
            return True
    if "\u9a8c\u8bc1\u7801" in lowered or "captcha" in lowered:
        if step_type == "captcha":
            return True
    if "\u7b49\u5f85" in lowered and contains_any(lowered, ["\u8df3\u8f6c", "\u52a0\u8f7d", "\u5b8c\u6210"]):
        if step_type == "runtime" and action == "wait":
            return True
    requested_actions = set(detect_element_actions(lowered))
    semantic_text = " ".join((method, description, str(step.get("element") or ""))).lower()
    if requested_actions:
        if step_type == "method" and method == "login" and contains_any(lowered, ["\u767b\u5f55", "\u767b\u9646"]):
            return True
        if (
            step_type == "element"
            and action == "captchalogin"
            and "click" in requested_actions
            and contains_any(lowered, ["\u767b\u5f55", "\u767b\u9646"])
        ):
            return True
        if step_type == "element" and action in requested_actions:
            normalized_clause = re.sub(r"[\s\W_]+", "", lowered)
            normalized_description = re.sub(r"[\s\W_]+", "", description)
            if normalized_clause and normalized_clause == normalized_description:
                return True
            semantic_keywords = [
                "\u8d26\u53f7", "\u5bc6\u7801", "\u9a8c\u8bc1\u7801", "\u534f\u8bae", "\u767b\u5f55", "\u767b\u9646",
                "\u521b\u5efa\u667a\u80fd\u4f53", "\u81ea\u4e3b\u89c4\u5212", "\u667a\u80fd\u4f53\u540d\u79f0", "\u89d2\u8272\u8bbe\u5b9a", "\u53d1\u5e03",
            ]
            if any(keyword in lowered and keyword in semantic_text for keyword in semantic_keywords):
                return True

    clause_tokens = word_tokens(lowered)
    step_tokens = word_tokens(" ".join((method, description, str(step.get("element") or ""))))
    return bool(clause_tokens and clause_tokens.intersection(step_tokens))


def normalized_step_action(step: Mapping[str, Any], clause: str) -> str:
    step_type = str(step.get("type") or "").lower()
    action = str(step.get("action") or "").lower()
    method = str(step.get("method") or "").lower()
    if step_type == "runtime" and action == "wait":
        return "wait"
    if step_type == "element" and action == "captchalogin":
        return "click"
    if step_type == "method" and method == "login" and contains_any(clause, ["\u767b\u5f55", "\u767b\u9646"]):
        return "click"
    return action


def compound_actions_covered(clause: str, matched_steps: List[Mapping[str, Any]]) -> bool:
    requests = clause_action_requests(clause)
    if len(requests) <= 1:
        return True
    available = [normalized_step_action(step, clause) for step in matched_steps]
    for request in requests:
        action = str(request.get("action") or "")
        if action not in available:
            return False
        available.remove(action)
    return True


def build_requirements(natural_language: str, steps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    clauses = split_steps(natural_language) or ([natural_language.strip()] if natural_language.strip() else [])
    requirements = []
    for index, clause in enumerate(clauses, start=1):
        matched_steps = [step for step in steps if requirement_matches_step(clause, step)]
        if not compound_actions_covered(clause, matched_steps):
            matched_steps = []
        mapped_steps = [
            step.get("step") or position
            for position, step in enumerate(matched_steps, start=1)
        ]
        requirements.append(
            {
                "id": f"requirement_{index}",
                "text": clause,
                "critical": True,
                "mapped_steps": mapped_steps,
                "status": "covered" if mapped_steps else "uncovered",
            }
        )
    return requirements


def build_plan(
    case_name: str,
    natural_language: str,
    page_object_root: Path,
    output_root: Optional[Path],
    assertion: str = "",
    prefer_variables: bool = True,
) -> Dict[str, Any]:
    pages = load_page_objects(page_object_root)
    urls = extract_urls(natural_language)
    matched_pages = choose_pages(pages, natural_language, urls)
    primary = matched_pages[0] if matched_pages else None
    variables = build_variables(natural_language, prefer_variables=prefer_variables)
    detected_name = detect_case_name(case_name, natural_language)

    steps: List[Dict[str, Any]] = []
    unresolved: List[Dict[str, str]] = []

    for url in urls:
        steps.append(
            {
                "step": len(steps) + 1,
                "type": "runtime",
                "action": "navigate",
                "target": url,
                "description": f"访问 {url}",
            }
        )

    if not pages:
        unresolved.append(
            {
                "text": natural_language or case_name,
                "reason": f"No PageObjects found under: {normalize_path(page_object_root)}",
            }
        )
        if not steps:
            steps.append(
                {
                    "step": 1,
                    "type": "runtime",
                    "action": "navigate",
                    "target": "{{base_url}}",
                    "description": "打开目标页面",
                }
            )

    if primary:
        captcha_requested = (variables.get("captcha") or {}).get("source") == "runtime_ocr"
        captcha_steps_added = False
        captcha_success_url_pattern = "**"
        for matched_page in matched_pages:
            if matched_page.page_key == primary.page_key or not _is_url_like(matched_page.url_pattern):
                continue
            target_path = re.sub(r"^https?://[^/]+", "", matched_page.url_pattern).rstrip("/")
            if target_path:
                captcha_success_url_pattern = f"**{target_path}**"
                break
        if captcha_requested:
            captcha_steps_added = add_captcha_login_steps(
                steps,
                unresolved,
                primary,
                variables,
                prefer_variables,
                success_url_pattern=captcha_success_url_pattern,
                include_agreement=contains_any(natural_language, ["\u52fe\u9009\u534f\u8bae", "\u540c\u610f\u534f\u8bae", "\u540c\u610f\u5e76\u7ee7\u7eed", "\u6211\u5df2\u9605\u8bfb\u5e76\u540c\u610f"]),
                agreement_after_submit=contains_any(natural_language, ["\u540c\u610f\u5e76\u7ee7\u7eed", "\u5f39\u7a97", "\u5f39\u51fa\u7684\u5f39\u7a97"]),
            )

        login_method = primary.method("login")
        if not captcha_steps_added and login_method and contains_any(natural_language, ["登录", "账号", "密码"]):
            params = {
                name: param_value(name, variables, prefer_variables)
                for name in login_method.get("parameters", [])
            }
            add_method_step(steps, primary, login_method, params, "调用登录页公共方法完成账号密码登录")

        assert_ready_method = primary.method("assert_login_ready")
        if assert_ready_method and contains_any(natural_language + "\n" + assertion, ["登录按钮可见", "验证登录按钮", "断言登录按钮"]):
            add_method_step(steps, primary, assert_ready_method, {}, "调用登录页公共方法断言登录按钮可见")

        if contains_any(natural_language, ["勾选协议", "同意协议", "勾选用户协议"]) and not any(
            step.get("type") == "element"
            and step.get("page_key") == primary.page_key
            and step.get("action") in {"check", "click"}
            and "协议" in str(step.get("description") or "")
            for step in steps
        ):
            agreement_methods = [
                method for method in primary.public_methods
                if contains_any(method.get("name", ""), ["agreement", "protocol", "terms", "privacy", "checkbox"])
            ]
            agreement_elements = [
                item for item in primary.matching_elements(["协议", "隐私", "同意", "checkbox"])
                if str(item.get("element_type", "")).upper() in {"CHECKBOX", "BUTTON"}
            ]
            if agreement_methods:
                method = agreement_methods[0]
                add_method_step(steps, primary, method, {}, "调用公共方法处理协议勾选")
            elif agreement_elements:
                element = agreement_elements[0]
                steps.append(
                    {
                        "step": len(steps) + 1,
                        "type": "element",
                        "page": primary.class_name,
                        "page_key": primary.page_key,
                        "action": "click",
                        "element": element.get("name"),
                        "description": "通过已封装元素处理协议勾选",
                        "fallback": True,
                    }
                )
            else:
                unresolved.append(
                    {
                        "text": "勾选协议",
                        "reason": "No matching PageObject public method or checkbox/button element was found.",
                    }
                )

        if not captcha_steps_added and contains_any(
            natural_language,
            ["等待页面跳转", "等待页面加载", "页面跳转和加载完成", "登录成功"],
        ):
            steps.append(
                {
                    "step": len(steps) + 1,
                    "type": "runtime",
                    "action": "wait",
                    "value": 1000,
                    "description": "登录后等待页面跳转和加载完成",
                }
            )

        add_cross_page_fallback_steps(steps, matched_pages, natural_language)
        add_created_entity_transition_steps(steps, matched_pages)
        normalize_release_page_steps(steps, matched_pages)

    post_assertion_text = assertion.strip()
    if not post_assertion_text and contains_any(natural_language, ["跳转首页", "进入首页", "登录成功", "首页"]):
        post_assertion_text = "验证登录后跳转首页或进入登录后的页面"

    requirements = build_requirements(natural_language, steps)

    plan = {
        "schemaVersion": "1.0.0",
        "source": {
            "skill": SKILL_NAME,
            "page_object_root": normalize_path(page_object_root),
            "planner": "rule_based_page_object_method_planner",
        },
        "compiler_target": "playwright_pytest_page_object",
        "engine": "playwright",
        "framework": "pytest",
        "case": {
            "case_name": detected_name,
            "case_key": safe_key(detected_name, "ui_case"),
            "natural_language": natural_language,
        },
        "runtime": {
            "base_url": "{{base_url}}",
            "browser": "chromium",
            "headless": True,
            "video": True,
            "screenshots": True,
            "trace": True,
            "captcha": {
                "mode": "ddddocr" if (variables.get("captcha") or {}).get("source") == "runtime_ocr" else "disabled",
                "max_attempts": 4,
            },
        },
        "page_objects": [
            {
                "page_key": page.page_key,
                "page_name": page.page_name,
                "class_name": page.class_name,
                "url_pattern": page.url_pattern if _is_url_like(page.url_pattern) else "",
                "ready_locators": page.ready_locators,
                "ready_timeout_ms": page.ready_timeout_ms,
                "import_path": page.import_path,
                "file": page.page_object_file,
                "db_payload": page.db_payload_file,
                "public_methods": [
                    {
                        "name": method.get("name"),
                        "parameters": method.get("parameters", []),
                        "description": method.get("description", ""),
                    }
                    for method in page.public_methods
                ],
            }
            for page in matched_pages
        ],
        "steps": steps,
        "requirements": requirements,
        "variables": variables,
        "post_assertion": {
            "enabled": bool(post_assertion_text),
            "type": "ai_assertion",
            "assertion_description": post_assertion_text,
            "trigger": "after_playwright_execution",
        },
        "unresolved_requirements": unresolved,
        "metadata": {
            "matched_page_count": len(matched_pages),
            "step_count": len(steps),
            "fallback_used": not pages,
            "can_compile_without_review": False,
        },
    }
    quality_gate = evaluate_plan_quality(plan)
    plan["metadata"]["quality_gate"] = quality_gate
    plan["metadata"]["can_compile_without_review"] = quality_gate["status"] == "passed"

    if output_root:
        output_path = output_root / plan["case"]["case_key"] / "test_plan.json"
        write_json(output_path, plan)
        plan["source"]["output_file"] = normalize_path(output_path)
        write_json(output_path, plan)

    return plan


def load_case_payload(args: argparse.Namespace) -> Dict[str, str]:
    if args.case_json:
        payload = load_json(Path(args.case_json))
        return {
            "case_name": payload.get("case_name") or payload.get("name") or "",
            "natural_language": payload.get("natural_language") or payload.get("task_description") or payload.get("case_text") or "",
            "assertion": payload.get("assertion") or payload.get("assertion_description") or "",
        }
    return {
        "case_name": args.case_name or "",
        "natural_language": args.case_text or "",
        "assertion": args.assertion or "",
    }


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan a natural-language UI case into PageObject method JSON.")
    parser.add_argument("--case-json", help="JSON file containing name/task_description/assertion_description.")
    parser.add_argument("--case-name", default="", help="Case name.")
    parser.add_argument("--case-text", default="", help="Natural-language UI test case.")
    parser.add_argument("--assertion", default="", help="Natural-language assertion text.")
    parser.add_argument("--page-objects", default="backend/app/modules/automation/ui_automation/page_objects", help="page-object-builder output root.")
    parser.add_argument("--output", default="backend/app/modules/automation/ui_automation/test_plans", help="Directory where test_plan.json will be written.")
    parser.add_argument("--stdout-only", action="store_true", help="Only print plan; do not write a file.")
    parser.add_argument("--literal-values", action="store_true", help="Use extracted literal values directly in method params.")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    case_payload = load_case_payload(args)
    natural_language = case_payload["natural_language"].strip()
    if not natural_language:
        print("case text is required", file=sys.stderr)
        return 2

    output_root = None if args.stdout_only else Path(args.output)
    plan = build_plan(
        case_name=case_payload["case_name"],
        natural_language=natural_language,
        assertion=case_payload["assertion"],
        page_object_root=Path(args.page_objects),
        output_root=output_root,
        prefer_variables=not args.literal_values,
    )
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
