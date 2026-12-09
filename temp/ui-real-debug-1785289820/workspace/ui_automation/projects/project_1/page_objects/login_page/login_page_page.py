from app.modules.automation.framework import UIElement


class LoginPagePage:
    """PageObject for Login page页面."""

    def __init__(self, runtime):
        self.runtime = runtime
        self.submit_login_button = UIElement.from_mapping({'name': 'submit login', 'key': 'submit_login_button', 'description': 'submit login', 'element_type': 'BUTTON', 'page': 'login_page', 'force_action': False, 'locators': [{'strategy': 'css', 'value': '#login', 'is_primary': True}], 'metadata': {'component_name': 'login_form', 'action_type': 'click'}})

    def locator(self, element):
        return self.runtime.locator_for(element)

    def submit_login_button_locator(self):
        return self.locator(self.submit_login_button)
