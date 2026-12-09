from __future__ import annotations

import pytest

from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
from app.modules.automation.framework.elements import UIElement
from app.modules.automation.services import ui_captcha


def test_captcha_login_does_not_refresh_when_credentials_are_rejected(monkeypatch, tmp_path):
    class FakePolicy:
        max_attempts = 4

        def assert_allowed(self, environment_name, page_url, requested_mode):
            return None

    class FakeBody:
        def inner_text(self, timeout=None):
            return "password incorrect"

    class FakePage:
        url = "https://www.cybotstar.cn/login"

        def wait_for_url(self, target, timeout=None, wait_until=None):
            raise RuntimeError("password incorrect")

        def locator(self, selector):
            assert selector == "body"
            return FakeBody()

    class FakeImageLocator:
        def __init__(self):
            self.clicks = 0

        def screenshot(self, type="png"):
            return b"captcha"

        def click(self, force=False):
            self.clicks += 1

    class FakeInputLocator:
        def __init__(self):
            self.values = []

        def fill(self, value):
            self.values.append(value)

    class FakeLoginLocator:
        def __init__(self):
            self.clicks = 0

        def click(self, force=False):
            self.clicks += 1

    runtime = AutomationRuntime(
        RuntimeEnvironment.from_mapping(
            {
                "name": "local",
                "artifact_root": str(tmp_path / "artifacts"),
                "report_root": str(tmp_path / "reports"),
                "captcha": {"mode": "ddddocr", "max_attempts": 4},
                "screenshot_on_failure": False,
            }
        ),
        case_name="captcha credential failure",
    )
    runtime.page = FakePage()
    image_element = UIElement(name="captcha_image")
    input_element = UIElement(name="captcha_input")
    login_element = UIElement(name="login_button")
    image_locator = FakeImageLocator()
    input_locator = FakeInputLocator()
    login_locator = FakeLoginLocator()

    def locator_for(element):
        if element is image_element:
            return image_locator
        if element is input_element:
            return input_locator
        return login_locator

    runtime.locator_for = locator_for
    monkeypatch.setattr(ui_captcha.CaptchaPolicy, "from_environment", classmethod(lambda cls: FakePolicy()))
    monkeypatch.setattr(ui_captcha, "recognize_captcha", lambda image_bytes, max_attempts=1: "A1")

    runtime.solve_captcha(1, "solve captcha", image_element=image_element, input_element=input_element)
    with pytest.raises(AssertionError, match="password incorrect"):
        runtime.run_step(2, "captchaLogin", "login", element=login_element, value="**/workbench**")

    assert login_locator.clicks == 1
    assert image_locator.clicks == 0
    assert input_locator.values == ["A1"]
