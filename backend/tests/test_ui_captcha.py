import pytest


def test_captcha_policy_uses_application_settings_when_process_env_is_missing(monkeypatch):
    from types import SimpleNamespace

    from app.modules.automation.services import ui_captcha

    for name in (
        "UI_CAPTCHA_OCR_ENABLED",
        "UI_CAPTCHA_OCR_ALLOWED_ENVIRONMENTS",
        "UI_CAPTCHA_OCR_ALLOWED_HOSTS",
        "UI_CAPTCHA_OCR_MAX_ATTEMPTS",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = SimpleNamespace(
        ui_captcha_ocr_enabled=True,
        ui_captcha_ocr_allowed_environments="local,pre",
        ui_captcha_ocr_allowed_hosts="www.cybotstar.cn",
        ui_captcha_ocr_max_attempts=2,
    )

    policy = ui_captcha.CaptchaPolicy.from_environment(settings=settings)

    policy.assert_allowed("local", "https://www.cybotstar.cn/login", "ddddocr")
    assert policy.enabled is True
    assert policy.max_attempts == 2


def test_captcha_policy_is_disabled_by_default(monkeypatch):
    from app.modules.automation.services import ui_captcha

    monkeypatch.delenv("UI_CAPTCHA_OCR_ENABLED", raising=False)
    monkeypatch.delenv("UI_CAPTCHA_OCR_ALLOWED_HOSTS", raising=False)

    policy = ui_captcha.CaptchaPolicy.from_environment()

    with pytest.raises(ui_captcha.CaptchaPolicyError, match="未启用"):
        policy.assert_allowed("test", "https://example.test/login", "ddddocr")


def test_captcha_policy_requires_allowed_environment_and_host(monkeypatch):
    from app.modules.automation.services import ui_captcha

    monkeypatch.setenv("UI_CAPTCHA_OCR_ENABLED", "true")
    monkeypatch.setenv("UI_CAPTCHA_OCR_ALLOWED_ENVIRONMENTS", "test,pre,uat")
    monkeypatch.setenv("UI_CAPTCHA_OCR_ALLOWED_HOSTS", "saibotan-pre.100credit.cn")

    policy = ui_captcha.CaptchaPolicy.from_environment()

    with pytest.raises(ui_captcha.CaptchaPolicyError, match="环境"):
        policy.assert_allowed("prod", "https://saibotan-pre.100credit.cn/login", "ddddocr")
    with pytest.raises(ui_captcha.CaptchaPolicyError, match="域名"):
        policy.assert_allowed("pre", "https://example.test/login", "ddddocr")

    policy.assert_allowed("pre", "https://saibotan-pre.100credit.cn/login", "ddddocr")


def test_captcha_policy_caps_attempts_at_four(monkeypatch):
    from app.modules.automation.services import ui_captcha

    monkeypatch.setenv("UI_CAPTCHA_OCR_MAX_ATTEMPTS", "9")

    policy = ui_captcha.CaptchaPolicy.from_environment()

    assert policy.max_attempts == 4


def test_captcha_login_error_classifier_marks_credential_errors_non_retryable():
    from app.modules.automation.services import ui_captcha

    assert ui_captcha.is_non_retryable_login_error("password incorrect")
    assert ui_captcha.is_non_retryable_login_error("invalid account credentials")
    assert ui_captcha.is_non_retryable_login_error("用户名或密码错误")
    assert not ui_captcha.is_non_retryable_login_error("captcha rejected")
    assert not ui_captcha.is_non_retryable_login_error("验证码校验失败，登录页面未发生跳转")
    assert not ui_captcha.is_non_retryable_login_error("登录失败，请重新输入验证码")


def test_recognize_captcha_sanitizes_result_and_retries_once():
    from app.modules.automation.services import ui_captcha

    class FakeClassifier:
        def __init__(self):
            self.calls = 0

        def classification(self, _image_bytes):
            self.calls += 1
            return "***" if self.calls == 1 else " A-12 b "

    classifier = FakeClassifier()

    result = ui_captcha.recognize_captcha(b"image", max_attempts=2, classifier=classifier)

    assert result == "A12b"
    assert classifier.calls == 2


def test_recognize_captcha_rejects_empty_result():
    from app.modules.automation.services import ui_captcha

    class EmptyClassifier:
        def classification(self, _image_bytes):
            return "---"

    with pytest.raises(ui_captcha.CaptchaRecognitionError, match="识别失败"):
        ui_captcha.recognize_captcha(b"image", max_attempts=2, classifier=EmptyClassifier())
