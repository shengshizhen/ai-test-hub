// 回归调试结果摘要（自源项目 baigong-regression/tasks/resultSummary.js 移植）
// 用于把冗长的 result_data 精简为可读的步骤/请求/响应视图。

function summarizeHttpStep(step) {
  if (!step || typeof step !== "object") return step;
  const summary = {};
  if (step.request !== undefined) summary.request = step.request;
  if (step.response !== undefined) summary.response = step.response;
  if (step.file_uuid !== undefined) summary.file_uuid = step.file_uuid;
  if (step.task_id !== undefined) summary.task_id = step.task_id;
  if (step.file_id !== undefined) summary.file_id = step.file_id;
  return summary;
}

function summarizeFileParsePoll(status) {
  if (!status || typeof status !== "object") return status;
  const summary = {};
  if (status.file_id !== undefined) summary.file_id = status.file_id;
  if (status.file_status !== undefined) summary.file_status = status.file_status;
  if (status.is_parse !== undefined) summary.is_parse = status.is_parse;
  if (status.final_attempt !== undefined) summary.final_attempt = status.final_attempt;
  if (status.request) summary.request = status.request;
  if (status.response) summary.response = status.response;
  if (!summary.request && !summary.response && status.final_result) {
    if (status.final_result.request) summary.request = status.final_result.request;
    if (status.final_result.response) summary.response = status.final_result.response;
  }
  if (
    !summary.request &&
    !summary.response &&
    Array.isArray(status.attempts) &&
    status.attempts.length
  ) {
    const lastResult = status.attempts[status.attempts.length - 1]?.result;
    if (lastResult?.request) summary.request = lastResult.request;
    if (lastResult?.response) summary.response = lastResult.response;
  }
  return summary;
}

function summarizeOfflineStatus(status) {
  if (!status || typeof status !== "object") return status;
  const summary = {};
  if (status.task_id !== undefined) summary.task_id = status.task_id;
  if (status.task_status !== undefined) summary.task_status = status.task_status;
  if (status.final_attempt !== undefined) summary.final_attempt = status.final_attempt;
  if (status.request) summary.request = status.request;
  if (status.response) summary.response = status.response;
  if (!summary.request && !summary.response && status.final_result) {
    if (status.final_result.request) summary.request = status.final_result.request;
    if (status.final_result.response) summary.response = status.final_result.response;
  }
  if (
    !summary.request &&
    !summary.response &&
    Array.isArray(status.attempts) &&
    status.attempts.length
  ) {
    const lastResult = status.attempts[status.attempts.length - 1]?.result;
    if (lastResult?.request) summary.request = lastResult.request;
    if (lastResult?.response) summary.response = lastResult.response;
  }
  return summary;
}

function truncateLongText(value, maxLength = 240) {
  if (typeof value !== "string" || value.length <= maxLength) return value;
  return `${value.slice(0, maxLength)}...(已截断，原长度 ${value.length})`;
}

function summarizeWsResponse(response) {
  if (!response || typeof response !== "object") return response;
  const summary = JSON.parse(JSON.stringify(response));
  const answer = summary?.data?.answer;
  if (answer && typeof answer === "object" && typeof answer.data?.instruction === "string") {
    answer.data.instruction = truncateLongText(answer.data.instruction);
  }
  return summary;
}

function normalizeStatusCode(value) {
  if (value === undefined || value === null || value === "") return "";
  return String(value).trim();
}

export function getResponseDiagnostics(response, passed, transport = "ws") {
  if (!response || typeof response !== "object") return null;
  const data = response.data && typeof response.data === "object" ? response.data : {};
  const statusCode = normalizeStatusCode(response.code ?? response.status_code);
  const businessCode = normalizeStatusCode(data.code);
  const answer = data.answer;
  const isWs = transport !== "http";
  const statusLabel = isWs ? "WS状态码" : "接口状态码";
  const successMeaning = isWs ? "WS 返回成功" : "接口返回成功";
  const fallbackMeaning = isWs ? "WS 返回状态" : "接口返回状态";
  const isCompletionOnly =
    businessCode === "002005" &&
    answer === "current_communication_complete" &&
    response.finish === "y";
  let businessMeaning = "";
  if (isCompletionOnly) {
    businessMeaning = "会话已完成，无后续业务内容";
  } else if (businessCode === "000000") {
    businessMeaning = "业务正常返回";
  } else if (businessCode) {
    businessMeaning = typeof answer === "string" && answer ? answer : (response.message || "业务状态返回");
  } else if (statusCode === "000000") {
    businessMeaning = successMeaning;
  } else if (statusCode) {
    businessMeaning = response.message || fallbackMeaning;
  }

  let conclusion = "";
  if (passed === true) {
    conclusion = isCompletionOnly ? "通过 / 已完成" : "通过";
  } else if (passed === false) {
    conclusion = "失败";
  }

  if (!statusCode && !businessCode && !businessMeaning && !conclusion) return null;
  return { statusCode, statusLabel, businessCode, businessMeaning, conclusion };
}

export function getWsResponseDiagnostics(response, passed) {
  const diagnostics = getResponseDiagnostics(response, passed, "ws");
  if (!diagnostics) return null;
  return { ...diagnostics, wsCode: diagnostics.statusCode };
}

function summarizeWsStreamMessages(messages) {
  if (!Array.isArray(messages) || !messages.length) return undefined;
  return {
    count: messages.length,
    codes: messages.map((item) => item?.code).filter(Boolean),
    messages: messages.map((item) => summarizeWsResponse(item)),
  };
}

function isInternalApiResult(result) {
  return Boolean(
    result?.api_type === "internal_api" ||
      result?.init_request ||
      result?.chatflow_upload ||
      result?.chatflow_file_content ||
      result?.upload_request,
  );
}

function summarizeInternalApiResult(result) {
  const summary = {};
  if (result.ws_url) summary.ws_url = result.ws_url;
  if (result.init_context) summary.init_context = result.init_context;
  if (result.error_step) summary.error_step = result.error_step;
  if (result.file_info) summary.file_info = result.file_info;
  if (result.file_format) summary.file_format = result.file_format;

  const steps = [];

  if (result.init_request || result.init_final_response || result.init_messages?.length) {
    steps.push({
      step: 1,
      name: "ws_init",
      label: "WS 初始化",
      request: result.init_request,
      response: summarizeWsResponse(result.init_final_response),
      stream: summarizeWsStreamMessages(result.init_messages),
    });
  }

  if (result.chatflow_upload) {
    steps.push({
      step: 2,
      name: "http_upload",
      label: "HTTP 文件上传",
      ...summarizeHttpStep(result.chatflow_upload),
    });
  }

  if (result.chatflow_file_content) {
    steps.push({
      step: 3,
      name: "file_parse_poll",
      label: "文件解析状态查询",
      ...summarizeFileParsePoll(result.chatflow_file_content),
    });
  }

  if (result.upload_request || result.upload_final_response || result.upload_messages?.length) {
    const validatedResponse = result.upload_validation?.validated_response || result.upload_final_response;
    const wsUploadStep = {
      step: 4,
      name: "ws_upload",
      label: "WS 上传",
      request: result.upload_request,
      response: summarizeWsResponse(validatedResponse),
      stream: summarizeWsStreamMessages(result.upload_messages),
    };
    if (result.upload_validation) {
      wsUploadStep.validation = {
        answer_source: result.upload_validation.answer_source,
        validated_data_code: result.upload_validation.validated_data_code,
        validated_answer: result.upload_validation.validated_answer,
      };
      if (result.upload_validation.answer_source === "previous_on_flow_exit") {
        wsUploadStep.raw_final_response = summarizeWsResponse(result.upload_final_response);
      }
    }
    steps.push(wsUploadStep);
  }

  if (steps.length) summary.steps = steps;
  return summary;
}

function summarizeWsLikeResult(result) {
  if (!result || typeof result !== "object") return result;
  if (isInternalApiResult(result)) return summarizeInternalApiResult(result);

  const summary = {};
  const keys = [
    "ws_url",
    "init_context",
    "error_step",
    "request",
    "final_response",
    "file_info",
    "file_format",
    "response",
  ];
  keys.forEach((key) => {
    if (key in result) summary[key] = result[key];
  });
  return summary;
}

export function summarizeResultData(data) {
  if (!data || typeof data !== "object") return data;

  const summary = {};
  const metaKeys = [
    "regression_data_id",
    "api_type",
    "execution_handler",
    "file_uuid",
    "task_id",
    "file_info",
    "workflow_config",
  ];
  metaKeys.forEach((key) => {
    if (key in data) summary[key] = data[key];
  });

  if (Array.isArray(data.questions)) {
    summary.questions = data.questions.map((item) => ({
      index: item.index,
      question: item.question,
      passed: item.passed,
      reason: item.reason,
      result: summarizeWsLikeResult(item.result),
    }));
    return summary;
  }

  if (data.upload) summary.upload = summarizeHttpStep(data.upload);
  if (data.offline_start) summary.offline_start = summarizeHttpStep(data.offline_start);
  if (data.offline_status) summary.offline_status = summarizeOfflineStatus(data.offline_status);

  Object.assign(summary, summarizeWsLikeResult(data));

  return summary;
}
