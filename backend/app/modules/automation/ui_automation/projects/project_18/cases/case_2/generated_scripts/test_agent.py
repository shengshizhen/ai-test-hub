"""
由 PageObjectPlanCompiler 根据 AI 规划结果自动生成。
来源计划文件：D:/code/python/ai-test-hub/backend/app/modules/automation/ui_automation/projects/project_18/cases/case_2/test_plans/agent/test_plan.json

这个脚本使用 pytest + Playwright Runtime 执行 UI 自动化。
业务流程和参数可以在本文件中调整；页面元素定位和通用 UI 行为应维护在 PageObject 中。
MANUAL EDITS 标记之间的代码会在重新生成脚本时保留，适合放人工补充的调试步骤或临时断言。
"""

import json
import os

import pytest

from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
from app.modules.automation.ui_automation.projects.project_18.page_objects.ui_page_dac44fc4.ui_page_dac44fc4_page import UiPageDac44fc4Page
from app.modules.automation.ui_automation.projects.project_18.page_objects.agent_8c246acc.agent_8c246acc_page import Agent8c246accPage
from app.modules.automation.ui_automation.projects.project_18.page_objects.ui_page_e7fd9440.ui_page_e7fd9440_page import UiPageE7fd9440Page
from app.modules.automation.ui_automation.projects.project_18.page_objects.ui_page_7ba1b75c.ui_page_7ba1b75c_page import UiPage7ba1b75cPage
from app.modules.automation.ui_automation.projects.project_18.page_objects.agent_ca5ffb34.agent_ca5ffb34_page import AgentCa5ffb34Page


# 是否检测到人工维护区已经被修改。True 表示重新生成脚本时保留了人工补充内容。
MANUAL_MODIFIED = False

# 默认执行环境。runner 会通过 UI_AUTOMATION_ENVIRONMENT_OVERRIDES 注入环境、变量和 Mock 数据。
ENVIRONMENT = {'name': 'local',
 'base_url': '',
 'browser': 'chromium',
 'headless': True,
 'viewport': {'width': 1920, 'height': 1080},
 'timeout_ms': 10000,
 'slow_mo_ms': 0,
 'ignore_https_errors': True,
 'enable_video': True,
 'enable_trace': True,
 'enable_self_healing': True,
 'screenshot_on_step': True,
 'screenshot_on_failure': True,
 'artifact_root': 'backend\\app\\modules\\automation\\ui_automation\\artifacts',
 'report_root': 'backend\\app\\modules\\automation\\ui_automation\\reports',
 'variables': {'username': 'bg.br@brgroup.com', 'password': '@Brgroup0', 'captcha': '${captcha}'},
 'mock_data': {},
 'headers': {},
 'cookies': {},
 'captcha_mode': 'ddddocr',
 'captcha_max_attempts': 4}

# 自然语言断言配置。Playwright 步骤执行完成后，runner 会基于最终页面内容触发 AI 后置断言。
POST_ASSERTION = {'enabled': True,
 'type': 'ai_assertion',
 'assertion_description': '页面中存在包含”自动化创建003“的智能体',
 'trigger': 'after_playwright_execution'}

# AI 规划时无法匹配到 PageObject 方法或元素的需求，保留在这里方便人工补齐。
UNRESOLVED_REQUIREMENTS = []


def _deep_update(target, updates):
    # 递归合并运行时覆盖配置，保证不同环境可以复用同一份脚本。
    for key, value in (updates or {}).items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_update(target[key], value)
        else:
            target[key] = value
    return target


def _runtime_environment():
    # 从默认配置开始，再叠加 runner 传入的环境变量、测试数据和 Mock 参数。
    payload = dict(ENVIRONMENT)
    overrides = json.loads(os.getenv("UI_AUTOMATION_ENVIRONMENT_OVERRIDES") or "{}")
    _deep_update(payload, overrides)
    return RuntimeEnvironment.from_mapping(payload)


@pytest.mark.ui
def test_agent():
    # 创建自动化运行时：负责启动浏览器、记录步骤、截图、视频、trace 和最终页面快照。
    environment = _runtime_environment()
    with AutomationRuntime(environment, case_name='创建自主规划agent') as runtime:
        ui_page_dac44fc4_page = UiPageDac44fc4Page(runtime)
        runtime.register_page_state('ui_page_dac44fc4', page_name='登录页页面', url_pattern='', ready_locators=[], ready_timeout_ms=15000)
        agent_8c246acc_page = Agent8c246accPage(runtime)
        runtime.register_page_state('agent_8c246acc', page_name='自主规划agent发布页面页面', url_pattern='', ready_locators=[], ready_timeout_ms=15000)
        ui_page_e7fd9440_page = UiPageE7fd9440Page(runtime)
        runtime.register_page_state('ui_page_e7fd9440', page_name='工作台页面', url_pattern='', ready_locators=[], ready_timeout_ms=15000)
        ui_page_7ba1b75c_page = UiPage7ba1b75cPage(runtime)
        runtime.register_page_state('ui_page_7ba1b75c', page_name='首页页面', url_pattern='', ready_locators=[], ready_timeout_ms=15000)
        agent_ca5ffb34_page = AgentCa5ffb34Page(runtime)
        runtime.register_page_state('agent_ca5ffb34', page_name='自主规划agent页面', url_pattern='', ready_locators=[], ready_timeout_ms=15000)
        if environment.auth_mode == "reuse_if_available" and environment.storage_state:
            if not environment.auth_target_url:
                raise AssertionError('Reusable login state requires an authentication target URL')
            runtime.run_step(0, 'navigate', 'Open authenticated target page', value=environment.auth_target_url)
        else:
            # 步骤 1：访问 https://www.cybotstar.cn/login
            # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
            runtime.run_step(1, 'navigate', '访问 https://www.cybotstar.cn/login', value='https://www.cybotstar.cn/login')
            # 步骤 2：输入登录账号
            # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
            runtime.run_step(2, 'fill', '输入登录账号', element=ui_page_dac44fc4_page.username_input, value='${username}')
            # 步骤 3：输入登录密码
            # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
            runtime.run_step(3, 'fill', '输入登录密码', element=ui_page_dac44fc4_page.password_input, value='${password}')
            # 步骤 4：识别并填写图形验证码
            # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
            runtime.solve_captcha(4, '识别并填写图形验证码', image_element=ui_page_dac44fc4_page.captcha_element, input_element=ui_page_dac44fc4_page.captcha_input, mode='ddddocr', max_attempts=4)
            # 步骤 5：勾选并同意用户协议
            # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
            runtime.run_step(5, 'check', '勾选并同意用户协议', element=ui_page_dac44fc4_page.agreement_checkbox, value=None)
            # 步骤 6：点击登录按钮
            # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
            runtime.run_step(6, 'captchaLogin', '点击登录按钮', element=ui_page_dac44fc4_page.login_button, value='**')
            # 步骤 7：等待页面完成跳转。
            # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
            runtime.run_step(7, 'wait', '等待页面完成跳转。', value=1000)
        # 步骤 8：点击页面左侧的“工作台”按钮，等待页面加载完成。
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(8, 'click', '点击页面左侧的“工作台”按钮，等待页面加载完成。', element=ui_page_7ba1b75c_page.element_button_4, value=None)
        # 步骤 9：点击页面左侧的“工作台”按钮，等待页面加载完成。
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(9, 'wait', '点击页面左侧的“工作台”按钮，等待页面加载完成。', value=1000)
        # 步骤 10：点击右上角的“创建按钮”，
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(10, 'click', '点击右上角的“创建按钮”，', element=ui_page_e7fd9440_page.element_button, value=None)
        # 步骤 11：点击"自助规划Agent"，等待弹框加载完成
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(11, 'click', '点击"自助规划Agent"，等待弹框加载完成', element=ui_page_e7fd9440_page.agent_button, value=None)
        # 步骤 12：点击"自助规划Agent"，等待弹框加载完成
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(12, 'wait', '点击"自助规划Agent"，等待弹框加载完成', value=1000)
        # 步骤 13：弹框中"头像 & 名称"输入框输入"自动化创建003",'智能体功能介绍'文本框输入"test"
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(13, 'fill', '弹框中"头像 & 名称"输入框输入"自动化创建003",\'智能体功能介绍\'文本框输入"test"', element=ui_page_e7fd9440_page.element_input, value='自动化创建003_${run.unique}')
        # 步骤 14：弹框中"头像 & 名称"输入框输入"自动化创建003",'智能体功能介绍'文本框输入"test"
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(14, 'fill', '弹框中"头像 & 名称"输入框输入"自动化创建003",\'智能体功能介绍\'文本框输入"test"', element=ui_page_e7fd9440_page.element_input_2, value='test')
        # 步骤 15：点击弹框中的创建按钮
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(15, 'click', '点击弹框中的创建按钮', element=ui_page_e7fd9440_page.element_button_11, value=None)
        # 步骤 16：等待页面加载完成。
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(16, 'wait', '等待页面加载完成。', value=1000)
        # 步骤 17：返回工作台查看刚创建的智能体
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(17, 'click', '返回工作台查看刚创建的智能体', element=ui_page_7ba1b75c_page.element_button_4, value=None)
        # 步骤 18：刷新工作台列表
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(18, 'reload', '刷新工作台列表', value=None)
        # 步骤 19：等待新建智能体出现在工作台
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(19, 'wait', '等待新建智能体出现在工作台', value=2000)
        # 步骤 20：打开刚创建的智能体自动化创建003_${run.unique}
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(20, 'openCard', '打开刚创建的智能体自动化创建003_${run.unique}', value='自动化创建003_${run.unique}')
        # 步骤 21：等待新建智能体编辑页加载完成
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(21, 'wait', '等待新建智能体编辑页加载完成', value=1000)
        # 步骤 22：在角色设定的文本框中输入"我是旅游小助手"
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(22, 'fill', '在角色设定的文本框中输入"我是旅游小助手"', element=agent_ca5ffb34_page.prompt_input, value='我是旅游小助手')
        # 步骤 23：点击右上角的"发布"按钮
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(23, 'click', '点击右上角的"发布"按钮', element=agent_8c246acc_page.element_button, value=None)
        # 步骤 24：在发布日志输入框输入"测试"
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(24, 'fill', '在发布日志输入框输入"测试"', element=agent_8c246acc_page.element_input_2, value='测试')
        # 步骤 25：点击右上角的发布按钮
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(25, 'click', '点击右上角的发布按钮', element=agent_8c246acc_page.element_button, value=None)
        # 步骤 26：点击页面弹框中的确定按钮
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(26, 'click', '点击页面弹框中的确定按钮', element=agent_8c246acc_page.element_button_2, value=None)
        # 步骤 27：等待页面加载完成，点击右上角的"完成"按钮
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(27, 'wait', '等待页面加载完成，点击右上角的"完成"按钮', value=1000)
        # 步骤 28：等待页面加载完成，点击右上角的"完成"按钮
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(28, 'click', '等待页面加载完成，点击右上角的"完成"按钮', element=agent_8c246acc_page.element_button_3, value=None)
        # 步骤 29：等待页面加载完成，等待工作台列表刷新
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(29, 'wait', '等待页面加载完成，等待工作台列表刷新', value=1000)
        # >>> MANUAL EDITS START
        # 可以在这里补充人工维护的步骤，例如 runtime.run_step(...) 或 PageObject 方法调用。
        # <<< MANUAL EDITS END
