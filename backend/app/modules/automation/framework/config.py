from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Tuple

import yaml


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def _parse_viewport(value: Any) -> Tuple[int, int]:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return int(value[0]), int(value[1])
    if isinstance(value, str) and "x" in value.lower():
        width, height = value.lower().split("x", 1)
        return int(width), int(height)
    if isinstance(value, Mapping):
        return int(value.get("width", 1920)), int(value.get("height", 1080))
    return 1920, 1080


@dataclass
class RuntimeEnvironment:
    """Execution configuration used by generated UI scripts."""

    name: str = "local"
    base_url: str = ""
    browser: str = "chromium"
    headless: bool = True
    captcha_mode: str = "disabled"
    captcha_max_attempts: int = 2
    viewport: Tuple[int, int] = (1920, 1080)
    timeout_ms: int = 10000
    slow_mo_ms: int = 0
    ignore_https_errors: bool = True
    enable_video: bool = True
    enable_trace: bool = False
    enable_self_healing: bool = True
    screenshot_on_step: bool = False
    screenshot_on_failure: bool = True
    artifact_root: Path = Path("backend/app/modules/automation/ui_automation/artifacts")
    report_root: Path = Path("backend/app/modules/automation/ui_automation/reports")
    variables: Dict[str, Any] = field(default_factory=dict)
    mock_data: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    cookies: Dict[str, str] = field(default_factory=dict)
    storage_state: Dict[str, Any] | None = None
    auth_mode: str = "none"
    auth_target_url: str = ""

    @classmethod
    def from_mapping(cls, data: Optional[Mapping[str, Any]]) -> "RuntimeEnvironment":
        data = data or {}
        viewport = _parse_viewport(data.get("viewport") or data.get("resolution"))
        captcha = data.get("captcha") if isinstance(data.get("captcha"), Mapping) else {}
        raw_captcha_attempts = captcha.get("max_attempts") or data.get("captcha_max_attempts") or 2
        try:
            captcha_attempts = int(raw_captcha_attempts)
        except (TypeError, ValueError):
            captcha_attempts = 2
        return cls(
            name=str(data.get("name") or os.getenv("UI_AUTOMATION_ENVIRONMENT") or "local"),
            base_url=str(data.get("base_url") or data.get("baseUrl") or ""),
            browser=str(data.get("browser") or data.get("browser_type") or "chromium"),
            headless=_as_bool(data.get("headless"), True),
            captcha_mode=str(captcha.get("mode") or data.get("captcha_mode") or "disabled").strip().lower(),
            captcha_max_attempts=max(1, min(captcha_attempts, 4)),
            viewport=viewport,
            timeout_ms=int(data.get("timeout_ms") or data.get("timeout") or 10000),
            slow_mo_ms=int(data.get("slow_mo_ms") or data.get("slowMo") or 0),
            ignore_https_errors=_as_bool(data.get("ignore_https_errors"), True),
            enable_video=_as_bool(data.get("enable_video"), True),
            enable_trace=_as_bool(data.get("enable_trace"), False),
            enable_self_healing=_as_bool(data.get("enable_self_healing"), True),
            screenshot_on_step=_as_bool(data.get("screenshot_on_step"), False),
            screenshot_on_failure=_as_bool(data.get("screenshot_on_failure"), True),
            artifact_root=Path(data.get("artifact_root") or "backend/app/modules/automation/ui_automation/artifacts"),
            report_root=Path(data.get("report_root") or "backend/app/modules/automation/ui_automation/reports"),
            variables=dict(data.get("variables") or {}),
            mock_data=dict(data.get("mock_data") or data.get("mocks") or {}),
            headers=dict(data.get("headers") or {}),
            cookies=dict(data.get("cookies") or {}),
            storage_state=dict(data.get("storage_state") or {}) if data.get("storage_state") else None,
            auth_mode=str(data.get("auth_mode") or "none"),
            auth_target_url=str(data.get("auth_target_url") or ""),
        )

    @classmethod
    def from_yaml(cls, path: str | os.PathLike[str], env_name: Optional[str] = None) -> "RuntimeEnvironment":
        with open(path, "r", encoding="utf-8") as file_obj:
            raw = yaml.safe_load(file_obj) or {}
        environments = raw.get("environments")
        if isinstance(environments, Mapping):
            selected_name = env_name or raw.get("default") or next(iter(environments))
            selected = dict(environments.get(selected_name) or {})
            selected.setdefault("name", selected_name)
            shared = dict(raw.get("shared") or {})
            shared.update(selected)
            return cls.from_mapping(shared)
        return cls.from_mapping(raw)

    @classmethod
    def from_django_environment(cls, environment: Any, project: Any = None) -> "RuntimeEnvironment":
        capabilities = getattr(environment, "capabilities", None) or {}
        data = {
            "name": getattr(environment, "name", "django"),
            "base_url": getattr(project, "base_url", "") or capabilities.get("base_url", ""),
            "browser_type": getattr(environment, "browser_type", None),
            "resolution": getattr(environment, "resolution", None),
            "headless": capabilities.get("headless", True),
            "timeout_ms": capabilities.get("timeout_ms", 10000),
            "enable_video": capabilities.get("enable_video", True),
            "enable_trace": capabilities.get("enable_trace", False),
            "variables": capabilities.get("variables", {}),
            "mock_data": capabilities.get("mock_data", {}),
            "headers": capabilities.get("headers", {}),
            "cookies": capabilities.get("cookies", {}),
        }
        return cls.from_mapping(data)

    def merged_variables(self, overrides: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        merged = dict(self.variables)
        merged.update(self.mock_data)
        if overrides:
            merged.update(dict(overrides))
        return merged

    def as_playwright_viewport(self) -> Dict[str, int]:
        width, height = self.viewport
        return {"width": width, "height": height}
