"""回归数据 Excel 批量导入（自源项目 data_import/excel_importer.py 异步移植）。

导入失败不回滚已成功行；每行独立记录结果（success/failed/skipped + 原因）。
"""
from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import (
    AutomationRegressionData,
    AutomationRegressionEnvironment,
    AutomationRegressionImport,
)
from app.modules.regression.services import artifact_service
from . import credential_service

TEMPLATE_HEADERS = [
    "环境", "类型", "验证方式", "文件格式", "智能体", "对话流", "用户名",
    "Robot ID", "Robot Key", "Robot Token", "Flow UUID", "Question", "租户名称",
]

TEMPLATE_SAMPLE_ROW = [
    "测试环境", "智能体", "query输入", "", "示例智能体", "",
    "shizhen.sheng@brgroup.com", "", "your_robot_key", "your_robot_token",
    "", "广州旅游景点", "",
]

FIELD_ALIASES: dict[str, list[str]] = {
    "environment": ["环境", "环境名称", "environment"],
    "data_type": ["类型", "data_type", "类型名称"],
    "verification_method": ["验证方式", "verification_method", "验证方法"],
    "file_format": ["文件格式", "file_format", "格式"],
    "agent": ["智能体", "agent", "任务名称", "task_name", "任务名"],
    "workflow_name": ["对话流", "workflow_name", "workflow name"],
    "username": ["用户名", "username", "用户"],
    "robot_id": ["robot id", "robot_id", "robotid"],
    "robot_key": ["robot key", "robot_key", "robotkey"],
    "robot_token": ["robot token", "robot_token", "robottoken"],
    "flow_uuid": ["flow uuid", "flow_uuid", "flowuuid"],
    "questions": ["question", "questions", "验证 query", "verify_query", "验证query", "query"],
    "tenant_name": ["租户名称", "tenant_name", "租户"],
}

DATA_TYPE_MAP = {
    "agent": "agent", "智能体": "agent",
    "workflow": "workflow", "对话流": "workflow",
}

VERIFICATION_METHOD_MAP = {
    "query_input": "query_input", "query输入": "query_input", "query 输入": "query_input",
    "upload_image": "upload_image", "上传文件": "upload_image", "上传图片": "upload_image",
}

FILE_FORMAT_MAP = {
    "image": "image", "图片": "image",
    "audio": "audio", "音频": "audio",
}


def _normalize_header(value: Any) -> str:
    return str(value or "").strip().lower().replace("_", " ")


def _build_header_index(headers: list[Any]) -> dict[str, int]:
    normalized = {_normalize_header(h): idx for idx, h in enumerate(headers) if h is not None}
    index: dict[str, int] = {}
    for field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            key = _normalize_header(alias)
            if key in normalized:
                index[field] = normalized[key]
                break
    return index


def _cell(row: tuple[Any, ...], index: dict[str, int], field: str) -> str:
    col = index.get(field)
    if col is None or col >= len(row):
        return ""
    value = row[col]
    if value is None:
        return ""
    return str(value).strip()


def _is_empty_row(row: tuple[Any, ...]) -> bool:
    return not any(cell is not None and str(cell).strip() for cell in row)


def _parse_data_type(raw: str) -> str | None:
    key = raw.strip()
    if not key:
        return None
    return DATA_TYPE_MAP.get(key) or DATA_TYPE_MAP.get(key.lower())


def _parse_verification_method(raw: str) -> str | None:
    key = raw.strip()
    if not key:
        return None
    normalized = key.lower().replace(" ", "")
    for candidate, value in VERIFICATION_METHOD_MAP.items():
        if candidate.replace(" ", "").lower() == normalized or candidate == key:
            return value
    return VERIFICATION_METHOD_MAP.get(key)


def _parse_file_format(raw: str) -> str:
    key = raw.strip()
    if not key:
        return ""
    return FILE_FORMAT_MAP.get(key) or FILE_FORMAT_MAP.get(key.lower(), "")


def _parse_questions(raw: str) -> list[str]:
    text = (raw or "").strip()
    if not text:
        return [""]
    parts = [part.strip() for part in text.replace("\n", ";").split(";") if part.strip()]
    return parts or [""]


def build_import_template_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "回归数据"
    ws.append(TEMPLATE_HEADERS)
    ws.append(TEMPLATE_SAMPLE_ROW)
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _dedupe_key(environment_id: int, data_type: str, verification_method: str, agent: str, workflow_name: str = "") -> tuple:
    """去重键：对话流类型额外加入 workflow_name 作为区分维度。"""
    if data_type == "workflow":
        return (environment_id, data_type, verification_method, agent, workflow_name)
    return (environment_id, data_type, verification_method, agent)


def _format_errors(errors: dict) -> str:
    parts: list[str] = []
    for field, messages in errors.items():
        if isinstance(messages, (list, tuple)):
            parts.append(f"{field}: {'; '.join(str(item) for item in messages)}")
        else:
            parts.append(f"{field}: {messages}")
    return "; ".join(parts) or "校验失败"


async def _resolve_environment(
    db: AsyncSession, project_id: int, name: str, cache: dict[str, AutomationRegressionEnvironment | None]
) -> AutomationRegressionEnvironment | None:
    key = (name or "").strip()
    if not key:
        return None
    if key in cache:
        return cache[key]
    env = (
        await db.execute(
            select(AutomationRegressionEnvironment).where(
                AutomationRegressionEnvironment.project_id == project_id,
                AutomationRegressionEnvironment.name == key,
            )
        )
    ).scalars().first()
    cache[key] = env
    return env


async def import_regression_data_from_excel(
    db: AsyncSession,
    *,
    project_id: int,
    file_bytes: bytes,
    file_name: str,
    created_by: int | None,
) -> AutomationRegressionImport:
    """解析 Excel 并逐行创建回归数据，返回一条导入历史记录（含逐行明细）。"""
    wb = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))

    if not rows:
        return await _finish_import(
            db, project_id, file_name, created_by,
            total_count=0, success_count=0, failed_count=1, skipped_count=0,
            details=[{"row": 0, "status": "failed", "message": "Excel 文件为空"}],
            source_bytes=file_bytes,
        )

    header_index = _build_header_index(list(rows[0]))
    required_fields = ["environment", "data_type", "verification_method", "agent"]
    missing = [field for field in required_fields if field not in header_index]
    if missing:
        label_map = {
            "environment": "环境", "data_type": "类型",
            "verification_method": "验证方式", "agent": "智能体",
        }
        missing_labels = "、".join(label_map.get(field, field) for field in missing)
        return await _finish_import(
            db, project_id, file_name, created_by,
            total_count=0, success_count=0, failed_count=1, skipped_count=0,
            details=[{"row": 1, "status": "failed", "message": f"缺少必填列: {missing_labels}"}],
            source_bytes=file_bytes,
        )

    env_cache: dict[str, AutomationRegressionEnvironment | None] = {}
    existing_rows = (
        await db.execute(
            select(
                AutomationRegressionData.environment_id,
                AutomationRegressionData.data_type,
                AutomationRegressionData.verification_method,
                AutomationRegressionData.agent,
                AutomationRegressionData.workflow_name,
            ).where(AutomationRegressionData.project_id == project_id)
        )
    ).all()
    existing_keys = {
        _dedupe_key(row.environment_id, row.data_type, row.verification_method, row.agent, row.workflow_name or "")
        for row in existing_rows
    }
    batch_seen: set[tuple] = set()

    details: list[dict[str, Any]] = []
    success_count = 0
    failed_count = 0
    skipped_count = 0
    total_count = 0

    for row_number, row in enumerate(rows[1:], start=2):
        if _is_empty_row(row):
            continue
        total_count += 1
        row_tuple = tuple(row)

        environment_name = _cell(row_tuple, header_index, "environment")
        data_type_raw = _cell(row_tuple, header_index, "data_type")
        verification_raw = _cell(row_tuple, header_index, "verification_method")
        agent = _cell(row_tuple, header_index, "agent")

        data_type = _parse_data_type(data_type_raw)
        verification_method = _parse_verification_method(verification_raw)
        environment = await _resolve_environment(db, project_id, environment_name, env_cache)

        if not environment:
            failed_count += 1
            details.append({
                "row": row_number, "status": "failed", "agent": agent,
                "message": f"环境不存在: {environment_name or '空'}",
            })
            continue
        if not data_type:
            failed_count += 1
            details.append({
                "row": row_number, "status": "failed", "agent": agent,
                "message": f"类型无效: {data_type_raw or '空'}",
            })
            continue
        if not verification_method:
            failed_count += 1
            details.append({
                "row": row_number, "status": "failed", "agent": agent,
                "message": f"验证方式无效: {verification_raw or '空'}",
            })
            continue
        if not agent:
            failed_count += 1
            details.append({
                "row": row_number, "status": "failed",
                "message": "智能体为空",
            })
            continue

        workflow_name = _cell(row_tuple, header_index, "workflow_name")
        dedupe = _dedupe_key(environment.id, data_type, verification_method, agent, workflow_name)
        if dedupe in existing_keys or dedupe in batch_seen:
            skipped_count += 1
            details.append({
                "row": row_number, "status": "skipped", "agent": agent,
                "message": "重复数据已跳过（环境+类型+验证方式+智能体" + ("+对话流" if data_type == "workflow" else "") + "）",
            })
            batch_seen.add(dedupe)
            continue

        file_format = _parse_file_format(_cell(row_tuple, header_index, "file_format"))
        questions = _parse_questions(_cell(row_tuple, header_index, "questions"))

        # 条件校验与源 RegressionDataSerializer 保持等价
        if data_type == "workflow" and not _cell(row_tuple, header_index, "flow_uuid"):
            failed_count += 1
            details.append({
                "row": row_number, "status": "failed", "agent": agent,
                "message": "flow_uuid: 对话流数据必须配置 Flow UUID",
            })
            continue
        if verification_method == "upload_image" and not file_format:
            failed_count += 1
            details.append({
                "row": row_number, "status": "failed", "agent": agent,
                "message": "file_format: 上传文件验证必须配置文件格式",
            })
            continue

        try:
            data_row = AutomationRegressionData(
                project_id=project_id,
                environment_id=environment.id,
                name="",
                data_type=data_type,
                verification_method=verification_method,
                file_format=file_format,
                agent=agent,
                workflow_name=workflow_name,
                username=_cell(row_tuple, header_index, "username"),
                robot_id=_cell(row_tuple, header_index, "robot_id"),
                questions=questions,
                flow_uuid=_cell(row_tuple, header_index, "flow_uuid"),
                tenant_name=_cell(row_tuple, header_index, "tenant_name"),
                is_enabled=True,
                created_by=created_by,
            )
            db.add(data_row)
            await db.flush()

            robot_key = _cell(row_tuple, header_index, "robot_key")
            robot_token = _cell(row_tuple, header_index, "robot_token")
            if robot_key:
                data_row.robot_key_secret_id = await credential_service.upsert_secret_value(
                    db,
                    project_id=project_id,
                    name=credential_service.data_robot_key_secret_name(data_row.id),
                    plaintext=robot_key,
                )
            if robot_token:
                data_row.robot_token_secret_id = await credential_service.upsert_secret_value(
                    db,
                    project_id=project_id,
                    name=credential_service.data_robot_token_secret_name(data_row.id),
                    plaintext=robot_token,
                )
        except Exception as exc:
            failed_count += 1
            details.append({
                "row": row_number, "status": "failed", "agent": agent,
                "message": str(exc),
            })
            continue

        existing_keys.add(dedupe)
        batch_seen.add(dedupe)
        success_count += 1
        details.append({
            "row": row_number, "status": "success", "agent": agent,
            "data_id": data_row.id, "message": "导入成功",
        })

    return await _finish_import(
        db, project_id, file_name, created_by,
        total_count=total_count,
        success_count=success_count,
        failed_count=failed_count,
        skipped_count=skipped_count,
        details=details,
        source_bytes=file_bytes,
    )


async def _finish_import(
    db: AsyncSession,
    project_id: int,
    file_name: str,
    created_by: int | None,
    *,
    total_count: int,
    success_count: int,
    failed_count: int,
    skipped_count: int,
    details: list[dict[str, Any]],
    source_bytes: bytes,
) -> AutomationRegressionImport:
    """创建导入历史记录，保存源文件到工作区。"""
    record = AutomationRegressionImport(
        project_id=project_id,
        file_name=file_name,
        file_path="",
        status="done",
        total_count=total_count,
        success_count=success_count,
        failed_count=failed_count,
        skipped_count=skipped_count,
        details=details,
        created_by=created_by,
    )
    db.add(record)
    await db.flush()

    storage = artifact_service.ensure_directory(
        artifact_service.import_storage_dir(settings.workspace_dir, project_id, record.id)
    )
    source_path = storage / "source.xlsx"
    artifact_service.write_bytes(source_path, source_bytes)
    record.file_path = str(source_path)

    from datetime import UTC, datetime
    record.finished_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(record)
    return record
