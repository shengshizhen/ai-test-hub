from __future__ import annotations

import asyncio
import json
import logging
import math
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import session as db_session
from app.services.time_utils import beijing_now_naive
from app.db.models import SkillInvocation, SkillInvocationAttemptCounter

logger = logging.getLogger(__name__)

_REDACTED = "[REDACTED]"
_ERROR_MESSAGE_UNAVAILABLE = "<error message unavailable>"
_SENSITIVE_KEY_PARTS = (
    "authorization",
    "cookie",
    "token",
    "secret",
    "password",
    "api_key",
    "credential",
)
_BLOCKED_CONTENT_KEY_PARTS = (
    "body",
    "content",
    "conversation",
    "html",
    "message",
    "payload",
    "prompt",
    "raw_output",
    "request",
    "response",
    "transcript",
)
_ALLOWED_METADATA_KEYS = frozenset(
    {
        "artifact_id",
        "artifact_ids",
        "attachment_id",
        "attachment_ids",
        "attempt_no",
        "case_id",
        "count",
        "details",
        "duration_ms",
        "file_name",
        "file_names",
        "filename",
        "filenames",
        "format",
        "input_count",
        "model_name",
        "nested",
        "node_id",
        "node_run_id",
        "operation",
        "output_count",
        "parent_invocation_id",
        "pipeline_run_id",
        "project_id",
        "reason",
        "requirement_id",
        "result_count",
        "run_id",
        "scenario_id",
        "session_id",
        "skill_name",
        "source_module",
        "status",
        "summary",
        "tool_name",
        "type",
        "user_id",
    }
)
_ERROR_MESSAGE_LIMIT = 2000
_METADATA_MAX_BYTES = 4096
_METADATA_MAX_DEPTH = 4
_METADATA_MAX_ITEMS = 32
_METADATA_MAX_LIST_ITEMS = 20
_METADATA_MAX_STRING_LENGTH = 256
_ATTEMPT_ALLOCATION_RETRIES = 8
_RETRYABLE_MYSQL_ERROR_CODES = frozenset({1205, 1213})
_RETRYABLE_OPERATIONAL_ERROR_TEXT = (
    "locked",
    "deadlock",
    "lock wait timeout exceeded",
)
_DROP = object()
_SENSITIVE_KEY_PATTERN = (
    r"authorization|cookie|api[_-]?key|"
    r"[a-z0-9_-]*(?:token|secret|password|credential)[a-z0-9_-]*"
)

_SENSITIVE_ERROR_PATTERN = re.compile(
    rf"\b({_SENSITIVE_KEY_PATTERN})(\s*[:=]\s*)[^,;\r\n]*",
    re.IGNORECASE,
)
_JSON_UNICODE_ESCAPE_PATTERN = re.compile(r"\\u([0-9a-fA-F]{4})")
_MULTI_ESCAPED_QUOTE_PATTERN = re.compile(r"\\{2,}(?=[\"'])")
_BLOCK_COMMENT_PATTERN = re.compile(r"/\*.*?\*/", re.DOTALL)


@dataclass(frozen=True)
class SkillInvocationContext:
    project_id: int
    skill_name: str
    skill_source: str
    caller_type: str
    invocation_kind: str
    source_module: str
    user_id: int | None = None
    session_id: int | None = None
    requirement_id: int | None = None
    pipeline_run_id: int | None = None
    node_run_id: int | None = None
    business_key: str | None = None
    attempt_no: int = 1
    parent_invocation_id: str | None = None
    skill_version: str | None = None
    metadata: dict[str, Any] | None = None


def _utcnow() -> datetime:
    return beijing_now_naive()


def _normalize_key(key: Any) -> str:
    return str(key).strip().lower().replace("-", "_")


def _is_sensitive_key(key: Any) -> bool:
    normalized = _normalize_key(key)
    return any(part in normalized for part in _SENSITIVE_KEY_PARTS)


def _is_blocked_content_key(key: Any) -> bool:
    normalized = _normalize_key(key)
    return any(part in normalized for part in _BLOCKED_CONTENT_KEY_PARTS)


def _quote_token_at(value: str, index: int) -> str | None:
    if value.startswith(r'\"', index):
        return r'\"'
    if index < len(value) and value[index] in {"'", '"'}:
        return value[index]
    return None


def _find_quoted_end(value: str, start: int, quote_token: str) -> int | None:
    quote_character = quote_token[-1]
    for index in range(start, len(value)):
        if value[index] != quote_character:
            continue
        backslash_count = 0
        cursor = index - 1
        while cursor >= start and value[cursor] == "\\":
            backslash_count += 1
            cursor -= 1
        if quote_token == r'\"':
            if backslash_count == 1:
                return index - 1
        elif backslash_count % 2 == 0:
            return index
    return None


def _find_unquoted_value_end(value: str, start: int) -> int:
    depth = 0
    index = start
    while index < len(value):
        quote_token = _quote_token_at(value, index)
        if quote_token is not None:
            quoted_end = _find_quoted_end(
                value,
                index + len(quote_token),
                quote_token,
            )
            if quoted_end is None:
                return len(value)
            index = quoted_end + len(quote_token)
            continue
        character = value[index]
        if character in "[{(":
            depth += 1
        elif character in "]})":
            if depth == 0:
                return index
            depth -= 1
        elif depth == 0 and character in {",", ";", "\r", "\n"}:
            return index
        index += 1
    return len(value)


def _sanitize_quoted_sensitive_values(value: str) -> str:
    output: list[str] = []
    cursor = 0
    index = 0
    while index < len(value):
        key_quote = _quote_token_at(value, index)
        if key_quote is None:
            index += 1
            continue
        key_start = index + len(key_quote)
        key_end = _find_quoted_end(value, key_start, key_quote)
        if key_end is None:
            index += len(key_quote)
            continue
        separator = key_end + len(key_quote)
        while separator < len(value) and value[separator].isspace():
            separator += 1
        if separator >= len(value) or value[separator] != ":":
            index = key_end + len(key_quote)
            continue
        key = value[key_start:key_end]
        sensitive_key = _is_sensitive_key(key)
        value_quote_start = separator + 1
        while value_quote_start < len(value) and value[value_quote_start].isspace():
            value_quote_start += 1
        value_quote = _quote_token_at(value, value_quote_start)
        if value_quote is None:
            if sensitive_key:
                value_end = _find_unquoted_value_end(value, value_quote_start)
                output.append(value[cursor:value_quote_start])
                output.append(f"{key_quote}{_REDACTED}{key_quote}")
                cursor = value_end
                index = value_end
                continue
            index = value_quote_start + 1
            continue
        value_start = value_quote_start + len(value_quote)
        value_end = _find_quoted_end(value, value_start, value_quote)
        if value_end is None:
            if sensitive_key:
                output.append(value[cursor:value_start])
                output.append(_REDACTED)
                output.append(value_quote)
                cursor = len(value)
                index = len(value)
                continue
            index = value_start
            continue
        if sensitive_key:
            output.append(value[cursor:value_start])
            output.append(_REDACTED)
            output.append(value[value_end:value_end + len(value_quote)])
            cursor = value_end + len(value_quote)
            index = cursor
            continue
        index = value_end + len(value_quote)
    output.append(value[cursor:])
    return "".join(output)


def _normalize_obfuscated_text(value: str) -> str:
    normalized = _JSON_UNICODE_ESCAPE_PATTERN.sub(
        lambda match: chr(int(match.group(1), 16)),
        value,
    )
    normalized = _MULTI_ESCAPED_QUOTE_PATTERN.sub("", normalized)
    return _BLOCK_COMMENT_PATTERN.sub("", normalized)


def _contains_obfuscated_sensitive_mapping(value: str) -> bool:
    sanitized = _sanitize_quoted_sensitive_values(value)
    normalized = _normalize_obfuscated_text(value)
    normalized_sanitized = _sanitize_quoted_sensitive_values(normalized)
    return (
        normalized != value
        and normalized_sanitized != _normalize_obfuscated_text(sanitized)
    )


def _sanitize_text(value: str, limit: int) -> str:
    if _contains_obfuscated_sensitive_mapping(value):
        return _REDACTED
    sanitized = _sanitize_quoted_sensitive_values(value)
    sanitized = _SENSITIVE_ERROR_PATTERN.sub(
        lambda match: f"{match.group(1)}{match.group(2)}{_REDACTED}",
        sanitized,
    )
    return sanitized[:limit]


def _sanitize_value(value: Any, depth: int) -> Any:
    if depth > _METADATA_MAX_DEPTH:
        return _DROP
    if isinstance(value, dict):
        return _sanitize_mapping(value, depth)
    if isinstance(value, (list, tuple)):
        sanitized_items = []
        for item in value[:_METADATA_MAX_LIST_ITEMS]:
            sanitized = _sanitize_value(item, depth + 1)
            if sanitized is not _DROP:
                sanitized_items.append(sanitized)
        return sanitized_items
    if isinstance(value, str):
        return _sanitize_text(value, _METADATA_MAX_STRING_LENGTH)
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    return _DROP


def _sanitize_mapping(value: dict[Any, Any], depth: int) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for key, item in value.items():
        if len(sanitized) >= _METADATA_MAX_ITEMS:
            break
        output_key = str(key)
        normalized = _normalize_key(key)
        if _is_sensitive_key(key):
            sanitized[output_key] = _REDACTED
            continue
        if (
            _is_blocked_content_key(key)
            or normalized not in _ALLOWED_METADATA_KEYS
        ):
            continue
        sanitized_item = _sanitize_value(item, depth + 1)
        if sanitized_item is not _DROP:
            sanitized[output_key] = sanitized_item
    return sanitized


def _metadata_size(metadata: dict[str, Any]) -> int:
    return len(
        json.dumps(metadata, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    )


def _sanitize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(metadata, dict) or not metadata:
        return {}
    candidate = _sanitize_mapping(metadata, 0)
    bounded: dict[str, Any] = {}
    for key, value in candidate.items():
        trial = {**bounded, key: value}
        if _metadata_size(trial) <= _METADATA_MAX_BYTES:
            bounded[key] = value
    return bounded


def _sanitize_error_message(message: str) -> str:
    return _sanitize_text(message, _ERROR_MESSAGE_LIMIT)


def _safe_error_message(error: BaseException) -> str:
    try:
        return str(error)
    except BaseException:
        return _ERROR_MESSAGE_UNAVAILABLE


def _duration_ms(started_at: datetime | None, finished_at: datetime) -> int | None:
    if started_at is None:
        return None
    return max(0, int((finished_at - started_at).total_seconds() * 1000))


async def start_invocation(context: SkillInvocationContext) -> str:
    invocation_id = uuid4().hex
    try:
        async with db_session.SessionLocal() as db:
            db.add(
                SkillInvocation(
                    invocation_id=invocation_id,
                    project_id=context.project_id,
                    skill_name=context.skill_name,
                    skill_version=context.skill_version,
                    skill_source=context.skill_source,
                    caller_type=context.caller_type,
                    invocation_kind=context.invocation_kind,
                    source_module=context.source_module,
                    user_id=context.user_id,
                    session_id=context.session_id,
                    requirement_id=context.requirement_id,
                    pipeline_run_id=context.pipeline_run_id,
                    node_run_id=context.node_run_id,
                    business_key=context.business_key,
                    attempt_no=context.attempt_no,
                    parent_invocation_id=context.parent_invocation_id,
                    metadata_json=_sanitize_metadata(context.metadata),
                )
            )
            await db.commit()
    except Exception:
        logger.exception("Failed to persist Skill invocation start")
    return invocation_id


async def _finish_invocation(
    invocation_id: str,
    status: str,
    *,
    metadata: dict[str, Any] | None = None,
    error_type: str | None = None,
    error_message: str | None = None,
) -> None:
    try:
        async with db_session.SessionLocal() as db:
            result = await db.execute(
                select(SkillInvocation).where(
                    SkillInvocation.invocation_id == invocation_id,
                    SkillInvocation.status == "started",
                )
            )
            invocation = result.scalar_one_or_none()
            if invocation is None:
                return

            finished_at = await db.scalar(select(func.now())) or _utcnow()
            merged_metadata = dict(invocation.metadata_json or {})
            merged_metadata.update(_sanitize_metadata(metadata))
            await db.execute(
                update(SkillInvocation)
                .where(
                    SkillInvocation.invocation_id == invocation_id,
                    SkillInvocation.status == "started",
                )
                .values(
                    status=status,
                    finished_at=finished_at,
                    duration_ms=_duration_ms(invocation.started_at, finished_at),
                    error_type=error_type,
                    error_message=(
                        _sanitize_error_message(error_message)
                        if error_message is not None
                        else None
                    ),
                    metadata_json=_sanitize_metadata(merged_metadata),
                )
            )
            await db.commit()
    except Exception:
        logger.exception("Failed to persist Skill invocation finish")


async def finish_success(
    invocation_id: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    await _finish_invocation(invocation_id, "succeeded", metadata=metadata)


async def finish_failure(invocation_id: str, error: BaseException) -> None:
    await _finish_invocation(
        invocation_id,
        "failed",
        error_type=type(error).__name__,
        error_message=_safe_error_message(error),
    )


async def finish_cancelled(invocation_id: str, reason: str) -> None:
    await _finish_invocation(
        invocation_id,
        "cancelled",
        error_type="Cancelled",
        error_message=reason,
    )


async def run_tracked_internal_skill(
    context: SkillInvocationContext,
    operation,
) -> Any:
    """Run a synchronous internal-skill operation with best-effort recording.

    Recording is by design side-effect-free for the caller: a persistence
    failure is logged inside start/finish and never escapes. The operation
    runs in a worker thread so blocking subprocess calls do not stall the
    event loop, and its result or exception is returned/raised unchanged.
    """
    invocation_id = await start_invocation(context)
    try:
        result = await asyncio.to_thread(operation)
    except asyncio.CancelledError as exc:
        await finish_cancelled(invocation_id, str(exc) or "cancelled")
        raise
    except Exception as exc:
        await finish_failure(invocation_id, exc)
        raise
    await finish_success(invocation_id)
    return result


async def _allocate_attempt(
    db: AsyncSession,
    project_id: int,
    business_key: str,
) -> int:
    dialect_name = db.get_bind().dialect.name
    if dialect_name == "sqlite":
        await db.execute(text("BEGIN IMMEDIATE"))

    counter_query = select(SkillInvocationAttemptCounter).where(
        SkillInvocationAttemptCounter.project_id == project_id,
        SkillInvocationAttemptCounter.business_key == business_key,
    )
    if dialect_name == "mysql":
        counter_query = counter_query.with_for_update()
    counter_result = await db.execute(counter_query)
    counter = counter_result.scalar_one_or_none()

    max_result = await db.execute(
        select(func.max(SkillInvocation.attempt_no)).where(
            SkillInvocation.project_id == project_id,
            SkillInvocation.business_key == business_key,
        )
    )
    minimum_attempt_no = int(max_result.scalar_one_or_none() or 0) + 1

    if counter is not None:
        attempt_no = max(counter.next_attempt_no, minimum_attempt_no)
        counter.next_attempt_no = attempt_no + 1
    else:
        attempt_no = minimum_attempt_no
        db.add(
            SkillInvocationAttemptCounter(
                project_id=project_id,
                business_key=business_key,
                next_attempt_no=attempt_no + 1,
            )
        )

    await db.commit()
    return attempt_no


def _is_retryable_operational_error(error: OperationalError) -> bool:
    original_error = getattr(error, "orig", None)
    original_args = getattr(original_error, "args", ())
    if original_args and original_args[0] in _RETRYABLE_MYSQL_ERROR_CODES:
        return True

    error_text = _safe_error_message(error).lower()
    return any(
        retryable_text in error_text
        for retryable_text in _RETRYABLE_OPERATIONAL_ERROR_TEXT
    )


async def next_attempt_no(project_id: int, business_key: str) -> int:
    for retry_no in range(_ATTEMPT_ALLOCATION_RETRIES):
        try:
            async with db_session.SessionLocal() as db:
                return await _allocate_attempt(db, project_id, business_key)
        except IntegrityError:
            await asyncio.sleep(0.01 * (retry_no + 1))
        except OperationalError as error:
            if not _is_retryable_operational_error(error):
                logger.exception("Failed to allocate Skill invocation attempt")
                return 1
            await asyncio.sleep(0.01 * (retry_no + 1))
        except Exception:
            logger.exception("Failed to allocate Skill invocation attempt")
            return 1

    logger.error("Exhausted retries allocating Skill invocation attempt")
    return 1
