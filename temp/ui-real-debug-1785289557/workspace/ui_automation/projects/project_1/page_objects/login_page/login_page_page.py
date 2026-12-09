from app.modules.automation.framework import UIElement


class LoginPagePage:
    """PageObject for Login page页面."""

    def __init__(self, runtime):
        self.runtime = runtime

    def locator(self, element):
        return self.runtime.locator_for(element)
