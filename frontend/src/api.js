// API 客户端：JSON 端点统一走 {detail} 错误信封；chat 走 fetch+ReadableStream 的 SSE 消费。
const BASE = "/api";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// pydantic 校验错误翻译：将 FastAPI 默认英文错误转为中文
function _translate(msg, ctx) {
  if (typeof msg !== "string") return msg;
  // 使用正则匹配 pydantic 典型消息模式，从 ctx 提取参数值
  const m =
    /String should have at least (\d+) characters?/.exec(msg) ||
    /ensure this value has at least (\d+) characters?/.exec(msg);
  if (m) return `长度至少 ${m[1]} 位`;

  if (/String should have at most (\d+) characters?/.test(msg) ||
      /ensure this value has at most (\d+) characters?/.test(msg)) {
    const n = msg.match(/\d+/);
    return `长度至多 ${n ? n[0] : ""} 位`;
  }

  if (/Field required/.test(msg)) return "必填";
  if (/value is not a valid integer/.test(msg) || /ensure this value is a valid integer/.test(msg)) return "请输入整数";
  if (/Input should be a valid string/.test(msg)) return "请输入文本";
  if (/List should have at least \d+ items/.test(msg)) {
    const n = msg.match(/\d+/);
    return `至少选择 ${n ? n[0] : ""} 项`;
  }
  if (/JSON decode/.test(msg)) return "数据格式错误";

  return msg;
}

async function readDetail(resp) {
  try {
    const body = await resp.json();
    if (!body || !body.detail) return "请求失败，请稍后重试";
    // FastAPI 校验错误：detail 是 {loc, msg, type, ctx} 数组
    if (Array.isArray(body.detail)) {
      const msgs = body.detail.map((e) => {
        const field = e.loc ? e.loc[e.loc.length - 1] : "";
        const msg = _translate(e.msg, e.ctx);
        return field ? `${field}：${msg}` : msg;
      });
      return msgs.join("；");
    }
    if (typeof body.detail === "string") return body.detail;
    if (body.detail && typeof body.detail === "object") {
      if (typeof body.detail.message === "string") return body.detail.message;
      const issue = body.detail.quality_gate?.blocking_issues?.[0];
      if (typeof issue?.text === "string") return issue.text;
    }
  } catch {
    /* 非 JSON 响应，回退 */
  }
  return "请求失败，请稍后重试";
}

export async function request(method, path, { body, signal } = {}) {
  const opts = { method, headers: {}, signal, credentials: "include" };
  if (body !== undefined) {
    if (body instanceof FormData) {
      opts.body = body;
    } else {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
  }
  const resp = await fetch(BASE + path, opts);
  if (resp.status === 401 && !path.startsWith("/auth/")) {
    // 受保护资源 401：跳登录页（cookie 由后端管理，无需清 localStorage）
    if (typeof window !== "undefined") window.location.href = "/login";
    throw new ApiError("请先登录", 401);
  }
  if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
  if (resp.status === 204) return null;
  const text = await resp.text();
  return text ? JSON.parse(text) : null;
}

// 把筛选对象序列化为 URL 查询串：数组转重复参数、空值省略、
// range 时间范围展开为 started_from/started_to。返回 "?…" 前缀或空串。
export function queryString(filters = {}) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value == null || value === "") return;
    if (key === "range") {
      if (value && typeof value === "object") {
        if (value.from) params.append("started_from", value.from);
        if (value.to) params.append("started_to", value.to);
      }
      return;
    }
    if (Array.isArray(value)) {
      value.forEach((item) => {
        if (item != null && item !== "") params.append(key, item);
      });
      return;
    }
    params.append(key, value);
  });
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

export const automationApi = {
  api: {
    listScenarios: (pid) => request("GET", `/projects/${pid}/automation/api/scenarios`),
    getScenario: (pid, scenarioId) => request("GET", `/projects/${pid}/automation/api/scenarios/${scenarioId}`),
    createScenario: (pid, data) => request("POST", `/projects/${pid}/automation/api/scenarios`, { body: data }),
    uploadScenario: (pid, { name, module, description = "", harFile }) => {
      const fd = new FormData();
      fd.append("name", name);
      fd.append("module", module || "");
      fd.append("description", description || "");
      if (harFile) fd.append("har_file", harFile);
      return request("POST", `/projects/${pid}/automation/api/scenarios`, { body: fd });
    },
    deleteScenario: (pid, scenarioId) => request("DELETE", `/projects/${pid}/automation/api/scenarios/${scenarioId}`),
    listInterfaces: (pid, scenarioId, options = {}) => {
      const query = options.summary ? "?summary=true" : "";
      return request("GET", `/projects/${pid}/automation/api/scenarios/${scenarioId}/interfaces${query}`);
    },
    getInterface: (pid, interfaceId) =>
      request("GET", `/projects/${pid}/automation/api/interfaces/${interfaceId}?include_debug=true`),    createInterface: (pid, scenarioId, data) =>
      request("POST", `/projects/${pid}/automation/api/scenarios/${scenarioId}/interfaces`, { body: data }),
    updateInterface: (pid, interfaceId, data) =>
      request("PATCH", `/projects/${pid}/automation/api/interfaces/${interfaceId}`, { body: data }),
    deleteInterface: (pid, interfaceId) =>
      request("DELETE", `/projects/${pid}/automation/api/interfaces/${interfaceId}`),
    getScenarioArtifact: (pid, scenarioId, kind) =>
      request("GET", `/projects/${pid}/automation/api/scenarios/${scenarioId}/artifacts/${kind}`),
    listEnvironments: (pid) => request("GET", `/projects/${pid}/automation/api/environments`),
    createEnvironment: (pid, data) => request("POST", `/projects/${pid}/automation/api/environments`, { body: data }),
    updateEnvironment: (pid, environmentId, data) =>
      request("PATCH", `/projects/${pid}/automation/api/environments/${environmentId}`, { body: data }),
    deleteEnvironment: (pid, environmentId) =>
      request("DELETE", `/projects/${pid}/automation/api/environments/${environmentId}`),
    variableizeScenario: (pid, scenarioId, data) =>
      request("POST", `/projects/${pid}/automation/api/scenarios/${scenarioId}/variableize`, { body: data }),
    variableizeInterface: (pid, interfaceId, data) =>
      request("POST", `/projects/${pid}/automation/api/interfaces/${interfaceId}/variableize`, { body: data }),
    batchScenarios: (pid, data) => request("POST", `/projects/${pid}/automation/api/scenarios/batch`, { body: data }),
    preflightScenario: (pid, scenarioId, data) =>
      request("POST", `/projects/${pid}/automation/api/scenarios/${scenarioId}/preflight`, { body: data }),
    debugScenario: (pid, scenarioId, data) =>
      request("POST", `/projects/${pid}/automation/api/scenarios/${scenarioId}/debug`, { body: data }),
    getScenarioRun: (pid, scenarioId, runId, options = {}) => {
      const query = options.includeLogs === false ? "?include_logs=false" : "?include_logs=true";
      return request("GET", `/projects/${pid}/automation/api/scenarios/${scenarioId}/runs/${runId}${query}`);
    },
    getRun: (pid, runId) => request("GET", `/projects/${pid}/automation/api/runs/${runId}?include_logs=true`),
    cancelRun: (pid, runId) => request("POST", `/projects/${pid}/automation/api/runs/${runId}/cancel`),
    listScenarioRuns: (pid, scenarioId, options = {}) => {
      const query = options.includeLogs === false ? "?include_logs=false" : "";
      return request("GET", `/projects/${pid}/automation/api/scenarios/${scenarioId}/runs${query}`);
    },    listTestPlans: (pid) => request("GET", `/projects/${pid}/automation/api/test-plans`),
    getTestPlan: (pid, planId) => request("GET", `/projects/${pid}/automation/api/test-plans/${planId}`),
    createTestPlan: (pid, data) => request("POST", `/projects/${pid}/automation/api/test-plans`, { body: data }),
    updateTestPlan: (pid, planId, data) => request("PATCH", `/projects/${pid}/automation/api/test-plans/${planId}`, { body: data }),
    batchTestPlans: (pid, data) => request("POST", `/projects/${pid}/automation/api/test-plans/batch`, { body: data }),
    deleteTestPlan: (pid, planId) => request("DELETE", `/projects/${pid}/automation/api/test-plans/${planId}`),
    runTestPlan: (pid, planId, data) => request("POST", `/projects/${pid}/automation/api/test-plans/${planId}/run`, { body: data }),
    listReports: (pid) => request("GET", `/projects/${pid}/automation/api/reports`),
    getReport: (pid, reportId) => request("GET", `/projects/${pid}/automation/api/reports/${reportId}`),
    deleteReport: (pid, reportId) => request("DELETE", `/projects/${pid}/automation/api/reports/${reportId}`),
  },
  ui: {
    listLocalCollectors: (pid) => request("GET", `/projects/${pid}/automation/ui/local-collectors`),
    createLocalCollector: (pid, data) => request("POST", `/projects/${pid}/automation/ui/local-collectors`, { body: data }),
    rotateLocalCollectorToken: (pid, collectorId) => request("POST", `/projects/${pid}/automation/ui/local-collectors/${collectorId}/rotate-token`),
    deleteLocalCollector: (pid, collectorId) => request("DELETE", `/projects/${pid}/automation/ui/local-collectors/${collectorId}`),
    listAuthProfiles: (pid) => request("GET", `/projects/${pid}/automation/ui/auth-profiles`),
    createAuthProfile: (pid, data) => request("POST", `/projects/${pid}/automation/ui/auth-profiles`, { body: data }),
    updateAuthProfile: (pid, id, data) => request("PATCH", `/projects/${pid}/automation/ui/auth-profiles/${id}`, { body: data }),
    deleteAuthProfile: (pid, id) => request("DELETE", `/projects/${pid}/automation/ui/auth-profiles/${id}`),
    startAuthLogin: (pid, id) => request("POST", `/projects/${pid}/automation/ui/auth-profiles/${id}/login/start`),
    saveAuthLogin: (pid, id, session_id) => request("POST", `/projects/${pid}/automation/ui/auth-profiles/${id}/login/save`, { body: { session_id } }),
    cancelAuthLogin: (pid, id, session_id) => request("POST", `/projects/${pid}/automation/ui/auth-profiles/${id}/login/cancel`, { body: { session_id } }),
    verifyAuthProfile: (pid, id) => request("POST", `/projects/${pid}/automation/ui/auth-profiles/${id}/verify`),
    importElementsFromUrl: (pid, data) => request("POST", `/projects/${pid}/automation/ui/elements/imports/url`, { body: data }),
    listStateExplorations: (pid) => request("GET", `/projects/${pid}/automation/ui/elements/state-explorations`),
    createStateExploration: (pid, data) => request("POST", `/projects/${pid}/automation/ui/elements/state-explorations`, { body: data }),
    listPageStates: (pid, explorationId) => request("GET", `/projects/${pid}/automation/ui/elements/state-explorations/${explorationId}/states`),
    buildPageObjects: (pid, data) => request("POST", `/projects/${pid}/automation/ui/page-objects/build`, { body: data }),
    listElements: (pid) => request("GET", `/projects/${pid}/automation/ui/elements`),
    listElementsForReview: (pid, group = "all") => request("GET", `/projects/${pid}/automation/ui/element-reviews?group=${encodeURIComponent(group)}`),
    reviewElement: (pid, elementId, data) => request("POST", `/projects/${pid}/automation/ui/elements/${elementId}/review`, { body: data }),
    batchAcceptElements: (pid, data) => request("POST", `/projects/${pid}/automation/ui/element-reviews/batch-accept`, { body: data }),
    batchDeleteElements: (pid, elementIds) => request("POST", `/projects/${pid}/automation/ui/element-reviews/batch-delete`, { body: { element_ids: elementIds } }),
    createElement: (pid, data) => request("POST", `/projects/${pid}/automation/ui/elements`, { body: data }),
    getElement: (pid, elementId) => request("GET", `/projects/${pid}/automation/ui/elements/${elementId}`),
    updateElement: (pid, elementId, data) => request("PATCH", `/projects/${pid}/automation/ui/elements/${elementId}`, { body: data }),
    deleteElement: (pid, elementId) => request("DELETE", `/projects/${pid}/automation/ui/elements/${elementId}`),
    importElements: (pid, { page_name, page_url = "", htmlFile, screenshotFile = null }) => {
      const fd = new FormData();
      fd.append("page_name", page_name || "");
      fd.append("page_url", page_url || "");
      if (htmlFile) fd.append("html_file", htmlFile);
      if (screenshotFile) fd.append("screenshot_file", screenshotFile);
      return request("POST", `/projects/${pid}/automation/ui/elements/imports`, { body: fd });
    },
    getElementImport: (pid, importId) => request("GET", `/projects/${pid}/automation/ui/elements/imports/${importId}`),
    listElementImports: (pid) => request("GET", `/projects/${pid}/automation/ui/elements/imports`),
    getElementImportSource: (pid, importId) => request("GET", `/projects/${pid}/automation/ui/elements/imports/${importId}/source`),
    getElementImportResult: (pid, importId) => request("GET", `/projects/${pid}/automation/ui/elements/imports/${importId}/result`),
    listCases: (pid) => request("GET", `/projects/${pid}/automation/ui/cases`),
    getCase: (pid, caseId) => request("GET", `/projects/${pid}/automation/ui/cases/${caseId}`),
    createCase: (pid, data) => request("POST", `/projects/${pid}/automation/ui/cases`, { body: data }),
    updateCase: (pid, caseId, data) => request("PATCH", `/projects/${pid}/automation/ui/cases/${caseId}`, { body: data }),
    deleteCase: (pid, caseId) => request("DELETE", `/projects/${pid}/automation/ui/cases/${caseId}`),
    planCase: (pid, description) => request("POST", `/projects/${pid}/automation/ui/cases/plan`, { body: { description } }),
    getCasePlan: (pid, caseId) => request("GET", `/projects/${pid}/automation/ui/cases/${caseId}/plan`),
    compileCase: (pid, caseId) => request("POST", `/projects/${pid}/automation/ui/cases/${caseId}/compile`),
    getCaseScript: (pid, caseId) => request("GET", `/projects/${pid}/automation/ui/cases/${caseId}/script`),
    confirmCaseScriptReview: (pid, caseId) => request("POST", `/projects/${pid}/automation/ui/cases/${caseId}/script-review/confirm`),
    rejectCaseScriptReview: (pid, caseId) => request("POST", `/projects/${pid}/automation/ui/cases/${caseId}/script-review/reject`),
    debugCase: (pid, caseId) => request("POST", `/projects/${pid}/automation/ui/cases/${caseId}/debug`),
    startCaseSelfHealing: (pid, caseId) => request("POST", `/projects/${pid}/automation/ui/cases/${caseId}/self-heal`),
    getCaseSelfHealing: (pid, caseId, healingId) => request("GET", `/projects/${pid}/automation/ui/cases/${caseId}/self-heal/${healingId}`),
    listCaseRuns: (pid, caseId, params = {}) => request("GET", `/projects/${pid}/automation/ui/cases/${caseId}/runs`, { query: params }),
    listPlans: (pid) => request("GET", `/projects/${pid}/automation/ui/test-plans`),
    listEligibleUiCases: (pid) => request("GET", `/projects/${pid}/automation/ui/test-plans/eligible-cases`),
    getPlan: (pid, planId) => request("GET", `/projects/${pid}/automation/ui/test-plans/${planId}`),
    createPlan: (pid, data) => request("POST", `/projects/${pid}/automation/ui/test-plans`, { body: data }),
    updatePlan: (pid, planId, data) => request("PATCH", `/projects/${pid}/automation/ui/test-plans/${planId}`, { body: data }),
    syncPlan: (pid, planId) => request("POST", `/projects/${pid}/automation/ui/test-plans/${planId}/sync`),
    deletePlan: (pid, planId) => request("DELETE", `/projects/${pid}/automation/ui/test-plans/${planId}`),
    runPlan: (pid, planId) => request("POST", `/projects/${pid}/automation/ui/test-plans/${planId}/run`),
    getStability: (pid, days = 30) => request("GET", `/projects/${pid}/automation/ui/stability`, { query: { days } }),
    getRun: (pid, runId) => request("GET", `/projects/${pid}/automation/ui/runs/${runId}`),
    listReports: (pid) => request("GET", `/projects/${pid}/automation/ui/reports`),
    getReport: (pid, reportId) => request("GET", `/projects/${pid}/automation/ui/reports/${reportId}`),
    deleteReport: (pid, reportId) => request("DELETE", `/projects/${pid}/automation/ui/reports/${reportId}`),
  },
};

export const api = {
  // —— 项目 ——
  listProjects: () => request("GET", "/projects"),
  getProject: (pid) => request("GET", `/projects/${pid}`),
  projectStats: () => request("GET", "/projects/stats"),
  createProject: (name, status, color) => request("POST", "/projects", { body: { name, status, color } }),
  renameProject: (pid, name) => request("PATCH", `/projects/${pid}`, { body: { name } }),
  deleteProject: (pid) => request("DELETE", `/projects/${pid}`),
  getProjectGitConfig: (pid) =>
    request("GET", `/projects/${pid}/git-config`),
  updateProjectGitConfig: (pid, config) =>
    request("PUT", `/projects/${pid}/git-config`, { body: config }),

  // —— 成员 ——
  listMembers: (pid) => request("GET", `/projects/${pid}/members`),
  addMember: (pid, username) => request("POST", `/projects/${pid}/members`, { body: { username } }),
  removeMember: (pid, userId) => request("DELETE", `/projects/${pid}/members/${userId}`),

  // —— 秘钥（环境变量）——
  listSecrets: (pid) => request("GET", `/projects/${pid}/secrets`),
  saveSecret: (pid, name, value) => request("POST", `/projects/${pid}/secrets`, { body: { name, value } }),
  deleteSecret: (pid, name) => request("DELETE", `/projects/${pid}/secrets/${encodeURIComponent(name)}`),

  // —— 模型配置（projectId 首参）——
  listConfigs: (pid) => request("GET", `/projects/${pid}/configs`),
  createConfig: (pid, cfg) => request("POST", `/projects/${pid}/configs`, { body: cfg }),
  setDefault: (pid, id) => request("POST", `/projects/${pid}/configs/${id}/default`),
  deleteConfig: (pid, id) => request("DELETE", `/projects/${pid}/configs/${id}`),
  // 连通性校验：成功 200 {ok:true}；失败 400 {ok:false,detail}（预期业务结果，不抛异常）
  testConfig: async (pid, id) => {
    const resp = await fetch(BASE + `/projects/${pid}/configs/${id}/test`, { method: "POST", credentials: "include" });
    const data = await resp.json().catch(() => ({}));
    if (resp.ok) return { ok: true };
    return { ok: false, detail: (data && data.detail) || "连接失败，请检查配置后重试" };
  },

  // —— 技能（按项目隔离）——
  listSkills: (pid) => request("GET", `/skills?project_id=${encodeURIComponent(pid)}`),
  getSkill: (pid, name) => request("GET", `/skills/${encodeURIComponent(name)}?project_id=${encodeURIComponent(pid)}`),
  createSkill: (pid, name, content) => request("POST", `/skills?project_id=${encodeURIComponent(pid)}`, { body: { name, content } }),
  updateSkill: (pid, name, content) =>
    request("PUT", `/skills/${encodeURIComponent(name)}?project_id=${encodeURIComponent(pid)}`, { body: { content } }),
  toggleSkill: (pid, name) => request("POST", `/skills/${encodeURIComponent(name)}/toggle?project_id=${encodeURIComponent(pid)}`),
  deleteSkill: (pid, name) => request("DELETE", `/skills/${encodeURIComponent(name)}?project_id=${encodeURIComponent(pid)}`),
  updateSkillFiles: async (pid, name, folderName, files) => {
    const fd = new FormData();
    fd.append("folder_name", folderName || name);
    for (const file of files) {
      fd.append("files", file, file.webkitRelativePath || file.name);
    }
    return request("POST", `/skills/${encodeURIComponent(name)}/update-files?project_id=${encodeURIComponent(pid)}`, { body: fd });
  },
  importSkills: async (pid, mode, file) => {
    const fd = new FormData();
    fd.append("file", file);
    const resp = await fetch(BASE + `/skills/import?project_id=${encodeURIComponent(pid)}`, {
      method: "POST", body: fd, credentials: "include",
    });
    if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
    return resp.json();
  },
  // 对话助手：项目作用域（取项目默认模型）。messages: [{role, content}]
  assistSkill: (pid, messages) =>
    request("POST", `/projects/${pid}/skills/assist`, { body: { messages } }),

  // ——— 接口资产库 ———
  apiAssetStats: (pid) => request("GET", `/projects/${pid}/api-assets/stats`),
  listApiAssets: (pid, params = {}) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.module) qs.set("module", params.module);
    const query = qs.toString();
    return request("GET", `/projects/${pid}/api-assets${query ? "?" + query : ""}`);
  },
  getApiAsset: (pid, id) => request("GET", `/projects/${pid}/api-assets/assets/${id}`),
  createApiAsset: (pid, data) => request("POST", `/projects/${pid}/api-assets`, { body: data }),
  updateApiAsset: (pid, id, data) => request("PATCH", `/projects/${pid}/api-assets/assets/${id}`, { body: data }),
  variableizeApiAsset: (pid, id, data) => request("POST", `/projects/${pid}/api-assets/assets/${id}/variableize`, { body: data }),
  batchApiAssets: (pid, data) => request("POST", `/projects/${pid}/api-assets/assets/batch`, { body: data }),
  deleteApiAsset: (pid, id) => request("DELETE", `/projects/${pid}/api-assets/assets/${id}`),
  listApiAssetVersions: (pid, id) => request("GET", `/projects/${pid}/api-assets/assets/${id}/versions`),
  listApiAssetScenarios: (pid) => request("GET", `/projects/${pid}/api-assets/scenarios`),
  createApiAssetScenario: (pid, data) => request("POST", `/projects/${pid}/api-assets/scenarios`, { body: data }),
  updateApiAssetScenario: (pid, id, data) => request("PATCH", `/projects/${pid}/api-assets/scenarios/${id}`, { body: data }),
  deleteApiAssetScenario: (pid, id) => request("DELETE", `/projects/${pid}/api-assets/scenarios/${id}`),
  listApiAssetTasks: (pid, params = {}) => {
    const qs = new URLSearchParams();
    if (params.paged) qs.set("paged", "true");
    if (params.q) qs.set("q", params.q);
    if (params.status) qs.set("status", params.status);
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    const query = qs.toString();
    return request("GET", `/projects/${pid}/api-assets/change-tasks${query ? "?" + query : ""}`);
  },
  updateApiAssetTask: (pid, id, data) => request("PATCH", `/projects/${pid}/api-assets/change-tasks/${id}`, { body: data }),
  batchApiAssetTasks: (pid, data) => request("POST", `/projects/${pid}/api-assets/change-tasks/batch`, { body: data }),
  reanalyzeApiAssetTask: (pid, id) => request("POST", `/projects/${pid}/api-assets/change-tasks/${id}/reanalyze`),
  generateApiAssetTaskRepair: (pid, id) => request("POST", `/projects/${pid}/api-assets/change-tasks/${id}/ai-repair`),
  applyApiAssetTaskRepair: (pid, id, data) => request("POST", `/projects/${pid}/api-assets/change-tasks/${id}/ai-repair/apply`, { body: data }),
  importHarToApiAssets: (pid, file, scenarioName) => {
    const body = new FormData();
    body.append("file", file);
    return request(
      "POST",
      `/projects/${pid}/api-assets/import-har?scenario_name=${encodeURIComponent(scenarioName)}`,
      { body },
    );
  },

  // —— 用例集（suites / cases）——
  listSuites: (pid) => request("GET", `/projects/${pid}/suites`),
  createSuite: (pid, name) => request("POST", `/projects/${pid}/suites`, { body: { name } }),
  listCases: (pid, sid) => request("GET", `/projects/${pid}/suites/${sid}/cases`),
  addCase: (pid, sid, c) => request("POST", `/projects/${pid}/suites/${sid}/cases`, { body: c }),
  bulkAddCases: (pid, sid, format, data) =>
    request("POST", `/projects/${pid}/suites/${sid}/cases/bulk`, { body: { format, data } }),
  updateCase: (pid, cid, fields) => request("PATCH", `/projects/${pid}/cases/${cid}`, { body: fields }),
  deleteCase: (pid, cid) => request("DELETE", `/projects/${pid}/cases/${cid}`),
  deleteSuite: (pid, sid) => request("DELETE", `/projects/${pid}/suites/${sid}`),

  // —— Run ——
  triggerRun: (pid, body) => request("POST", `/projects/${pid}/runs`, { body }),
  getRun: (pid, rid) => request("GET", `/projects/${pid}/runs/${rid}`),
  listRuns: (pid) => request("GET", `/projects/${pid}/runs`),
  getRunStages: (pid, rid) => request("GET", `/projects/${pid}/runs/${rid}/stages`),

  // —— 阶段对话 API ——
  startStageChat: (pid, rid, stageName) =>
    request("POST", `/projects/${pid}/runs/${rid}/stages/${stageName}/start`),

  getStageMessages: (pid, rid, stageName, nodeId) => {
    const qs = nodeId ? `?node_id=${encodeURIComponent(nodeId)}` : "";
    return request("GET", `/projects/${pid}/runs/${rid}/stages/${stageName}/messages${qs}`);
  },

  submitReview: (pid, rid, stageName) =>
    request("POST", `/projects/${pid}/runs/${rid}/stages/${stageName}/submit-review`),

  completeStage: (pid, rid, stageName) =>
    request("POST", `/projects/${pid}/runs/${rid}/stages/${stageName}/complete`),

  rejectStage: (pid, rid, stageName) =>
    request("POST", `/projects/${pid}/runs/${rid}/stages/${stageName}/reject`),

  uploadStageFile: async (pid, rid, stageName, file) => {
    const fd = new FormData();
    fd.append("file", file);
    const resp = await fetch(
      BASE + `/projects/${pid}/runs/${rid}/stages/${stageName}/upload`,
      { method: "POST", body: fd, credentials: "include" }
    );
    if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
    return resp.json();
  },

  // —— Pipeline ——
  listPipelines: (pid) => request("GET", `/projects/${pid}/pipelines`),
  getPipeline: (pid, pipelineId) => request("GET", `/projects/${pid}/pipelines/${pipelineId}`),
  createPipeline: (pid, data) => request("POST", `/projects/${pid}/pipelines`, { body: data }),
  updatePipeline: (pid, pipelineId, data) => request("PATCH", `/projects/${pid}/pipelines/${pipelineId}`, { body: data }),
  deletePipeline: (pid, pipelineId) => request("DELETE", `/projects/${pid}/pipelines/${pipelineId}`),

  // —— 会话（projectId 首参）——
  listSessions: (pid) => request("GET", `/projects/${pid}/sessions`),
  createSession: (pid, title = "新对话") => request("POST", `/projects/${pid}/sessions`, { body: { title } }),
  listMessages: (pid, id) => request("GET", `/projects/${pid}/sessions/${id}/messages`),
  uploadFile: async (pid, sessionId, file) => {
    const fd = new FormData();
    fd.append("file", file);
    const resp = await fetch(BASE + `/projects/${pid}/sessions/${sessionId}/upload`, { method: "POST", body: fd, credentials: "include" });
    if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
    return resp.json();
  },

  // —— 认证 ——
  register: (username, password) => request("POST", "/auth/register", { body: { username, password } }),
  login: (username, password) => request("POST", "/auth/login", { body: { username, password } }),
  logout: () => request("POST", "/auth/logout"),
  me: () => request("GET", "/auth/me"),

  // —— 个人中心 ——
  getGitTokenProfile: () => request("GET", "/profile/git-token"),
  updateGitToken: (token) => request("PUT", "/profile/git-token", { body: { token } }),

  // —— Skill 统计 ——
  getSkillUsageSummary: (filters, options = {}) =>
    request("GET", "/skill-usage/summary" + queryString(filters), { signal: options.signal }),
  getSkillUsageTrend: (filters, options = {}) =>
    request("GET", "/skill-usage/trend" + queryString(filters), { signal: options.signal }),
  getSkillUsageSkillRanking: (filters, options = {}) =>
    request("GET", "/skill-usage/skill-ranking" + queryString(filters), { signal: options.signal }),
  getSkillUsageProjectRanking: (filters, options = {}) =>
    request("GET", "/skill-usage/project-ranking" + queryString(filters), { signal: options.signal }),
  listSkillInvocations: (filters, options = {}) =>
    request("GET", "/skill-usage/invocations" + queryString(filters), { signal: options.signal }),
  getSkillInvocation: (id, filters = {}, options = {}) =>
    request("GET", "/skill-usage/invocations/" + id + queryString(filters), { signal: options.signal }),
  skillUsageExportUrl: (filters) => BASE + "/skill-usage/export" + queryString(filters),

  workflowExecute,
};

export const requirementsApi = {
  list: (pid, params = {}) => {
    const qs = new URLSearchParams();
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.pageSize ?? 10));
    const query = qs.toString();
    return request("GET", `/projects/${pid}/requirements${query ? "?" + query : ""}`);
  },
  create: (pid, data) => request("POST", `/projects/${pid}/requirements`, { body: data }),
  get: (pid, rid) => request("GET", `/projects/${pid}/requirements/${rid}`),
  setExecutionMode: (pid, rid, mode, confirm = false) =>
    request("PUT", `/projects/${pid}/requirements/${rid}/execution-mode`, {
      body: { mode, confirm },
    }),
  update: (pid, rid, data) => request("PATCH", `/projects/${pid}/requirements/${rid}`, { body: data }),
  delete: (pid, rid) => request("DELETE", `/projects/${pid}/requirements/${rid}`),
  stats: (pid) => request("GET", `/projects/${pid}/requirements/stats`),

  bindPipeline: (pid, rid, pipelineId) =>
    request("PUT", `/projects/${pid}/requirements/${rid}/pipeline`,
      { body: { pipeline_id: pipelineId } }),

  unbindPipeline: (pid, rid) =>
    request("DELETE", `/projects/${pid}/requirements/${rid}/pipeline`),

  saveStagePipelines: (pid, rid, stagePipelineIds) =>
    request("PUT", `/projects/${pid}/requirements/${rid}/stage-pipelines`,
      { body: { stage_pipeline_ids: stagePipelineIds } }),

  execute: (pid, rid, skipMissing = false) =>
    request("POST", `/projects/${pid}/requirements/${rid}/execute`,
      { body: { skip_missing: skipMissing } }),

  getRuns: (pid, rid) =>
    request("GET", `/projects/${pid}/requirements/${rid}/runs`),

  listRunBatches: (pid, rid) =>
    request("GET", `/projects/${pid}/requirements/${rid}/run-batches`),

  listChatMessages: (pid, rid) =>
    request("GET", `/projects/${pid}/requirements/${rid}/chat/messages`),

  sendChatMessage: (pid, rid, content) =>
    request("POST", `/projects/${pid}/requirements/${rid}/chat/messages`,
      { body: { content } }),

  listChatSources: (pid, rid) =>
    request("GET", `/projects/${pid}/requirements/${rid}/chat/sources`),

  previewChatSource: (pid, rid, path) =>
    request(
      "GET",
      `/projects/${pid}/requirements/${rid}/chat/sources/preview?path=${encodeURIComponent(path)}`,
    ),

  uploadChatFile: async (pid, rid, file) => {
    const body = new FormData();
    body.append("file", file);
    return request(
      "POST",
      `/projects/${pid}/requirements/${rid}/chat/upload`,
      { body },
    );
  },

  createWorkflowRun: (pid, rid) =>
    request("POST", `/projects/${pid}/requirements/${rid}/workflow-runs`),

  getWorkflowRun: (pid, rid, runId) =>
    request("GET", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}`),

  startWorkflowRun: (pid, rid, runId) =>
    request("POST", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/start`),

  executeWorkflowNode: (pid, rid, runId, nodeId, sourceRefs) =>
    request("POST", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/execute`,
      { body: { source_refs: sourceRefs } }),

  updateWorkflowReport: (pid, rid, runId, nodeId, content) =>
    request("PATCH", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/report`,
      { body: { content } }),

  approveWorkflowNode: (pid, rid, runId, nodeId) =>
    request("POST", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/approve`),

  getWorkflowNodeMessages: (pid, rid, runId, nodeId) =>
    request("GET", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/messages`),

  sendWorkflowNodeMessage: (pid, rid, runId, nodeId, content) =>
    request("POST", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/messages`,
      { body: { content } }),

  acceptWorkflowNodeMessage: (pid, rid, runId, messageId) =>
    request("POST", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/messages/${messageId}/accept`),

  regenerateWorkflowNodeMessage: (pid, rid, runId, messageId) =>
    request("POST", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/messages/${messageId}/regenerate`),

  listWorkflowNodeDocuments: (pid, rid, runId, nodeId) =>
    request("GET", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/documents`),

  previewWorkflowNodeDocument: (pid, rid, runId, nodeId, documentId) =>
    request("GET", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/documents/${documentId}/preview`),

  downloadWorkflowNodeDocument: async (pid, rid, runId, nodeId, documentId) => {
    const resp = await fetch(BASE + `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/documents/${documentId}/download`, { credentials: "include" });
    if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
    const disposition = resp.headers.get("Content-Disposition") || "";
    const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1];
    return { blob: await resp.blob(), filename: encoded ? decodeURIComponent(encoded) : "document" };
  },

  downloadWorkflowReport: async (pid, rid, runId, nodeId, format) => {
    const resp = await fetch(
      BASE + `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/download?format=${encodeURIComponent(format)}`,
      { credentials: "include" }
    );
    if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
    const disposition = resp.headers.get("Content-Disposition") || "";
    const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1];
    return {
      blob: await resp.blob(),
      filename: encoded ? decodeURIComponent(encoded) : `workflow-report.${format}`,
    };
  },

  archiveWorkflowRun: (pid, rid, runId, completeRequirement) =>
    request("POST", `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/archive`,
      { body: { complete_requirement: completeRequirement } }),

  uploadMaterial: async (pid, rid, file) => {
    const form = new FormData();
    form.append("file", file);
    const resp = await fetch(BASE + `/projects/${pid}/requirements/${rid}/material/upload`, {
      method: "POST",
      body: form,
      credentials: "include",
    });
    if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
    return resp.json();
  },
};

export async function streamRequirementChat(pid, rid, payload, cb) {
  let response;
  try {
    response = await fetch(
      BASE + `/projects/${pid}/requirements/${rid}/chat/stream`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        credentials: "include",
      },
    );
  } catch {
    cb.onError?.({
      detail: "网络连接失败，请检查网络后重试",
      retryable: true,
    });
    return;
  }
  if (!response.ok) {
    cb.onError?.({
      detail: await readDetail(response),
      retryable: false,
    });
    return;
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let eventType = "message";
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const lines = buffer.split("\n");
    buffer = done ? "" : lines.pop();
    for (const raw of lines) {
      const line = raw.replace(/\r$/, "");
      if (line.startsWith("event:")) {
        eventType = line.slice(6).trim();
        continue;
      }
      if (!line.startsWith("data:")) continue;
      try {
        const data = JSON.parse(line.slice(5).trim());
        if (eventType === "token") cb.onToken?.(data.delta || "");
        else if (eventType === "skill") cb.onSkill?.(data.skill_key);
        else if (eventType === "error") cb.onError?.(data);
        else if (eventType === "done") cb.onDone?.(data);
      } catch {
        // Ignore malformed individual SSE events; the remaining stream is valid.
      }
      eventType = "message";
    }
    if (done) break;
  }
}

export async function streamWorkflowNodeMessage(pid, rid, runId, nodeId, content, cb) {
  let response;
  try {
    response = await fetch(
      BASE + `/projects/${pid}/requirements/${rid}/workflow-runs/${runId}/nodes/${encodeURIComponent(nodeId)}/messages/stream`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content }),
        credentials: "include",
      },
    );
  } catch {
    throw new ApiError("网络连接失败，请检查网络后重试", 0);
  }
  if (!response.ok) throw new ApiError(await readDetail(response), response.status);
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let eventType = "message";
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const lines = buffer.split("\n");
    buffer = done ? "" : lines.pop();
    for (const raw of lines) {
      const line = raw.replace(/\r$/, "");
      if (line.startsWith("event:")) {
        eventType = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        const data = JSON.parse(line.slice(5).trim());
        if (eventType === "token") cb.onToken?.(data.delta || "");
        else if (eventType === "done") cb.onDone?.(data);
        else if (eventType === "error") cb.onError?.(data);
        eventType = "message";
      }
    }
    if (done) break;
  }
}

/**
 * 流式消费 chat SSE。EventSource 不支持 POST，故用 fetch + ReadableStream 手解。
 * 服务端每事件形如：`event: <type>\ndata: <json>\n\n`
 *
 * @param {number} projectId
 * @param {number} sessionId
 * @param {{content:string, attachments?:string[]}} payload
 * @param {{onToken?,onTool?,onError?,onDone?}} cb
 */
export async function streamChat(projectId, sessionId, payload, cb) {
  let resp;
  try {
    resp = await fetch(BASE + `/projects/${projectId}/sessions/${sessionId}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      credentials: "include",
    });
  } catch (e) {
    cb.onError?.({ detail: "网络连接失败，请检查网络后重试", retryable: true });
    return;
  }
  // 流前致命错误（session 不存在 / 未配置模型）走 4xx，不开流
  if (!resp.ok) {
    if (resp.status === 401) {
      if (typeof window !== "undefined") window.location.href = "/login";
      cb.onError?.({ detail: "请先登录", retryable: false });
      return;
    }
    cb.onError?.({ detail: await readDetail(resp), retryable: false });
    return;
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let eventType = "message";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop(); // 末尾可能不完整，留到下一轮
    for (const raw of lines) {
      const line = raw.replace(/\r$/, "");
      if (line.startsWith("event:")) {
        eventType = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        const data = line.slice(5).trim();
        if (!data) continue;
        let parsed;
        try {
          parsed = JSON.parse(data);
        } catch {
          continue;
        }
        dispatch(eventType, parsed, cb);
        eventType = "message";
      }
    }
  }
}

function dispatch(eventType, payload, cb) {
  switch (eventType) {
    case "token":
      cb.onToken?.(payload.delta || "");
      break;
    case "tool":
      cb.onTool?.(payload);
      break;
    case "error":
      cb.onError?.(payload);
      break;
    case "done":
      cb.onDone?.(payload);
      break;
    default:
      break;
  }
}

/**
 * 阶段对话 SSE 流式消费。与服务端 POST /chat SSE 端点通信。
 * 事件类型: token / tool / error / done
 *
 * @param {number} projectId
 * @param {number} runId
 * @param {string} stageName
 * @param {{content:string, node_id?:string, attachments?:string[]}} payload
 * @param {{onToken?,onTool?,onError?,onDone?}} cb
 */
export async function stageChat(projectId, runId, stageName, payload, cb) {
  let resp;
  try {
    resp = await fetch(
      BASE + `/projects/${projectId}/runs/${runId}/stages/${stageName}/chat`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        credentials: "include",
      }
    );
  } catch (e) {
    cb.onError?.({ message: "网络连接失败，请检查网络后重试", retryable: true });
    return;
  }
  if (!resp.ok) {
    if (resp.status === 401) {
      if (typeof window !== "undefined") window.location.href = "/login";
      cb.onError?.({ message: "请先登录", retryable: false });
      return;
    }
    const err = await resp.json().catch(() => ({}));
    cb.onError?.({ message: err.detail || "请求失败", retryable: false });
    return;
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let eventType = "message";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop();
      for (const raw of lines) {
        const line = raw.replace(/\r$/, "");
        if (line.startsWith("event:")) {
          eventType = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          const dataStr = line.slice(5).trim();
          if (!dataStr) continue;
          let parsed;
          try { parsed = JSON.parse(dataStr); } catch { continue; }
          dispatch(eventType, parsed, cb);
          eventType = "message";
        }
      }
    }
  } catch {
    cb.onError?.({ message: "连接中断，请重试", retryable: true });
  }
}

/**
 * 工作流执行 SSE 流式消费。按拓扑顺序逐节点执行绑定的 skill。
 *
 * @param {number} projectId
 * @param {number} runId
 * @param {{content:string, nodes:object[], edges:object[], attachments?:string[]}} payload
 * @param {{onNodeStart?,onToken?,onNodeEnd?,onTool?,onError?,onDone?}} cb
 */
export async function workflowExecute(projectId, runId, payload, cb) {
  let resp;
  try {
    resp = await fetch(
      BASE + `/projects/${projectId}/runs/${runId}/workflow-execute`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        credentials: "include",
      }
    );
  } catch (e) {
    cb.onError?.({ detail: "网络连接失败，请检查网络后重试", retryable: true });
    return;
  }
  if (!resp.ok) {
    if (resp.status === 401) {
      if (typeof window !== "undefined") window.location.href = "/login";
      cb.onError?.({ detail: "请先登录", retryable: false });
      return;
    }
    const err = await resp.json().catch(() => ({}));
    cb.onError?.({ detail: err.detail || "请求失败", retryable: false });
    return;
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let eventType = "message";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop();
      for (const raw of lines) {
        const line = raw.replace(/\r$/, "");
        if (line.startsWith("event:")) {
          eventType = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          const dataStr = line.slice(5).trim();
          if (!dataStr) continue;
          try {
            const data = JSON.parse(dataStr);
            console.log("[SSE] event:", eventType, data);
            if (eventType === "node_start") {
              cb.onNodeStart?.(data);
            } else if (eventType === "token") {
              cb.onToken?.(data);
            } else if (eventType === "node_end") {
              cb.onNodeEnd?.(data);
            } else if (eventType === "tool") {
              cb.onTool?.(data);
            } else if (eventType === "error") {
              cb.onError?.(data);
              break;
            } else if (eventType === "done") {
              cb.onDone?.(data);
            }
          } catch (e) { console.warn("[SSE] parse error:", e); }
        }
      }
    }
  } catch (e) {
    cb.onError?.({ detail: "连接中断", retryable: true });
  }
}

// 接口契约模块：契约列表 / 配置编辑 / 调试运行。数据来自后端本地镜像（同步自元平台只读接口）。
const contractBase = (pid) => "/projects/" + pid + "/automation/api/contracts";

export const contractApi = {
  meta: (pid) => request("GET", contractBase(pid) + "/meta"),
  sync: (pid, body = {}) => request("POST", contractBase(pid) + "/sync", { body }),
  listOperations: (pid, filters = {}) =>
    request("GET", contractBase(pid) + "/operations" + queryString(filters)),
  getOperation: (pid, opId) => request("GET", contractBase(pid) + "/operations/" + opId),
  updateOperation: (pid, opId, body) =>
    request("PUT", contractBase(pid) + "/operations/" + opId, { body }),
  domains: (pid) => request("GET", contractBase(pid) + "/domains"),
  environments: (pid) => request("GET", contractBase(pid) + "/environments"),
  execute: (pid, opId, body) =>
    request("POST", contractBase(pid) + "/operations/" + opId + "/execute", { body }),
  listRuns: (pid, filters = {}) =>
    request("GET", contractBase(pid) + "/runs" + queryString(filters)),
  getRun: (pid, runId) => request("GET", contractBase(pid) + "/runs/" + runId),
  deleteRun: (pid, runId) => request("DELETE", contractBase(pid) + "/runs/" + runId),
};
