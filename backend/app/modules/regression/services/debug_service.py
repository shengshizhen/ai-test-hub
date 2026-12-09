"""回归数据单条调试执行：按 api_type 分发到异步 runner，结果先脱敏再落库。"""
from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationRegressionData, AutomationRegressionEnvironment
from ..context import RegressionDataContext
from ..enums import (
    API_TYPE_INTERNAL_API,
    API_TYPE_OFFLINE_TASK,
    API_TYPE_OPENAPI,
    API_TYPE_SHARE_PAGE,
    DATA_TYPE_SHARE_PAGE,
    is_workflow_upload_config,
    resolve_api_types,
)
from ..runners import (
    internal_upload_runner,
    offline_upload_runner,
    share_page_query_runner,
    ws_query_runner,
    ws_workflow_query_runner,
)
from ..runners.constants import ITEM_EXECUTION_TIMEOUT, OFFLINE_TASK_ITEM_EXECUTION_TIMEOUT
from ..runners.questions import get_effective_questions
from ..runners.segment_code import generate_random_segment_code
from ..runners.assertion import assert_answer
from . import credential_service, redaction
from .storage import strip_raw_messages

logger = logging.getLogger(__name__)

AGENT_DATA_TYPE = "agent"
WORKFLOW_DATA_TYPE = "workflow"
QUERY_VERIFICATION_METHOD = "query_input"
UPLOAD_IMAGE_VERIFICATION_METHOD = "upload_image"


async def _build_context(
    db: AsyncSession,
    data_row: AutomationRegressionData,
    environment: AutomationRegressionEnvironment,
) -> RegressionDataContext:
    """构建运行时上下文；robot_key / robot_token 在此 JIT 解密，仅存于内存。"""
    return RegressionDataContext(
        id=data_row.id,
        project_id=data_row.project_id,
        environment_id=environment.id,
        environment_name=environment.name or "",
        data_type=data_row.data_type,
        verification_method=data_row.verification_method,
        file_format=data_row.file_format or "",
        agent=data_row.agent,
        workflow_name=data_row.workflow_name or "",
        username=data_row.username or "",
        robot_id=data_row.robot_id or "",
        flow_uuid=data_row.flow_uuid or "",
        tenant_name=data_row.tenant_name or "",
        questions=list(data_row.questions or []),
        expected_answers=list(data_row.expected_answers or []),
        robot_key=await credential_service.decrypt(db, data_row.robot_key_secret_id),
        robot_token=await credential_service.decrypt(db, data_row.robot_token_secret_id),
    )


async def _run_query_verification_for_questions(ctx, ws_url, auth_token, executor) -> tuple[bool, str, dict]:
    questions = get_effective_questions(ctx)
    if not questions:
        return False, "未配置 Question", {}

    expected_answers = list(getattr(ctx, "expected_answers", []) or [])
    llm_client = await _get_default_llm_client(ctx)

    question_results: list[dict[str, Any]] = []
    segment_code = generate_random_segment_code()
    question_count = len(questions)
    for index, question in enumerate(questions, start=1):
        passed, reason, result_data = await executor(
            ws_url,
            ctx,
            auth_token=auth_token,
            question=question,
            segment_code=segment_code,
            question_index=index,
            question_count=question_count,
        )

        question_entry: dict[str, Any] = {
            "index": index,
            "question": question,
            "passed": passed,
            "reason": reason,
            "result": result_data,
            "assertions": [],
        }

        # 结构验证通过后 → 有 expected_answer 时跑内容断言
        if passed and index <= len(expected_answers):
            expected = expected_answers[index - 1]
            if expected and expected.strip():
                actual_answer = _extract_answer_text(result_data)
                if actual_answer:
                    assertion = await assert_answer(
                        question=question,
                        expected_answer=expected,
                        actual_answer=actual_answer,
                        llm_client=llm_client,
                    )
                    question_entry["assertions"].append(assertion.to_dict())
                    if not assertion.passed:
                        passed = False
                        reason = (
                            f"内容断言: {assertion.operator} 失败 — "
                            f"期望=\"{expected[:60]}\" 实际=\"{actual_answer[:60]}\""
                        )

        question_entry["passed"] = passed
        question_entry["reason"] = reason
        question_results.append(question_entry)

        if not passed:
            return False, f"Question {index} 验证失败: {reason}", {"questions": question_results}

    return True, "", {"questions": question_results}


def _extract_answer_text(result_data: dict) -> str | None:
    """从 runner 返回的 result_data 中提取最终 answer 文本。

    兼容三种形态：``data.answer``（智能体逐字流）、
    ``data.data.output.variables.last_response`` / ``data.output.variables.last_response``
    （对话流真实业务答案），以及 ``data.last_response``。
    """
    final = result_data.get("final_response") or {}
    payload = final.get("data") or {}
    if not isinstance(payload, dict):
        return None

    # 对话流：data.data 双层与单层 data 都要覆盖
    nested = payload.get("data")
    payloads = [nested, payload] if isinstance(nested, dict) else [payload]
    for item in payloads:
        direct = item.get("last_response")
        if isinstance(direct, str) and direct.strip():
            return direct
        output = item.get("output")
        variables = output.get("variables") if isinstance(output, dict) else None
        if isinstance(variables, dict):
            value = variables.get("last_response")
            if isinstance(value, str) and value.strip():
                return value

    answer = payload.get("answer")
    if isinstance(answer, str) and answer.strip():
        return answer
    return None


async def _get_default_llm_client(ctx) -> Any:
    """获取系统默认模型供应商的客户端，用于 AI 判定。

    如果当前项目没有配置默认模型，返回 None（跳过 AI 判定）。
    """
    try:
        from app.db.session import SessionLocal
        from app.services import model_repository
        from app.services.provider import _OpenAICompatClient, _AnthropicClient

        project_id = ctx.project_id
        if not project_id:
            return None
        async with SessionLocal() as db:
            cfg = await model_repository.get_default(db, project_id)
        if cfg is None:
            return None
        if cfg.provider in ("openai", "openai-compatible"):
            return _OpenAICompatClient(cfg)
        if cfg.provider == "anthropic":
            return _AnthropicClient(cfg)
        return None
    except Exception as exc:
        logger.warning("获取默认 LLM 客户端失败: %s", exc)
        return None


async def _run_agent_query_verification(ctx, ws_url, _http_url, _rows, auth_token) -> tuple[bool, str, dict]:
    return await _run_query_verification_for_questions(
        ctx, ws_url, auth_token, ws_query_runner.execute_query_input_verification
    )


async def _run_workflow_query_verification(ctx, ws_url, _http_url, _rows, auth_token) -> tuple[bool, str, dict]:
    return await _run_query_verification_for_questions(
        ctx, ws_url, auth_token, ws_workflow_query_runner.execute_workflow_query_input_verification
    )


async def _run_upload_image_verification(ctx, _ws_url, http_url, rows, auth_token) -> tuple[bool, str, dict]:
    return await offline_upload_runner.execute_upload_image_verification(
        http_url, ctx, rows, auth_token=auth_token
    )


async def _run_internal_api_upload_verification(ctx, ws_url, http_url, _rows, auth_token) -> tuple[bool, str, dict]:
    return await internal_upload_runner.execute_internal_api_upload_verification(
        ws_url, http_url, ctx, auth_token=auth_token
    )


async def _run_share_page_query_verification(ctx, ws_url, http_url, _rows, auth_token) -> tuple[bool, str, dict]:
    """分享页 + query 输入：业务 HTTP 初始化（owner_robot_id/segment_code/user_code/页面），
    再开一条 WS 逐 question 发问并断言。"""
    questions = get_effective_questions(ctx)
    if not questions:
        return False, "未配置 Question", {}

    result_data: dict[str, Any] = {
        "share_page_url": share_page_query_runner.build_share_page_url(http_url, ctx),
        "business": {},
    }

    ok, reason, identity = await share_page_query_runner._resolve_share_identity(http_url, ctx)
    # 真实页面流程调用的业务接口（get_shared_web_conversation 不需要）
    result_data["business"]["identity"] = [
        {"name": "get_robot_by_secret_id", **identity.get("get_robot_by_secret_id", {})},
        {"name": "get_conversation_segment_code_share", **identity.get("get_conversation_segment_code_share", {})},
        {"name": "get_conversation_segment_list_share", **identity.get("get_conversation_segment_list_share", {})},
    ]
    result_data["business"]["owner_robot_id"] = identity.get("owner_robot_id")
    result_data["business"]["segment_source"] = identity.get("segment_source")
    if not ok:
        return False, reason, result_data

    # 分享页可达性为参考信息，不作为业务断言（业务断言以三个接口的 code==000000 为准）
    _page_ok, _page_reason, page_info = await share_page_query_runner._check_share_page(http_url, ctx)
    result_data["business"]["share_page"] = page_info

    username = (ctx.username or "").strip() or identity.get("user_code") or ""
    passed, reason, ws_result = await share_page_query_runner.execute_share_page_query_input_verification(
        ws_url,
        ctx,
        segment_code=identity["segment_code"],
        owner_robot_id=identity["owner_robot_id"],
        username=username,
        questions=questions,
        auth_token=auth_token,
    )
    result_data.update(ws_result)
    return passed, reason, result_data


async def _run_workflow_internal_api_query(ctx, ws_url, _http_url, _rows, auth_token) -> tuple[bool, str, dict]:
    """对话流 + query输入 + 业务接口：连接 dialog_v1 并验证响应（不要求 questions）。"""
    return await internal_upload_runner.execute_internal_api_upload_verification(
        ws_url, ws_url, ctx, auth_token=auth_token
    )


def get_execution_handler(ctx, api_type: str):
    workflow_upload = is_workflow_upload_config(
        data_type=ctx.data_type, verification_method=ctx.verification_method
    )
    if api_type == API_TYPE_OFFLINE_TASK:
        return _run_upload_image_verification if workflow_upload else None
    if api_type == API_TYPE_INTERNAL_API:
        if workflow_upload:
            return _run_internal_api_upload_verification
        # 对话流 + query输入 + 业务接口：不要求 questions
        if (
            ctx.data_type == WORKFLOW_DATA_TYPE
            and ctx.verification_method == QUERY_VERIFICATION_METHOD
        ):
            return _run_workflow_internal_api_query
        return None
    if api_type == API_TYPE_SHARE_PAGE:
        return (
            _run_share_page_query_verification
            if ctx.data_type == DATA_TYPE_SHARE_PAGE
            and ctx.verification_method == QUERY_VERIFICATION_METHOD
            else None
        )
    if api_type != API_TYPE_OPENAPI:
        return None

    handlers: dict[tuple[str, str], Any] = {
        (AGENT_DATA_TYPE, QUERY_VERIFICATION_METHOD): _run_agent_query_verification,
        # 对话流 + query输入：配了 Question 就逐条发问验证；没配 Question 也合法，
        # 退化为「连接 dialog_v1 做初始化验证」的 query-only 链路。
        (WORKFLOW_DATA_TYPE, QUERY_VERIFICATION_METHOD): _run_workflow_query_verification,
    }
    if (ctx.data_type, ctx.verification_method) == (WORKFLOW_DATA_TYPE, QUERY_VERIFICATION_METHOD):
        if not get_effective_questions(ctx):
            return _run_workflow_internal_api_query
    return handlers.get((ctx.data_type, ctx.verification_method))


def unsupported_execution_reason(ctx, api_type: str = API_TYPE_OPENAPI) -> str:
    if api_type == API_TYPE_INTERNAL_API:
        return "内网 API 仅支持类型=对话流、验证方式=上传文件"
    if api_type == API_TYPE_OFFLINE_TASK:
        return "离线任务仅支持类型=对话流、验证方式=上传文件"
    if api_type == API_TYPE_SHARE_PAGE:
        return "分享页仅支持类型=分享页、验证方式=query输入"
    if ctx.data_type == AGENT_DATA_TYPE and ctx.verification_method == UPLOAD_IMAGE_VERIFICATION_METHOD:
        return "类型=智能体、验证方式=上传文件 暂不支持"
    if ctx.data_type == WORKFLOW_DATA_TYPE and ctx.verification_method == UPLOAD_IMAGE_VERIFICATION_METHOD:
        return "对话流+上传文件请使用离线任务或内网 API 接口类型"
    from ..enums import data_type_display, verification_method_display
    return (
        "当前支持：智能体+query输入、对话流+query输入（不配 Question 亦可）、"
        "对话流+上传文件、分享页+query输入；"
        f"实际为类型={data_type_display(ctx.data_type)}、验证方式={verification_method_display(ctx.verification_method)}"
    )


async def run_handler_with_timeout(handler, ctx, ws_url, http_url, rows, auth_token, *, api_type: str):
    item_timeout = (
        OFFLINE_TASK_ITEM_EXECUTION_TIMEOUT
        if api_type == API_TYPE_OFFLINE_TASK
        else ITEM_EXECUTION_TIMEOUT
    )
    return await asyncio.wait_for(
        handler(ctx, ws_url, http_url, rows, auth_token),
        timeout=item_timeout,
    )


async def _workflow_upload_contexts(
    db: AsyncSession,
    environment: AutomationRegressionEnvironment,
) -> list[RegressionDataContext]:
    rows = (
        await db.execute(
            select(AutomationRegressionData)
            .where(
                AutomationRegressionData.environment_id == environment.id,
                AutomationRegressionData.is_enabled.is_(True),
                AutomationRegressionData.data_type == WORKFLOW_DATA_TYPE,
                AutomationRegressionData.verification_method == UPLOAD_IMAGE_VERIFICATION_METHOD,
            )
            .order_by(AutomationRegressionData.id)
        )
    ).scalars().all()
    return [await _build_context(db, row, environment) for row in rows]


async def execute_regression_data_debug(
    db: AsyncSession,
    data_row: AutomationRegressionData,
    environment: AutomationRegressionEnvironment,
) -> dict[str, Any]:
    """同步调试单条回归数据，按 api_type 依次执行并返回请求/响应明细。"""
    api_types = resolve_api_types(
        data_type=data_row.data_type,
        verification_method=data_row.verification_method,
    )
    logger.info(
        "回归数据调试开始: data_id=%s agent=%s api_types=%s",
        data_row.id,
        data_row.agent,
        ",".join(api_types) or "(无)",
    )

    # 解析不出任何执行项时不能算通过：循环空转会让 overall_passed 停在初始 True，
    # 落库成 status=passed + items=[]，前端只显示「步骤 0」的空白结果。
    if not api_types:
        probe_ctx = SimpleNamespace(
            data_type=data_row.data_type,
            verification_method=data_row.verification_method,
            )
        reason = unsupported_execution_reason(probe_ctx)
        logger.warning("回归数据调试无可执行项: data_id=%s reason=%s", data_row.id, reason)
        return {
            "regression_data_id": data_row.id,
            "agent": data_row.agent,
            "environment_name": environment.name or "",
            "status": "failed",
            "items": [
                {
                    "api_type": "none",
                    "status": "failed",
                    "error_message": reason,
                    "result_data": {
                        "regression_data_id": data_row.id,
                        "api_type": "none",
                        "execution_handler": "unsupported",
                    },
                }
            ],
        }

    ctx = await _build_context(db, data_row, environment)
    ws_url = (environment.ws_address or "").strip()
    http_url = (environment.http_address or "").strip()
    auth_token = await credential_service.decrypt(db, environment.secret_id)

    if is_workflow_upload_config(data_type=data_row.data_type, verification_method=data_row.verification_method):
        workflow_upload_rows = [ctx]
    else:
        workflow_upload_rows = await _workflow_upload_contexts(db, environment)

    items: list[dict[str, Any]] = []
    overall_passed = True

    for api_type in api_types:
        handler = get_execution_handler(ctx, api_type)
        handler_name = handler.__name__ if handler else "unsupported"

        try:
            if handler is None:
                passed, reason, result_data = False, unsupported_execution_reason(ctx, api_type), {}
            else:
                passed, reason, result_data = await run_handler_with_timeout(
                    handler, ctx, ws_url, http_url, workflow_upload_rows, auth_token, api_type=api_type
                )
        except asyncio.TimeoutError:
            logger.warning("回归数据调试超时: data_id=%s api_type=%s", data_row.id, api_type)
            passed, reason, result_data = False, "执行超时", {}
        except Exception as exc:
            logger.exception("回归数据调试异常: data_id=%s api_type=%s", data_row.id, api_type)
            passed, reason, result_data = False, f"执行异常: {exc}", {}

        # 调试结果保留原始请求/响应，便于排查（不做脱敏）。
        result_data = result_data or {}
        if isinstance(result_data, dict):
            result_data.setdefault("regression_data_id", data_row.id)
            result_data.setdefault("api_type", api_type)
            result_data.setdefault("execution_handler", handler_name)

        items.append({
            "api_type": api_type,
            "status": "passed" if passed else "failed",
            "error_message": "" if passed else reason,
            # 剔除 raw_messages：LLM 流式逐字帧上百条、带遥测 headers，
            # 无任何消费者，全量落库会让 debug_result 膨胀到 MB 级拖垮列表查询。
            "result_data": strip_raw_messages(result_data or {}),
        })
        logger.info(
            "回归数据调试完成: data_id=%s api_type=%s status=%s reason=%s",
            data_row.id,
            api_type,
            "passed" if passed else "failed",
            reason,
        )
        if not passed:
            overall_passed = False

    return {
        "regression_data_id": data_row.id,
        "agent": data_row.agent,
        "environment_name": environment.name or "",
        "status": "passed" if overall_passed else "failed",
        "items": items,
    }
