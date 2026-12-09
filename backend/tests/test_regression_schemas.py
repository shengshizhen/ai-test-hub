"""Compatibility tests for regression request schemas."""

import pytest
from pydantic import ValidationError

from app.modules.regression import api_router
from app.modules.regression.schemas import (
    DataBatchIn,
    DataIn,
    DataPatch,
    EnvironmentIn,
    EnvironmentPatch,
    ScheduleIn,
    SchedulePatch,
    TaskIn,
)


def test_api_router_reexports_extracted_schema_classes():
    assert api_router.EnvironmentIn is EnvironmentIn
    assert api_router.EnvironmentPatch is EnvironmentPatch
    assert api_router.DataIn is DataIn
    assert api_router.DataPatch is DataPatch
    assert api_router.DataBatchIn is DataBatchIn
    assert api_router.TaskIn is TaskIn
    assert api_router.ScheduleIn is ScheduleIn
    assert api_router.SchedulePatch is SchedulePatch


def test_environment_schema_defaults_and_limits_are_preserved():
    payload = EnvironmentIn(name="测试环境")

    assert payload.model_dump() == {
        "name": "测试环境",
        "description": "",
        "http_address": "",
        "ws_address": "",
        "auth_token": "",
    }

    with pytest.raises(ValidationError):
        EnvironmentIn(name="")
    with pytest.raises(ValidationError):
        EnvironmentIn(name="x" * 101)


def test_data_schema_defaults_literals_and_list_factories_are_preserved():
    first = DataIn(
        environment_id=1,
        data_type="agent",
        verification_method="query_input",
        agent="agent-a",
    )
    second = DataIn(
        environment_id=2,
        data_type="workflow",
        verification_method="upload_image",
        agent="agent-b",
    )

    first.questions.append("问题一")

    assert second.questions == []
    assert first.model_dump(exclude={"environment_id", "data_type", "verification_method", "agent"}) == {
        "name": "",
        "file_format": "",
        "workflow_name": "",
        "username": "",
        "robot_id": "",
        "robot_key": "",
        "robot_token": "",
        "questions": ["问题一"],
        "expected_answers": [],
        "flow_uuid": "",
        "tenant_name": "",
        "is_enabled": True,
    }

    with pytest.raises(ValidationError):
        DataIn(
            environment_id=1,
            data_type="invalid",
            verification_method="query_input",
            agent="agent-a",
        )
    with pytest.raises(ValidationError):
        DataIn(
            environment_id=1,
            data_type="agent",
            verification_method="query_input",
            agent="",
        )


def test_data_schema_ignores_removed_business_type_field():
    """business_type 已从模型/Schema 移除：老客户端仍传它时静默忽略，不 422。"""
    payload = DataIn(
        environment_id=1,
        data_type="workflow",
        verification_method="query_input",
        agent="工作流A",
        business_type="internal_api",
    )
    assert not hasattr(payload, "business_type")

    patch = DataPatch(business_type="internal_api")
    assert not hasattr(patch, "business_type")


def test_batch_task_and_schedule_defaults_are_preserved():
    task_one = TaskIn(environment_id=1)
    task_two = TaskIn(environment_id=2)
    schedule_one = ScheduleIn(environment_id=1, cron="0 0 * * *")
    schedule_two = ScheduleIn(environment_id=2, cron="0 1 * * *")

    task_one.data_ids.append(10)
    schedule_one.data_ids.append(20)

    assert task_two.data_ids == []
    assert schedule_two.data_ids == []
    assert task_one.model_dump() == {
        "environment_id": 1,
        "name": "",
        "version": "",
        "data_ids": [10],
    }
    assert schedule_one.model_dump() == {
        "environment_id": 1,
        "name": "",
        "cron": "0 0 * * *",
        "data_ids": [20],
        "is_enabled": True,
    }

    with pytest.raises(ValidationError):
        DataBatchIn(ids=[], action="enable")
    with pytest.raises(ValidationError):
        DataBatchIn(ids=[1], action="invalid")
    with pytest.raises(ValidationError):
        ScheduleIn(environment_id=1, cron="")


def test_patch_schemas_keep_all_fields_optional():
    assert EnvironmentPatch().model_dump() == {
        "name": None,
        "description": None,
        "http_address": None,
        "ws_address": None,
        "auth_token": None,
        "status": None,
    }
    assert DataPatch().model_dump() == {
        "environment_id": None,
        "name": None,
        "data_type": None,
        "verification_method": None,
        "file_format": None,
        "agent": None,
        "workflow_name": None,
        "username": None,
        "robot_id": None,
        "robot_key": None,
        "robot_token": None,
        "questions": None,
        "expected_answers": None,
        "flow_uuid": None,
        "tenant_name": None,
        "is_enabled": None,
    }
    assert SchedulePatch().model_dump() == {
        "environment_id": None,
        "name": None,
        "cron": None,
        "data_ids": None,
        "is_enabled": None,
    }
