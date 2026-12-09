from app.modules.automation.framework import UIElement


class UiPage49a4c09fPage:
    """PageObject for 百融百工页面."""

    def __init__(self, runtime):
        self.runtime = runtime
        self.element_button = UIElement.from_mapping({'name': '创建智能体', 'key': 'element_button', 'description': '创建智能体', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByRole('button', { name: '创建智能体', exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_2 = UIElement.from_mapping({'name': '探索广场', 'key': 'element_button_2', 'description': '探索广场', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('探索广场', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_3 = UIElement.from_mapping({'name': '批量任务', 'key': 'element_button_3', 'description': '批量任务', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('批量任务', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_4 = UIElement.from_mapping({'name': '工作台', 'key': 'element_button_4', 'description': '工作台', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('工作台', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_5 = UIElement.from_mapping({'name': '资源库', 'key': 'element_button_5', 'description': '资源库', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('资源库', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_6 = UIElement.from_mapping({'name': '效果评测', 'key': 'element_button_6', 'description': '效果评测', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('效果评测', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_7 = UIElement.from_mapping({'name': '发布管理', 'key': 'element_button_7', 'description': '发布管理', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('发布管理', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_8 = UIElement.from_mapping({'name': '线上观测', 'key': 'element_button_8', 'description': '线上观测', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('线上观测', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_9 = UIElement.from_mapping({'name': '自动优化', 'key': 'element_button_9', 'description': '自动优化', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('自动优化', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_10 = UIElement.from_mapping({'name': '空间管理', 'key': 'element_button_10', 'description': '空间管理', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('空间管理', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_11 = UIElement.from_mapping({'name': '文档中心', 'key': 'element_button_11', 'description': '文档中心', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('文档中心', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_12 = UIElement.from_mapping({'name': '选择语言', 'key': 'element_button_12', 'description': '选择语言', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('选择语言', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_13 = UIElement.from_mapping({'name': '全部', 'key': 'element_button_13', 'description': '全部', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('全部', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_14 = UIElement.from_mapping({'name': '按发布时间排序', 'key': 'element_button_14', 'description': '按发布时间排序', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('按发布时间排序', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_15 = UIElement.from_mapping({'name': '按更新时间排序', 'key': 'element_button_15', 'description': '按更新时间排序', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('按更新时间排序', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_16 = UIElement.from_mapping({'name': '按使用热度排序', 'key': 'element_button_16', 'description': '按使用热度排序', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('按使用热度排序', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_17 = UIElement.from_mapping({'name': '仅使用', 'key': 'element_button_17', 'description': '仅使用', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('仅使用', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_18 = UIElement.from_mapping({'name': '可复制', 'key': 'element_button_18', 'description': '可复制', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('可复制', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_19 = UIElement.from_mapping({'name': '中文', 'key': 'element_button_19', 'description': '中文', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('中文', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_20 = UIElement.from_mapping({'name': '英文', 'key': 'element_button_20', 'description': '英文', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('英文', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_21 = UIElement.from_mapping({'name': '已订阅', 'key': 'element_button_21', 'description': '已订阅', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('已订阅', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.element_button_22 = UIElement.from_mapping({'name': '最近使用', 'key': 'element_button_22', 'description': '最近使用', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.getByText('最近使用', { exact: true })", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})
        self.svg_button = UIElement.from_mapping({'name': 'svg', 'key': 'svg_button', 'description': 'svg', 'element_type': 'BUTTON', 'page': 'ui_page_49a4c09f', 'force_action': False, 'locators': [{'strategy': 'playwright', 'value': "page.locator('div#app > div > div > div > div > div > div > div:nth-of-type(2) > div:nth-of-type(3) > div:nth-of-type(1) > div:nth-of-type(1) > div:nth-of-type(1) > div:nth-of-type(3) > div > div > svg')", 'is_primary': True}], 'metadata': {'component_name': 'main', 'action_type': 'click'}})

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

    def element_button_12_locator(self):
        return self.locator(self.element_button_12)

    def element_button_13_locator(self):
        return self.locator(self.element_button_13)

    def element_button_14_locator(self):
        return self.locator(self.element_button_14)

    def element_button_15_locator(self):
        return self.locator(self.element_button_15)

    def element_button_16_locator(self):
        return self.locator(self.element_button_16)

    def element_button_17_locator(self):
        return self.locator(self.element_button_17)

    def element_button_18_locator(self):
        return self.locator(self.element_button_18)

    def element_button_19_locator(self):
        return self.locator(self.element_button_19)

    def element_button_20_locator(self):
        return self.locator(self.element_button_20)

    def element_button_21_locator(self):
        return self.locator(self.element_button_21)

    def element_button_22_locator(self):
        return self.locator(self.element_button_22)

    def svg_button_locator(self):
        return self.locator(self.svg_button)
