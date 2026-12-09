from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from app.db.models import ApiAsset, AutomationApiEnvironment, AutomationApiInterface
from app.modules.automation.services.api_execution import normalize_template_variables


SENSITIVE_NAME_PARTS = ("token", "password", "secret", "authorization", "cookie")


@dataclass
class VariableReplacement:
    interface_id: int
    interface_name: str
    field_path: str
    variable: str
    from_value: Any
    to_value: Any
    sensitive: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "interface_id": self.interface_id,
            "interface_name": self.interface_name,
            "field_path": self.field_path,
            "variable": self.variable,
            "from_value": mask_value(self.from_value) if self.sensitive else self.from_value,
            "to_value": self.to_value,
            "sensitive": self.sensitive,
        }


def mask_value(value: Any) -> Any:
    text = str(value)
    if len(text) <= 8:
        return "***"
    return f"{text[:3]}***{text[-3:]}"


def is_sensitive(variable: str, field_path: str) -> bool:
    text = f"{variable}.{field_path}".lower()
    return any(part in text for part in SENSITIVE_NAME_PARTS)


def variables_from_environment(environment: AutomationApiEnvironment) -> dict[str, Any]:
    variables = normalize_template_variables(environment.variables or {})
    if environment.base_url:
        variables["base_url"] = environment.base_url
    return {
        str(name): value
        for name, value in variables.items()
        if value not in (None, "", [], {})
    }


def _string_replacements(value: str, variables: dict[str, Any]) -> tuple[str, list[tuple[str, Any, Any]]]:
    rendered = value
    changes: list[tuple[str, Any, Any]] = []
    candidates = sorted(
        variables.items(),
        key=lambda item: len(str(item[1])),
        reverse=True,
    )
    for name, raw in candidates:
        raw_text = str(raw)
        if not raw_text or raw_text not in rendered or f"{{{{{name}}}}}" in rendered:
            continue
        before = rendered
        rendered = rendered.replace(raw_text, f"{{{{{name}}}}}")
        if rendered != before:
            changes.append((name, before, rendered))
    return rendered, changes


def _replace_value(
    value: Any,
    variables: dict[str, Any],
    field_path: str,
    interface: AutomationApiInterface,
    replacements: list[VariableReplacement],
) -> Any:
    if isinstance(value, str):
        replaced, changes = _string_replacements(value, variables)
        for variable, before, after in changes:
            replacements.append(VariableReplacement(
                interface_id=interface.id,
                interface_name=interface.name,
                field_path=field_path,
                variable=variable,
                from_value=before,
                to_value=after,
                sensitive=is_sensitive(variable, field_path),
            ))
        return replaced
    for variable, raw in variables.items():
        if value == raw and not isinstance(value, (dict, list)):
            to_value = f"{{{{{variable}}}}}"
            replacements.append(VariableReplacement(
                interface_id=interface.id,
                interface_name=interface.name,
                field_path=field_path,
                variable=variable,
                from_value=value,
                to_value=to_value,
                sensitive=is_sensitive(variable, field_path),
            ))
            return to_value
    if isinstance(value, dict):
        return {
            key: _replace_value(child, variables, f"{field_path}.{key}" if field_path else str(key), interface, replacements)
            for key, child in value.items()
        }
    if isinstance(value, list):
        result = []
        for index, child in enumerate(value):
            if isinstance(child, dict) and child.get("name"):
                child_path = f"{field_path}.{child['name']}"
            else:
                child_path = f"{field_path}[{index}]"
            result.append(_replace_value(child, variables, child_path, interface, replacements))
        return result
    return value


def _variableize_interface_fields(
    interface: AutomationApiInterface,
    variables: dict[str, Any],
) -> tuple[dict[str, Any], list[VariableReplacement]]:
    replacements: list[VariableReplacement] = []
    patch = {
        "path": _replace_value(interface.path or "", variables, "path", interface, replacements),
        "url": _replace_value(interface.url or "", variables, "url", interface, replacements),
        "headers": _replace_value(deepcopy(interface.headers or {}), variables, "headers", interface, replacements),
        "request_params": _replace_value(
            deepcopy(interface.request_params or {}),
            variables,
            "request_params",
            interface,
            replacements,
        ),
        "body": _replace_value(deepcopy(interface.body), variables, "body", interface, replacements),
        "assertions": _replace_value(deepcopy(interface.assertions or []), variables, "assertions", interface, replacements),
        "wait_assertion": _replace_value(
            deepcopy(interface.wait_assertion or {}),
            variables,
            "wait_assertion",
            interface,
            replacements,
        ),
    }
    return patch, replacements


def preview_variableization(
    interfaces: list[AutomationApiInterface],
    environment: AutomationApiEnvironment,
) -> tuple[list[dict[str, Any]], list[VariableReplacement]]:
    variables = variables_from_environment(environment)
    patches: list[dict[str, Any]] = []
    replacements: list[VariableReplacement] = []
    for interface in interfaces:
        patch, interface_replacements = _variableize_interface_fields(interface, variables)
        replacements.extend(interface_replacements)
        patches.append({
            "interface_id": interface.id,
            "interface_name": interface.name,
            "patch": patch,
            "replacement_count": len(interface_replacements),
        })
    return patches, replacements


def apply_variableization(
    interfaces: list[AutomationApiInterface],
    environment: AutomationApiEnvironment,
) -> tuple[list[dict[str, Any]], list[VariableReplacement]]:
    patches, replacements = preview_variableization(interfaces, environment)
    patch_by_id = {item["interface_id"]: item["patch"] for item in patches}
    for interface in interfaces:
        patch = patch_by_id.get(interface.id) or {}
        for key, value in patch.items():
            setattr(interface, key, value)
    return patches, replacements


def preview_asset_variableization(
    asset: ApiAsset,
    environment: AutomationApiEnvironment,
) -> tuple[dict[str, Any], list[VariableReplacement]]:
    variables = variables_from_environment(environment)
    replacements: list[VariableReplacement] = []
    patch = {
        "url": _replace_value(asset.url or "", variables, "url", asset, replacements),
        "request_schema": _replace_value(
            deepcopy(asset.request_schema or {}),
            variables,
            "request_schema",
            asset,
            replacements,
        ),
    }
    return {
        "asset_id": asset.id,
        "asset_name": asset.name,
        "patch": patch,
        "replacement_count": len(replacements),
    }, replacements


def apply_asset_variableization(
    asset: ApiAsset,
    environment: AutomationApiEnvironment,
) -> tuple[dict[str, Any], list[VariableReplacement]]:
    patch_info, replacements = preview_asset_variableization(asset, environment)
    for key, value in patch_info["patch"].items():
        setattr(asset, key, value)
    return patch_info, replacements


def variableization_response(
    patches: list[dict[str, Any]],
    replacements: list[VariableReplacement],
    *,
    applied: bool,
) -> dict[str, Any]:
    return {
        "applied": applied,
        "replacement_count": len(replacements),
        "replacements": [item.as_dict() for item in replacements],
        "interfaces": patches,
    }
