"""
由 PageObjectPlanCompiler 根据 AI 规划结果自动生成。
来源计划文件：app/modules/automation/ui_automation/projects/project_18/cases/case_1/test_plans/ui_case/test_plan.json

这个脚本使用 pytest + Playwright Runtime 执行 UI 自动化。
业务流程和参数可以在本文件中调整；页面元素定位和通用 UI 行为应维护在 PageObject 中。
MANUAL EDITS 标记之间的代码会在重新生成脚本时保留，适合放人工补充的调试步骤或临时断言。
"""

import json
import os

import pytest

from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
from app.modules.automation.ui_automation.projects.project_18.page_objects.ui_page_e15d135c.ui_page_e15d135c_page import UiPageE15d135cPage
from app.modules.automation.ui_automation.projects.project_18.page_objects.ui_page_49a4c09f.ui_page_49a4c09f_page import UiPage49a4c09fPage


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
 'captcha_max_attempts': 2}

# 自然语言断言配置。Playwright 步骤执行完成后，runner 会基于最终页面内容触发 AI 后置断言。
POST_ASSERTION = {'enabled': True,
 'type': 'ai_assertion',
 'assertion_description': '存在线上观测菜单',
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
def test_ui_case():
    # 创建自动化运行时：负责启动浏览器、记录步骤、截图、视频、trace 和最终页面快照。
    environment = _runtime_environment()
    with AutomationRuntime(environment, case_name='登陆百工') as runtime:
        ui_page_e15d135c_page = UiPageE15d135cPage(runtime)
        ui_page_49a4c09f_page = UiPage49a4c09fPage(runtime)
        # 步骤 1：访问 https://www.cybotstar.cn/login
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(1, 'navigate', '访问 https://www.cybotstar.cn/login', value='https://www.cybotstar.cn/login')
        # 步骤 2：输入登录账号
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(2, 'fill', '输入登录账号', element=ui_page_e15d135c_page.username_input, value='${username}')
        # 步骤 3：输入登录密码
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(3, 'fill', '输入登录密码', element=ui_page_e15d135c_page.password_input, value='${password}')
        # 步骤 4：识别并填写图形验证码
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.solve_captcha(4, '识别并填写图形验证码', image_element=ui_page_e15d135c_page.captcha_element, input_element=ui_page_e15d135c_page.captcha_input, mode='ddddocr', max_attempts=2)
        # 步骤 5：勾选并同意用户协议
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(5, 'check', '勾选并同意用户协议', element=ui_page_e15d135c_page.agreement_checkbox, value=None)
        # 步骤 6：点击登录按钮
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(6, 'captchaLogin', '点击登录按钮', element=ui_page_e15d135c_page.login_button, value='**/agentStore**')
        # 步骤 7：点击【线上观测】菜单
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(7, 'click', '点击【线上观测】菜单', element=ui_page_49a4c09f_page.element_button_8, value=None)
        # >>> MANUAL EDITS START
        # 可以在这里补充人工维护的步骤，例如 runtime.run_step(...) 或 PageObject 方法调用。
        # <<< MANUAL EDITS END
