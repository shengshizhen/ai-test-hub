from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse


class CaptchaPolicyError(RuntimeError):
    pass


class CaptchaRecognitionError(RuntimeError):
    pass


def _enabled(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _csv_values(value: str | None) -> tuple[str, ...]:
    return tuple(item.strip().lower() for item in str(value or "").split(",") if item.strip())


@dataclass(frozen=True)
class CaptchaPolicy:
    enabled: bool
    allowed_environments: tuple[str, ...]
    allowed_hosts: tuple[str, ...]
    max_attempts: int

    @classmethod
    def from_environment(cls, settings: Any | None = None) -> "CaptchaPolicy":
        if settings is None:
            from app.config import settings as app_settings

            settings = app_settings

        def configured(name: str, attribute: str, default: Any) -> Any:
            value = os.getenv(name)
            if value is not None:
                return value
            return getattr(settings, attribute, default)

        raw_attempts = configured(
            "UI_CAPTCHA_OCR_MAX_ATTEMPTS",
            "ui_captcha_ocr_max_attempts",
            2,
        )
        try:
            attempts = int(raw_attempts)
        except (TypeError, ValueError):
            attempts = 2
        return cls(
            enabled=_enabled(
                configured("UI_CAPTCHA_OCR_ENABLED", "ui_captcha_ocr_enabled", False)
            ),
            allowed_environments=_csv_values(
                configured(
                    "UI_CAPTCHA_OCR_ALLOWED_ENVIRONMENTS",
                    "ui_captcha_ocr_allowed_environments",
                    "test,pre,uat",
                )
            ),
            allowed_hosts=_csv_values(
                configured(
                    "UI_CAPTCHA_OCR_ALLOWED_HOSTS",
                    "ui_captcha_ocr_allowed_hosts",
                    "",
                )
            ),
            max_attempts=max(1, min(attempts, 4)),
        )

    def assert_allowed(self, environment_name: str, page_url: str, requested_mode: str) -> None:
        if str(requested_mode or "").strip().lower() != "ddddocr":
            raise CaptchaPolicyError("验证码 OCR 模式未启用")
        if not self.enabled:
            raise CaptchaPolicyError("验证码 OCR 未启用")
        environment = str(environment_name or "").strip().lower()
        if environment not in self.allowed_environments:
            raise CaptchaPolicyError(f"当前环境不允许验证码 OCR：{environment or 'unknown'}")
        hostname = (urlparse(str(page_url or "")).hostname or "").lower()
        if not hostname or not any(
            hostname == allowed or hostname.endswith(f".{allowed.lstrip('.')}")
            for allowed in self.allowed_hosts
        ):
            raise CaptchaPolicyError(f"当前域名不允许验证码 OCR：{hostname or 'unknown'}")


def _classifier() -> Any:
    try:
        import ddddocr
    except ModuleNotFoundError as exc:
        raise CaptchaRecognitionError("ddddocr 未安装") from exc
    return ddddocr.DdddOcr(show_ad=False)


def is_non_retryable_login_error(message: str) -> bool:
    text = str(message or "").lower()
    keywords = (
        "password incorrect",
        "invalid account",
        "invalid credentials",
        "account locked",
        "username or password",
        "credential",
        "\u5bc6\u7801\u9519\u8bef",
        "\u8d26\u53f7\u9519\u8bef",
        "\u7528\u6237\u540d\u6216\u5bc6\u7801",
        "\u8d26\u53f7\u6216\u5bc6\u7801",
        "\u5bc6\u7801\u6216\u7528\u6237\u540d",
    )
    return any(keyword in text for keyword in keywords)


def recognize_captcha(
    image_bytes: bytes,
    *,
    max_attempts: int = 2,
    classifier: Any | None = None,
) -> str:
    if not image_bytes:
        raise CaptchaRecognitionError("验证码图片为空")
    engine = classifier or _classifier()
    attempts = max(1, min(int(max_attempts or 1), 2))
    for _ in range(attempts):
        raw_result = engine.classification(image_bytes)
        result = re.sub(r"[^0-9A-Za-z]", "", str(raw_result or ""))[:12]
        if result:
            return result
    raise CaptchaRecognitionError("验证码识别失败")
