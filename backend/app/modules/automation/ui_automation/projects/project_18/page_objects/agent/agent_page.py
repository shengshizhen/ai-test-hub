from app.modules.automation.framework import UIElement


class AgentPage:
    """PageObject for 自主规划agent发布页面页面."""

    def __init__(self, runtime):
        self.runtime = runtime
        self.element_input = UIElement.from_mapping({'name': '支持自定义版本号输入框', 'key': 'element_input', 'description': '支持自定义版本号输入框', 'element_type': 'INPUT', 'page': 'agent', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('textbox', { name: '支持自定义版本号；若为 X.Y.Z 格式，最大 99.9.9', exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'fill'}})
        self.element_input_2 = UIElement.from_mapping({'name': '发布日志输入框', 'key': 'element_input_2', 'description': '发布日志输入框', 'element_type': 'INPUT', 'page': 'agent', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('textbox', { name: '请填写发布日志', exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'fill'}})
        self.element_button = UIElement.from_mapping({'name': '发布', 'key': 'element_button', 'description': '发布', 'element_type': 'BUTTON', 'page': 'agent', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('发布', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})

    def locator(self, element):
        return self.runtime.locator_for(element)

    def element_input_locator(self):
        return self.locator(self.element_input)

    def element_input_2_locator(self):
        return self.locator(self.element_input_2)

    def element_button_locator(self):
        return self.locator(self.element_button)
