"""
由 PageObjectPlanCompiler 根据 AI 规划结果自动生成。
来源计划文件：D:/code/python/ai-test-hub/temp/ui-real-debug-1785289820/workspace/ui_automation/projects/project_1/cases/case_1/test_plans/local_login_smoke/test_plan.json

这个脚本使用 pytest + Playwright Runtime 执行 UI 自动化。
业务流程和参数可以在本文件中调整；页面元素定位和通用 UI 行为应维护在 PageObject 中。
MANUAL EDITS 标记之间的代码会在重新生成脚本时保留，适合放人工补充的调试步骤或临时断言。
"""

import json
import os

import pytest

from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
from workspace.ui_automation.projects.project_1.page_objects.login_page.login_page_page import LoginPagePage


# 是否检测到人工维护区已经被修改。True 表示重新生成脚本时保留了人工补充内容。
MANUAL_MODIFIED = False

# 默认执行环境。runner 会通过 UI_AUTOMATION_ENVIRONMENT_OVERRIDES 注入环境、变量和 Mock 数据。
ENVIRONMENT = {'name': 'local',
 'base_url': '',
 'browser': 'chromium',
 'headless': False,
 'viewport': {'width': 1920, 'height': 1080},
 'timeout_ms': 10000,
 'slow_mo_ms': 0,
 'ignore_https_errors': True,
 'enable_video': True,
 'enable_trace': True,
 'enable_self_healing': True,
 'screenshot_on_step': True,
 'screenshot_on_failure': True,
 'artifact_root': 'workspace\\ui_automation\\artifacts',
 'report_root': 'workspace\\ui_automation\\reports',
 'variables': {},
 'mock_data': {},
 'headers': {},
 'cookies': {}}

# 自然语言断言配置。Playwright 步骤执行完成后，runner 会基于最终页面内容触发 AI 后置断言。
POST_ASSERTION = {'enabled': True,
 'type': 'ai_assertion',
 'assertion_description': 'Home page is visible',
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
def test_local_login_smoke():
    # 创建自动化运行时：负责启动浏览器、记录步骤、截图、视频、trace 和最终页面快照。
    environment = _runtime_environment()
    with AutomationRuntime(environment, case_name='Local login smoke') as runtime:
        login_page_page = LoginPagePage(runtime)
        # 步骤 1：Fallback click on submit login
        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。
        runtime.run_step(1, 'click', 'Fallback click on submit login', element=login_page_page.submit_login_button, value=None)
        # >>> MANUAL EDITS START
        # 可以在这里补充人工维护的步骤，例如 runtime.run_step(...) 或 PageObject 方法调用。
        # <<< MANUAL EDITS END
