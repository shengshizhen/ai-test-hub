from __future__ import annotations

from typing import Any, Mapping


_ACTION_BY_TYPE = {
    "INPUT": "fill",
    "TEXTAREA": "fill",
    "DROPDOWN": "select",
    "CHECKBOX": "check",
    "RADIO": "check",
    "IMAGE": "screenshot",
    "LINK": "click",
    "BUTTON": "click",
    "TAB": "click",
    "MENUITEM": "click",
}


def _declared_action(item: Mapping[str, Any]) -> str:
    return str(item.get("action_type") or item.get("action") or "").strip().lower()


def _normalized_type(item: Mapping[str, Any]) -> str:
    tag = str(item.get("tag") or "").strip().lower()
    input_type = str(item.get("type") or item.get("input_type") or "").strip().lower()
    role = str(item.get("role") or "").strip().lower()
    declared_type = str(item.get("element_type") or "").strip().upper()

    if (tag == "input" and input_type == "checkbox") or role == "checkbox":
        return "CHECKBOX"
    if (tag == "input" and input_type == "radio") or role == "radio":
        return "RADIO"
    if tag in {"input", "textarea"} or role in {"textbox", "searchbox"}:
        return "INPUT"
    if tag == "select" or role in {"combobox", "listbox"}:
        return "DROPDOWN"
    if tag in {"img", "canvas"} or role == "img":
        return "IMAGE"
    if tag == "a" or role == "link":
        return "LINK"
    if tag == "button" or role in {"button", "tab", "menuitem"}:
        return {"tab": "TAB", "menuitem": "MENUITEM"}.get(role, "BUTTON")
    if declared_type in _ACTION_BY_TYPE:
        return declared_type
    return "BUTTON"


def semantic_conflicts(
    item: Mapping[str, Any], normalized: Mapping[str, Any]
) -> list[str]:
    conflicts: list[str] = []
    declared_type = str(item.get("element_type") or "").strip().upper()
    declared_action = _declared_action(item)
    normalized_type = str(normalized.get("element_type") or "").strip().upper()
    normalized_action = str(normalized.get("action_type") or "").strip().lower()
    if declared_type and declared_type != normalized_type:
        conflicts.append(f"element_type:{declared_type}->{normalized_type}")
    if declared_action and declared_action != normalized_action:
        conflicts.append(f"action_type:{declared_action}->{normalized_action}")
    return conflicts


def normalize_element_semantics(item: Mapping[str, Any]) -> dict[str, Any]:
    element_type = _normalized_type(item)
    action_type = _ACTION_BY_TYPE[element_type]
    result = {
        **dict(item),
        "element_type": element_type,
        "action_type": action_type,
        "semantic_evidence": {
            "tag": str(item.get("tag") or "").strip().lower(),
            "input_type": str(item.get("type") or item.get("input_type") or "")
            .strip()
            .lower(),
            "role": str(item.get("role") or "").strip().lower(),
        },
    }
    result["semantic_conflicts"] = semantic_conflicts(item, result)
    return result