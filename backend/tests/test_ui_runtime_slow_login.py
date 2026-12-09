from pathlib import Path


def test_wildcard_captcha_login_waits_for_slow_spa_navigation(monkeypatch, tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
    from app.modules.automation.framework.elements import UIElement
    from app.modules.automation.services import ui_captcha

    class FakePolicy:
        max_attempts = 2

        def assert_allowed(self, environment_name, page_url, requested_mode):
            return None

    class FakePage:
        url = "https://www.cybotstar.cn/login"

        def __init__(self):
            self.sleep_calls = 0

        def wait_for_timeout(self, timeout):
            self.sleep_calls += 1
            if self.sleep_calls == 45:
                self.url = "https://www.cybotstar.cn/agentStore"

    class FakeImageLocator:
        def __init__(self):
            self.clicks = 0

        def screenshot(self, type="png"):
            return b"captcha"

        def click(self, force=False):
            self.clicks += 1

    class FakeInputLocator:
        def fill(self, value):
            return None

    class FakeLoginLocator:
        def __init__(self):
            self.clicks = 0

        def click(self, force=False):
            self.clicks += 1

    environment = RuntimeEnvironment.from_mapping({
        "name": "local",
        "timeout_ms": 10000,
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "captcha": {"mode": "ddddocr", "max_attempts": 2},
    })
    runtime = AutomationRuntime(environment, case_name="slow spa login")
    runtime.page = FakePage()
    image_element = UIElement(name="captcha_image")
    input_element = UIElement(name="captcha_input")
    login_element = UIElement(name="login_button")
    image_locator = FakeImageLocator()
    input_locator = FakeInputLocator()
    login_locator = FakeLoginLocator()
    runtime.locator_for = lambda element: image_locator if element is image_element else input_locator if element is input_element else login_locator
    monkeypatch.setattr(ui_captcha.CaptchaPolicy, "from_environment", classmethod(lambda cls: FakePolicy()))
    monkeypatch.setattr(ui_captcha, "recognize_captcha", lambda image_bytes, max_attempts=1: "A1")

    runtime.solve_captcha(1, "captcha", image_element=image_element, input_element=input_element)
    runtime.run_step(2, "captchaLogin", "login", element=login_element, value="**")

    assert login_locator.clicks == 1
    assert image_locator.clicks == 0
    assert runtime.page.url.endswith("/agentStore")
