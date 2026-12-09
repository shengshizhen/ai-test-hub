from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Any

from app.modules.automation.services import ui_artifacts

_OCR: Any | None = None


def _ui_workspace() -> Path:
    return ui_artifacts.automation_workspace()


def reset_ocr() -> None:
    global _OCR
    _OCR = None


def _ocr_client() -> Any:
    global _OCR
    if _OCR is None:
        try:
            import ddddocr
        except ModuleNotFoundError as exc:
            raise RuntimeError("ddddocr is not installed; install it before recognizing UI captchas") from exc
        _OCR = ddddocr.DdddOcr(show_ad=False)
    return _OCR


def _image_bytes(source: str | bytes | Path) -> bytes:
    if isinstance(source, bytes):
        return source
    if isinstance(source, Path):
        return source.read_bytes()
    text = str(source).strip()
    path = Path(text)
    if path.is_file():
        return path.read_bytes()
    if "," in text and text.lower().startswith("data:image"):
        text = text.split(",", 1)[1]
    return base64.b64decode(text)


def _normalize_captcha(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", value or "")


def recognize_captcha(source: str | bytes | Path) -> str:
    """Recognize an image captcha from bytes, file path, or base64 data URL."""
    return _normalize_captcha(str(_ocr_client().classification(_image_bytes(source))))


def recognize_captcha_locator(locator: Any) -> str:
    """Screenshot a Playwright Locator and recognize the captcha image."""
    return recognize_captcha(locator.screenshot())


def _safe_name(value: str, fallback: str) -> str:
    name = re.sub(r"[^0-9A-Za-z_-]+", "_", value or "").strip("_").lower()
    return name or fallback


def auth_root(project_id: int) -> Path:
    return _ui_workspace() / "projects" / f"project_{project_id}" / "auth"


def storage_state_path(project_id: int, account: str = "default", environment: str = "local") -> Path:
    filename = f"{_safe_name(environment, 'local')}_{_safe_name(account, 'default')}_storage_state.json"
    return auth_root(project_id) / filename


def save_storage_state(context: Any, project_id: int, account: str = "default", environment: str = "local") -> Path:
    path = storage_state_path(project_id, account=account, environment=environment)
    path.parent.mkdir(parents=True, exist_ok=True)
    context.storage_state(path=str(path))
    return path


def load_storage_state(project_id: int, account: str = "default", environment: str = "local") -> str | None:
    path = storage_state_path(project_id, account=account, environment=environment)
    return str(path) if path.is_file() else None


def storage_state_context_options(project_id: int, account: str = "default", environment: str = "local") -> dict[str, str]:
    state = load_storage_state(project_id, account=account, environment=environment)
    return {"storage_state": state} if state else {}
