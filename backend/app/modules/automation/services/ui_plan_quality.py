from __future__ import annotations

from typing import Any, Mapping


class PlanQualityError(ValueError):
    def __init__(self, quality_gate: Mapping[str, Any]):
        self.quality_gate = dict(quality_gate)
        super().__init__("测试计划存在未解决的关键步骤，不能编译或执行")


_ACTIONS_BY_ELEMENT_TYPE = {
    "INPUT": {"fill", "clear", "press", "upload"},
    "TEXTAREA": {"fill", "clear", "press"},
    "BUTTON": {"click"},
    "LINK": {"click"},
    "CHECKBOX": {"check", "uncheck", "click"},
    "RADIO": {"check", "click"},
    "DROPDOWN": {"select", "selectoption"},
    "SELECT": {"select", "selectoption"},
    "IMAGE": {"screenshot", "click"},
}
_EXECUTABLE_STEP_TYPES = {"runtime", "navigate", "element", "method", "captcha", "assert", "wait"}


def _issue(code: str, text: str, **details: Any) -> dict[str, Any]:
    return {"code": code, "text": text, **details}


def _mapped_steps(requirement: Mapping[str, Any]) -> list[Any]:
    value = requirement.get("mapped_steps") or []
    return list(value) if isinstance(value, (list, tuple, set)) else []


def evaluate_plan_quality(plan: Mapping[str, Any]) -> dict[str, Any]:
    requirements = [item for item in (plan.get("requirements") or []) if isinstance(item, Mapping)]
    critical_requirements = [item for item in requirements if item.get("critical", True)]
    covered_requirements = [item for item in requirements if _mapped_steps(item)]
    covered_critical = [item for item in critical_requirements if _mapped_steps(item)]

    coverage_rate = len(covered_requirements) / len(requirements) if requirements else 1.0
    critical_coverage = (
        len(covered_critical) / len(critical_requirements) if critical_requirements else 1.0
    )

    blocking_issues: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    unresolved = [
        item for item in (plan.get("unresolved_requirements") or []) if isinstance(item, Mapping)
    ]
    if unresolved:
        blocking_issues.append(
            _issue(
                "unresolved_requirements",
                "测试计划仍有未解决的自然语言要求",
                requirements=unresolved,
            )
        )

    uncovered = [item for item in critical_requirements if not _mapped_steps(item)]
    if uncovered:
        blocking_issues.append(
            _issue(
                "critical_steps_uncovered",
                "关键自然语言步骤未被测试计划覆盖",
                requirements=uncovered,
            )
        )

    executable_count = 0
    for step in plan.get("steps") or []:
        if not isinstance(step, Mapping):
            continue
        step_type = str(step.get("type") or "").strip().lower()
        step_number = step.get("step") or step.get("order")
        if step_type in _EXECUTABLE_STEP_TYPES:
            executable_count += 1

        if step_type == "method":
            declared = step.get("parameters") or step.get("required_parameters") or []
            params = step.get("params") or step.get("arguments") or {}
            if isinstance(declared, Mapping):
                declared = list(declared)
            missing = [name for name in declared if not isinstance(params, Mapping) or name not in params]
            if missing:
                blocking_issues.append(
                    _issue(
                        "method_parameters_missing",
                        "PageObject 方法缺少必填参数",
                        step=step_number,
                        method=step.get("method") or step.get("name"),
                        missing_parameters=missing,
                    )
                )

        if step_type == "captcha":
            missing = [
                name
                for name, value in (
                    ("image_element", step.get("image_element")),
                    ("input_element", step.get("input_element")),
                )
                if not value
            ]
            if missing:
                blocking_issues.append(
                    _issue(
                        "captcha_elements_incomplete",
                        "验证码步骤缺少图片元素或输入框元素",
                        step=step_number,
                        missing_elements=missing,
                    )
                )

        if step_type == "element":
            action = str(step.get("action") or "").strip().lower()
            element_type = str(step.get("element_type") or "").strip().upper()
            allowed = _ACTIONS_BY_ELEMENT_TYPE.get(element_type)
            if action and allowed is not None and action not in allowed:
                blocking_issues.append(
                    _issue(
                        "action_type_incompatible",
                        "元素动作与元素类型不兼容",
                        step=step_number,
                        action=action,
                        element_type=element_type,
                    )
                )

    if executable_count == 0:
        blocking_issues.append(_issue("no_executable_steps", "测试计划没有可执行步骤"))

    blocking_codes = list(dict.fromkeys(item["code"] for item in blocking_issues))
    return {
        "status": "blocked" if blocking_issues else "passed",
        "coverage_rate": round(coverage_rate, 4),
        "critical_step_coverage": round(critical_coverage, 4),
        "blocking_codes": blocking_codes,
        "blocking_issues": blocking_issues,
        "warnings": warnings,
    }


def require_plan_quality(plan: Mapping[str, Any]) -> dict[str, Any]:
    quality_gate = evaluate_plan_quality(plan)
    if quality_gate["status"] == "blocked":
        raise PlanQualityError(quality_gate)
    return quality_gate