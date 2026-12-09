from app.modules.automation.framework import UIElement


class Agent8c246accPage:
    """PageObject for 自主规划agent发布页面页面."""

    def __init__(self, runtime):
        self.runtime = runtime
        runtime.register_page_state('agent_8c246acc', page_name='自主规划agent发布页面页面', url_pattern='自主规划agent发布页面', ready_locators=[], ready_timeout_ms=15000)
        self.element_input = UIElement.from_mapping({'name': '支持自定义版本号输入框', 'key': 'element_input', 'description': '支持自定义版本号输入框', 'element_type': 'INPUT', 'page': 'agent_8c246acc', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('textbox', { name: '支持自定义版本号；若为 X.Y.Z 格式，最大 99.9.9', exact: true })", 'is_primary': True}, {'strategy': 'placeholder', 'value': "page.getByPlaceholder('支持自定义版本号；若为 X.Y.Z 格式，最大 99.9.9')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[2]/div[1]/form[1]/div[1]/div[2]/div[1]/input[1]')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('div#agent-release-page > div:nth-of-type(2) > div > form > div:nth-of-type(1) > div:nth-of-type(2) > div > input')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'fill'}})
        self.element_input_2 = UIElement.from_mapping({'name': '发布日志输入框', 'key': 'element_input_2', 'description': '发布日志输入框', 'element_type': 'INPUT', 'page': 'agent_8c246acc', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('textbox', { name: '请填写发布日志', exact: true })", 'is_primary': True}, {'strategy': 'placeholder', 'value': "page.getByPlaceholder('请填写发布日志')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[2]/div[1]/form[1]/div[2]/div[2]/div[1]/textarea[1]')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('div#agent-release-page > div:nth-of-type(2) > div > form > div:nth-of-type(2) > div:nth-of-type(2) > div > textarea')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'fill'}})
        self.element_button = UIElement.from_mapping({'name': '发布', 'key': 'element_button', 'description': '发布', 'element_type': 'BUTTON', 'page': 'agent_8c246acc', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('发布', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[1]/div[2]/span[1]')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('div#agent-release-page > div:nth-of-type(1) > div:nth-of-type(2) > span')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_2 = UIElement.from_mapping({'name': '确认', 'key': 'element_button_2', 'description': '确认', 'element_type': 'BUTTON', 'page': 'agent_8c246acc', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('button', { name: '确认', exact: true })", 'is_primary': True}, {'strategy': 'text', 'value': "page.getByText('确认', { exact: true })", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[8]/div[2]/div[1]/div[1]/div[2]/div[1]/button[1]')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('body > div:nth-of-type(8) > div:nth-of-type(2) > div > div > div:nth-of-type(2) > div > button')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_3 = UIElement.from_mapping({'name': '完成', 'key': 'element_button_3', 'description': '完成', 'element_type': 'BUTTON', 'page': 'agent_8c246acc', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('完成', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[1]/div[2]/span[1]')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('div#agent-release-page > div:nth-of-type(1) > div:nth-of-type(2) > span')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})

    def locator(self, element):
        return self.runtime.locator_for(element)

    def element_input_locator(self):
        return self.locator(self.element_input)

    def element_input_2_locator(self):
        return self.locator(self.element_input_2)

    def element_button_locator(self):
        return self.locator(self.element_button)

    def element_button_2_locator(self):
        return self.locator(self.element_button_2)

    def element_button_3_locator(self):
        return self.locator(self.element_button_3)
