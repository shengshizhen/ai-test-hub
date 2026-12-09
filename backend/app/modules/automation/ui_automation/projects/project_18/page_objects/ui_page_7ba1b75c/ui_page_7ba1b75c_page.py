from app.modules.automation.framework import UIElement


class UiPage7ba1b75cPage:
    """PageObject for 首页页面."""

    def __init__(self, runtime):
        self.runtime = runtime
        runtime.register_page_state('ui_page_7ba1b75c', page_name='首页页面', url_pattern='首页', ready_locators=[], ready_timeout_ms=15000)
        self.element_button = UIElement.from_mapping({'name': '创建智能体', 'key': 'element_button', 'description': '创建智能体', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('button', { name: '创建智能体', exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.getByText('创建智能体', { exact: true })", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(2) > button')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[2]/button[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_2 = UIElement.from_mapping({'name': '探索广场', 'key': 'element_button_2', 'description': '探索广场', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('探索广场', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(1) > div:nth-of-type(2) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[1]/div[2]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_3 = UIElement.from_mapping({'name': '批量任务', 'key': 'element_button_3', 'description': '批量任务', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('批量任务', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(2) > div:nth-of-type(2) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[2]/div[2]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_4 = UIElement.from_mapping({'name': '工作台', 'key': 'element_button_4', 'description': '工作台', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('工作台', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(3) > div:nth-of-type(1) > div:nth-of-type(4) > div:nth-of-type(1) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[3]/div[1]/div[4]/div[1]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_5 = UIElement.from_mapping({'name': '资源库', 'key': 'element_button_5', 'description': '资源库', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('资源库', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(3) > div:nth-of-type(1) > div:nth-of-type(4) > div:nth-of-type(2) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[3]/div[1]/div[4]/div[2]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_6 = UIElement.from_mapping({'name': '效果评测', 'key': 'element_button_6', 'description': '效果评测', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('效果评测', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(3) > div:nth-of-type(1) > div:nth-of-type(4) > div:nth-of-type(3) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[3]/div[1]/div[4]/div[3]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_7 = UIElement.from_mapping({'name': '发布管理', 'key': 'element_button_7', 'description': '发布管理', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('发布管理', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(3) > div:nth-of-type(2) > div:nth-of-type(2) > div:nth-of-type(1) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[3]/div[2]/div[2]/div[1]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_8 = UIElement.from_mapping({'name': '线上观测', 'key': 'element_button_8', 'description': '线上观测', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('线上观测', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(3) > div:nth-of-type(2) > div:nth-of-type(2) > div:nth-of-type(2) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[3]/div[2]/div[2]/div[2]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_9 = UIElement.from_mapping({'name': '自动优化', 'key': 'element_button_9', 'description': '自动优化', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('自动优化', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(3) > div:nth-of-type(2) > div:nth-of-type(2) > div:nth-of-type(3) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[3]/div[2]/div[2]/div[3]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_10 = UIElement.from_mapping({'name': '空间管理', 'key': 'element_button_10', 'description': '空间管理', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('空间管理', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(3) > div:nth-of-type(3) > div:nth-of-type(2) > div:nth-of-type(1) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[3]/div[3]/div[2]/div[1]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_11 = UIElement.from_mapping({'name': '文档中心', 'key': 'element_button_11', 'description': '文档中心', 'element_type': 'BUTTON', 'page': 'ui_page_7ba1b75c', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('文档中心', { exact: true })", 'is_primary': True}, {'strategy': 'playwright', 'value': "page.locator('div#app > div > aside > div > div > div:nth-of-type(4) > div:nth-of-type(1) > div > div:nth-of-type(3) > div:nth-of-type(3) > div:nth-of-type(2) > div:nth-of-type(2) > span')", 'is_primary': False}, {'strategy': 'playwright', 'value': "page.locator('xpath=/html[1]/body[1]/div[1]/div[1]/aside[1]/div[1]/div[1]/div[4]/div[1]/div[1]/div[3]/div[3]/div[2]/div[2]/span[1]')", 'is_primary': False}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})

    def locator(self, element):
        return self.runtime.locator_for(element)

    def element_button_locator(self):
        return self.locator(self.element_button)

    def element_button_2_locator(self):
        return self.locator(self.element_button_2)

    def element_button_3_locator(self):
        return self.locator(self.element_button_3)

    def element_button_4_locator(self):
        return self.locator(self.element_button_4)

    def element_button_5_locator(self):
        return self.locator(self.element_button_5)

    def element_button_6_locator(self):
        return self.locator(self.element_button_6)

    def element_button_7_locator(self):
        return self.locator(self.element_button_7)

    def element_button_8_locator(self):
        return self.locator(self.element_button_8)

    def element_button_9_locator(self):
        return self.locator(self.element_button_9)

    def element_button_10_locator(self):
        return self.locator(self.element_button_10)

    def element_button_11_locator(self):
        return self.locator(self.element_button_11)
