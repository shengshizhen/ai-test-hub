from __future__ import annotations

import json
import pprint
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

from .config import RuntimeEnvironment
from .elements import ElementRepository, UIElement, safe_identifier


ACTION_PATTERNS = [
    ("click", re.compile(r"(点击|单击|click|tap)", re.I)),
    ("fill", re.compile(r"(输入|填写|填入|fill|type)", re.I)),
    ("hover", re.compile(r"(悬停|hover)", re.I)),
    ("select", re.compile(r"(选择|下拉|select)", re.I)),
    ("assert", re.compile(r"(断言|校验|验证|应当|应该|看到|assert|expect|verify)", re.I)),
    ("wait", re.compile(r"(等待|wait)", re.I)),
    ("screenshot", re.compile(r"(截图|screenshot)", re.I)),
    ("navigate", re.compile(r"(打开|访问|进入|navigate|goto)", re.I)),
]


@dataclass
class CompiledStep:
    action: str
    description: str
    element_key: Optional[str] = None
    value: Optional[str] = None
    assertion: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CompiledCase:
    name: str
    description: str = ""
    page: str = ""
    steps: List[CompiledStep] = field(default_factory=list)


class NaturalLanguageStepParser:
    """Rule-based parser used before an LLM planner is connected."""

    def parse(self, case_name: str, description: str, repository: ElementRepository, page: str = "") -> CompiledCase:
        lines = [line.strip(" -\t") for line in re.split(r"[\n；;]", description) if line.strip()]
        steps = []
        for line in lines:
            action = self._detect_action(line)
            element = self._detect_element(line, repository)
            value = self._detect_quoted_value(line)
            assertion = {}
            if action == "assert":
                assertion = {"type": "textContains", "value": value or self._tail_after_keyword(line)}
            steps.append(
                CompiledStep(
                    action=action,
                    description=line,
                    element_key=element.key if element else None,
                    value=value,
                    assertion=assertion,
                )
            )
        return CompiledCase(name=case_name, description=description, page=page, steps=steps)

    def _detect_action(self, text: str) -> str:
        for action, pattern in ACTION_PATTERNS:
            if pattern.search(text):
                return action
        return "click"

    def _detect_element(self, text: str, repository: ElementRepository) -> Optional[UIElement]:
        candidates = sorted(repository.elements, key=lambda item: len(item.name), reverse=True)
        for element in candidates:
            if element.name and element.name in text:
                return element
            if element.description and element.description in text:
                return element
            if element.key and element.key in safe_identifier(text):
                return element
        return None

    def _detect_quoted_value(self, text: str) -> Optional[str]:
        match = re.search(r"['\"“”‘’](.*?)['\"“”‘’]", text)
        if match:
            return match.group(1)
        return None

    def _tail_after_keyword(self, text: str) -> str:
        parts = re.split(r"(包含|等于|为|是|看到|显示)", text, maxsplit=1)
        return parts[-1].strip() if len(parts) > 1 else text


class ScriptCaseCompiler:
    """Compiles one test case into one executable pytest script."""

    def __init__(self, environment: RuntimeEnvironment):
        self.environment = environment

    def from_django_case(self, test_case: Any, repository: Optional[ElementRepository] = None) -> CompiledCase:
        repository = repository or ElementRepository.from_django_project(test_case.project)
        steps = []
        for step in test_case.steps.select_related("element").order_by("step_number"):
            element_key = UIElement.from_django(step.element).key if step.element else None
            assertion = {}
            if step.action_type == "assert":
                assertion = {"type": step.assert_type or "isVisible", "value": step.assert_value}
            steps.append(
                CompiledStep(
                    action=step.action_type,
                    description=step.description or f"Step {step.step_number}",
                    element_key=element_key,
                    value=step.input_value or step.wait_time,
                    assertion=assertion,
                )
            )
        return CompiledCase(name=test_case.name, description=test_case.description, steps=steps)

    def render_pytest(self, compiled_case: CompiledCase, repository: ElementRepository) -> str:
        case_id = safe_identifier(compiled_case.name, "test_case")
        used_elements = self._used_elements(compiled_case, repository)
        element_payload = json.dumps(
            {key: element.as_script_dict() for key, element in used_elements.items()},
            ensure_ascii=False,
            indent=4,
        )
        env_payload = json.dumps(self._environment_payload(), ensure_ascii=False, indent=4)
        step_lines = []
        for index, step in enumerate(compiled_case.steps, start=1):
            element_expr = f"elements[{step.element_key!r}]" if step.element_key else "None"
            assertion = json.dumps(step.assertion, ensure_ascii=False)
            value = repr(step.value)
            step_lines.append(
                "        runtime.run_step("
                f"{index}, {step.action!r}, {step.description!r}, "
                f"element={element_expr}, value={value}, assertion={assertion})"
            )

        if not step_lines:
            step_lines.append("        assert False, 'No steps generated for this case'")

        return f'''import pytest

from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment, UIElement


ENVIRONMENT = {env_payload}

ELEMENTS = {element_payload}


@pytest.mark.ui
def test_{case_id}():
    environment = RuntimeEnvironment.from_mapping(ENVIRONMENT)
    elements = {{key: UIElement.from_mapping(value) for key, value in ELEMENTS.items()}}
    with AutomationRuntime(environment, case_name={compiled_case.name!r}) as runtime:
{chr(10).join(step_lines)}
'''

    def write_pytest(self, compiled_case: CompiledCase, repository: ElementRepository, output_dir: str | Path) -> Path:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        script_path = output_path / f"test_{safe_identifier(compiled_case.name, 'case')}.py"
        with open(script_path, "w", encoding="utf-8") as file_obj:
            file_obj.write(self.render_pytest(compiled_case, repository))
        return script_path

    def _used_elements(self, compiled_case: CompiledCase, repository: ElementRepository) -> Dict[str, UIElement]:
        used = {}
        for step in compiled_case.steps:
            if step.element_key:
                used[step.element_key] = repository.find(step.element_key)
        return used

    def _environment_payload(self) -> Dict[str, Any]:
        return {
            "name": self.environment.name,
            "base_url": self.environment.base_url,
            "browser": self.environment.browser,
            "headless": self.environment.headless,
            "captcha_mode": self.environment.captcha_mode,
            "captcha_max_attempts": self.environment.captcha_max_attempts,
            "viewport": {"width": self.environment.viewport[0], "height": self.environment.viewport[1]},
            "timeout_ms": self.environment.timeout_ms,
            "slow_mo_ms": self.environment.slow_mo_ms,
            "ignore_https_errors": self.environment.ignore_https_errors,
            "enable_video": self.environment.enable_video,
            "enable_trace": self.environment.enable_trace,
            "enable_self_healing": self.environment.enable_self_healing,
            "screenshot_on_step": self.environment.screenshot_on_step,
            "screenshot_on_failure": self.environment.screenshot_on_failure,
            "artifact_root": str(self.environment.artifact_root),
            "report_root": str(self.environment.report_root),
            "variables": self.environment.variables,
            "mock_data": self.environment.mock_data,
            "headers": self.environment.headers,
            "cookies": self.environment.cookies,
        }


class PageObjectPlanCompiler:
    """Compiles ui-test-case-planner JSON into Playwright pytest scripts using PageObject methods."""

    MANUAL_START = "        # >>> MANUAL EDITS START"
    MANUAL_END = "        # <<< MANUAL EDITS END"
    MANUAL_PLACEHOLDER = "        # 可以在这里补充人工维护的步骤，例如 runtime.run_step(...) 或 PageObject 方法调用。"

    def __init__(self, environment: Optional[RuntimeEnvironment] = None, strict: bool = True):
        self.environment = environment or RuntimeEnvironment()
        self.strict = strict

    def load_plan(self, path: str | Path) -> Dict[str, Any]:
        with open(path, "r", encoding="utf-8") as file_obj:
            return json.load(file_obj)

    def render_pytest(
        self,
        plan: Mapping[str, Any],
        strict: Optional[bool] = None,
        manual_block: Optional[str] = None,
        source_plan: Optional[str | Path] = None,
    ) -> str:
        self._validate_plan(plan, self.strict if strict is None else strict)

        case = dict(plan.get("case") or {})
        case_name = str(case.get("case_name") or "UI自动化用例")
        case_key = safe_identifier(str(case.get("case_key") or case_name), "ui_case")
        environment_payload = pprint.pformat(self._environment_payload(plan), width=100, sort_dicts=False)
        post_assertion_payload = pprint.pformat(plan.get("post_assertion") or {}, width=100, sort_dicts=False)
        unresolved_payload = pprint.pformat(plan.get("unresolved_requirements") or [], width=100, sort_dicts=False)

        imports, page_instances = self._render_page_object_imports_and_instances(plan)
        step_lines = self._render_steps(plan)
        auth_prefix_length = self._authentication_prefix_length(plan)
        if auth_prefix_length and auth_prefix_length < len(step_lines):
            auth_lines = [self._indent_step(line, 4) for line in step_lines[:auth_prefix_length]]
            step_lines = [
                '        if environment.auth_mode == "reuse_if_available" and environment.storage_state:',
                "            if not environment.auth_target_url:",
                "                raise AssertionError('Reusable login state requires an authentication target URL')",
                "            runtime.run_step(0, 'navigate', 'Open authenticated target page', value=environment.auth_target_url)",
                "        else:",
                *auth_lines,
                *step_lines[auth_prefix_length:],
            ]
        if not step_lines:
            step_lines = ["        assert False, 'No executable steps generated for this PageObject plan'"]
        manual_block = self._normalize_manual_block(manual_block)
        manual_modified = self._manual_block_modified(manual_block)
        source_plan_text = str(source_plan).replace("\\", "/") if source_plan else "in-memory plan"

        return f'''"""
由 PageObjectPlanCompiler 根据 AI 规划结果自动生成。
来源计划文件：{source_plan_text}

这个脚本使用 pytest + Playwright Runtime 执行 UI 自动化。
业务流程和参数可以在本文件中调整；页面元素定位和通用 UI 行为应维护在 PageObject 中。
MANUAL EDITS 标记之间的代码会在重新生成脚本时保留，适合放人工补充的调试步骤或临时断言。
"""

import json
import os

import pytest

from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
{imports}


# 是否检测到人工维护区已经被修改。True 表示重新生成脚本时保留了人工补充内容。
MANUAL_MODIFIED = {manual_modified!r}

# 默认执行环境。runner 会通过 UI_AUTOMATION_ENVIRONMENT_OVERRIDES 注入环境、变量和 Mock 数据。
ENVIRONMENT = {environment_payload}

# 自然语言断言配置。Playwright 步骤执行完成后，runner 会基于最终页面内容触发 AI 后置断言。
POST_ASSERTION = {post_assertion_payload}

# AI 规划时无法匹配到 PageObject 方法或元素的需求，保留在这里方便人工补齐。
UNRESOLVED_REQUIREMENTS = {unresolved_payload}


def _deep_update(target, updates):
    # 递归合并运行时覆盖配置，保证不同环境可以复用同一份脚本。
    for key, value in (updates or {{}}).items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_update(target[key], value)
        else:
            target[key] = value
    return target


def _runtime_environment():
    # 从默认配置开始，再叠加 runner 传入的环境变量、测试数据和 Mock 参数。
    payload = dict(ENVIRONMENT)
    overrides = json.loads(os.getenv("UI_AUTOMATION_ENVIRONMENT_OVERRIDES") or "{{}}")
    _deep_update(payload, overrides)
    return RuntimeEnvironment.from_mapping(payload)


@pytest.mark.ui
def test_{case_key}():
    # 创建自动化运行时：负责启动浏览器、记录步骤、截图、视频、trace 和最终页面快照。
    environment = _runtime_environment()
    with AutomationRuntime(environment, case_name={case_name!r}) as runtime:
{page_instances}
{chr(10).join(step_lines)}
{self.MANUAL_START}
{manual_block}
{self.MANUAL_END}
'''

    def write_pytest(
        self,
        plan: Mapping[str, Any],
        output_dir: str | Path,
        strict: Optional[bool] = None,
        source_plan: Optional[str | Path] = None,
    ) -> Path:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        case = dict(plan.get("case") or {})
        case_key = safe_identifier(str(case.get("case_key") or case.get("case_name") or "ui_case"), "ui_case")
        script_path = output_path / f"test_{case_key}.py"
        manual_block = self._extract_manual_block(script_path) if script_path.exists() else None
        with open(script_path, "w", encoding="utf-8") as file_obj:
            file_obj.write(
                self.render_pytest(
                    plan,
                    strict=strict,
                    manual_block=manual_block,
                    source_plan=source_plan,
                )
            )
        return script_path

    def compile_file(self, plan_path: str | Path, output_dir: str | Path, strict: Optional[bool] = None) -> Path:
        return self.write_pytest(self.load_plan(plan_path), output_dir, strict=strict, source_plan=plan_path)

    def _validate_plan(self, plan: Mapping[str, Any], strict: bool) -> None:
        if not isinstance(plan, Mapping):
            raise ValueError("PageObject plan must be a mapping")
        if plan.get("engine") != "playwright":
            raise ValueError("PageObject plan must target Playwright")
        if plan.get("framework") != "pytest":
            raise ValueError("PageObject plan must target pytest")
        if plan.get("compiler_target") != "playwright_pytest_page_object":
            raise ValueError("Unsupported compiler_target for PageObjectPlanCompiler")
        if strict and plan.get("unresolved_requirements"):
            raise ValueError(f"Plan has unresolved requirements: {plan.get('unresolved_requirements')}")

    def _environment_payload(self, plan: Mapping[str, Any]) -> Dict[str, Any]:
        runtime = dict(plan.get("runtime") or {})
        payload = self._base_environment_payload()

        if "name" in runtime:
            payload["name"] = runtime.get("name")
        if "base_url" in runtime:
            payload["base_url"] = self._runtime_base_url(runtime.get("base_url"))
        if "browser" in runtime:
            payload["browser"] = runtime.get("browser")
        if "headless" in runtime:
            payload["headless"] = runtime.get("headless")
        if "timeout_ms" in runtime:
            payload["timeout_ms"] = runtime.get("timeout_ms")
        if "viewport" in runtime:
            payload["viewport"] = runtime.get("viewport")
        captcha = runtime.get("captcha") if isinstance(runtime.get("captcha"), Mapping) else {}
        if captcha:
            payload["captcha_mode"] = str(captcha.get("mode") or "disabled")
            payload["captcha_max_attempts"] = max(1, min(int(captcha.get("max_attempts") or 4), 4))

        payload["enable_video"] = bool(runtime.get("video", payload.get("enable_video")))
        payload["enable_trace"] = bool(runtime.get("trace", payload.get("enable_trace")))
        payload["screenshot_on_step"] = bool(runtime.get("screenshots", payload.get("screenshot_on_step")))
        payload["screenshot_on_failure"] = True
        payload["variables"] = self._flatten_variables(plan.get("variables") or {})
        return payload

    def _base_environment_payload(self) -> Dict[str, Any]:
        return {
            "name": self.environment.name,
            "base_url": self.environment.base_url,
            "browser": self.environment.browser,
            "headless": self.environment.headless,
            "viewport": {"width": self.environment.viewport[0], "height": self.environment.viewport[1]},
            "timeout_ms": self.environment.timeout_ms,
            "slow_mo_ms": self.environment.slow_mo_ms,
            "ignore_https_errors": self.environment.ignore_https_errors,
            "enable_video": self.environment.enable_video,
            "enable_trace": self.environment.enable_trace,
            "enable_self_healing": self.environment.enable_self_healing,
            "screenshot_on_step": self.environment.screenshot_on_step,
            "screenshot_on_failure": self.environment.screenshot_on_failure,
            "artifact_root": str(self.environment.artifact_root),
            "report_root": str(self.environment.report_root),
            "variables": dict(self.environment.variables),
            "mock_data": dict(self.environment.mock_data),
            "headers": dict(self.environment.headers),
            "cookies": dict(self.environment.cookies),
        }

    def _flatten_variables(self, variables: Mapping[str, Any]) -> Dict[str, Any]:
        flattened = {}
        for name, value in variables.items():
            if isinstance(value, Mapping):
                flattened[name] = self._normalize_placeholder(value.get("value"))
            else:
                flattened[name] = self._normalize_placeholder(value)
        return flattened

    def _runtime_base_url(self, value: Any) -> str:
        if not value:
            return ""
        normalized = self._normalize_placeholder(value)
        if isinstance(normalized, str) and re.search(r"\$\{[^}]+\}", normalized):
            return ""
        return str(normalized)

    def _render_page_object_imports_and_instances(self, plan: Mapping[str, Any]) -> tuple[str, str]:
        import_lines = []
        instance_lines = []
        for page_object in plan.get("page_objects") or []:
            class_name = str(page_object.get("class_name") or "")
            import_path = str(page_object.get("import_path") or "")
            if not class_name or not import_path:
                continue
            import_lines.append(f"from {import_path} import {class_name}")
            instance_name = self._page_instance_name(page_object)
            instance_lines.append(f"        {instance_name} = {class_name}(runtime)")
            page_key = str(page_object.get("page_key") or "")
            if page_key:
                page_name = str(page_object.get("page_name") or page_key)
                url_pattern = str(page_object.get("url_pattern") or "")
                ready_locators = list(page_object.get("ready_locators") or [])
                ready_timeout_ms = int(page_object.get("ready_timeout_ms") or 15000)
                instance_lines.append(
                    "        runtime.register_page_state("
                    f"{page_key!r}, page_name={page_name!r}, url_pattern={url_pattern!r}, "
                    f"ready_locators={ready_locators!r}, ready_timeout_ms={ready_timeout_ms!r})"
                )

        imports = "\n".join(dict.fromkeys(import_lines))
        instances = "\n".join(dict.fromkeys(instance_lines))
        if not instances:
            instances = "        # AI 规划未匹配到 PageObject，当前脚本没有可实例化的页面对象。"
        return imports, instances

    def _authentication_prefix_length(self, plan: Mapping[str, Any]) -> int:
        steps = list(plan.get("steps") or [])
        login_index = next(
            (index for index, step in enumerate(steps) if str(step.get("action") or "").lower() == "captchalogin"),
            None,
        )
        if login_index is None:
            return 0
        prefix_length = login_index + 1
        while prefix_length < len(steps):
            step = steps[prefix_length]
            action = str(step.get("action") or "").lower()
            if str(step.get("type") or "") != "runtime" or action not in {"wait", "waitforurl", "waitforloadstate"}:
                break
            prefix_length += 1
        return prefix_length if prefix_length < len(steps) else 0

    @staticmethod
    def _indent_step(rendered_step: str, spaces: int) -> str:
        prefix = " " * spaces
        return "\n".join(f"{prefix}{line}" if line else line for line in rendered_step.splitlines())

    def _render_steps(self, plan: Mapping[str, Any]) -> List[str]:
        lines = []
        for step in plan.get("steps") or []:
            step_type = step.get("type")
            if step_type == "runtime":
                lines.append(self._render_runtime_step(step))
            elif step_type == "method":
                lines.append(self._render_method_step(step, plan))
            elif step_type == "element":
                lines.append(self._render_element_step(step, plan))
            elif step_type == "captcha":
                lines.append(self._render_captcha_step(step, plan))
        return [line for line in lines if line]

    def _render_runtime_step(self, step: Mapping[str, Any]) -> str:
        action = str(step.get("action") or "")
        description = str(step.get("description") or action)
        value = self._normalize_placeholder(step.get("target") or step.get("value"))
        index = int(step.get("step") or 1)
        return (
            f"{self._step_comment(step, description)}\n"
            "        runtime.run_step("
            f"{index}, {action!r}, {description!r}, value={value!r})"
        )

    def _render_method_step(self, step: Mapping[str, Any], plan: Mapping[str, Any]) -> str:
        page_object = self._find_page_object(plan, step)
        if not page_object:
            raise ValueError(f"Method step references unknown PageObject: {step}")
        instance_name = self._page_instance_name(page_object)
        method = str(step.get("method") or "")
        params = step.get("params") or {}
        args = ", ".join(
            f"{name}={self._normalize_placeholder(value)!r}"
            for name, value in params.items()
        )
        class_name = str(page_object.get("class_name") or instance_name)
        detail = str(step.get("description") or f"Call {class_name}.{method}({', '.join(params.keys())})")
        return f"{self._step_comment(step, detail)}\n        {instance_name}.{method}({args})"

    def _render_element_step(self, step: Mapping[str, Any], plan: Mapping[str, Any]) -> str:
        page_object = self._find_page_object(plan, step)
        if not page_object:
            raise ValueError(f"Element step references unknown PageObject: {step}")
        instance_name = self._page_instance_name(page_object)
        element_name = str(step.get("element") or "")
        action = str(step.get("action") or "")
        description = str(step.get("description") or action)
        value = self._normalize_placeholder(step.get("value"))
        index = int(step.get("step") or 1)
        return (
            f"{self._step_comment(step, description)}\n"
            "        runtime.run_step("
            f"{index}, {action!r}, {description!r}, "
            f"element={instance_name}.{element_name}, value={value!r})"
        )

    def _render_captcha_step(self, step: Mapping[str, Any], plan: Mapping[str, Any]) -> str:
        page_object = self._find_page_object(plan, step)
        if not page_object:
            raise ValueError(f"Captcha step references unknown PageObject: {step}")
        instance_name = self._page_instance_name(page_object)
        image_element = str(step.get("image_element") or "")
        input_element = str(step.get("input_element") or "")
        if not image_element or not input_element:
            raise ValueError(f"Captcha step requires image_element and input_element: {step}")
        captcha_config = (plan.get("runtime") or {}).get("captcha") or {}
        mode = str(step.get("mode") or captcha_config.get("mode") or "ddddocr")
        max_attempts = max(1, min(int(step.get("max_attempts") or captcha_config.get("max_attempts") or 4), 4))
        description = str(step.get("description") or "识别并填写图形验证码")
        index = int(step.get("step") or 1)
        return (
            f"{self._step_comment(step, description)}\n"
            "        runtime.solve_captcha("
            f"{index}, {description!r}, "
            f"image_element={instance_name}.{image_element}, "
            f"input_element={instance_name}.{input_element}, "
            f"mode={mode!r}, max_attempts={max_attempts})"
        )


    def _step_comment(self, step: Mapping[str, Any], detail: str) -> str:
        index = step.get("step") or "?"
        return (
            f"        # 步骤 {index}：{detail}\n"
            f"        # 说明：该步骤来自自然语言用例规划，优先调用已封装的 PageObject 公共方法。"
        )

    def _normalize_manual_block(self, manual_block: Optional[str]) -> str:
        if manual_block is None:
            return self.MANUAL_PLACEHOLDER
        block = manual_block.strip("\n")
        if not block.strip():
            return self.MANUAL_PLACEHOLDER
        return block

    def _extract_manual_block(self, script_path: Path) -> Optional[str]:
        content = script_path.read_text(encoding="utf-8")
        start_index = content.find(self.MANUAL_START)
        end_index = content.find(self.MANUAL_END)
        if start_index == -1 or end_index == -1 or end_index <= start_index:
            return None
        block_start = content.find("\n", start_index)
        if block_start == -1:
            return None
        return content[block_start + 1:end_index].rstrip("\n")

    def _manual_block_modified(self, manual_block: str) -> bool:
        meaningful_lines = [line.strip() for line in manual_block.splitlines() if line.strip()]
        if not meaningful_lines:
            return False
        return any(line != self.MANUAL_PLACEHOLDER.strip() for line in meaningful_lines)

    def _find_page_object(self, plan: Mapping[str, Any], step: Mapping[str, Any]) -> Optional[Mapping[str, Any]]:
        page_name = str(step.get("page") or "")
        page_key = str(step.get("page_key") or "")
        for page_object in plan.get("page_objects") or []:
            if page_name and page_name == page_object.get("class_name"):
                return page_object
            if page_key and page_key == page_object.get("page_key"):
                return page_object
        return None

    def _page_instance_name(self, page_object: Mapping[str, Any]) -> str:
        page_key = str(page_object.get("page_key") or page_object.get("class_name") or "page")
        return safe_identifier(page_key, "page") + "_page"

    def _normalize_placeholder(self, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        return re.sub(r"\{\{\s*([A-Za-z_][A-Za-z0-9_.-]*)\s*\}\}", r"${\1}", value)
