"""回归数据服务：校验、序列化（掩码）、克隆。"""
from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationRegressionData
from app.services.secrets import mask_key
from ..enums import data_type_display, file_format_display, verification_method_display
from . import credential_service


class DataValidationError(ValueError):
    """回归数据条件校验失败（路由层映射 400）。"""


def validate_data_payload(payload: dict[str, Any]) -> None:
    """按数据类型/验证方式做条件校验，不满足抛 DataValidationError。"""
    data_type = (payload.get("data_type") or "").strip()
    verification_method = (payload.get("verification_method") or "").strip()

    if data_type == "workflow" and not (payload.get("flow_uuid") or "").strip():
        raise DataValidationError("对话流数据必须配置 flow_uuid")
    if data_type == "share_page" and not (payload.get("robot_id") or "").strip():
        raise DataValidationError("分享页数据必须配置分享页 ID（robot_id）")
    if verification_method == "upload_image" and not (payload.get("file_format") or "").strip():
        raise DataValidationError("上传文件验证必须配置文件格式")
    if verification_method == "query_input":
        questions = [str(q or "").strip() for q in (payload.get("questions") or [])]
        # 业务接口(内网)已下线：query_input 无条件至少需要一条问题
        if not any(questions):
            raise DataValidationError("query输入验证至少需要一条问题")


async def serialize_data_row(
    db: AsyncSession,
    data: AutomationRegressionData,
    *,
    environment_name: str = "",
    environment_http_address: str = "",
    include_debug: bool = False,
) -> dict[str, Any]:
    """序列化单条回归数据；凭据只返回 has_* 与掩码。"""
    robot_key = await credential_service.decrypt(db, data.robot_key_secret_id)
    robot_token = await credential_service.decrypt(db, data.robot_token_secret_id)

    share_link = ""
    if (data.data_type or "").strip() == "share_page" and environment_http_address:
        from ..context import RegressionDataContext
        from ..runners.share_page_query_runner import build_share_page_url

        ctx = RegressionDataContext(
            id=data.id,
            environment_id=data.environment_id,
            environment_name=environment_name or "",
            data_type=data.data_type,
            verification_method=data.verification_method,
            agent=data.agent or "",
            robot_id=data.robot_id or "",
            robot_key=robot_key,
            robot_token=robot_token,
        )
        share_link = build_share_page_url(environment_http_address, ctx)

    result: dict[str, Any] = {
        "id": data.id,
        "project_id": data.project_id,
        "environment_id": data.environment_id,
        "environment_name": environment_name or "",
        "name": data.name or "",
        "data_type": data.data_type,
        "data_type_display": data_type_display(data.data_type),
        "verification_method": data.verification_method,
        "verification_method_display": verification_method_display(data.verification_method),
        "file_format": data.file_format or "",
        "file_format_display": file_format_display(data.file_format),
        "agent": data.agent,
        "workflow_name": data.workflow_name or "",
        "username": data.username or "",
        "robot_id": data.robot_id or "",
        "has_robot_key": bool(data.robot_key_secret_id),
        "robot_key_masked": mask_key(robot_key) if robot_key else "",
        "has_robot_token": bool(data.robot_token_secret_id),
        "robot_token_masked": mask_key(robot_token) if robot_token else "",
        "share_link": share_link,
        "questions": data.questions or [],
        "expected_answers": data.expected_answers or [],
        "flow_uuid": data.flow_uuid or "",
        "tenant_name": data.tenant_name or "",
        "is_enabled": bool(data.is_enabled),
        "debug_status": data.debug_status or "",
        "debugged_at": data.debugged_at,
        "created_at": data.created_at,
        "updated_at": data.updated_at,
    }
    if include_debug:
        result["debug_result"] = data.debug_result or {}
    return result


async def clone_data_row(
    db: AsyncSession,
    project_id: int,
    data: AutomationRegressionData,
    *,
    created_by: int | None,
) -> AutomationRegressionData:
    """克隆回归数据并复制 robot 凭据（新 secret，不共享）。"""
    new_row = AutomationRegressionData(
        project_id=project_id,
        environment_id=data.environment_id,
        name=f"{data.name or data.agent} 副本",
        data_type=data.data_type,
        verification_method=data.verification_method,
        file_format=data.file_format or "",
        agent=data.agent,
        workflow_name=data.workflow_name or "",
        username=data.username or "",
        robot_id=data.robot_id or "",
        questions=list(data.questions or []),
        expected_answers=list(data.expected_answers or []),
        flow_uuid=data.flow_uuid or "",
        tenant_name=data.tenant_name or "",
        is_enabled=data.is_enabled,
        created_by=created_by,
    )
    db.add(new_row)
    await db.flush()

    if data.robot_key_secret_id:
        plain = await credential_service.decrypt(db, data.robot_key_secret_id)
        new_row.robot_key_secret_id = await credential_service.upsert_secret_value(
            db,
            project_id=project_id,
            name=credential_service.data_robot_key_secret_name(new_row.id),
            plaintext=plain,
        )
    if data.robot_token_secret_id:
        plain = await credential_service.decrypt(db, data.robot_token_secret_id)
        new_row.robot_token_secret_id = await credential_service.upsert_secret_value(
            db,
            project_id=project_id,
            name=credential_service.data_robot_token_secret_name(new_row.id),
            plaintext=plain,
        )
    await db.commit()
    await db.refresh(new_row)
    return new_row
