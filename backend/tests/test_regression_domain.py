"""Serialization contracts for regression execution domain objects."""

from app.modules.regression.domain import (
    RegressionAssertionResult,
    RegressionExecutionContext,
    RegressionExecutionResult,
    RegressionStepResult,
)


def test_execution_context_serializes_runtime_fields_without_credentials():
    context = RegressionExecutionContext(
        project_id=8,
        task_id=12,
        item_id=34,
        data_id=56,
        api_type="openapi",
        environment_name="测试环境",
    )

    assert context.to_dict() == {
        "project_id": 8,
        "task_id": 12,
        "item_id": 34,
        "regression_data_id": 56,
        "api_type": "openapi",
        "environment_name": "测试环境",
    }
    assert "robot_key" not in context.to_dict()
    assert "robot_token" not in context.to_dict()


def test_execution_result_preserves_nested_result_shape():
    result = RegressionExecutionResult(
        passed=True,
        reason="",
        error_type="",
        attempt_no=2,
        steps=[
            RegressionStepResult(
                name="请求接口",
                passed=True,
                assertions=[
                    RegressionAssertionResult(
                        path="$.code",
                        operator="equals",
                        expected=200,
                        actual=200,
                        passed=True,
                    )
                ],
            )
        ],
        details={"response_status": 200},
    )

    assert result.to_dict() == {
        "passed": True,
        "reason": "",
        "error_type": "",
        "attempt_no": 2,
        "steps": [
            {
                "name": "请求接口",
                "passed": True,
                "assertions": [
                    {
                        "path": "$.code",
                        "operator": "equals",
                        "expected": 200,
                        "actual": 200,
                        "passed": True,
                    }
                ],
            }
        ],
        "details": {"response_status": 200},
    }
