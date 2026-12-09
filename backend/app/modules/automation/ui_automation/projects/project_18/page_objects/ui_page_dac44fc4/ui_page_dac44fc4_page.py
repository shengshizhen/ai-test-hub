from app.modules.automation.framework import UIElement


class UiPageDac44fc4Page:
    """PageObject for 登录页页面."""

    def __init__(self, runtime):
        self.runtime = runtime
        runtime.register_page_state('ui_page_dac44fc4', page_name='登录页页面', url_pattern='登录页', ready_locators=[], ready_timeout_ms=15000)
        self.username_input = UIElement.from_mapping({'name': '请输入邮箱/手机号', 'key': 'username_input', 'description': '请输入邮箱/手机号', 'element_type': 'INPUT', 'page': 'ui_page_dac44fc4', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('textbox', { name: '请输入邮箱/手机号', exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.getByPlaceholder('请输入邮箱/手机号')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('div#app > div:nth-of-type(1) > div:nth-of-type(1) > div > div:nth-of-type(1) > div:nth-of-type(2) > form > div:nth-of-type(1) > div:nth-of-type(2) > div:nth-of-type(1) > div > input')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[1]/div[1]/div[1]/div[2]/form[1]/div[1]/div[2]/div[1]/div[1]/input[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.password_input = UIElement.from_mapping({'name': '请输入密码', 'key': 'password_input', 'description': '请输入密码', 'element_type': 'INPUT', 'page': 'ui_page_dac44fc4', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('textbox', { name: '请输入密码', exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.getByPlaceholder('请输入密码')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('div#app > div:nth-of-type(1) > div:nth-of-type(1) > div > div:nth-of-type(1) > div:nth-of-type(2) > form > div:nth-of-type(2) > div:nth-of-type(2) > div:nth-of-type(1) > div > div > input')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[1]/div[1]/div[1]/div[2]/form[1]/div[2]/div[2]/div[1]/div[1]/div[1]/input[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.captcha_input = UIElement.from_mapping({'name': '请输入图形验证码', 'key': 'captcha_input', 'description': '请输入图形验证码', 'element_type': 'INPUT', 'page': 'ui_page_dac44fc4', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('textbox', { name: '请输入图形验证码', exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.getByPlaceholder('请输入图形验证码')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('div#app > div:nth-of-type(1) > div:nth-of-type(1) > div > div:nth-of-type(1) > div:nth-of-type(2) > form > div:nth-of-type(3) > div:nth-of-type(2) > div:nth-of-type(1) > div > div > input')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[1]/div[1]/div[1]/div[2]/form[1]/div[3]/div[2]/div[1]/div[1]/div[1]/input[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.captcha_element = UIElement.from_mapping({'name': '验证码', 'key': 'captcha_element', 'description': '验证码', 'element_type': 'IMAGE', 'page': 'ui_page_dac44fc4', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.locator('div#app > div:nth-of-type(1) > div:nth-of-type(1) > div > div:nth-of-type(1) > div:nth-of-type(2) > form > div:nth-of-type(3) > div:nth-of-type(2) > div:nth-of-type(1) > div > img')", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[1]/div[1]/div[1]/div[2]/form[1]/div[3]/div[2]/div[1]/div[1]/img[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.login_button = UIElement.from_mapping({'name': '登录', 'key': 'login_button', 'description': '登录', 'element_type': 'BUTTON', 'page': 'ui_page_dac44fc4', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('button', { name: '登录', exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.getByText('登录', { exact: true })", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('div#app > div:nth-of-type(1) > div:nth-of-type(1) > div > div:nth-of-type(1) > div:nth-of-type(2) > form > div:nth-of-type(5) > div > button')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[1]/div[1]/div[1]/div[2]/form[1]/div[5]/div[1]/button[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.agreement_checkbox = UIElement.from_mapping({'name': '勾选用户协议', 'key': 'agreement_checkbox', 'description': '勾选用户协议', 'element_type': 'CHECKBOX', 'page': 'ui_page_dac44fc4', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.locator('div#app > div:nth-of-type(1) > div:nth-of-type(1) > div > div:nth-of-type(2) > p > span')", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/div[1]/div[1]/div[2]/p[1]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'check'}})
        self.element_button = UIElement.from_mapping({'name': '同意并继续', 'key': 'element_button', 'description': '同意并继续', 'element_type': 'BUTTON', 'page': 'ui_page_dac44fc4', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('button', { name: '同意并继续', exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.getByText('同意并继续', { exact: true })", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('body > div:nth-of-type(2) > div:nth-of-type(2) > div > div > div:nth-of-type(3) > div > button:nth-of-type(2)')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[2]/div[2]/div[1]/div[1]/div[3]/div[1]/button[2]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.cancel_button = UIElement.from_mapping({'name': '取消', 'key': 'cancel_button', 'description': '取消', 'element_type': 'BUTTON', 'page': 'ui_page_dac44fc4', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('button', { name: '取消', exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.getByText('取消', { exact: true })", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('body > div:nth-of-type(2) > div:nth-of-type(2) > div > div > div:nth-of-type(3) > div > button:nth-of-type(1)')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[2]/div[2]/div[1]/div[1]/div[3]/div[1]/button[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})

    def locator(self, element):
        return self.runtime.locator_for(element)

    def username_input_locator(self):
        return self.locator(self.username_input)

    def password_input_locator(self):
        return self.locator(self.password_input)

    def captcha_input_locator(self):
        return self.locator(self.captcha_input)

    def captcha_element_locator(self):
        return self.locator(self.captcha_element)

    def login_button_locator(self):
        return self.locator(self.login_button)

    def agreement_checkbox_locator(self):
        return self.locator(self.agreement_checkbox)

    def element_button_locator(self):
        return self.locator(self.element_button)

    def cancel_button_locator(self):
        return self.locator(self.cancel_button)

    def login(self, username, password):
        self.runtime.run_step(1, 'fill', 'fill', element=self.username_input, value=f'{username}', assertion={'type': 'isVisible', 'value': ''})
        self.runtime.run_step(2, 'fill', 'fill', element=self.password_input, value=f'{password}', assertion={'type': 'isVisible', 'value': ''})
        self.runtime.run_step(3, 'click', 'click', element=self.login_button, value=None, assertion={'type': 'isVisible', 'value': ''})

    def assert_login_ready(self):
        self.runtime.run_step(1, 'assert', 'assert', element=self.login_button, value=None, assertion={'type': 'isVisible', 'value': ''})
