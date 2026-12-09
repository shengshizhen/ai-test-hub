import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { ApiError, automationApi } from "../../api.js";
import MarkdownReport from "../../components/MarkdownReport.jsx";
import PaginationControls from "../../components/Pagination.jsx";
import { useToast } from "../../components/Toast.jsx";
import { useProject } from "../../context/ProjectContext.jsx";

const interfaceDraft = {
  name: "",
  method: "GET",
  path: "/health",
  url: "",
  scheme: "",
  host: "",
  path_with_query: "",
  headers: "{}",
  request_params: "{}",
  body: "",
  assertions: '[{"type":"status_code","op":"eq","value":200}]',
  wait_assertion: '{"enabled":false,"json_path":"$.ok","operator":"equals","expected":true}',
  parameter_extractors: "[]",
  ai_assertion_params: '{"enabled":false,"prompt":""}',
};

const uiCaseDraft = {
  name: "",
  priority: "P0",
  natural_language: "",
  assertion_text: "",
};

function useAutomationData(loader, deps) {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async (options = {}) => {
    if (!options.keepCurrent) setItems([]);
    setLoading(true);
    try {
      setItems(await loader());
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps

  const updateItems = useCallback((updater) => {
    setItems((current) => (typeof updater === "function" ? updater(current) : current));
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { items, loading, refresh, updateItems };
}

function parseJson(text, fallback) {
  if (!String(text || "").trim()) return fallback;
  return JSON.parse(text);
}

function safeParseJson(text, fallback) {
  try {
    return parseJson(text, fallback);
  } catch {
    return fallback;
  }
}

function stringifyJson(value, fallback = "{}") {
  if (value === undefined || value === null || value === "") return fallback;
  return JSON.stringify(value, null, 2);
}

function formatTime(value) {
  if (!value) return "-";
  const source = value instanceof Date ? value : String(value);
  const normalized = source instanceof Date || /(?:Z|[+-]\d{2}:?\d{2})$/i.test(source)
    ? source
    : `${source}+08:00`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat("zh-CN", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(date);
}

function formattedResultValue(value, fallback = "-") {
  if (value === null || value === undefined || value === "") return fallback;
  if (typeof value !== "string") return JSON.stringify(value, null, 2);
  try {
    return JSON.stringify(JSON.parse(value), null, 2);
  } catch {
    return value;
  }
}

function statusText(status) {
  const map = {
    draft: "草稿",
    parsing: "解析中",
    pending_debug: "待调试",
    planned: "\u5df2\u89c4\u5212",
    plan_incomplete: "\u89c4\u5212\u4e0d\u5b8c\u6574",
    compile_failed: "\u7f16\u8bd1\u5931\u8d25",
    parse_failed: "解析失败",
    running: "运行中",
    debug_running: "调试中",
    debug_passed: "调试通过",
    debug_failed: "调试失败",
    pending: "待执行",
    queued: "排队中",
    completed: "已完成",
     execution_running: "执行中",
    passed: "通过",
    failed: "失败",
    online: "在线",
    offline: "离线",
    auth_failed: "认证失败",
  };
  return map[status] || status || "-";
}

function qualityGateOf(item) {
  return item?.quality_gate || item?.metadata?.quality_gate || {};
}

function qualityIssueText(quality) {
  const issue = quality?.blocking_issues?.[0];
  if (!issue) return "";
  if (issue.text) return issue.text;
  if (issue.quality_gate) return qualityIssueText(issue.quality_gate);
  return "存在未覆盖的关键步骤";
}

function canRunUiItem(item) {
  const quality = qualityGateOf(item);
  return item?.status !== "plan_incomplete" && quality.status !== "blocked";
}

function planQualityGate(plan, caseById) {
  const ownQuality = qualityGateOf(plan);
  if (ownQuality.status) return ownQuality;
  const blockedCases = (plan?.case_ids || []).map((id) => caseById.get(id)).filter((item) => item && !canRunUiItem(item));
  if (!blockedCases.length) return { status: "passed", critical_step_coverage: 1, blocking_issues: [] };
  const coverage = Math.min(...blockedCases.map((item) => qualityGateOf(item).critical_step_coverage ?? 0));
  return { status: "blocked", critical_step_coverage: coverage, blocking_issues: blockedCases.map((item) => ({ case_id: item.id, text: qualityIssueText(qualityGateOf(item)) || `${item.name} 待完善` })) };
}
function planBindingState(plan, caseById) {
  const bindings = plan?.case_bindings || [];
  if ((plan?.case_ids || []).length !== bindings.length) return "needs_sync";
  for (const binding of bindings) {
    const item = caseById.get(Number(binding.case_id));
    if (!item) return "missing";
    if (!canRunUiItem(item)) return "blocked";
    if (Number(binding.script_version || 0) !== Number(item.script_version || 0)) return "needs_sync";
    if (binding.script_hash && item.script_hash && binding.script_hash !== item.script_hash) return "needs_sync";
  }
  return "synced";
}

function planBindingText(status) {
  return { synced: "\u5df2\u540c\u6b65", needs_sync: "\u5f85\u540c\u6b65", blocked: "\u5f85\u5b8c\u5584", missing: "\u7528\u4f8b\u7f3a\u5931" }[status] || "\u5f85\u540c\u6b65";
}

function canViewCaseScript(status) {
  return ["passed", "failed", "debug_passed", "debug_failed", "debug_running"].includes(status);
}

function needsScriptReview(row) {
  return row?.script_review_status === "pending_review" || row?.latest_result?.healing?.manual_review_required;
}

function scriptReviewMessage(value) {
  return value || "脚本已自愈，待人工审核";
}

function selfHealingTerminalMessage(task = {}) {
  const status = String(task.status || "");
  if (status === "passed_pending_review") return task.message || "AI 自愈完成，脚本验证通过，等待审核";
  if (status === "skipped") return task.message || task.failure_reason || "AI 自愈已跳过";
  if (status === "failed") return task.message || task.failure_reason || "AI 自愈失败，原脚本未修改";
  return task.message || task.failure_reason || "";
}

function selfHealingToastType(status) {
  if (status === "failed") return "error";
  if (status === "skipped") return "warning";
  return "success";
}

function isSelfHealingNonHealableError(error) {
  return error instanceof ApiError && error.status === 409;
}

function ScriptReviewBadge({ row }) {
  if (!needsScriptReview(row)) return null;
  return <span className="automation-script-review-badge">自愈待审核</span>;
}

function StatusPill({ status }) {
  const cls = ["passed", "completed", "debug_passed", "pending_debug", "online"].includes(status)
    ? "enabled"
    : ["failed", "debug_failed", "parse_failed", "offline"].includes(status)
      ? "error"
      : ["execution_running", "debug_running", "running", "parsing"].includes(status)
        ? "testing"
        : "draft";
  return <span className={`status ${cls} ${status || ""}`}><span className="status-dot" />{statusText(status)}</span>;
}

function ImportStatusPill({ status }) {
  const label = {
    pending: "待解析",
    running: "解析中",
    completed: "解析完成",
    failed: "解析失败",
  }[status] || status || "-";
  const cls = status === "completed" ? "enabled" : status === "failed" ? "error" : status === "running" ? "testing" : "draft";
  return <span className={`status ${cls} ${status || ""}`}><span className="status-dot" />{label}</span>;
}

function reportResultText(summary = {}) {
  const passed = summary.passed ?? summary.scenario_passed ?? summary.case_passed ?? summary.interface_passed ?? 0;
  const total = summary.total ?? summary.scenario_total ?? summary.case_total ?? summary.interface_total ?? 0;
  return `通过 ${passed} / ${total}`;
}

function apiReportStatusText(summary = {}) {
  const status = String(summary.status || "").toUpperCase();
  if (status === "PASSED") return "测试通过";
  if (status === "FAILED") return "测试失败";
  return statusText(String(summary.status || "").toLowerCase());
}

function apiReportStatusClass(summary = {}) {
  const status = String(summary.status || "").toUpperCase();
  if (status === "PASSED") return "passed";
  if (status === "FAILED") return "failed";
  return "pending";
}

function formatDurationMs(value) {
  const ms = Number(value || 0);
  if (!Number.isFinite(ms) || ms <= 0) return "-";
  if (ms < 1000) return `${Math.round(ms)}ms`;
  if (ms < 60000) {
    const seconds = ms / 1000;
    return `${Number.isInteger(seconds) ? seconds : seconds.toFixed(1)}s`;
  }
  const minutes = Math.floor(ms / 60000);
  const seconds = Math.round((ms % 60000) / 1000);
  return `${minutes}m${seconds}s`;
}

function reportScenarioStatusText(status) {
  const normalized = String(status || "").toUpperCase();
  if (normalized === "PASSED") return "通过";
  if (normalized === "FAILED") return "失败";
  return statusText(String(status || "").toLowerCase());
}

function reportScenarios(report) {
  return Array.isArray(report?.logs) ? report.logs : [];
}

function reportInterfaceRows(scenario) {
  return Array.isArray(scenario?.interfaces) ? scenario.interfaces : [];
}

function reportHasValue(value) {
  if (value === undefined || value === null || value === "") return false;
  if (Array.isArray(value)) return value.length > 0;
  if (typeof value === "object") return Object.keys(value).length > 0;
  return true;
}

function reportPreview(value, limit = 360) {
  if (!reportHasValue(value)) return "";
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return text.length > limit ? `${text.slice(0, limit).trimEnd()}…` : text;
}

function reportAssertionSummary(assertions) {
  const rows = Array.isArray(assertions) ? assertions : [];
  if (!rows.length) return "无断言";
  const failed = rows.filter((item) => item?.passed === false).length;
  const passed = rows.filter((item) => item?.passed === true).length;
  if (failed > 0) return `${passed}/${rows.length} 通过，${failed} 失败`;
  return `${rows.length}/${rows.length} 通过`;
}

function reportVariableEntries(value) {
  return value && typeof value === "object" && !Array.isArray(value) ? Object.entries(value) : [];
}

function reportAiAnalyses(scenarios) {
  return scenarios.flatMap((scenario) =>
    reportInterfaceRows(scenario)
      .filter((item) => item.ai_error_analysis)
      .map((item) => ({
        key: `${scenario.scenario_id || "scenario"}-${item.interface_id || item.sequence || item.name}`,
        title: item.name || `${item.method || ""} ${item.url || ""}`.trim() || "失败接口",
        content: item.ai_error_analysis,
      })),
  );
}

function apiReportFailureRows(scenarios) {
  return scenarios.flatMap((scenario) => reportInterfaceRows(scenario)
    .filter((item) => !item.passed || item.error || String(item.status || "").toUpperCase() === "FAILED")
    .map((item) => ({
      key: `${scenario.scenario_id || scenario.scenario_name}-${item.interface_id || item.name}`,
      scenario,
      item,
      reason: item.error || reportAssertionSummary(item.assertions) || "执行失败",
    })));
}

function reportSummaryValue(summary, key, fallback) {
  const value = summary?.[key];
  return value === undefined || value === null ? fallback : value;
}

function uiReportStatusText(summary = {}) {
  if (summary.status_text) return summary.status_text;
  const status = String(summary.status || "").toUpperCase();
  if (status === "PASSED") return "执行通过";
  if (status === "FAILED") return "执行失败";
  if (status === "RUNNING") return "执行中";
  return statusText(String(summary.status || "").toLowerCase());
}

function uiReportStatusClass(summary = {}) {
  const status = String(summary.status || "").toUpperCase();
  if (status === "PASSED") return "passed";
  if (status === "FAILED") return "failed";
  return "pending";
}

function uiReportCases(report) {
  return Array.isArray(report?.cases) ? report.cases : [];
}

function uiReportCaseStatusText(status) {
  const normalized = String(status || "").toLowerCase();
  if (normalized === "passed") return "通过";
  if (normalized === "failed") return "失败";
  if (normalized === "running") return "运行中";
  return statusText(normalized);
}

function uiReportMarkdownValue(value) {
  if (!value) return "";
  return typeof value === "string" ? value : `\`\`\`json\n${JSON.stringify(value, null, 2)}\n\`\`\``;
}

function uiReportAiEntries(report) {
  const source = report?.ai_analysis || {};
  const entries = [];
  const push = (title, value) => {
    if (reportHasValue(value)) entries.push({ title, value });
  };
  push("AI 后置断言", source.post_assertion ?? report?.ai_assertion ?? report?.post_assertion);
  push("AI 错误分析", source.failure_analysis ?? report?.failure_analysis ?? report?.ai_error_analysis);
  return entries;
}

function uiReportCaseStatusClass(status) {
  const normalized = String(status || "").toLowerCase();
  if (normalized === "passed") return "passed";
  if (normalized === "failed") return "failed";
  return "pending";
}

function uiReportArtifactEntries(report) {
  const cases = uiReportCases(report);
  const direct = report?.artifacts;
  if (direct && typeof direct === "object") {
    return Object.entries(direct).flatMap(([key, value]) => (
      Array.isArray(value)
        ? value.map((item) => [`${key}`, item])
        : []
    ));
  }
  return cases.flatMap((item) => {
    const artifacts = item?.artifacts;
    if (!artifacts || typeof artifacts !== "object") return [];
    return Object.entries(artifacts).flatMap(([key, value]) => (
      Array.isArray(value)
        ? value.map((entry) => [`${item.case_name || item.case_id || "case"} / ${key}`, entry])
        : []
    ));
  });
}

function uiReportCount(report, key, fallback = 0) {
  const summary = report?.summary || {};
  const value = summary?.[key];
  if (value !== undefined && value !== null) return Number(value) || 0;
  return fallback;
}

function uiReportDetailMeta(report) {
  const summary = report?.summary || {};
  const cases = uiReportCases(report);
  const casePassed = uiReportCount(report, "case_passed", cases.filter((item) => String(item.status || "").toLowerCase() === "passed").length);
  const caseTotal = uiReportCount(report, "case_total", cases.length);
  const stepPassed = uiReportCount(report, "step_passed", cases.reduce((total, item) => total + Number(item.step_passed || 0), 0));
  const stepTotal = uiReportCount(report, "step_total", cases.reduce((total, item) => total + Number(item.step_total || 0), 0));
  const screenshotTotal = uiReportCount(report, "screenshot_total", cases.reduce((total, item) => total + Number((item.artifacts?.screenshots || []).length), 0));
  const videoTotal = uiReportCount(report, "video_total", cases.reduce((total, item) => total + Number((item.artifacts?.videos || []).length), 0));
  const traceTotal = uiReportCount(report, "trace_total", cases.reduce((total, item) => total + Number((item.artifacts?.traces || []).length), 0));
  const passRate = summary.pass_rate ?? (caseTotal ? Number(((casePassed / caseTotal) * 100).toFixed(1)) : 0);
  const durationText = summary.duration_text || formatDurationMs(summary.duration_ms);
  const startedAt = report?.report?.started_at || report?.started_at;
  const endedAt = report?.report?.ended_at || report?.ended_at;
  return [
    { label: "用例", value: `${casePassed}/${caseTotal}` },
    { label: "步骤", value: `${stepPassed}/${stepTotal}` },
    { label: "通过率", value: `${passRate}%` },
    { label: "耗时", value: durationText },
    { label: "截图", value: String(screenshotTotal) },
    { label: "视频", value: String(videoTotal) },
    { label: "Trace", value: String(traceTotal) },
    { label: "开始时间", value: startedAt ? formatTime(startedAt) : "-" },
    { label: "结束时间", value: endedAt ? formatTime(endedAt) : "-" },
  ];
}

function UiReportCaseCard({ item }) {
  const status = String(item.status || "").toLowerCase();
  const rows = Array.isArray(item.steps) ? item.steps : [];
  const passedCount = Number(item.step_passed ?? rows.filter((step) => String(step.status || "").toLowerCase() === "passed").length);
  const totalCount = Number(item.step_total ?? rows.length);
  return (
    <article className="automation-report-case-card">
      <div className="automation-report-case-head">
        <div>
          <strong>{item.case_name || item.name || `用例 ${item.case_id || "-"}`}</strong>
          <span>{item.task_description || item.assertion_description || item.final_title || "-"}</span>
        </div>
        <span className={`automation-report-result ${uiReportCaseStatusClass(status)}`}>{item.status_text || uiReportCaseStatusText(status)}</span>
      </div>
      <div className="automation-report-case-meta">
        <span>步骤 {passedCount}/{totalCount}</span>
        <span>{item.final_title || item.final_url || "-"}</span>
      </div>
      {item.final_url && <code className="automation-report-case-code">{item.final_url}</code>}
    </article>
  );
}

function uiReportArtifactsByKind(report, kind) {
  const cases = uiReportCases(report);
  const caseArtifacts = cases.flatMap((item, caseIndex) => {
    const artifacts = item?.artifacts || {};
    const values = Array.isArray(artifacts[kind]) ? artifacts[kind] : [];
    return values.map((value, index) => ({
      key: `${item.case_id || caseIndex}-${kind}-${index}`,
      title: item.case_name || item.name || `用例 ${item.case_id || caseIndex + 1}`,
      value,
    }));
  });
  if (caseArtifacts.length > 0) return caseArtifacts;
  const directValues = Array.isArray(report?.artifacts?.[kind]) ? report.artifacts[kind] : [];
  return directValues.map((value, index) => ({
    key: `${kind}-${index}`,
    title: report?.title || "报告产物",
    value,
  }));
}

function uiReportArtifactValue(value) {
  if (!value) return "";
  if (typeof value === "string") return value;
  if (typeof value === "object") return value.url || value.path || value.file || value.value || "";
  return String(value);
}

function uiReportArtifactName(value) {
  const text = uiReportArtifactValue(value);
  return text.split(/[\\/]/).filter(Boolean).pop() || text || "artifact";
}

function uiReportArtifactUrl(projectId, value) {
  const path = uiReportArtifactValue(value);
  if (!path) return "";
  if (/^(https?:|data:|blob:)/i.test(path) || path.startsWith("/api/")) return path;
  return `/api/projects/${projectId}/automation/ui/artifacts/file?path=${encodeURIComponent(path)}`;
}

function UiReportLogGroup({ item }) {
  const steps = Array.isArray(item.steps) ? item.steps : [];
  return (
    <div className="automation-report-log-group">
      <div className="automation-report-log-title">{item.case_name || item.name || `用例 ${item.case_id || "-"}`}</div>
      {!steps.length && <div className="automation-empty-row">暂无步骤日志</div>}
      {steps.map((step, index) => {
        const stepStatus = String(step.status || "").toLowerCase();
        return (
          <div key={`${item.case_id || item.case_name || "case"}-${step.index || index}`} className={`automation-log-item ${stepStatus === "passed" ? "pass" : "fail"}`}>
            <div className="automation-report-log-head">
              <b>步骤 {step.index ?? index + 1}</b>
              <span className={`automation-report-result ${uiReportCaseStatusClass(stepStatus)}`}>{step.status_text || uiReportCaseStatusText(stepStatus)}</span>
            </div>
            <div className="automation-report-request-line">
              <span>{step.action || "-"}</span>
              <span>{step.description || "-"}</span>
            </div>
            <div className="automation-report-log-meta">
              <span>耗时：{formatDurationMs(step.duration_ms)}</span>
              {step.screenshot && <span>截图：{step.screenshot}</span>}
              {step.error && <span>错误：{step.error}</span>}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function UiReportArtifactPanel({ report, kind, emptyText, projectId }) {
  const items = uiReportArtifactsByKind(report, kind);
  const isVideo = kind === "videos";
  return (
    <section className="automation-report-tab-panel">
      {items.length > 0 ? (
        <div className="automation-report-media-grid">
          {items.map((item) => (
            <div key={item.key} className="automation-report-media-card">
              <div className="automation-report-media-preview">
                {isVideo ? (
                  <video
                    aria-label={`${item.title} - ${uiReportArtifactName(item.value)}`}
                    className="automation-report-media-video"
                    controls
                    src={uiReportArtifactUrl(projectId, item.value)}
                  />
                ) : (
                  <img
                    alt={`${item.title} - ${uiReportArtifactName(item.value)}`}
                    className="automation-report-media-image"
                    loading="lazy"
                    src={uiReportArtifactUrl(projectId, item.value)}
                  />
                )}
              </div>
              <span title={uiReportArtifactValue(item.value)}>{item.title} · {uiReportArtifactName(item.value)}</span>
            </div>
          ))}
        </div>
      ) : (
        <div className="automation-empty-row">{emptyText}</div>
      )}
    </section>
  );
}

function UiReportDetail({ report }) {
  const { projectId } = useProject();
  const [activeTab, setActiveTab] = useState("screenshots");
  const [aiOpen, setAiOpen] = useState(true);
  const summary = report?.summary || {};
  const meta = uiReportDetailMeta(report);
  const aiNotes = uiReportAiEntries(report);
  const planName = report?.test_plan?.name || report?.title || report?.report?.name || "测试报告";
  const projectName = report?.test_plan?.project_name || "-";
  const statusClass = uiReportStatusClass(summary);
  const mediaProjectId = report?.project_id || projectId;

  return (
    <div className="automation-report-detail automation-ui-report-detail">
      <section className="automation-report-hero automation-report-hero--ui">
        <div>
          <div className="automation-report-eyebrow">智能 UI 自动化报告</div>
          <h2>{report.title || planName}</h2>
          <p>{projectName} · {planName} · {formatTime(report?.created_at || report?.report?.started_at)}</p>
        </div>
        <span className={`automation-report-status ${statusClass}`}>{uiReportStatusText(summary)}</span>
      </section>

      <section className="automation-report-stat-grid automation-report-stat-grid--ui">
        {meta.slice(0, 4).map((item) => (
          <div key={item.label}>
            <span>{item.label}</span>
            <strong>{item.value}</strong>
          </div>
        ))}
      </section>

      {aiNotes.length > 0 && (
        <section className="automation-report-ai automation-report-ai--ui">
          <button type="button" onClick={() => setAiOpen(!aiOpen)}>
            <span>AI 错误分析</span>
            <b>{aiNotes.length}条</b>
            <span>{aiOpen ? "⌃" : "⌄"}</span>
          </button>
          {aiOpen && (
            <div className="automation-report-ai-body automation-report-ai-body--compact">
              {aiNotes.map((item, index) => (
                <div key={`${report.id || "report"}-ai-${index}`} className="automation-report-ai-item">
                  <div>{item.title}</div>
                  <MarkdownReport content={uiReportMarkdownValue(item.value)} />
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      <section className="automation-report-ui-layout automation-report-ui-layout--single">
        <div className="automation-report-ui-main">
          <div className="automation-report-tabs automation-report-tabs--ui" role="tablist" aria-label="UI 报告详情菜单">
            <button className={activeTab === "screenshots" ? "active" : ""} type="button" onClick={() => setActiveTab("screenshots")}>截图</button>
            <button className={activeTab === "videos" ? "active" : ""} type="button" onClick={() => setActiveTab("videos")}>视频</button>
            <button className={activeTab === "markdown" ? "active" : ""} type="button" onClick={() => setActiveTab("markdown")}>Markdown报告</button>
          </div>

          {activeTab === "screenshots" ? (
            <UiReportArtifactPanel report={report} kind="screenshots" emptyText="暂无截图" projectId={mediaProjectId} />
          ) : activeTab === "videos" ? (
            <UiReportArtifactPanel report={report} kind="videos" emptyText="暂无视频" projectId={mediaProjectId} />
          ) : (
            <section className="automation-report-markdown">
              {report?.content ? <MarkdownReport content={report.content} /> : <div className="automation-empty-row">暂无报告内容</div>}
            </section>
          )}
        </div>
      </section>
    </div>
  );
}

function MethodPill({ method }) {
  const cls = method === "POST" ? "method-post" : method === "DELETE" ? "method-delete" : "method-get";
  return <span className={`automation-method ${cls}`}>{method || "GET"}</span>;
}

function PageShell({ title, description, stats, actions, children, className = "" }) {
  return (
    <div className={`page automation-page ${className}`.trim()}>
      <div className="automation-page-header">
        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
        {actions && <div className="automation-page-actions">{actions}</div>}
      </div>
      <div className="stats-row automation-stats">
        {stats.map((stat) => (
          <div key={stat.label} className="stat-card">
            <div className="label">{stat.label}</div>
            <div className="value">{stat.value}</div>
            {stat.sub && <div className="sub">{stat.sub}</div>}
          </div>
        ))}
      </div>
      {children}
    </div>
  );
}

function FilterBar({ children }) {
  return <div className="automation-filter-bar">{children}</div>;
}

function DataTable({ columns, rows, loading, empty = "暂无数据", tableClassName = "", wrapClassName = "", pagination = false, paginationResetKey = "" }) {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));
  const visibleRows = pagination ? rows.slice((page - 1) * pageSize, page * pageSize) : rows;
  useEffect(() => setPage(1), [paginationResetKey]);
  useEffect(() => setPage((current) => Math.min(current, pageCount)), [pageCount]);
  return (
    <>
      <div className={`automation-table-wrap ${wrapClassName}`.trim()}>
        <table className={`automation-table ${tableClassName}`.trim()}>
          <thead>
            <tr>{columns.map((column) => <th key={column.key} className={column.className || ""} style={column.width ? { width: column.width } : undefined}>{column.title}</th>)}</tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td className="automation-empty" colSpan={columns.length}>加载中...</td></tr>
            ) : rows.length === 0 ? (
              <tr><td className="automation-empty" colSpan={columns.length}>{empty}</td></tr>
            ) : visibleRows.map((row) => (
              <tr key={row.id}>
                {columns.map((column) => (
                  <td
                    key={column.key}
                    className={[column.className || "", column.ellipsis ? "automation-ellipsis-cell" : ""].filter(Boolean).join(" ")}
                    style={column.width ? { width: column.width } : undefined}
                    title={column.tooltip ? column.tooltip(row) : undefined}
                  >
                    {column.render ? column.render(row) : row[column.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {pagination && <PaginationControls total={rows.length} page={page} pageSize={pageSize} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
    </>
  );
}

function Modal({ title, open, onClose, children, footer, size = "normal" }) {
  if (!open) return null;
  return (
    <div className="modal-mask" onClick={onClose}>
      <div className={`modal automation-modal automation-modal-${size}`} onClick={(event) => event.stopPropagation()}>
        <div className="modal-header">
          <h3>{title}</h3>
          <button className="modal-close" type="button" onClick={onClose}>×</button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-footer">{footer}</div>}
      </div>
    </div>
  );
}

function Drawer({ title, open, onClose, children, size = "normal" }) {
  if (!open) return null;
  return (
    <div className="automation-drawer-mask" onClick={onClose}>
      <aside className={`automation-drawer automation-drawer-${size}`} onClick={(event) => event.stopPropagation()}>
        <header>
          <h3>{title}</h3>
          <button className="modal-close" type="button" onClick={onClose}>×</button>
        </header>
        <div className="automation-drawer-body">{children}</div>
      </aside>
    </div>
  );
}

function FormRow({ label, children, required = false, full = false }) {
  return (
    <label className={`automation-form-row${full ? " full" : ""}`}>
      <span>{required && <b>*</b>}{label}</span>
      {children}
    </label>
  );
}

function EllipsisText({ value, className = "" }) {
  const text = value || "-";
  return <span className={`automation-ellipsis automation-tooltip ${className}`.trim()} title={text} data-tooltip={text}>{text}</span>;
}

function environmentVariableRows(variables = {}) {
  return Object.entries(variables || {}).map(([name, raw], index) => ({
    id: `${name}-${index}`,
    name,
    value: typeof raw === "object" && raw !== null && "value" in raw ? raw.value ?? "" : raw ?? "",
    description: typeof raw === "object" && raw !== null ? raw.description || "" : "",
    editing: false,
  }));
}

function environmentVariablesFromRows(rows) {
  return rows.reduce((acc, row) => {
    const name = String(row.name || "").trim();
    if (!name) return acc;
    acc[name] = {
      value: row.value ?? "",
      description: row.description || "",
    };
    return acc;
  }, {});
}

function toInterfaceDraft(item = {}) {
  return {
    name: item.name || "",
    method: item.method || "GET",
    path: item.path || "/health",
    url: item.url || "",
    scheme: item.scheme || "",
    host: item.host || "",
    path_with_query: item.path_with_query || "",
    headers: stringifyJson(item.headers, "{}"),
    request_params: stringifyJson(item.request_params, "{}"),
    body: stringifyJson(item.body, ""),
    assertions: stringifyJson(item.assertions || [{ type: "status_code", op: "eq", value: 200 }], "[]"),
    wait_assertion: stringifyJson(item.wait_assertion || { enabled: false }, "{}"),
    parameter_extractors: stringifyJson(item.parameter_extractors || [], "[]"),
    ai_assertion_params: stringifyJson(item.ai_assertion_params || { enabled: false, prompt: "" }, "{}"),
  };
}

function interfacePayload(form) {
  return {
    name: form.name,
    method: form.method,
    path: form.path,
    url: form.url || "",
    scheme: form.scheme || "",
    host: form.host || "",
    path_with_query: form.path_with_query || "",
    headers: parseJson(form.headers, {}),
    request_params: parseJson(form.request_params, {}),
    body: parseJson(form.body, null),
    assertions: parseJson(form.assertions, []).map(({ name, enabled, ...assertion }) => assertion),
    wait_assertion: parseJson(form.wait_assertion, {}),
    parameter_extractors: parseJson(form.parameter_extractors, []).map(({ enabled, ...extractor }) => extractor),
    ai_assertion_params: parseJson(form.ai_assertion_params, {}),
  };
}

function toUiCaseDraft(item = {}) {
  const naturalLanguage = item.natural_language || item.description || "";
  return {
    name: item.name || "",
    priority: item.priority || "P0",
    natural_language: naturalLanguage,
    assertion_text: item.assertion_text || "",
  };
}

function uiCasePayload(form) {
  return {
    name: form.name.trim(),
    priority: form.priority || "P0",
    natural_language: form.natural_language || "",
    description: form.natural_language || "",
    assertion_text: form.assertion_text || "",
  };
}

function artifactList(run, key) {
  const direct = run?.artifacts?.[key];
  if (Array.isArray(direct)) return direct;
  return (Array.isArray(run?.logs) ? run.logs : []).flatMap((item) => item?.artifacts?.[key] || []);
}

function UiEvidenceSection({ title, items }) {
  if (!items?.length) return null;
  return (
    <section className="automation-evidence-section">
      <h4>{title}</h4>
      <div className="automation-evidence-list">
        {items.map((item) => <code key={item} className="automation-evidence-path">{item}</code>)}
      </div>
    </section>
  );
}

function UiAnalysisBlock({ title, value }) {
  if (!value || (typeof value === "object" && Object.keys(value).length === 0)) return null;
  return (
    <section className="automation-evidence-section">
      <h4>{title}</h4>
      <pre className="automation-json compact">{typeof value === "string" ? value : JSON.stringify(value, null, 2)}</pre>
    </section>
  );
}

function interfaceAddress(row = {}) {
  return row.url || row.path_with_query || row.path || "";
}

function assetVersionText(row = {}) {
  if (!row.asset_id) return "未关联资产";
  const current = row.asset_version ? `v${row.asset_version}` : "未记录版本";
  const latest = row.asset_latest_version ? `最新 v${row.asset_latest_version}` : "";
  return [row.asset_name || `资产 #${row.asset_id}`, current, latest].filter(Boolean).join(" / ");
}

function runSummaryText(run) {
  if (!run) return "";
  const summary = run.summary || {};
  return `总数：${summary.total ?? 0}　通过：${summary.passed ?? 0}　失败：${summary.failed ?? 0}　环境：${run.environment_id ? `#${run.environment_id}` : "无环境"}`;
}

function previewValueText(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function InterfaceAssignForm({ value, onChange }) {
  const [activeTab, setActiveTab] = useState("params");
  const assertions = Array.isArray(safeParseJson(value.assertions, [])) ? safeParseJson(value.assertions, []) : [];
  const extractors = Array.isArray(safeParseJson(value.parameter_extractors, [])) ? safeParseJson(value.parameter_extractors, []) : [];
  const aiParams = safeParseJson(value.ai_assertion_params, {});
  const statusAssertion = assertions.find((item) => item.type === "status_code") || { type: "status_code", op: "eq", value: 200 };
  const customAssertions = assertions
    .map((item, index) => ({ item, index }))
    .filter(({ item }) => item.type !== "status_code");
  const writeAssertions = (rows) => onChange({ ...value, assertions: JSON.stringify(rows, null, 2) });
  const writeExtractors = (rows) => onChange({ ...value, parameter_extractors: JSON.stringify(rows, null, 2) });
  const writeAiParams = (next) => onChange({ ...value, ai_assertion_params: JSON.stringify(next, null, 2) });
  const updateStatusAssertion = (statusCode) => {
    const next = [...assertions];
    const index = next.findIndex((item) => item.type === "status_code");
    const row = { ...statusAssertion, type: "status_code", op: "eq", value: Number(statusCode) || 0 };
    if (index >= 0) next[index] = row;
    else next.unshift(row);
    writeAssertions(next);
  };
  const addAssertion = () => writeAssertions([
    ...assertions,
    { type: "json_path", path: "$.code", op: "eq", value: "" },
  ]);
  const updateAssertion = (index, patch) => {
    const next = [...assertions];
    next[index] = { ...next[index], ...patch };
    writeAssertions(next);
  };
  const removeAssertion = (index) => writeAssertions(assertions.filter((_, rowIndex) => rowIndex !== index));
  const addExtractor = () => writeExtractors([...extractors, { name: "", json_path: "$.data.token" }]);
  const updateExtractor = (index, patch) => {
    const next = [...extractors];
    next[index] = { ...next[index], ...patch };
    writeExtractors(next);
  };
  const removeExtractor = (index) => writeExtractors(extractors.filter((_, rowIndex) => rowIndex !== index));
  return (
    <div className="automation-assign-form" data-active-tab={activeTab}>
     <FormRow label="接口名称" required><input className="form-input" value={value.name} onChange={(e) => onChange({ ...value, name: e.target.value })} /></FormRow>
      <FormRow label="请求方法" required>
        <select className="form-select" value={value.method} onChange={(e) => onChange({ ...value, method: e.target.value })}>
          {["GET", "POST", "PUT", "PATCH", "DELETE"].map((method) => <option key={method}>{method}</option>)}
        </select>
      </FormRow>
      <FormRow label="接口路径" required full><input className="form-input" value={value.path} onChange={(e) => onChange({ ...value, path: e.target.value })} /></FormRow>
      <FormRow label="完整 URL" full><input className="form-input" placeholder="HAR 解析出的 http/https 完整地址" value={value.url || ""} onChange={(e) => onChange({ ...value, url: e.target.value })} /></FormRow>
      <div className="api-request-tab-list automation-assign-tabs" role="tablist" aria-label="接口请求配置">
        {[['params', '请求参数'], ['headers', 'Header'], ['body', 'Body'], ['assertions', '断言'], ['extractors', '提取器']].map(([key, label]) => (
          <button key={key} type="button" role="tab" aria-selected={activeTab === key} className={activeTab === key ? "active" : ""} onClick={() => setActiveTab(key)}>{label}</button>
        ))}
      </div>
      <div className="api-interface-tab-panel" data-tab="headers">
        <FormRow label="请求头 JSON" full><textarea className="form-input automation-code" value={value.headers} onChange={(e) => onChange({ ...value, headers: e.target.value })} /></FormRow>
      </div>
      <div className="api-interface-tab-panel" data-tab="params">
        <FormRow label="请求参数 JSON" full><textarea className="form-input automation-code" value={value.request_params} onChange={(e) => onChange({ ...value, request_params: e.target.value })} /></FormRow>
      </div>
      <section className="automation-assign-section full api-interface-tab-panel" data-tab="body">
        <div className="automation-section-title">Body</div>
        <textarea className="form-input automation-code large" placeholder="请输入请求体，支持 {{变量名}}" value={value.body} onChange={(e) => onChange({ ...value, body: e.target.value })} />
      </section>
      <section className="automation-assign-section full api-interface-tab-panel" data-tab="assertions">
        <div className="automation-section-title">
          <span>断言</span>
          <span className="automation-section-actions"><button className="automation-action" type="button">查看变量</button><button className="automation-action primary" type="button" onClick={addAssertion}>新增</button></span>
        </div>
        <div className="automation-status-rule">
          <span>预期状态码</span>
          <input className="form-input" value={statusAssertion.value ?? 200} onChange={(e) => updateStatusAssertion(e.target.value)} />
        </div>
        {customAssertions.map(({ item, index }) => (
          <div className="automation-assertion-row" key={index}>
            <label><span>提取路径</span><input className="form-input" value={item.path || item.json_path || ""} placeholder="$.code" onChange={(e) => updateAssertion(index, { path: e.target.value, json_path: e.target.value })} /></label>
            <label><span>规则</span><select className="form-select" value={item.op || item.operator || "eq"} onChange={(e) => updateAssertion(index, { op: e.target.value, operator: e.target.value })}><option value="eq">等于</option><option value="ne">不等于</option><option value="contains">包含</option></select></label>
            <label><span>期望值</span><input className="form-input" value={item.value ?? item.expected ?? ""} onChange={(e) => updateAssertion(index, { value: e.target.value, expected: e.target.value })} /></label>
            <button className="automation-action danger" type="button" onClick={() => removeAssertion(index)}>删除</button>
          </div>
        ))}
      </section>
      <section className="automation-assign-section full api-interface-tab-panel" data-tab="extractors">
        <div className="automation-section-title"><span>参数提取</span><button className="automation-action primary" type="button" onClick={addExtractor}>新增</button></div>
        <p className="automation-help">从当前接口响应中按 JSONPath 提取变量，后续接口可用 {"{{变量名}}"} 引用。</p>
        <div className="automation-extractor-table">
          <div className="automation-extractor-head"><span>场景变量名</span><span>提取路径</span><span>操作</span></div>
          {extractors.length === 0 ? <div className="automation-empty-row">暂无参数提取规则</div> : extractors.map((item, index) => (
            <div className="automation-extractor-row" key={index}>
              <input className="form-input" value={item.name || ""} placeholder="例如 token、order_id" onChange={(e) => updateExtractor(index, { name: e.target.value })} />
              <input className="form-input" value={item.json_path || item.path || ""} placeholder="JSONPath，例如 $.data.token" onChange={(e) => updateExtractor(index, { json_path: e.target.value, path: e.target.value })} />
              <button className="automation-action danger" type="button" onClick={() => removeExtractor(index)}>删除</button>
            </div>
          ))}
        </div>
        <section className="automation-assign-section automation-ai-section">
          <div className="automation-section-title automation-ai-title"><span>AI断言参数</span><label className="automation-switch small"><input type="checkbox" checked={!!aiParams.enabled} onChange={(e) => writeAiParams({ ...aiParams, enabled: e.target.checked })} /><span /></label></div>
          <p className="automation-ai-assertion-help">开启后会重复调用当前接口，直至 AI 断言通过后再执行下一步，最多调用 5 轮。</p>
          {aiParams.enabled && (
            <div className="automation-ai-rule-card">
              <label><span>期望路径</span><input className="form-input" value={aiParams.json_path || aiParams.path || ""} placeholder="JSONPath，例如 $.data.status" onChange={(e) => writeAiParams({ ...aiParams, json_path: e.target.value, path: e.target.value })} /></label>
              <label><span>规则</span><select className="form-select" value={aiParams.operator || aiParams.op || "eq"} onChange={(e) => writeAiParams({ ...aiParams, operator: e.target.value, op: e.target.value })}><option value="eq">等于</option><option value="ne">不等于</option><option value="contains">包含</option></select></label>
              <label><span>期望值</span><input className="form-input" value={aiParams.expected ?? aiParams.value ?? ""} placeholder="断言期望值" onChange={(e) => writeAiParams({ ...aiParams, expected: e.target.value, value: e.target.value })} /></label>
            </div>
          )}
        </section>
      </section>

    </div>
  );
}



function mergeScenarioRunRows(currentRows, incomingRows) {
  const currentById = new Map((currentRows || []).map((item) => [item.id, item]));
  return (incomingRows || []).map((item) => {
    const current = currentById.get(item.id);
    if (!Array.isArray(item.logs) && Array.isArray(current?.logs)) {
      return { ...item, logs: current.logs };
    }
    return item;
  });
}

function upsertScenarioRun(currentRows, run) {
  if (!run) return currentRows || [];
  return [run, ...(currentRows || []).filter((item) => item.id !== run.id)];
}

function RunPanels({ run, loading = false }) {
  const [logsOpen, setLogsOpen] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  if (!run && !loading) return null;
  const logs = run?.logs || [];
  const failedLogs = logs.filter((item) => item.ai_error_analysis);
  const aiAnalysisLoading = loading && run?.status === "failed" && !Array.isArray(run?.logs);
  return (
    <div className="automation-run-card">
      <section className="automation-collapse">
        <button type="button" onClick={() => setLogsOpen(!logsOpen)}>
          <span>▣ 运行日志</span><span>{logsOpen ? "⌃" : "⌄"}</span>
        </button>
        {logsOpen && (
          <div className="automation-log-list">
            {logs.map((log, index) => (
              <div key={`${log.interface_id}-${index}`} className={`automation-log-item ${log.passed ? "pass" : "fail"}`}>
                <b>{index + 1}. {log.name}</b>
                <span>{log.method} {log.url}</span>
                <span>状态码：{log.status_code} / 耗时：{log.elapsed_ms}ms</span>
                <pre>{JSON.stringify(log.assertions || [], null, 2)}</pre>
              </div>
            ))}
            {loading && <div className="automation-empty-row">运行记录加载中...</div>}
            {!loading && logs.length === 0 && <div className="automation-empty-row">暂无运行日志</div>}
          </div>
        )}
      </section>
      {(failedLogs.length > 0 || aiAnalysisLoading) && (
        <section className="automation-collapse automation-ai-panel">
          <button type="button" onClick={() => setAiOpen(!aiOpen)}>
            <span>✣ AI错误分析</span><span>{aiOpen ? "⌃" : "⌄"}</span>
          </button>
          {aiOpen && (
            <div className="automation-ai-analysis">
              {aiAnalysisLoading && <div className="automation-empty-row">AI 分析加载中...</div>}
              {failedLogs.map((log) => <MarkdownReport key={log.interface_id} content={log.ai_error_analysis} />)}
            </div>
          )}
        </section>
      )}
    </div>
  );
}

export function ApiScenarioPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const navigate = useNavigate();
  const scenarios = useAutomationData(() => automationApi.api.listScenarios(projectId), [projectId, toast]);
  const environments = useAutomationData(() => automationApi.api.listEnvironments(projectId), [projectId, toast]);
  const testPlans = useAutomationData(() => automationApi.api.listTestPlans(projectId), [projectId, toast]);
  const [query, setQuery] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState({ name: "", module: "", harFile: null });
  const [selectedScenarioIds, setSelectedScenarioIds] = useState([]);
  const [batchEnvironmentId, setBatchEnvironmentId] = useState("");
  const [batchPlanId, setBatchPlanId] = useState("");

  const filtered = scenarios.items.filter((item) =>
    [item.name, item.module, item.description].some((value) =>
      String(value || "").toLowerCase().includes(query.toLowerCase()),
    ),
  );

  async function createScenario() {
    if (!createForm.name.trim()) return toast.show("场景名称必填");
    if (!createForm.module.trim()) return toast.show("所属模块必填");
    if (!createForm.harFile) return toast.show("HAR 文件必填");
    try {
      await automationApi.api.uploadScenario(projectId, createForm);
      setCreateForm({ name: "", module: "", harFile: null });
      setCreateOpen(false);
      await scenarios.refresh();
      toast.show("场景已创建，HAR 正在解析", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "创建场景失败");
    }
  }

  async function deleteScenario(row) {
    if (!window.confirm(`确认删除场景「${row.name}」？`)) return;
    try {
      await automationApi.api.deleteScenario(projectId, row.id);
      await scenarios.refresh();
      toast.show("场景已删除", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除场景失败");
    }
  }

  async function batchScenarioAction(action) {
    if (!selectedScenarioIds.length) return toast.show("请先选择场景");
    if (action === "delete" && !window.confirm(`确认删除 ${selectedScenarioIds.length} 个场景？`)) return;
    if (action === "variableize" && !batchEnvironmentId) return toast.show("请选择批量变量化环境");
    if (action === "add_to_plan" && !batchPlanId) return toast.show("请选择要加入的测试计划");
    const payload = { ids: selectedScenarioIds, action };
    if (action === "variableize") payload.environment_id = Number(batchEnvironmentId);
    if (action === "add_to_plan") payload.target_plan_id = Number(batchPlanId);
    try {
      const result = await automationApi.api.batchScenarios(projectId, payload);
      const failed = result.failed?.length || 0;
      toast.show(failed ? `已处理 ${result.succeeded_ids?.length || 0} 个场景，${failed} 个失败` : `已处理 ${result.succeeded_ids?.length || 0} 个场景`, { type: failed ? "warning" : "success" });
      setSelectedScenarioIds([]);
      await Promise.all([scenarios.refresh({ keepCurrent: true }), testPlans.refresh({ keepCurrent: true })]);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "批量操作失败");
    }
  }

  return (
    <PageShell
      className="automation-scenario-page"
      title="场景管理"
      description="上传 HAR 文件后解析接口 JSON 与 Markdown，按顺序维护和调试接口。"
      stats={[
        { label: "场景数", value: scenarios.items.length },
        { label: "接口总数", value: scenarios.items.reduce((sum, item) => sum + (item.interface_count || 0), 0) },
        { label: "环境数", value: environments.items.length },
        { label: "解析中", value: scenarios.items.filter((item) => item.status === "parsing").length },
      ]}
      actions={<button className="btn btn-primary" type="button" onClick={() => setCreateOpen(true)}>新建场景</button>}
    >
      <div className="automation-table-card">
        <FilterBar>
          <input className="form-input" placeholder="搜索场景名称或所属模块" value={query} onChange={(event) => setQuery(event.target.value)} />
        </FilterBar>
        {selectedScenarioIds.length > 0 && <div className="automation-batch-toolbar"><span>已选择 {selectedScenarioIds.length} 个场景</span><button className="btn btn-sm" type="button" onClick={() => batchScenarioAction("enable")}>批量启用</button><button className="btn btn-sm" type="button" onClick={() => batchScenarioAction("disable")}>批量禁用</button><select className="form-select" aria-label="批量变量化环境" value={batchEnvironmentId} onChange={(event) => setBatchEnvironmentId(event.target.value)}><option value="">选择环境</option>{environments.items.map((environment) => <option key={environment.id} value={environment.id}>{environment.name}</option>)}</select><button className="btn btn-sm" type="button" onClick={() => batchScenarioAction("variableize")}>批量变量化</button><select className="form-select" aria-label="批量加入计划目标" value={batchPlanId} onChange={(event) => setBatchPlanId(event.target.value)}><option value="">选择测试计划</option>{testPlans.items.map((plan) => <option key={plan.id} value={plan.id}>{plan.name}</option>)}</select><button className="btn btn-sm" type="button" onClick={() => batchScenarioAction("add_to_plan")}>批量加入计划</button><button className="btn btn-sm btn-danger" type="button" onClick={() => batchScenarioAction("delete")}>批量删除</button></div>}
        <DataTable
          loading={scenarios.loading}
          rows={filtered}
          pagination
          paginationResetKey={query}
          columns={[
            { key: "selected", title: "选择", width: 62, render: (row) => <input type="checkbox" aria-label={`选择 ${row.name}`} checked={selectedScenarioIds.includes(row.id)} onChange={(event) => setSelectedScenarioIds((current) => event.target.checked ? [...new Set([...current, row.id])] : current.filter((id) => id !== row.id))} /> },
            { key: "name", title: "场景名称" },
            { key: "module", title: "所属模块", render: (row) => row.module || "-" },
            { key: "interface_count", title: "接口数量" },
            { key: "status", title: "状态", render: (row) => <StatusPill status={row.status} /> },
            { key: "created_at", title: "创建时间", render: (row) => formatTime(row.created_at) },
            { key: "actions", title: "操作", render: (row) => (
              <div className="automation-row-actions">
                <button className="automation-action primary" type="button" onClick={() => navigate(`/workspace/api/scenarios/${row.id}`, { state: { scenario: row, projectId } })}>详情</button>
                <button className="automation-action danger" type="button" onClick={() => deleteScenario(row)}>删除</button>
              </div>
            ) },
          ]}
        />
      </div>
      <Modal
        title="新建场景"
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        footer={<><button className="btn" type="button" onClick={() => setCreateOpen(false)}>取消</button><button className="btn btn-primary" type="button" onClick={createScenario}>保存</button></>}
      >
        <div className="automation-form-grid">
          <FormRow label="场景名称" required full><input className="form-input" placeholder="请输入场景名称" value={createForm.name} onChange={(event) => setCreateForm({ ...createForm, name: event.target.value })} /></FormRow>
          <FormRow label="所属模块" required full><input className="form-input" placeholder="请输入所属模块" value={createForm.module} onChange={(event) => setCreateForm({ ...createForm, module: event.target.value })} /></FormRow>
          <FormRow label="HAR 文件" required full><input className="form-input" type="file" accept=".har,application/json" onChange={(event) => setCreateForm({ ...createForm, harFile: event.target.files?.[0] || null })} /></FormRow>
        </div>
      </Modal>
    </PageShell>
  );
}

export function ApiScenarioDetailPage() {
  const { projectId } = useProject();
  const { scenarioId } = useParams();
  const location = useLocation();
  const toast = useToast();
  const navigationScenario = location.state?.projectId === projectId
    && String(location.state?.scenario?.id) === String(scenarioId)
    ? location.state.scenario
    : null;
  const [scenario, setScenario] = useState(() => navigationScenario);
  const [scenarioUnavailable, setScenarioUnavailable] = useState(false);
  const [interfaces, setInterfaces] = useState([]);
  const [runs, setRuns] = useState([]);
  const [environments, setEnvironments] = useState([]);
  const [runsLoading, setRunsLoading] = useState(false);
  const [interfacesLoading, setInterfacesLoading] = useState(false);
  const [environmentsLoading, setEnvironmentsLoading] = useState(false);
  const [environmentId, setEnvironmentId] = useState("");
  const [loading, setLoading] = useState(false);
  const [assignInterface, setAssignInterface] = useState(null);
  const [assignForm, setAssignForm] = useState(interfaceDraft);
  const [interfaceDetailLoading, setInterfaceDetailLoading] = useState(false);
  const [interfaceResult, setInterfaceResult] = useState(null);
  const [interfaceResultLoading, setInterfaceResultLoading] = useState(false);
  const interfaceRequestRef = useRef(0);
  const [variableizePreview, setVariableizePreview] = useState(null);
  const [variableizeTarget, setVariableizeTarget] = useState(null);
  const [variableizeLoading, setVariableizeLoading] = useState(false);
  const [preflightResult, setPreflightResult] = useState(null);
  const [preflightLoading, setPreflightLoading] = useState(false);
  const [retryCount, setRetryCount] = useState(1);
  const [runPolling, setRunPolling] = useState(false);
  const hydratedRunIdsRef = useRef(new Set());
  const latestRun = runs[0] || scenario?.latest_run_summary || scenario?.latest_run || null;

  const refresh = useCallback(async () => {
    if (!projectId || !scenarioId) return;
    setScenario(null);
    setInterfaces([]);
    setRuns([]);
    setEnvironments([]);
    setRunsLoading(false);
    setEnvironmentId("");
    setLoading(true);
    try {
      const [detail, rows, envs] = await Promise.all([
        automationApi.api.getScenario(projectId, scenarioId),
        automationApi.api.listInterfaces(projectId, scenarioId, { summary: true }),
        automationApi.api.listEnvironments(projectId),
      ]);
      setScenario(detail);
      setInterfaces(rows);
      setEnvironments(envs);
      setEnvironmentId((current) => current || String(envs.find((item) => item.is_default)?.id || ""));
      setLoading(false);
      setRunsLoading(true);
      automationApi.api.listScenarioRuns(projectId, scenarioId, { includeLogs: false })
        .then(async (runRows) => {
          setRuns((current) => mergeScenarioRunRows(current, runRows));
          const latest = runRows?.[0];
          if (latest?.status === "failed" && !Array.isArray(latest.logs)) {
            const fullRun = await automationApi.api.getScenarioRun(projectId, scenarioId, latest.id);
            if (fullRun) setRuns((current) => upsertScenarioRun(current, fullRun));
          }
        })
        .catch((error) => {
          toast.show(error instanceof ApiError ? error.message : "加载运行记录失败");
        })
        .finally(() => setRunsLoading(false));
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载场景详情失败");
      setLoading(false);
    }
  }, [projectId, scenarioId, toast]);

  const hydrateFailedRun = useCallback(async (run, isCancelled = () => false) => {
    if (!run?.id || run.status !== "failed" || Array.isArray(run.logs) || hydratedRunIdsRef.current.has(run.id)) return;
    hydratedRunIdsRef.current.add(run.id);
    try {
      const fullRun = await automationApi.api.getScenarioRun(projectId, scenarioId, run.id);
      if (!isCancelled() && fullRun) setRuns((current) => upsertScenarioRun(current, fullRun));
    } catch (error) {
      hydratedRunIdsRef.current.delete(run.id);
      if (!isCancelled()) toast.show(error instanceof ApiError ? error.message : "加载 AI 错误分析失败");
    }
  }, [projectId, scenarioId, toast]);

  const refreshProgressively = useCallback((options = {}) => {
    if (!projectId || !scenarioId) return undefined;
    let cancelled = false;
    setScenario(navigationScenario);
    setScenarioUnavailable(false);
    setInterfaces([]);
    if (!options.preserveRuns) setRuns([]);
    setEnvironments([]);
    setEnvironmentId("");
    setLoading(true);
    setInterfacesLoading(true);
    setEnvironmentsLoading(true);
    setRunsLoading(true);
    const notify = (error, fallback) => {
      if (!cancelled) toast.show(error instanceof ApiError ? error.message : fallback);
    };
    const loadAuxiliaryData = () => {
      automationApi.api.listEnvironments(projectId)
        .then((environmentRows) => {
          if (!cancelled) {
            setEnvironments(environmentRows);
            setEnvironmentId((current) => current || String(environmentRows.find((item) => item.is_default)?.id || ""));
          }
        })
        .catch((error) => notify(error, "加载环境失败"))
        .finally(() => { if (!cancelled) setEnvironmentsLoading(false); });
      automationApi.api.listScenarioRuns(projectId, scenarioId, { includeLogs: false })
        .then((runRows) => {
          if (!cancelled) {
            setRuns((current) => mergeScenarioRunRows(current, runRows));
            const historicalEnvironmentId = runRows?.find((item) => item.environment_id)?.environment_id;
            if (historicalEnvironmentId) setEnvironmentId((current) => current || String(historicalEnvironmentId));
            return hydrateFailedRun(runRows?.[0], () => cancelled);
          }
          return undefined;
        })
        .catch((error) => notify(error, "加载运行记录失败"))
        .finally(() => { if (!cancelled) setRunsLoading(false); });
    };
    automationApi.api.getScenario(projectId, scenarioId)
      .then((detail) => {
        if (!cancelled) {
          setScenario(detail);
          setScenarioUnavailable(false);
          const historicalEnvironmentId = detail?.latest_run_summary?.environment_id || detail?.latest_run?.environment_id;
          if (historicalEnvironmentId) setEnvironmentId((current) => current || String(historicalEnvironmentId));
          setLoading(false);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setScenario(null);
          setScenarioUnavailable(true);
          setLoading(false);
        }
        notify(error, "加载场景详情失败");
      });
    automationApi.api.listInterfaces(projectId, scenarioId, { summary: true })
      .then((rows) => {
        if (!cancelled) {
          setInterfaces(rows);
          setInterfacesLoading(false);
          loadAuxiliaryData();
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setInterfacesLoading(false);
          setEnvironmentsLoading(false);
          setRunsLoading(false);
        }
        notify(error, "加载接口失败");
      });    return () => { cancelled = true; };
  }, [hydrateFailedRun, navigationScenario, projectId, scenarioId, toast]);

  useEffect(() => {
    hydratedRunIdsRef.current.clear();
  }, [scenarioId]);

  useEffect(() => refreshProgressively(), [refreshProgressively]);

  function openInterfaceDetail(row, readonly = false) {
    const requestId = interfaceRequestRef.current + 1;
    interfaceRequestRef.current = requestId;
    setAssignInterface({ ...row, readonly });
    setAssignForm(toInterfaceDraft(row));
    setInterfaceDetailLoading(true);
    automationApi.api.getInterface(projectId, row.id)
      .then((detail) => {
        if (interfaceRequestRef.current !== requestId) return;
        setAssignInterface({ ...detail, readonly });
        setAssignForm(toInterfaceDraft(detail));
      })
      .catch((error) => {
        if (interfaceRequestRef.current === requestId) {
          toast.show(error instanceof ApiError ? error.message : "加载接口详情失败");
        }
      })
      .finally(() => {
        if (interfaceRequestRef.current === requestId) setInterfaceDetailLoading(false);
      });
  }

  function openAssign(row) {
    openInterfaceDetail(row, false);
  }

  function closeAssign() {
    interfaceRequestRef.current += 1;
    setInterfaceDetailLoading(false);
    setAssignInterface(null);
  }

  async function openLatestResult(row) {
    if (!row?.last_run_id) {
      toast.show("该接口暂无执行结果");
      return;
    }
    setInterfaceResult({ row, run: null, log: null });
    setInterfaceResultLoading(true);
    try {
      const run = await automationApi.api.getScenarioRun(projectId, scenarioId, row.last_run_id);
      const log = (run?.logs || []).find((item) => String(item?.interface_id) === String(row.id)) || null;
      setInterfaceResult({ row, run, log });
    } catch (error) {
      setInterfaceResult(null);
      toast.show(error instanceof ApiError ? error.message : "获取最近执行结果失败");
    } finally {
      setInterfaceResultLoading(false);
    }
  }
  async function saveAssign() {
    if (!assignInterface) return;
    try {
      await automationApi.api.updateInterface(projectId, assignInterface.id, interfacePayload(assignForm));
      closeAssign();
      await refresh();
      toast.show("接口赋值已保存", { type: "success" });
    } catch (error) {
      toast.show(error instanceof SyntaxError ? "JSON 格式不正确" : error instanceof ApiError ? error.message : "保存赋值失败");
    }
  }

  async function deleteInterface(row) {
    if (!window.confirm(`确认删除接口「${row.name}」？`)) return;
    try {
      await automationApi.api.deleteInterface(projectId, row.id);
      await refresh();
      toast.show("接口已删除", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除接口失败");
    }
  }

  async function copyCurl(row) {
    const curl = `curl --location --request ${row.method} '${interfaceAddress(row)}'`;
    await navigator.clipboard?.writeText(curl);
    toast.show("curl 已复制", { type: "success" });
  }

  async function executePreflight({ showToast = true } = {}) {
    setPreflightLoading(true);
    try {
      const selectedEnvironmentId = environmentId || latestRun?.environment_id || environments.find((item) => item.is_default)?.id || "";
      const result = await automationApi.api.preflightScenario(projectId, scenarioId, {
        environment_id: selectedEnvironmentId ? Number(selectedEnvironmentId) : null,
      });
      setPreflightResult(result);
      if (!environmentId && result?.environment_id) {
        setEnvironmentId(String(result.environment_id));
      }
      if (showToast) {
        toast.show(result?.status === "blocked" ? "执行检查发现阻断问题" : "执行检查通过", {
          type: result?.status === "blocked" ? "error" : "success",
        });
      }
      return result;
    } catch (error) {
      if (showToast) toast.show(error instanceof ApiError ? error.message : "执行检查失败");
      return null;
    } finally {
      setPreflightLoading(false);
    }
  }

  function updateRunInterfaceStatuses(result) {
    const resultByInterface = new Map((result?.logs || []).map((log) => [log.interface_id, log]));
    setInterfaces((current) => current.map((item) => {
      const log = resultByInterface.get(item.id);
      if (!log) {
        return ["queued", "running"].includes(result?.status)
          ? { ...item, last_run_id: result.id, last_result: "running" }
          : item;
      }
      return {
        ...item,
        debug_status: log.passed ? "passed" : "failed",
        debug_result: log,
        last_run_id: result.id,
        last_run_status: result.status,
        last_executed_at: result.finished_at || result.started_at || item.last_executed_at,
        last_result: log.passed ? "passed" : "failed",
      };
    }));
  }

  async function pollRun(runId) {
    setRunPolling(true);
    try {
      for (let attempt = 0; attempt < 120; attempt += 1) {
        const result = await automationApi.api.getScenarioRun(projectId, scenarioId, runId);
        if (!result) break;
        if (Array.isArray(result.logs)) hydratedRunIdsRef.current.add(result.id);
        setRuns((current) => upsertScenarioRun(current, result));
        updateRunInterfaceStatuses(result);
        if (["passed", "failed", "cancelled"].includes(result.status)) {
          toast.show(result.status === "passed" ? "调试通过" : "调试完成，存在失败接口", { type: result.status === "passed" ? "success" : "error" });
          break;
        }
        await new Promise((resolve) => window.setTimeout(resolve, 1000));
      }
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "获取运行进度失败");
    } finally {
      setRunPolling(false);
      refreshProgressively({ preserveRuns: true });
    }
  }

  async function startDebug({ rerunRunId = null, failedOnly = false, environmentIdOverride = null } = {}) {
    setScenario((current) => current ? { ...current, status: "debug_running" } : current);
    setInterfaces((current) => current.map((item) => ({ ...item, debug_status: "running", last_result: "running" })));
    const selectedEnvironmentId = environmentIdOverride || environmentId || latestRun?.environment_id || environments.find((item) => item.is_default)?.id || "";
    const result = await automationApi.api.debugScenario(projectId, scenarioId, {
      environment_id: selectedEnvironmentId ? Number(selectedEnvironmentId) : null,
      async_execute: true,
      retry_count: retryCount,
      rerun_run_id: rerunRunId,
      failed_only: failedOnly,
    });
    setRuns((current) => [result, ...current.filter((item) => item.id !== result.id)]);
    updateRunInterfaceStatuses(result);
    if (["queued", "running"].includes(result?.status)) {
      await pollRun(result.id);
    } else {
      refreshProgressively({ preserveRuns: true });
      toast.show(result.status === "passed" ? "调试通过" : "调试完成，存在失败接口", { type: result.status === "passed" ? "success" : "error" });
    }
    return result;
  }

  async function runDebug() {
    try {
      const preflight = await executePreflight();
      if (preflight?.status === "blocked" || preflight?.blocking === true || (preflight?.blocking_count || 0) > 0) return;
      await startDebug({ environmentIdOverride: preflight?.environment_id || null });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "调试失败");
    }
  }

  async function rerunFailed() {
    try {
      const preflight = await executePreflight({ showToast: false });
      if (preflight?.status === "blocked" || preflight?.blocking === true || (preflight?.blocking_count || 0) > 0) return;
      if (!latestRun?.id) return;
      await startDebug({ rerunRunId: latestRun.id, failedOnly: true, environmentIdOverride: preflight?.environment_id || null });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "失败接口重跑失败");
    }
  }

  async function cancelCurrentRun() {
    if (!latestRun?.id) return;
    try {
      const result = await automationApi.api.cancelRun(projectId, latestRun.id);
      setRuns((current) => [result, ...current.filter((item) => item.id !== result.id)]);
      setScenario((current) => current ? { ...current, status: "cancelled" } : current);
      toast.show("运行已取消", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "取消运行失败");
    }
  }
  async function previewVariableization(row = null) {
    if (!environmentId) {
      toast.show("请先选择环境");
      return;
    }
    setVariableizeLoading(true);
    try {
      const payload = { environment_id: Number(environmentId), apply: false };
      const result = row
        ? await automationApi.api.variableizeInterface(projectId, row.id, payload)
        : await automationApi.api.variableizeScenario(projectId, scenarioId, payload);
      setVariableizePreview(result);
      setVariableizeTarget(row ? { type: "interface", id: row.id } : { type: "scenario", id: scenarioId });
      toast.show(result.replacement_count ? "变量化预览已生成" : "没有发现可变量化字段", {
        type: result.replacement_count ? "success" : "info",
      });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "变量化预览失败");
    } finally {
      setVariableizeLoading(false);
    }
  }

  async function applyVariableization() {
    if (!environmentId) return;
    setVariableizeLoading(true);
    try {
      const payload = { environment_id: Number(environmentId), apply: true };
      if (variableizeTarget?.type === "interface") {
        await automationApi.api.variableizeInterface(projectId, variableizeTarget.id, payload);
      } else {
        await automationApi.api.variableizeScenario(projectId, scenarioId, payload);
      }
      setVariableizePreview(null);
      setVariableizeTarget(null);
      await refresh();
      toast.show("变量化已保存", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "变量化保存失败");
    } finally {
      setVariableizeLoading(false);
    }
  }

  function viewArtifact(kind) {
    window.open(`/api/projects/${projectId}/automation/api/scenarios/${scenarioId}/artifacts/${kind}`, "_blank");
  }

  if (scenarioUnavailable && !scenario) return <div className="page automation-page">场景不存在</div>;

  return (
    <div className="page automation-page automation-scenario-page">
      <div className="automation-breadcrumb"><Link to="/workspace/api/scenarios">场景管理</Link><span>/</span><strong>{scenario?.name || "场景详情"}</strong></div>
      <div className="automation-scenario-panel">
        <div className="automation-detail-page-header">
          <div className="automation-detail-meta">
            {scenario ? <StatusPill status={scenario.status} /> : <span className="automation-detail-loading">场景信息加载中...</span>}
            <span>所属模块：{scenario?.module || "-"}</span>
            {latestRun && <span className="automation-detail-run-summary">{runSummaryText(latestRun)}</span>}

          </div>
          <div className="automation-page-actions">
            <select className="form-select compact" value={environmentId} onChange={(event) => setEnvironmentId(event.target.value)}>
              <option value="">无环境</option>
              {environments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
            <button className="btn btn-outline btn-sm" type="button" disabled={variableizeLoading} onClick={() => previewVariableization()}>变量化</button>
            <button className="btn btn-outline btn-sm" type="button" disabled={preflightLoading} onClick={() => executePreflight()}>执行检查</button>
            <button className="btn btn-primary btn-sm" type="button" disabled={runPolling} onClick={runDebug}>▷运行调试</button>
            {latestRun?.status === "failed" && <button className="btn btn-outline btn-sm" type="button" disabled={runPolling} onClick={rerunFailed}>重跑失败接口</button>}
            {["queued", "running"].includes(latestRun?.status) && <button className="btn btn-outline btn-sm" type="button" onClick={cancelCurrentRun}>取消运行</button>}
            <button className="btn btn-outline btn-sm" type="button" onClick={() => viewArtifact("md")}>查看MD</button>
            <button className="btn btn-outline btn-sm" type="button" onClick={() => viewArtifact("json")}>查看JSON</button>
          </div>
        </div>
        {latestRun && ["queued", "running"].includes(latestRun.status) && (
          <div className="automation-run-progress" aria-label="运行进度">
            <div><strong>{latestRun.summary?.stage === "queued" ? "等待执行" : "正在执行"}</strong><span>{latestRun.summary?.completed || 0}/{latestRun.summary?.total || 0} · {latestRun.summary?.progress || 0}%</span></div>
            <div className="automation-run-progress-track"><span style={{ width: `${latestRun.summary?.progress || 0}%` }} /></div>
            {latestRun.summary?.current_interface && <small title={latestRun.summary.current_interface}>当前接口：{latestRun.summary.current_interface}</small>}
          </div>
        )}
        <RunPanels run={latestRun} loading={runsLoading} />
        <DataTable
          loading={interfacesLoading}
           rows={interfaces.map((item, index) => ({ ...item, display_position: index + 1 }))}
          empty="暂无接口数据"
          tableClassName="automation-scenario-interface-table"
          wrapClassName="automation-scenario-interface-wrap"
          columns={[
            { key: "position", title: "序号", render: (row) => row.display_position },
            { key: "path", title: "接口地址", render: (row) => {
              const address = interfaceAddress(row);
              return <code className="mono automation-interface-address" title={address}>{address}</code>;
            } },
            { key: "method", title: "请求方式", render: (row) => <MethodPill method={row.method} /> },
            { key: "asset", title: "关联资产", render: (row) => (
              <span className={`automation-asset-link ${row.asset_outdated ? "outdated" : ""}`} title={assetVersionText(row)}>
                {assetVersionText(row)}
              </span>
            ) },
            { key: "debug_status", title: "状态", className: "automation-status-cell automation-execution-status-cell", render: (row) => <StatusPill status={row.debug_status} /> },
            { key: "last_executed_at", title: "最近执行时间", render: (row) => <span title={formatTime(row.last_executed_at)}>{formatTime(row.last_executed_at)}</span> },
            { key: "created_at", title: "创建时间", render: (row) => formatTime(row.created_at) },
            { key: "actions", title: "操作", width: "420px", className: "automation-actions-cell automation-sticky-actions-cell", render: (row) => (
              <div className="automation-row-actions">
                <button className="automation-action" type="button" onClick={() => openInterfaceDetail(row, true)}>参数</button>
                <button className="automation-action primary" type="button" onClick={() => openAssign(row)}>编辑</button>
                <button className="automation-action" type="button" disabled={!row.last_run_id} onClick={() => openLatestResult(row)}>查看结果</button>
                <button className="automation-action" type="button" onClick={() => previewVariableization(row)}>变量化</button>
                <button className="automation-action warn" type="button" onClick={() => navigator.clipboard?.writeText(JSON.stringify(row, null, 2))}>复制接口</button>
                <button className="automation-action danger" type="button" onClick={() => deleteInterface(row)}>删除</button>
                <button className="automation-action success" type="button" onClick={() => copyCurl(row)}>复制curl</button>
              </div>
            ) },
          ]}
        />
      </div>
      <Drawer title={interfaceResult?.row ? `最近执行结果：${interfaceResult.row.name || interfaceResult.row.path}` : "最近执行结果"} open={!!interfaceResult} onClose={() => setInterfaceResult(null)} size="wide">
        {interfaceResultLoading ? (
          <div className="api-empty compact">正在加载最近执行结果...</div>
        ) : interfaceResult?.log ? (
          <div className="automation-interface-result-drawer">
            <div className="automation-debug-summary">
              <StatusPill status={interfaceResult.log.passed ? "passed" : "failed"} />
              <span>运行 #{interfaceResult.run?.id || interfaceResult.row.last_run_id}</span>
              <span>执行时间：{formatTime(interfaceResult.run?.finished_at || interfaceResult.run?.started_at)}</span>
              <span>耗时：{interfaceResult.log.elapsed_ms ? `${interfaceResult.log.elapsed_ms}ms` : "-"}</span>
            </div>
            <div className="automation-result-section">
              <h4>请求信息</h4>
              <div className="automation-result-meta"><span>{interfaceResult.log.method || interfaceResult.row.method}</span><code title={interfaceResult.log.url || interfaceResult.row.url || interfaceResult.row.path}>{interfaceResult.log.url || interfaceResult.row.url || interfaceResult.row.path}</code></div>
              <pre className="automation-json compact">{formattedResultValue(interfaceResult.log.request_snapshot || interfaceResult.log.request)}</pre>
            </div>
            <div className="automation-result-section">
              <h4>响应信息</h4>
              <div className="automation-result-meta"><span>状态码：{interfaceResult.log.status_code ?? "-"}</span><span>错误类型：{interfaceResult.log.error_type || "-"}</span></div>
              <pre className="automation-json compact">{formattedResultValue(interfaceResult.log.response_preview)}</pre>
            </div>
            {Array.isArray(interfaceResult.log.assertions) && interfaceResult.log.assertions.length > 0 && (
              <div className="automation-result-section">
                <h4>断言结果</h4>
                <div className="automation-result-assertions">
                  {interfaceResult.log.assertions.map((assertion, index) => (
                    <div className={`automation-result-assertion ${assertion.passed ? "passed" : "failed"}`} key={`${assertion.type || "assertion"}-${index}`}>
                      <StatusPill status={assertion.passed ? "passed" : "failed"} />
                      <span>{assertion.message || assertion.type || `断言 ${index + 1}`}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
            {(!interfaceResult.log.passed || interfaceResult.log.ai_error_analysis) && (
              <div className="automation-result-section">
                <h4>失败原因</h4>
                <p className="automation-result-error">{interfaceResult.log.ai_error_analysis || interfaceResult.log.error_message || interfaceResult.log.error_type || "接口执行失败，请结合请求和响应信息排查。"}</p>
              </div>
            )}
          </div>
        ) : (
          <div className="api-empty compact">最近一次运行中没有找到该接口的执行明细。</div>
        )}
      </Drawer>
      <Drawer title={assignInterface?.readonly ? "接口参数" : "编辑接口"} open={!!assignInterface} onClose={closeAssign} size="wide">
        {interfaceDetailLoading ? (
          <div className="api-empty compact">正在加载接口详情...</div>
        ) : assignInterface?.readonly ? (
          <pre className="automation-json">{JSON.stringify(assignInterface, null, 2)}</pre>
        ) : (
          <div className="automation-interface-assign-drawer">
            <div className={`automation-asset-banner ${assignInterface?.asset_outdated ? "outdated" : ""}`}>
              <span>关联资产</span>
              <strong>{assetVersionText(assignInterface || {})}</strong>
            </div>
            <InterfaceAssignForm value={assignForm} onChange={setAssignForm} />
            <div className="automation-drawer-footer automation-interface-assign-footer">
              <button className="btn btn-sm" type="button" onClick={closeAssign}>取消</button>
              <button className="btn btn-primary btn-sm" type="button" onClick={saveAssign}>保存</button>
            </div>
          </div>
        )}
      </Drawer>
      <Drawer title="执行检查" open={!!preflightResult} onClose={() => setPreflightResult(null)} size="wide">
        <div className={`automation-preflight-summary ${preflightResult?.status === "blocked" ? "blocked" : "ready"}`}>
          <strong>{preflightResult?.status === "blocked" ? "存在阻断问题" : "检查通过"}</strong>
          <span>接口数：{preflightResult?.total ?? 0}</span>
          <span>阻断数：{preflightResult?.blocking_count ?? 0}</span>
        </div>
        {(preflightResult?.blocking_issues || []).map((issue, index) => (
          <div className="automation-preflight-issue" key={`${issue.code || "issue"}-${index}`}>
            <strong>{issue.code || "执行检查"}</strong><span>{issue.message || issue.detail || "检查未通过"}</span>
          </div>
        ))}
        <div className="automation-preflight-list">
          {(preflightResult?.items || []).map((item, index) => (
            <div className={`automation-preflight-item ${item.blocking ? "blocked" : "ready"}`} key={item.interface_id || index}>
              <div className="automation-preflight-item-header">
                <strong title={item.interface_name || `接口 ${index + 1}`}>{item.interface_name || `接口 ${index + 1}`}</strong>
                <span>{item.blocking ? "需处理" : "可执行"}</span>
              </div>
              <code className="mono automation-preflight-url" title={item.request?.url || ""}>{item.request?.url || "-"}</code>
              {Object.keys(item.variable_sources || {}).length > 0 && (
                <div className="automation-preflight-vars">
                  {Object.entries(item.variable_sources || {}).map(([name, source]) => <span key={name}><code>{name}</code>：{source}</span>)}
                </div>
              )}
              {(item.unresolved_variables || []).length > 0 && <div className="automation-preflight-unresolved">未解析变量：{item.unresolved_variables.join("、")}</div>}
              {(item.issues || []).map((issue, issueIndex) => <div className="automation-preflight-item-issue" key={`${issue.code || "issue"}-${issueIndex}`}>{issue.message || issue.detail || issue.code}</div>)}
            </div>
          ))}
        </div>
        <div className="automation-drawer-footer">
          <button className="btn btn-sm" type="button" onClick={() => setPreflightResult(null)}>关闭</button>
          <button className="btn btn-primary btn-sm" type="button" disabled={preflightLoading} onClick={() => executePreflight()}>重新检查</button>
        </div>
      </Drawer>      <Drawer title="变量化预览" open={!!variableizePreview} onClose={() => { setVariableizePreview(null); setVariableizeTarget(null); }} size="wide">
        <div className="automation-variableize-summary">
          <span>替换项：{variableizePreview?.replacement_count || 0}</span>
          <span>环境：{environments.find((item) => String(item.id) === String(environmentId))?.name || "-"}</span>
        </div>
        <DataTable
          rows={(variableizePreview?.replacements || []).map((item, index) => ({
            ...item,
            id: `${item.interface_id}-${item.field_path}-${index}`,
          }))}
          empty="暂无可变量化字段"
          columns={[
            { key: "interface_name", title: "接口", render: (row) => <span title={row.interface_name}>{row.interface_name}</span> },
            { key: "field_path", title: "字段", render: (row) => <code className="mono">{row.field_path}</code> },
            { key: "variable", title: "变量", render: (row) => <code className="mono">{`{{${row.variable}}}`}</code> },
            { key: "from_value", title: "原值", render: (row) => <span className="automation-preview-value" title={previewValueText(row.from_value)}>{previewValueText(row.from_value)}</span> },
            { key: "to_value", title: "替换后", render: (row) => <span className="automation-preview-value" title={previewValueText(row.to_value)}>{previewValueText(row.to_value)}</span> },
          ]}
        />
        <div className="automation-drawer-footer">
          <button className="btn" type="button" onClick={() => { setVariableizePreview(null); setVariableizeTarget(null); }}>取消</button>
          <button className="btn btn-primary" type="button" disabled={variableizeLoading || !variableizePreview?.replacement_count} onClick={applyVariableization}>确认保存</button>
        </div>
      </Drawer>
    </div>
  );
}

export function ApiEnvironmentPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const environments = useAutomationData(() => automationApi.api.listEnvironments(projectId), [projectId, toast]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingEnvironment, setEditingEnvironment] = useState(null);
  const [form, setForm] = useState({ name: "", base_url: "", description: "" });
  const [query, setQuery] = useState("");
  const [variableEnvironment, setVariableEnvironment] = useState(null);
  const [variableRows, setVariableRows] = useState([]);

  const filteredEnvironments = environments.items.filter((item) =>
    [item.name, item.base_url].some((value) => String(value || "").toLowerCase().includes(query.toLowerCase())),
  ).map((item, index) => ({ ...item, row_no: index + 1 }));

  function openCreateEnvironment() {
    setEditingEnvironment(null);
    setForm({ name: "", base_url: "", description: "" });
    setModalOpen(true);
  }

  function openEditEnvironment(row) {
    setEditingEnvironment(row);
    setForm({ name: row.name || "", base_url: row.base_url || "", description: row.description || "" });
    setModalOpen(true);
  }

  function openVariables(row) {
    setVariableEnvironment(row);
    setVariableRows(environmentVariableRows(row.variables));
  }

  async function submit() {
    try {
      if (editingEnvironment) {
        await automationApi.api.updateEnvironment(projectId, editingEnvironment.id, form);
      } else {
        await automationApi.api.createEnvironment(projectId, form);
      }
      setForm({ name: "", base_url: "", description: "" });
      setEditingEnvironment(null);
      setModalOpen(false);
      await environments.refresh();
      toast.show(editingEnvironment ? "环境已更新" : "环境已保存", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存环境失败");
    }
  }

  async function deleteEnvironment(row) {
    if (!window.confirm(`确认删除环境「${row.name}」？`)) return;
    try {
      await automationApi.api.deleteEnvironment(projectId, row.id);
      await environments.refresh();
      toast.show("环境已删除", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除环境失败");
    }
  }

  function updateVariableRow(id, patch) {
    setVariableRows((rows) => rows.map((row) => row.id === id ? { ...row, ...patch } : row));
  }

  function addVariableRow() {
    setVariableRows((rows) => [...rows, { id: `new-${Date.now()}`, name: "", value: "", description: "", editing: true }]);
  }

  async function saveVariables(rows = variableRows) {
    if (!variableEnvironment) return;
    try {
      await automationApi.api.updateEnvironment(projectId, variableEnvironment.id, {
        variables: environmentVariablesFromRows(rows),
      });
      setVariableRows(rows.map((row) => ({ ...row, editing: false })));
      await environments.refresh();
      toast.show("变量已保存", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存变量失败");
    }
  }

  async function deleteVariable(row) {
    const rows = variableRows.filter((item) => item.id !== row.id);
    setVariableRows(rows);
    await saveVariables(rows);
  }

  function closeVariableDrawer() {
    setVariableEnvironment(null);
    setVariableRows([]);
  }

  const variableTitle = variableEnvironment ? `环境变量：${variableEnvironment.name}` : "环境变量";

  return (
    <PageShell
      title="环境管理"
      description="维护接口测试环境、Base URL 与变量。"
      stats={[
        { label: "环境数", value: environments.items.length },
        { label: "默认环境", value: environments.items.find((item) => item.is_default)?.name || "未设置" },
        { label: "变量引用", value: "{{base_url}}" },
        { label: "模块", value: "API" },
      ]}
      actions={<button className="btn btn-primary" type="button" onClick={openCreateEnvironment}>新增环境</button>}
    >
      <div className="automation-table-card">
        <div className="automation-filter-bar">
          <input className="form-input" placeholder="搜索环境名称或地址" value={query} onChange={(event) => setQuery(event.target.value)} />
        </div>
        <DataTable
          loading={environments.loading}
          rows={filteredEnvironments}
          pagination
          paginationResetKey={query}
          columns={[
            { key: "row_no", title: "序号" },
            { key: "name", title: "环境名称", render: (row) => <EllipsisText value={row.name} /> },
            { key: "base_url", title: "环境地址", render: (row) => <code className="mono automation-ellipsis-code automation-tooltip" title={row.base_url || "-"} data-tooltip={row.base_url || "-"}>{row.base_url || "-"}</code> },
            { key: "description", title: "描述", render: (row) => <EllipsisText value={row.description} /> },
            { key: "created_at", title: "创建时间", render: (row) => formatTime(row.created_at) },
            { key: "actions", title: "操作", render: (row) => (
              <div className="automation-row-actions">
                <button className="automation-action primary" type="button" onClick={() => openVariables(row)}>查看变量</button>
                <button className="automation-action" type="button" onClick={() => openEditEnvironment(row)}>编辑</button>
                <button className="automation-action danger" type="button" onClick={() => deleteEnvironment(row)}>删除</button>
              </div>
            ) },
          ]}
        />
      </div>
      <Modal
        title={editingEnvironment ? "编辑环境" : "新增环境"}
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        size="compact"
        footer={<><button className="btn" type="button" onClick={() => setModalOpen(false)}>取消</button><button className="btn btn-primary" type="button" onClick={submit}>保存</button></>}
      >
        <div className="automation-form-grid automation-environment-form">
          <FormRow label="环境名称" required><input className="form-input" placeholder="请输入环境名称" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></FormRow>
          <FormRow label="环境地址"><input className="form-input" placeholder="请输入环境地址，如 https://api.example.com" value={form.base_url} onChange={(event) => setForm({ ...form, base_url: event.target.value })} /></FormRow>
          <FormRow label="描述"><textarea className="form-input automation-environment-description" placeholder="请输入环境描述" value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></FormRow>
        </div>
      </Modal>
      <Drawer title={variableTitle} open={!!variableEnvironment} onClose={closeVariableDrawer} size="compact">
        <div className="automation-variable-drawer">
          <div className="automation-section-actions">
            <button className="btn btn-primary btn-sm" type="button" onClick={addVariableRow}>新增变量</button>
          </div>
          <div className="automation-variable-table">
            <div className="automation-variable-head">
              <span>变量名</span>
              <span>变量值</span>
              <span>描述</span>
              <span>操作</span>
            </div>
            {variableRows.map((row) => (
              <div className="automation-variable-row" key={row.id}>
                {row.editing ? (
                  <>
                    <input className="form-input" placeholder="变量名" value={row.name} onChange={(event) => updateVariableRow(row.id, { name: event.target.value })} />
                    <input className="form-input" placeholder="变量值" value={row.value} onChange={(event) => updateVariableRow(row.id, { value: event.target.value })} />
                    <input className="form-input" placeholder="描述" value={row.description} onChange={(event) => updateVariableRow(row.id, { description: event.target.value })} />
                  </>
                ) : (
                  <>
                    <EllipsisText value={row.name} />
                    <EllipsisText value={row.value} />
                    <EllipsisText value={row.description} />
                  </>
                )}
                <div className="automation-row-actions">
                  <button className="automation-action primary" type="button" onClick={() => updateVariableRow(row.id, { editing: !row.editing })}>{row.editing ? "完成" : "编辑"}</button>
                  <button className="automation-action danger" type="button" onClick={() => deleteVariable(row)}>删除</button>
                </div>
              </div>
            ))}
            {variableRows.length === 0 && <div className="automation-empty-row">暂无变量</div>}
          </div>
          <div className="automation-drawer-footer">
            <button className="btn btn-sm" type="button" onClick={closeVariableDrawer}>取消</button>
            <button className="btn btn-primary btn-sm" type="button" onClick={() => saveVariables()}>保存变量</button>
          </div>
        </div>
      </Drawer>
    </PageShell>
  );
}

export function ApiTestingPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const plans = useAutomationData(() => automationApi.api.listTestPlans(projectId), [projectId, toast]);
  const scenarios = useAutomationData(() => automationApi.api.listScenarios(projectId), [projectId, toast]);
  const environments = useAutomationData(() => automationApi.api.listEnvironments(projectId), [projectId, toast]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editingPlan, setEditingPlan] = useState(null);
  const [planQuery, setPlanQuery] = useState("");
  const [scenarioQuery, setScenarioQuery] = useState("");
  const [form, setForm] = useState({ name: "", scenario_ids: [] });
  const [reportRun, setReportRun] = useState(null);
  const [runningPlanIds, setRunningPlanIds] = useState(() => new Set());
  const [planRuns, setPlanRuns] = useState({});
  const [selectedPlanIds, setSelectedPlanIds] = useState([]);
  const [batchEnvironmentId, setBatchEnvironmentId] = useState("");
  const [batchPlanId, setBatchPlanId] = useState("");

  const planRows = plans.items.map((item) => {
    const activeRun = planRuns[item.id];
    if (runningPlanIds.has(item.id) || ["queued", "running"].includes(activeRun?.status)) return { ...item, status: "running" };
    if (activeRun?.status) return { ...item, status: activeRun.status };
    return item;
  });
  const filteredPlans = planRows.filter((item) =>
    [item.name, (item.scenarios || []).map((scenario) => scenario.name).join(" ")].some((value) =>
      String(value || "").toLowerCase().includes(planQuery.toLowerCase()),
    ),
  );
  const filteredScenarios = scenarios.items.filter((item) =>
    [item.name, item.module, item.status].some((value) =>
      String(value || "").toLowerCase().includes(scenarioQuery.toLowerCase()),
    ),
  );

  function openCreatePlan() {
    setEditingPlan(null);
    setForm({ name: "", scenario_ids: [] });
    setScenarioQuery("");
    setDrawerOpen(true);
  }

  function openEditPlan(row) {
    setEditingPlan(row);
    setForm({ name: row.name || "", scenario_ids: (row.scenario_ids || []).map(Number) });
    setScenarioQuery("");
    setDrawerOpen(true);
  }

  async function submitPlan() {
    if (!form.name.trim()) return toast.show("测试计划名称必填");
    if (form.scenario_ids.length === 0) return toast.show("请至少选择一个场景");
    try {
      if (editingPlan) await automationApi.api.updateTestPlan(projectId, editingPlan.id, form);
      else await automationApi.api.createTestPlan(projectId, form);
      setDrawerOpen(false);
      setEditingPlan(null);
      await plans.refresh();
      toast.show(editingPlan ? "测试计划已更新" : "测试计划已创建", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存测试计划失败");
    }
  }

  async function pollPlanRun(planId, runId) {
    try {
      for (let attempt = 0; attempt < 360; attempt += 1) {
        const result = await automationApi.api.getRun(projectId, runId);
        if (!result) break;
        setPlanRuns((current) => ({ ...current, [planId]: result }));
        if (["passed", "failed", "cancelled"].includes(result.status)) {
          if (result.report) setReportRun(result.report);
          toast.show(result.status === "passed" ? "????????" : result.status === "cancelled" ? "???????" : "????????", { type: result.status === "passed" ? "success" : result.status === "cancelled" ? "info" : "error" });
          break;
        }
        await new Promise((resolve) => window.setTimeout(resolve, 1000));
      }
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "????????");
    } finally {
      setRunningPlanIds((current) => {
        const next = new Set(current);
        next.delete(planId);
        return next;
      });
      plans.refresh({ keepCurrent: true });
    }
  }

  async function runPlan(row) {
    if (runningPlanIds.has(row.id) || row.status === "running") return;
    setRunningPlanIds((current) => new Set(current).add(row.id));
    try {
      const result = await automationApi.api.runTestPlan(projectId, row.id, { environment_id: null, async_execute: true });
      setPlanRuns((current) => ({ ...current, [row.id]: result }));
      if (["queued", "running"].includes(result.status)) await pollPlanRun(row.id, result.id);
      else {
        if (result.report) setReportRun(result.report);
        await plans.refresh();
      }
    } catch (error) {
      setRunningPlanIds((current) => {
        const next = new Set(current);
        next.delete(row.id);
        return next;
      });
      toast.show(error instanceof ApiError ? error.message : "????????");
    }
  }

  async function cancelPlanRun(row) {
    const run = planRuns[row.id];
    if (!run?.id) return;
    try {
      const result = await automationApi.api.cancelRun(projectId, run.id);
      setPlanRuns((current) => ({ ...current, [row.id]: result }));
      setRunningPlanIds((current) => {
        const next = new Set(current);
        next.delete(row.id);
        return next;
      });
      await plans.refresh({ keepCurrent: true });
      toast.show("???????", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "????????");
    }
  }

  async function deletePlan(row) {
    if (!window.confirm(`确认删除测试计划「${row.name}」？关联报告也会一并删除。`)) return;
    try {
      await automationApi.api.deleteTestPlan(projectId, row.id);
      await plans.refresh();
      toast.show("测试计划已删除", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除测试计划失败");
    }
  }

  async function batchPlanAction(action) {
    if (!selectedPlanIds.length) return toast.show("请先选择测试计划");
    if (action === "delete" && !window.confirm(`确认删除 ${selectedPlanIds.length} 个测试计划？`)) return;
    if (action === "variableize" && !batchEnvironmentId) return toast.show("请选择批量变量化环境");
    if (action === "add_to_plan" && !batchPlanId) return toast.show("请选择要加入的测试计划");
    const payload = { ids: selectedPlanIds, action };
    if (action === "variableize") payload.environment_id = Number(batchEnvironmentId);
    if (action === "add_to_plan") payload.target_plan_id = Number(batchPlanId);
    try {
      const result = await automationApi.api.batchTestPlans(projectId, payload);
      const failed = result.failed?.length || 0;
      toast.show(failed ? `已处理 ${result.succeeded_ids?.length || 0} 个测试计划，${failed} 个失败` : `已处理 ${result.succeeded_ids?.length || 0} 个测试计划`, { type: failed ? "warning" : "success" });
      setSelectedPlanIds([]);
      await plans.refresh({ keepCurrent: true });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "批量操作失败");
    }
  }

  return (
    <PageShell
      title="接口测试"
      description="按测试计划组织场景顺序执行真实接口请求，并生成计划报告。"
      stats={[
        { label: "测试计划", value: plans.items.length },
        { label: "场景数", value: scenarios.items.length },
        { label: "最近状态", value: statusText(reportRun?.status || plans.items[0]?.status) },
        { label: "通过数", value: reportRun?.summary?.scenario_passed ?? "-" },
      ]}
      actions={<button className="btn btn-primary" type="button" onClick={openCreatePlan}>新建测试计划</button>}
    >
      <div className="automation-table-card">
        <div className="automation-filter-bar">
          <input className="form-input" placeholder="搜索测试计划名称或场景" value={planQuery} onChange={(event) => setPlanQuery(event.target.value)} />
        </div>
        {selectedPlanIds.length > 0 && <div className="automation-batch-toolbar"><span>已选择 {selectedPlanIds.length} 个测试计划</span><button className="btn btn-sm" type="button" onClick={() => batchPlanAction("enable")}>批量启用</button><button className="btn btn-sm" type="button" onClick={() => batchPlanAction("disable")}>批量禁用</button><select className="form-select" aria-label="批量变量化环境" value={batchEnvironmentId} onChange={(event) => setBatchEnvironmentId(event.target.value)}><option value="">选择环境</option>{environments.items.map((environment) => <option key={environment.id} value={environment.id}>{environment.name}</option>)}</select><button className="btn btn-sm" type="button" onClick={() => batchPlanAction("variableize")}>批量变量化</button><select className="form-select" aria-label="批量加入计划目标" value={batchPlanId} onChange={(event) => setBatchPlanId(event.target.value)}><option value="">选择测试计划</option>{plans.items.map((plan) => <option key={plan.id} value={plan.id}>{plan.name}</option>)}</select><button className="btn btn-sm" type="button" onClick={() => batchPlanAction("add_to_plan")}>批量加入计划</button><button className="btn btn-sm btn-danger" type="button" onClick={() => batchPlanAction("delete")}>批量删除</button></div>}
        <DataTable
          loading={plans.loading}
          rows={filteredPlans}
          pagination
          paginationResetKey={planQuery}
          empty="暂无测试计划"
          columns={[
            { key: "selected", title: "选择", width: 62, render: (row) => <input type="checkbox" aria-label={`选择 ${row.name}`} checked={selectedPlanIds.includes(row.id)} onChange={(event) => setSelectedPlanIds((current) => event.target.checked ? [...new Set([...current, row.id])] : current.filter((id) => id !== row.id))} /> },
            { key: "name", title: "测试计划名称", render: (row) => <button className="automation-link" type="button" onClick={() => openEditPlan(row)}>{row.name}</button> },
            { key: "scenario_count", title: "场景数" },
            { key: "status", title: "状态", render: (row) => <div className="automation-plan-status-cell"><StatusPill status={row.status === "passed" ? "passed" : row.status === "failed" ? "failed" : row.status} />{planRuns[row.id]?.summary?.progress != null && ["queued", "running"].includes(planRuns[row.id]?.status) && <small>{planRuns[row.id].summary.progress}%</small>}</div> },
            { key: "scenarios", title: "关联场景", render: (row) => (row.scenarios || []).map((item) => item.name).join("、") || "-" },
            { key: "created_at", title: "创建时间", render: (row) => formatTime(row.created_at) },
            { key: "actions", title: "操作", render: (row) => (
              <div className="automation-row-actions">
                <button className="automation-action success" type="button" disabled={row.status === "running"} onClick={() => runPlan(row)}>{row.status === "running" ? "执行中" : "执行"}</button>
                {row.status === "running" && planRuns[row.id]?.id && <button className="automation-action warn" type="button" onClick={() => cancelPlanRun(row)}>取消</button>}
                <button className="automation-action primary" type="button" onClick={() => openEditPlan(row)}>编辑</button>
                <button className="automation-action" type="button" disabled={!row.last_report} onClick={() => setReportRun(row.last_report)}>查看报告</button>
                <button className="automation-action danger" type="button" onClick={() => deletePlan(row)}>删除</button>
              </div>
            ) },
          ]}
        />
      </div>
      <Drawer
        title={editingPlan ? "编辑测试计划" : "新建测试计划"}
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        size="compact"
      >
        <div className="automation-form-grid automation-plan-drawer-form">
          <FormRow label="测试计划名称" required full>
            <input className="form-input automation-plan-name-input" placeholder="请输入测试计划名称" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} />
          </FormRow>
          <section className="automation-plan-selector-section">
            <div className="automation-section-title">选择场景</div>
            <div className="automation-plan-selector-filter">
              <input className="form-input" placeholder="按场景名称或所属模块筛选" value={scenarioQuery} onChange={(event) => setScenarioQuery(event.target.value)} />
            </div>
            <div className="automation-plan-selector">
              <div className="automation-plan-selector-head">
                <span />
                <span>场景名称</span>
                <span>所属模块</span>
                <span>接口数</span>
                <span>状态</span>
              </div>
              {filteredScenarios.map((item) => (
                <label key={item.id} className="automation-plan-selector-row">
                  <input
                    type="checkbox"
                    checked={form.scenario_ids.includes(item.id)}
                    onChange={(event) => setForm((current) => ({
                      ...current,
                      scenario_ids: event.target.checked
                        ? [...current.scenario_ids, item.id]
                        : current.scenario_ids.filter((scenarioId) => scenarioId !== item.id),
                    }))}
                    aria-label={`选择 ${item.name}`}
                  />
                  <span>{item.name}</span>
                  <span>{item.module || "-"}</span>
                  <span>{item.interface_count || 0}</span>
                  <span><StatusPill status={item.status} /></span>
                </label>
              ))}
              {filteredScenarios.length === 0 && <div className="automation-empty-row">暂无匹配场景</div>}
            </div>
          </section>
          <div className="automation-help">已选择 {form.scenario_ids.length} 个场景</div>
          <div className="automation-drawer-footer">
            <button className="btn" type="button" onClick={() => setDrawerOpen(false)}>取消</button>
            <button className="btn btn-primary" type="button" onClick={submitPlan}>{editingPlan ? "保存修改" : "保存测试计划"}</button>
          </div>
        </div>
      </Drawer>
      <Drawer title="测试报告" open={!!reportRun} onClose={() => setReportRun(null)} size="medium">
        {reportRun && <ApiReportDetail report={reportRun} />}
      </Drawer>
    </PageShell>
  );
}

export function ApiReportPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const reports = useAutomationData(() => automationApi.api.listReports(projectId), [projectId, toast]);
  const planReports = reports.items.filter((item) => item.plan_id != null);

  async function deleteReport(row) {
    try {
      await automationApi.api.deleteReport(projectId, row.id);
      await reports.refresh({ keepCurrent: true });
      toast.show("报告已删除", { type: "success" });
      return true;
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除报告失败");
      return false;
    }
  }

  return <ReportListPage key={`api:${projectId}`} title="测试报告" description="查看接口测试计划执行报告。" reports={planReports} loading={reports.loading} detailVariant="api" loadDetail={(reportId) => automationApi.api.getReport(projectId, reportId)} onDelete={deleteReport} />;
}

export function UiElementPage() {
  const { projectId, projects = [] } = useProject();
  const toast = useToast();
  const elements = useAutomationData(() => automationApi.ui.listElements(projectId), [projectId, toast]);
  const latestReviews = useAutomationData(() => automationApi.ui.listElementsForReview(projectId, "latest"), [projectId, toast]);
  const historyReviews = useAutomationData(() => automationApi.ui.listElementsForReview(projectId, "history"), [projectId, toast]);
  const pendingReviews = { items: [...latestReviews.items, ...historyReviews.items], loading: latestReviews.loading || historyReviews.loading, refresh: async (options = {}) => Promise.all([latestReviews.refresh(options), historyReviews.refresh(options)]) };
  const importRecords = useAutomationData(() => automationApi.ui.listElementImports(projectId), [projectId, toast]);
  const authProfiles = useAutomationData(() => automationApi.ui.listAuthProfiles(projectId), [projectId, toast]);
  const localCollectors = useAutomationData(() => automationApi.ui.listLocalCollectors(projectId), [projectId, toast]);
  const stateExplorations = useAutomationData(() => automationApi.ui.listStateExplorations(projectId), [projectId, toast]);
  const currentProject = projects.find((item) => Number(item.id) === Number(projectId));
  const emptyForm = { name: "", page_name: "", page_url: "", selector: "", selector_type: "css", description: "" };
  const emptyImportForm = { mode: "html", page_name: "", page_url: "", htmlFile: null, screenshotFile: null, auth_profile_id: "" };
  const emptyAuthForm = { name: "", environment: "local", login_url: "", target_url: "", success_selector: "" };
  const emptyStateExploreForm = { page_name: "", page_url: "", auth_profile_id: "", max_states: 30 };
  const emptyReviewPageForm = { page_name: "", page_url: "" };
  const [modalOpen, setModalOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [detailElement, setDetailElement] = useState(null);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [importForm, setImportForm] = useState(emptyImportForm);
  const [importing, setImporting] = useState(false);
  const [recordsOpen, setRecordsOpen] = useState(false);
  const [reviewOpen, setReviewOpen] = useState(false);
  const [reviewTab, setReviewTab] = useState("latest");
  const [selectedReviewIds, setSelectedReviewIds] = useState([]);
  const [reviewBatchBusy, setReviewBatchBusy] = useState(false);
  const [reviewDeleteBusy, setReviewDeleteBusy] = useState(false);
  const [reviewEditing, setReviewEditing] = useState(null);
  const [reviewEditName, setReviewEditName] = useState("");
  const [reviewEditBusy, setReviewEditBusy] = useState(false);
  const [reviewAcceptRequest, setReviewAcceptRequest] = useState(null);
  const [reviewPageForm, setReviewPageForm] = useState(emptyReviewPageForm);
  const [recordPreview, setRecordPreview] = useState(null);
  const [authOpen, setAuthOpen] = useState(false);
  const [authEditorOpen, setAuthEditorOpen] = useState(false);
  const [editingAuthProfile, setEditingAuthProfile] = useState(null);
  const [authForm, setAuthForm] = useState(emptyAuthForm);
  const [authSaving, setAuthSaving] = useState(false);
  const [authVerifyingIds, setAuthVerifyingIds] = useState(() => new Set());
  const [loginSession, setLoginSession] = useState(null);
  const [collectorOpen, setCollectorOpen] = useState(false);
  const [collectorCreateOpen, setCollectorCreateOpen] = useState(false);
  const [collectorName, setCollectorName] = useState("");
  const [collectorSaving, setCollectorSaving] = useState(false);
  const [collectorCredential, setCollectorCredential] = useState(null);
  const [stateExploreOpen, setStateExploreOpen] = useState(false);
  const [stateExploreForm, setStateExploreForm] = useState(emptyStateExploreForm);
  const [stateExploring, setStateExploring] = useState(false);
  const [stateManageOpen, setStateManageOpen] = useState(false);
  const [selectedExploration, setSelectedExploration] = useState(null);
  const [pageStates, setPageStates] = useState([]);
  const [pageStatesLoading, setPageStatesLoading] = useState(false);
  const reviewPageSuggestions = useMemo(() => {
    const pages = new Map();
    elements.items.forEach((item) => {
      const pageName = String(item.page_name || "").trim();
      if (pageName && !pages.has(pageName)) pages.set(pageName, item.page_url || "");
    });
    return [...pages.entries()].map(([page_name, page_url]) => ({ page_name, page_url }));
  }, [elements.items]);

  function openCreate() {
    setEditing(null);
    setForm(emptyForm);
    setModalOpen(true);
  }

  function openEdit(row) {
    setEditing(row);
    setForm({
      name: row.name || "",
      page_name: row.page_name || row.page_url || "",
      page_url: row.page_url || "",
      selector: row.selector || "",
      selector_type: row.selector_type || "css",
      description: row.description || "",
    });
    setModalOpen(true);
  }

  async function pollImport(importId) {
    for (let index = 0; index < 8; index += 1) {
      const task = await automationApi.ui.getElementImport(projectId, importId);
      if (["completed", "failed"].includes(task.status)) {
        await Promise.all([elements.refresh(), importRecords.refresh({ keepCurrent: true })]);
        toast.show(task.status === "completed" ? "元素解析完成" : task.error || "元素解析失败", { type: task.status === "completed" ? "success" : "error" });
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 1000));
    }
  }

  async function submit() {
    if (!form.name.trim()) return toast.show("元素名称必填");
    if (!form.selector.trim()) return toast.show("选择器值必填");
    if (!form.page_name.trim()) return toast.show("页面必填");
    try {
      const payload = { ...form, page_url: form.page_url || form.page_name };
      if (editing) await automationApi.ui.updateElement(projectId, editing.id, payload);
      else await automationApi.ui.createElement(projectId, payload);
      setForm(emptyForm);
      setEditing(null);
      setModalOpen(false);
      await elements.refresh();
      toast.show(editing ? "元素已更新" : "元素已保存", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存元素失败");
    }
  }

  async function importElements() {
    if (!importForm.page_name.trim()) return toast.show("页面信息必填");
    if (importForm.mode === "html" && !importForm.htmlFile) return toast.show("请选择 HTML 文件");
    if (importForm.mode === "url" && !importForm.page_url.trim()) return toast.show("页面 URL 必填");
    if (importForm.mode === "url" && !importForm.auth_profile_id) return toast.show("请选择登录身份");
    setImporting(true);
    try {
      const task = importForm.mode === "url"
        ? await automationApi.ui.importElementsFromUrl(projectId, {
          page_name: importForm.page_name.trim(),
          page_url: importForm.page_url.trim(),
          auth_profile_id: Number(importForm.auth_profile_id),
        })
        : await automationApi.ui.importElements(projectId, importForm);
      setImportOpen(false);
      setImportForm(emptyImportForm);
      toast.show(importForm.mode === "url" && task.status === "completed" ? "页面采集和元素解析完成" : "解析任务已提交", { type: "success" });
      if (task.status === "completed") await Promise.all([elements.refresh(), importRecords.refresh({ keepCurrent: true })]);
      else pollImport(task.id);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "导入元素失败");
    } finally {
      setImporting(false);
    }
  }

  async function viewImportSource(row) {
    try {
      const result = await automationApi.ui.getElementImportSource(projectId, row.id);
      setRecordPreview({ type: "source", title: `上传文档：${result.file_name || row.file_name || `#${row.id}`}`, content: result.content || "" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "读取上传文档失败");
    }
  }

  async function viewImportResult(row) {
    try {
      const result = await automationApi.ui.getElementImportResult(projectId, row.id);
      setRecordPreview({ type: "result", title: `解析结果：${row.file_name || `#${row.id}`}`, markdown: result.markdown || "", json: result.json || {} });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "读取解析结果失败");
    }
  }

  function openAuthEditor(profile = null) {
    setEditingAuthProfile(profile);
    setAuthForm(profile ? {
      name: profile.name || "",
      environment: profile.environment || "local",
      login_url: profile.login_url || "",
      target_url: profile.target_url || "",
      success_selector: profile.success_selector || "",
    } : emptyAuthForm);
    setAuthEditorOpen(true);
  }

  async function saveAuthProfile() {
    if (!authForm.name.trim()) return toast.show("身份名称必填");
    if (!authForm.login_url.trim()) return toast.show("登录地址必填");
    setAuthSaving(true);
    try {
      const payload = { ...authForm, name: authForm.name.trim(), login_url: authForm.login_url.trim(), target_url: authForm.target_url.trim() };
      if (editingAuthProfile) await automationApi.ui.updateAuthProfile(projectId, editingAuthProfile.id, payload);
      else await automationApi.ui.createAuthProfile(projectId, payload);
      setAuthEditorOpen(false);
      setEditingAuthProfile(null);
      setAuthForm(emptyAuthForm);
      await authProfiles.refresh({ keepCurrent: true });
      toast.show(editingAuthProfile ? "登录身份已更新" : "登录身份已创建", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存登录身份失败");
    } finally {
      setAuthSaving(false);
    }
  }

  async function startProfileLogin(profile) {
    try {
      const result = await automationApi.ui.startAuthLogin(projectId, profile.id);
      setLoginSession({ profileId: profile.id, sessionId: result.session_id });
      toast.show("登录窗口已打开，请完成登录后保存登录态", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "打开登录窗口失败");
    }
  }

  async function saveProfileLogin(profile) {
    if (!loginSession || loginSession.profileId !== profile.id) return toast.show("请先打开登录窗口并完成登录");
    try {
      await automationApi.ui.saveAuthLogin(projectId, profile.id, loginSession.sessionId);
      setLoginSession(null);
      await authProfiles.refresh({ keepCurrent: true });
      toast.show("登录态已加密保存", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存登录态失败");
    }
  }

  async function verifyProfile(profile) {
    if (authVerifyingIds.has(profile.id)) return;
    setAuthVerifyingIds((current) => new Set(current).add(profile.id));
    try {
      const result = await automationApi.ui.verifyAuthProfile(projectId, profile.id);
      await authProfiles.refresh({ keepCurrent: true });
      toast.show(result.valid ? "登录态验证通过" : result.reason || "登录态已失效", { type: result.valid ? "success" : "error" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "验证登录态失败");
    } finally {
      setAuthVerifyingIds((current) => {
        const next = new Set(current);
        next.delete(profile.id);
        return next;
      });
    }
  }

  async function deleteAuthProfile(profile) {
    if (!window.confirm(`确定删除登录身份「${profile.name}」吗？已保存的登录态也会一并删除。`)) return;
    try {
      if (loginSession?.profileId === profile.id) {
        await automationApi.ui.cancelAuthLogin(projectId, profile.id, loginSession.sessionId);
        setLoginSession(null);
      }
      await automationApi.ui.deleteAuthProfile(projectId, profile.id);
      await authProfiles.refresh({ keepCurrent: true });
      toast.show("登录身份已删除", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除登录身份失败");
    }
  }


  async function createLocalCollector() {
    if (!collectorName.trim()) return toast.show("采集器名称必填");
    setCollectorSaving(true);
    try {
      const result = await automationApi.ui.createLocalCollector(projectId, { name: collectorName.trim() });
      setCollectorName("");
      setCollectorCreateOpen(false);
      setCollectorCredential(result);
      await localCollectors.refresh({ keepCurrent: true });
      toast.show("本地采集器已创建", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "创建本地采集器失败");
    } finally {
      setCollectorSaving(false);
    }
  }

  async function rotateLocalCollectorToken(collector) {
    try {
      const result = await automationApi.ui.rotateLocalCollectorToken(projectId, collector.id);
      setCollectorCredential(result);
      await localCollectors.refresh({ keepCurrent: true });
      toast.show("采集器令牌已轮换", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "轮换采集器令牌失败");
    }
  }

  async function deleteLocalCollector(collector) {
    if (!window.confirm(`确定删除本地采集器「${collector.name}」吗？删除后原令牌立即失效。`)) return;
    try {
      await automationApi.ui.deleteLocalCollector(projectId, collector.id);
      await localCollectors.refresh({ keepCurrent: true });
      toast.show("本地采集器已删除", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除本地采集器失败");
    }
  }

  function collectorConnectionConfig(collector) {
    if (!collector) return "";
    return JSON.stringify({
      server_url: window.location.origin,
      project_id: Number(projectId),
      collector_id: collector.id,
      collector_token: collector.token,
    }, null, 2);
  }

  async function copyCollectorConfig() {
    try {
      await navigator.clipboard.writeText(collectorConnectionConfig(collectorCredential));
      toast.show("采集器连接信息已复制", { type: "success" });
    } catch (_error) {
      toast.show("复制失败，请手动复制连接信息");
    }
  }

  async function startStateExploration() {
    if (!stateExploreForm.page_name.trim()) return toast.show("页面名称必填");
    if (!stateExploreForm.page_url.trim()) return toast.show("页面 URL 必填");
    if (!stateExploreForm.auth_profile_id) return toast.show("请选择登录身份");
    setStateExploring(true);
    try {
      const result = await automationApi.ui.createStateExploration(projectId, {
        page_name: stateExploreForm.page_name.trim(),
        page_url: stateExploreForm.page_url.trim(),
        auth_profile_id: Number(stateExploreForm.auth_profile_id),
        max_states: Number(stateExploreForm.max_states) || 30,
      });
      setStateExploreOpen(false);
      setStateExploreForm(emptyStateExploreForm);
      await stateExplorations.refresh({ keepCurrent: true });
      toast.show(`页面状态探索完成，共发现 ${result.state_count || 0} 个状态`, { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "页面状态探索失败");
    } finally {
      setStateExploring(false);
    }
  }

  async function viewExplorationStates(run) {
    setSelectedExploration(run);
    setPageStatesLoading(true);
    try {
      setPageStates(await automationApi.ui.listPageStates(projectId, run.id));
    } catch (error) {
      setPageStates([]);
      toast.show(error instanceof ApiError ? error.message : "加载页面状态失败");
    } finally {
      setPageStatesLoading(false);
    }
  }

  function stateTypeText(type) {
    return ({ default: "默认", dropdown: "下拉框", modal: "弹窗", drawer: "抽屉", tabs: "标签页", hover: "Hover", pagination: "分页", page: "页面" })[type] || type || "-";
  }

  async function deleteElement(row) {
    if (!window.confirm(`确定删除元素「${row.name}」吗？`)) return;
    try {
      await automationApi.ui.deleteElement(projectId, row.id);
      await elements.refresh();
      toast.show("元素已删除", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除元素失败");
    }
  }

  function openReviewAccept(rows, mode) {
    const pageNames = [...new Set(rows.map((item) => String(item.page_name || "").trim()).filter(Boolean))];
    const pageName = pageNames.length === 1 ? pageNames[0] : "";
    const pageUrls = [...new Set(rows.filter((item) => String(item.page_name || "").trim() === pageName).map((item) => String(item.page_url || "").trim()).filter(Boolean))];
    setReviewPageForm({ page_name: pageName, page_url: pageUrls.length === 1 ? pageUrls[0] : "" });
    setReviewAcceptRequest({ mode, elements: rows });
  }

  async function reviewElement(row, action) {
    if (action === "accept") {
      openReviewAccept([row], "single");
      return;
    }
    try {
      await automationApi.ui.reviewElement(projectId, row.id, { action: "ignore" });
      setSelectedReviewIds((current) => current.filter((id) => id !== row.id));
      await Promise.all([elements.refresh(), pendingReviews.refresh({ keepCurrent: true })]);
      toast.show("元素已忽略", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "审核操作失败");
    }
  }

  function openReviewEdit(row) {
    setReviewEditing(row);
    setReviewEditName(row.name || "");
  }

  async function saveReviewElementName() {
    const name = reviewEditName.trim();
    if (!name) return toast.show("元素名称必填");
    setReviewEditBusy(true);
    try {
      await automationApi.ui.updateElement(projectId, reviewEditing.id, { name });
      setReviewEditing(null);
      setReviewEditName("");
      await pendingReviews.refresh({ keepCurrent: true });
      toast.show("元素名称已更新", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "更新元素名称失败");
    } finally {
      setReviewEditBusy(false);
    }
  }

  async function batchDeleteReviewElements() {
    if (!selectedReviewIds.length) return toast.show("请先选择待审核元素");
    if (!window.confirm(`确定删除选中的 ${selectedReviewIds.length} 个待审核元素吗？删除后无法恢复。`)) return;
    setReviewDeleteBusy(true);
    try {
      const result = await automationApi.ui.batchDeleteElements(projectId, selectedReviewIds);
      setSelectedReviewIds([]);
      await Promise.all([elements.refresh(), pendingReviews.refresh({ keepCurrent: true })]);
      toast.show(`已删除 ${result.deleted_count || 0} 个待审核元素`, { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "批量删除失败");
    } finally {
      setReviewDeleteBusy(false);
    }
  }

  function batchAcceptReviewElements() {
    if (!selectedReviewIds.length) return toast.show("请先选择待审核元素");
    const selectedElements = pendingReviews.items.filter((item) => selectedReviewIds.includes(item.id));
    if (selectedElements.length !== selectedReviewIds.length) return toast.show("所选元素已变化，请刷新后重试");
    openReviewAccept(selectedElements, "batch");
  }

  function closeReviewAccept() {
    if (reviewBatchBusy) return;
    setReviewAcceptRequest(null);
    setReviewPageForm(emptyReviewPageForm);
  }

  function updateReviewPageName(pageName) {
    const suggestion = reviewPageSuggestions.find((item) => item.page_name === pageName);
    setReviewPageForm((current) => ({
      page_name: pageName,
      page_url: suggestion?.page_url || current.page_url,
    }));
  }

  async function confirmReviewAccept() {
    const pageName = reviewPageForm.page_name.trim();
    if (!pageName) return toast.show("页面名称必填");
    if (!reviewAcceptRequest?.elements?.length) return;
    const pageUrl = reviewPageForm.page_url.trim();
    const reviewedIds = reviewAcceptRequest.elements.map((item) => item.id);
    setReviewBatchBusy(true);
    try {
      if (reviewAcceptRequest.mode === "single") {
        await automationApi.ui.reviewElement(projectId, reviewedIds[0], { action: "accept", page_name: pageName, page_url: pageUrl });
        toast.show("元素已采纳", { type: "success" });
      } else {
        const result = await automationApi.ui.batchAcceptElements(projectId, { element_ids: reviewedIds, page_name: pageName, page_url: pageUrl });
        toast.show(`已批量审核通过 ${result.accepted_count || 0} 个元素`, { type: "success" });
      }
      setSelectedReviewIds((current) => current.filter((id) => !reviewedIds.includes(id)));
      setReviewAcceptRequest(null);
      setReviewPageForm(emptyReviewPageForm);
      await Promise.all([elements.refresh(), pendingReviews.refresh({ keepCurrent: true })]);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "审核操作失败");
    } finally {
      setReviewBatchBusy(false);
    }
  }

  return (
    <PageShell title="元素管理" description="统一管理 UI 自动化测试元素。" stats={[{ label: "元素数", value: elements.items.length }, { label: "CSS", value: elements.items.filter((item) => item.selector_type === "css").length }, { label: "XPath", value: elements.items.filter((item) => item.selector_type === "xpath").length }, { label: "待审核", value: pendingReviews.items.length }]} actions={<><button className="automation-upload-history-link" type="button" onClick={() => { setRecordsOpen(true); importRecords.refresh({ keepCurrent: true }); }}>上传记录</button><button className="automation-upload-history-link" type="button" onClick={() => { setReviewOpen(true); pendingReviews.refresh({ keepCurrent: true }); }}>待审核{pendingReviews.items.length ? `（${pendingReviews.items.length}）` : ""}</button><button className="automation-upload-history-link" type="button" onClick={() => { setStateManageOpen(true); stateExplorations.refresh({ keepCurrent: true }); }}>状态管理</button><button className="btn btn-outline" type="button" onClick={() => { setCollectorOpen(true); localCollectors.refresh({ keepCurrent: true }); }}>本地采集器</button><button className="btn btn-outline" type="button" onClick={() => { setAuthOpen(true); authProfiles.refresh({ keepCurrent: true }); }}>登录身份</button><button className="btn btn-outline" type="button" onClick={() => setStateExploreOpen(true)}>状态探索</button><button className="btn btn-outline" type="button" onClick={() => setImportOpen(true)}>导入元素</button><button className="btn btn-primary" type="button" onClick={openCreate}>新增元素</button></>}>
      <DataTable loading={elements.loading} rows={elements.items} pagination tableClassName="automation-ui-element-table" wrapClassName="automation-ui-element-table-wrap" columns={[
        { key: "name", title: "元素名称", width: 180, ellipsis: true, tooltip: (row) => row.name, render: (row) => <button className="automation-link" type="button" onClick={() => setDetailElement(row)}>{row.name}</button> },
        { key: "selector_type", title: "选择器类型", width: 110 },
        { key: "selector", title: "选择器值", width: 300, ellipsis: true, tooltip: (row) => row.selector, render: (row) => <code className="mono automation-element-selector">{row.selector}</code> },
        { key: "page_name", title: "页面", width: 170, ellipsis: true, tooltip: (row) => row.page_name || row.page_url || "-", render: (row) => row.page_name || row.page_url || "-" },
        { key: "source_kind", title: "来源", width: 80, render: (row) => row.source_kind === "imported" ? "导入" : "手工" },
        { key: "created_at", title: "创建时间", width: 170, render: (row) => formatTime(row.created_at) },
        { key: "actions", title: "操作", width: 180, className: "automation-sticky-actions-cell", render: (row) => (
          <div className="automation-row-actions">
            <button className="automation-action primary" type="button" onClick={() => setDetailElement(row)}>详情</button>
            <button className="automation-action" type="button" onClick={() => openEdit(row)}>编辑</button>
            <button className="automation-action danger" type="button" onClick={() => deleteElement(row)}>删除</button>
          </div>
        ) },
      ]} />
      <Modal title={editing ? "编辑元素" : "新增元素"} open={modalOpen} onClose={() => setModalOpen(false)} footer={<><button className="btn" type="button" onClick={() => setModalOpen(false)}>取消</button><button className="btn btn-primary" type="button" onClick={submit}>保存</button></>}>
        <div className="automation-form-grid automation-element-form">
          <FormRow label="元素名称" required><input className="form-input" placeholder="请输入元素的中文名称，如：登录按钮" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></FormRow>
          <FormRow label="选择器类型" required><select className="form-select" value={form.selector_type} onChange={(e) => setForm({ ...form, selector_type: e.target.value })}><option value="css">CSS 选择器</option><option value="xpath">XPath 选择器</option><option value="text">文本选择器</option><option value="playwright">Playwright 定位器</option></select></FormRow>
          <FormRow label="选择器值" required><input className="form-input" placeholder="例如：#login-btn、.submit、//div/button" value={form.selector} onChange={(e) => setForm({ ...form, selector: e.target.value })} /></FormRow>
          <FormRow label="页面" required><input className="form-input" placeholder="例如：登录页、首页" value={form.page_name} onChange={(e) => setForm({ ...form, page_name: e.target.value, page_url: e.target.value })} /></FormRow>
          <FormRow label="项目" required>
            <select className="form-select" value={projectId || ""} disabled>
              <option value={projectId || ""}>{currentProject?.name || "当前项目"}</option>
            </select>
          </FormRow>
          <FormRow label="描述" full><textarea className="form-input" rows={3} placeholder="可选，元素的功能描述" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></FormRow>
        </div>
      </Modal>
      <Modal title="导入元素" open={importOpen} onClose={() => setImportOpen(false)} footer={<><button className="btn" type="button" onClick={() => setImportOpen(false)} disabled={importing}>取消</button><button className="btn btn-primary" type="button" onClick={importElements} disabled={importing}>{importing ? "提交中..." : importForm.mode === "url" ? "采集并解析" : "保存并解析"}</button></>}>
        <div className="automation-import-mode-tabs" role="group" aria-label="采集方式">
          <button className={`automation-import-mode-tab${importForm.mode === "html" ? " active" : ""}`} type="button" onClick={() => setImportForm({ ...emptyImportForm, mode: "html" })}>上传 HTML</button>
          <button className={`automation-import-mode-tab${importForm.mode === "url" ? " active" : ""}`} type="button" onClick={() => setImportForm({ ...emptyImportForm, mode: "url" })}>URL 在线采集</button>
        </div>
        <div className="automation-form-grid automation-element-form">
          <FormRow label="项目" required>
            <select className="form-select" value={projectId || ""} disabled>
              <option value={projectId || ""}>{currentProject?.name || "当前项目"}</option>
            </select>
          </FormRow>
          <FormRow label="页面信息" required><input className="form-input" placeholder={importForm.mode === "url" ? "例如：工作台、首页" : "例如：登录页、首页"} value={importForm.page_name} onChange={(e) => setImportForm({ ...importForm, page_name: e.target.value, ...(importForm.mode === "html" ? { page_url: e.target.value } : {}) })} /></FormRow>
          {importForm.mode === "html" ? (
            <>
              <FormRow label="网页源码" full>
                <div className="automation-file-row">
                  <label className="btn btn-outline">
                    选择 HTML 文件
                    <input type="file" accept=".html,.htm,text/html" style={{ display: "none" }} onChange={(e) => setImportForm({ ...importForm, htmlFile: e.target.files?.[0] || null })} />
                  </label>
                  <span>{importForm.htmlFile?.name || "未选择文件"}</span>
                </div>
              </FormRow>
              <FormRow label="页面截图" full>
                <div>
                  <div className="automation-file-row">
                    <label className="btn btn-outline">
                      选择页面截图
                      <input type="file" accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp" style={{ display: "none" }} onChange={(e) => setImportForm({ ...importForm, screenshotFile: e.target.files?.[0] || null })} />
                    </label>
                    <span>{importForm.screenshotFile?.name || "可选，建议上传与 HTML 同一时刻的完整页面截图"}</span>
                  </div>
                  <div className="automation-import-field-hint">上传截图后将由默认模型结合 Skill 的 DOM 候选进行视觉融合，不会用图片结果覆盖可执行选择器。</div>
                </div>
              </FormRow>
            </>
          ) : (
            <>
              <FormRow label="页面 URL" required><input className="form-input" placeholder="https://example.com/workbench" value={importForm.page_url} onChange={(e) => setImportForm({ ...importForm, page_url: e.target.value })} /></FormRow>
              <FormRow label="登录身份" required>
                <select className="form-select" aria-label="登录身份" value={importForm.auth_profile_id} onChange={(e) => setImportForm({ ...importForm, auth_profile_id: e.target.value })}>
                  <option value="">请选择已保存的登录身份</option>
                  {authProfiles.items.map((profile) => <option key={profile.id} value={profile.id} disabled={!profile.has_storage_state || profile.status === "expired"}>{profile.name}{profile.has_storage_state ? profile.status === "expired" ? "（已失效）" : "" : "（未登录）"}</option>)}
                </select>
              </FormRow>
              <div className="automation-auth-hint">系统会使用加密保存的登录态打开页面，采集 HTML 与截图后复用现有 Skill 解析元素；不会保存账号密码。</div>
            </>
          )}
        </div>
      </Modal>
      <Drawer title="本地采集器" open={collectorOpen} onClose={() => setCollectorOpen(false)} size="wide">
        <div className="automation-collector-manager">
          <div className="automation-auth-toolbar">
            <div><b>项目本地采集器</b><span>采集当前 Chrome/Edge 已登录标签页的 DOM 和可见截图，也可开启点选元素模式，将点击的单个元素保存到待审核。</span></div>
            <button className="btn btn-primary" type="button" onClick={() => { setCollectorName(""); setCollectorCreateOpen(true); }}>新增采集器</button>
          </div>
          <div className="automation-collector-notice">采集器仅在用户主动点击时读取当前标签页，不会上传 Cookie、账号密码、LocalStorage 或 MFA 信息。点选元素会先进入待审核，采纳后才参与 PageObject 封装和脚本生成。所属项目：{currentProject?.name || projectId}</div>
          <DataTable loading={localCollectors.loading} rows={localCollectors.items} empty="暂无本地采集器" columns={[
            { key: "name", title: "采集器名称" },
            { key: "status", title: "状态", render: (row) => <StatusPill status={row.status} /> },
            { key: "browser", title: "浏览器", render: (row) => row.browser || "-" },
            { key: "version", title: "版本", render: (row) => row.version || "-" },
            { key: "last_seen_at", title: "最后心跳", render: (row) => row.last_seen_at ? formatTime(row.last_seen_at) : "从未连接" },
            { key: "last_capture_at", title: "最近采集", render: (row) => row.last_capture_at ? formatTime(row.last_capture_at) : "尚未采集" },
            { key: "actions", title: "操作", render: (row) => (
              <div className="automation-row-actions">
                <button className="automation-action primary" type="button" onClick={() => rotateLocalCollectorToken(row)}>轮换令牌</button>
                <button className="automation-action danger" type="button" onClick={() => deleteLocalCollector(row)}>删除</button>
              </div>
            ) },
          ]} />
          <div className="automation-collector-extension-path">扩展目录：<code>tools/ui-local-collector-extension</code>，Chrome/Edge 可通过“加载已解压的扩展程序”安装。</div>
        </div>
      </Drawer>
      <Modal title="新增本地采集器" open={collectorCreateOpen} onClose={() => setCollectorCreateOpen(false)} footer={<><button className="btn" type="button" onClick={() => setCollectorCreateOpen(false)} disabled={collectorSaving}>取消</button><button className="btn btn-primary" type="button" onClick={createLocalCollector} disabled={collectorSaving}>{collectorSaving ? "创建中..." : "创建采集器"}</button></>}>
        <div className="automation-form-grid automation-element-form">
          <FormRow label="采集器名称" required><input className="form-input" placeholder="例如：办公机 Chrome" value={collectorName} onChange={(event) => setCollectorName(event.target.value)} /></FormRow>
          <div className="automation-state-explore-hint">名称用于区分不同电脑或浏览器。创建后平台会生成一次性连接令牌。</div>
        </div>
      </Modal>
      <Modal title="采集器连接信息" open={Boolean(collectorCredential)} onClose={() => setCollectorCredential(null)} footer={<><button className="btn" type="button" onClick={copyCollectorConfig}>复制全部配置</button><button className="btn btn-primary" type="button" onClick={() => setCollectorCredential(null)}>关闭连接信息</button></>}>
        {collectorCredential && (
          <div className="automation-collector-credential">
            <div className="automation-collector-warning">令牌只显示一次，请立即配置到本地扩展；关闭后无法再次查看，只能轮换令牌。</div>
            <dl>
              <div><dt>平台地址</dt><dd>{window.location.origin}</dd></div>
              <div><dt>项目 ID</dt><dd>{projectId}</dd></div>
              <div><dt>采集器 ID</dt><dd>{collectorCredential.id}</dd></div>
              <div><dt>采集器令牌</dt><dd><code>{collectorCredential.token}</code></dd></div>
            </dl>
            <pre>{collectorConnectionConfig(collectorCredential)}</pre>
          </div>
        )}
      </Modal>
      <Modal title="页面状态探索" open={stateExploreOpen} onClose={() => setStateExploreOpen(false)} footer={<><button className="btn" type="button" onClick={() => setStateExploreOpen(false)} disabled={stateExploring}>取消</button><button className="btn btn-primary" type="button" onClick={startStateExploration} disabled={stateExploring}>{stateExploring ? "探索中..." : "开始探索"}</button></>}>
        <div className="automation-form-grid automation-element-form">
          <FormRow label="页面名称" required><input className="form-input" placeholder="例如：首页、工作台" value={stateExploreForm.page_name} onChange={(e) => setStateExploreForm({ ...stateExploreForm, page_name: e.target.value })} /></FormRow>
          <FormRow label="页面 URL" required><input className="form-input" placeholder="https://example.com/home" value={stateExploreForm.page_url} onChange={(e) => setStateExploreForm({ ...stateExploreForm, page_url: e.target.value })} /></FormRow>
          <FormRow label="登录身份" required>
            <select className="form-select" aria-label="探索登录身份" value={stateExploreForm.auth_profile_id} onChange={(e) => setStateExploreForm({ ...stateExploreForm, auth_profile_id: e.target.value })}>
              <option value="">请选择已保存的登录身份</option>
              {authProfiles.items.map((profile) => <option key={profile.id} value={profile.id} disabled={!profile.has_storage_state || profile.status === "expired"}>{profile.name}</option>)}
            </select>
          </FormRow>
          <FormRow label="最大状态数"><input className="form-input" type="number" min="2" max="50" value={stateExploreForm.max_states} onChange={(e) => setStateExploreForm({ ...stateExploreForm, max_states: e.target.value })} /></FormRow>
          <div className="automation-state-explore-hint">系统会自动探索下拉框、弹窗、抽屉、标签页、Hover、分页和跳转后的多页面状态，并保存 HTML、截图和状态元素结果。</div>
        </div>
      </Modal>
      <Drawer title="页面状态管理" open={stateManageOpen} onClose={() => { setStateManageOpen(false); setSelectedExploration(null); setPageStates([]); }} size="wide">
        <div className="automation-state-manager">
          <DataTable loading={stateExplorations.loading} rows={stateExplorations.items} empty="暂无状态探索记录" columns={[
            { key: "page_name", title: "页面名称" },
            { key: "page_url", title: "页面 URL", render: (row) => <EllipsisText value={row.page_url} /> },
            { key: "status", title: "状态", render: (row) => <StatusPill status={row.status} /> },
            { key: "state_count", title: "状态数", render: (row) => row.state_count || 0 },
            { key: "created_at", title: "创建时间", render: (row) => formatTime(row.created_at) },
            { key: "actions", title: "操作", render: (row) => <button className="automation-action primary" type="button" disabled={row.status !== "completed"} onClick={() => viewExplorationStates(row)}>查看状态</button> },
          ]} />
          {selectedExploration && (
            <section className="automation-state-results">
              <div className="automation-state-results-title"><div><h4>{selectedExploration.page_name}</h4><span>{selectedExploration.page_url}</span></div><span>共 {pageStates.length} 个状态</span></div>
              <DataTable loading={pageStatesLoading} rows={pageStates} empty="暂无页面状态" columns={[
                { key: "state_name", title: "状态名称" },
                { key: "state_type", title: "状态类型", render: (row) => <span className={`automation-state-type ${row.state_type}`}>{stateTypeText(row.state_type)}</span> },
                { key: "page_url", title: "页面 URL", render: (row) => <EllipsisText value={row.page_url} /> },
                { key: "trigger_action", title: "触发方式", render: (row) => row.trigger_action || "-" },
                { key: "element_count", title: "元素数", render: (row) => row.metadata?.element_count ?? 0 },
              ]} />
            </section>
          )}
        </div>
      </Drawer>
      <Drawer title="登录身份" open={authOpen} onClose={() => setAuthOpen(false)} size="medium">
        <div className="automation-auth-manager">
          <div className="automation-auth-toolbar">
            <div><b>项目登录身份</b><span>手动登录一次后，加密复用 Cookie、Token 等浏览器状态。</span></div>
            <button className="btn btn-primary" type="button" onClick={() => openAuthEditor()}>新增身份</button>
          </div>
          <DataTable loading={authProfiles.loading} rows={authProfiles.items} empty="暂无登录身份" columns={[
            { key: "name", title: "身份名称" },
        { key: "environment", title: "\u73af\u5883", width: 90, ellipsis: true, tooltip: (row) => row.environment || "-" },
            { key: "login_url", title: "登录地址", render: (row) => <EllipsisText value={row.login_url} /> },
            { key: "status", title: "状态", render: (row) => {
              const verifying = authVerifyingIds.has(row.id);
              const statusClass = verifying ? "verifying" : row.has_storage_state && row.status !== "expired" ? "valid" : row.status === "expired" ? "expired" : "pending";
              const statusLabel = verifying ? "验证中" : row.has_storage_state && row.status !== "expired" ? "可用" : row.status === "expired" ? "已失效" : "未登录";
              return <span className={`automation-auth-status ${statusClass}`}>{statusLabel}</span>;
            } },
            { key: "actions", title: "操作", render: (row) => (
              <div className="automation-row-actions">
                <button className="automation-action primary" type="button" onClick={() => startProfileLogin(row)}>打开登录窗口</button>
                {loginSession?.profileId === row.id && <button className="automation-action primary" type="button" onClick={() => saveProfileLogin(row)}>保存登录态</button>}
                <button className="automation-action" type="button" disabled={!row.has_storage_state || authVerifyingIds.has(row.id)} onClick={() => verifyProfile(row)}>{authVerifyingIds.has(row.id) ? "验证中" : "验证"}</button>
                <button className="automation-action" type="button" onClick={() => openAuthEditor(row)}>编辑</button>
                <button className="automation-action danger" type="button" onClick={() => deleteAuthProfile(row)}>删除</button>
              </div>
            ) },
          ]} />
          {authEditorOpen && (
            <div className="automation-auth-editor">
              <h4>{editingAuthProfile ? "编辑登录身份" : "新增登录身份"}</h4>
              <div className="automation-form-grid automation-element-form">
                <FormRow label="身份名称" required><input className="form-input" placeholder="例如：测试环境管理员" value={authForm.name} onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })} /></FormRow>
                <FormRow label="环境"><input className="form-input" placeholder="例如：test、staging" value={authForm.environment} onChange={(e) => setAuthForm({ ...authForm, environment: e.target.value })} /></FormRow>
                <FormRow label="登录地址" required><input className="form-input" placeholder="https://example.com/login" value={authForm.login_url} onChange={(e) => setAuthForm({ ...authForm, login_url: e.target.value })} /></FormRow>
                <FormRow label="验证地址"><input className="form-input" placeholder="https://example.com/workbench" value={authForm.target_url} onChange={(e) => setAuthForm({ ...authForm, target_url: e.target.value })} /></FormRow>
                <FormRow label="成功选择器"><input className="form-input" placeholder="可选，例如：#app 或 [data-user-menu]" value={authForm.success_selector} onChange={(e) => setAuthForm({ ...authForm, success_selector: e.target.value })} /></FormRow>
              </div>
              <div className="automation-drawer-footer">
                <button className="btn" type="button" onClick={() => setAuthEditorOpen(false)} disabled={authSaving}>取消</button>
                <button className="btn btn-primary" type="button" onClick={saveAuthProfile} disabled={authSaving}>{authSaving ? "保存中..." : "保存身份"}</button>
              </div>
            </div>
          )}
        </div>
      </Drawer>
      <Drawer title="元素待审核" open={reviewOpen} onClose={() => setReviewOpen(false)} size="wide">
        <div className="automation-import-history">
          <div className="automation-review-notice"><strong>请每次只选择一个页面的元素。</strong><span>审核通过后，系统会根据所选页面统一生成或更新 PageObject。</span></div>
          <div className="automation-review-tabs" role="tablist" aria-label="待审核元素分组">
            <button className={reviewTab === "latest" ? "active" : ""} type="button" role="tab" aria-selected={reviewTab === "latest"} onClick={() => { setReviewTab("latest"); setSelectedReviewIds([]); }}>最新解析任务 ({latestReviews.items.length})</button>
            <button className={reviewTab === "history" ? "active" : ""} type="button" role="tab" aria-selected={reviewTab === "history"} onClick={() => { setReviewTab("history"); setSelectedReviewIds([]); }}>历史元素 ({historyReviews.items.length})</button>
          </div>
          <div className="automation-review-toolbar">
            <label><input type="checkbox" checked={(reviewTab === "latest" ? latestReviews.items : historyReviews.items).length > 0 && selectedReviewIds.length === (reviewTab === "latest" ? latestReviews.items : historyReviews.items).length} onChange={(event) => setSelectedReviewIds(event.target.checked ? (reviewTab === "latest" ? latestReviews.items : historyReviews.items).map((item) => item.id) : [])} /> 全选当前列表</label>
            <span>已选择 {selectedReviewIds.length} 项</span>
            <div className="automation-review-toolbar-actions"><button className="btn btn-primary" type="button" disabled={!selectedReviewIds.length || reviewBatchBusy || reviewDeleteBusy} onClick={batchAcceptReviewElements}>{reviewBatchBusy ? "审核中..." : "批量审核通过"}</button><button className="btn btn-danger" type="button" disabled={!selectedReviewIds.length || reviewBatchBusy || reviewDeleteBusy} onClick={batchDeleteReviewElements}>{reviewDeleteBusy ? "删除中..." : "批量删除"}</button></div>
          </div>
          <DataTable loading={reviewTab === "latest" ? latestReviews.loading : historyReviews.loading} rows={reviewTab === "latest" ? latestReviews.items : historyReviews.items} pagination paginationResetKey={reviewTab} empty="暂无待审核元素" tableClassName="automation-ui-review-table" wrapClassName="automation-ui-review-table-wrap" columns={[
            { key: "selected", title: "选择", width: 70, render: (row) => <input type="checkbox" aria-label={`选择 ${row.name}`} checked={selectedReviewIds.includes(row.id)} onChange={(event) => setSelectedReviewIds((current) => event.target.checked ? [...new Set([...current, row.id])] : current.filter((id) => id !== row.id))} /> },
            { key: "name", title: "元素名称", width: 180, ellipsis: true, tooltip: (row) => row.name, render: (row) => <button className="automation-link" type="button" onClick={() => setDetailElement(row)}>{row.name}</button> },
            { key: "page_name", title: "当前页面", width: 160, ellipsis: true, tooltip: (row) => [row.page_name || "未设置", row.page_url].filter(Boolean).join("\n"), render: (row) => <EllipsisText value={row.page_name || "未设置"} /> },
            { key: "selector", title: "选择器", width: 320, ellipsis: true, tooltip: (row) => row.selector, render: (row) => <code className="mono automation-element-selector">{row.selector}</code> },
            { key: "confidence_score", title: "评分", width: 80, render: (row) => <strong>{row.confidence_score}</strong> },
            { key: "review_status", title: "风险", width: 90, render: (row) => Number(row.confidence_score || 0) < 60 ? "高风险" : "待确认" },
            { key: "details", title: "评分明细", width: 240, render: (row) => <details><summary>查看</summary>{[...(row.confidence_details?.points || []), ...(row.confidence_details?.penalties || [])].map((item) => <div key={item}>{item}</div>)}</details> },
            { key: "actions", title: "操作", width: 180, className: "automation-sticky-actions-cell", render: (row) => <div className="automation-row-actions"><button className="automation-action" type="button" onClick={() => openReviewEdit(row)}>编辑</button><button className="automation-action primary" type="button" onClick={() => reviewElement(row, "accept")}>采纳</button><button className="automation-action danger" type="button" onClick={() => reviewElement(row, "ignore")}>忽略</button></div> },
          ]} />
        </div>
      </Drawer>
      <Modal title="确认元素页面归属" open={!!reviewAcceptRequest} onClose={closeReviewAccept} footer={<><button className="btn" type="button" disabled={reviewBatchBusy} onClick={closeReviewAccept}>取消</button><button className="btn btn-primary" type="button" disabled={reviewBatchBusy || !reviewPageForm.page_name.trim()} onClick={confirmReviewAccept}>{reviewBatchBusy ? "审核中..." : "确认审核通过"}</button></>}>
        <div className="automation-review-page-confirm">
          <div className="automation-review-page-summary">
            <strong>本次将审核通过 {reviewAcceptRequest?.elements?.length || 0} 个元素</strong>
            <span>{(reviewAcceptRequest?.elements || []).map((item) => item.name).join("、")}</span>
          </div>
          {new Set((reviewAcceptRequest?.elements || []).map((item) => item.page_name).filter(Boolean)).size > 1 && <div className="automation-review-page-warning">所选元素当前属于不同页面，确认后将统一修改为本次填写的页面。</div>}
          <div className="automation-form-grid automation-element-form">
            <FormRow label="页面名称" required><input className="form-input" list="review-page-suggestions" placeholder="例如：登录页、首页" value={reviewPageForm.page_name} onChange={(event) => updateReviewPageName(event.target.value)} /></FormRow>
            <datalist id="review-page-suggestions">{reviewPageSuggestions.map((item) => <option key={item.page_name} value={item.page_name} />)}</datalist>
            <FormRow label="页面地址"><input className="form-input" placeholder="可选，例如：https://example.com/login" value={reviewPageForm.page_url} onChange={(event) => setReviewPageForm((current) => ({ ...current, page_url: event.target.value }))} /></FormRow>
          </div>
        </div>
      </Modal>
      <Modal title="编辑待审核元素" open={!!reviewEditing} onClose={() => { if (!reviewEditBusy) { setReviewEditing(null); setReviewEditName(""); } }} footer={<><button className="btn" type="button" disabled={reviewEditBusy} onClick={() => { setReviewEditing(null); setReviewEditName(""); }}>取消</button><button className="btn btn-primary" type="button" disabled={reviewEditBusy} onClick={saveReviewElementName}>{reviewEditBusy ? "保存中..." : "保存名称"}</button></>}>
        <div className="automation-form-grid automation-element-form">
          <FormRow label="元素名称" required><input className="form-input" value={reviewEditName} onChange={(event) => setReviewEditName(event.target.value)} /></FormRow>
        </div>
      </Modal>
      <Drawer title="上传记录" open={recordsOpen} onClose={() => setRecordsOpen(false)} size="medium">
        <div className="automation-import-history">
          <DataTable loading={importRecords.loading} rows={importRecords.items || []} empty="暂无上传记录" columns={[
            { key: "file_name", title: "上传文档", render: (row) => row.file_name || `#${row.id}` },
            { key: "page_name", title: "页面", render: (row) => row.page_name || "-" },
            { key: "status", title: "状态", render: (row) => <ImportStatusPill status={row.status} /> },
            { key: "element_count", title: "元素数", render: (row) => row.summary?.element_count ?? 0 },
            { key: "image_fusion", title: "图片融合", render: (row) => row.summary?.image_fusion?.used ? "已融合" : row.screenshot_path ? "有截图，未融合" : "无截图" },
            { key: "created_at", title: "创建时间", render: (row) => formatTime(row.created_at) },
            { key: "error", title: "结果说明", render: (row) => <span className={row.status === "failed" ? "automation-import-error" : ""}>{row.error || (row.status === "completed" ? "解析成功" : "-")}</span> },
            { key: "actions", title: "操作", render: (row) => (
              <div className="automation-row-actions">
                <button className="automation-action primary" type="button" onClick={() => viewImportSource(row)}>查看文档</button>
                <button className="automation-action" type="button" disabled={!row.extracted_md_path && !row.extracted_json_path} onClick={() => viewImportResult(row)}>查看结果</button>
              </div>
            ) },
          ]} />
        </div>
      </Drawer>
      <Modal title={recordPreview?.title || "上传记录"} open={!!recordPreview} onClose={() => setRecordPreview(null)} size="wide">
        {recordPreview?.type === "source" ? (
          <pre className="automation-import-source-preview">{recordPreview.content || "文档内容为空"}</pre>
        ) : recordPreview?.type === "result" ? (
          <div className="automation-import-result-preview">
            {recordPreview.markdown ? <MarkdownReport content={recordPreview.markdown} /> : <div className="automation-empty-row">暂无 Markdown 解析结果</div>}
            <details>
              <summary>查看 JSON 结果</summary>
              <pre>{JSON.stringify(recordPreview.json || {}, null, 2)}</pre>
            </details>
          </div>
        ) : null}
      </Modal>
      <Drawer title={detailElement ? `元素详情：${detailElement.name}` : "元素详情"} open={!!detailElement} onClose={() => setDetailElement(null)}>
        {detailElement && (
          <div className="automation-detail-list">
            <div><b>元素名称</b><span>{detailElement.name}</span></div>
            <div><b>页面</b><span>{detailElement.page_name || detailElement.page_url || "-"}</span></div>
            <div><b>选择器类型</b><span>{detailElement.selector_type}</span></div>
            <div><b>选择器值</b><code className="mono">{detailElement.selector}</code></div>
            <div><b>来源</b><span>{detailElement.source_kind === "imported" ? "导入" : "手工"}</span></div>
            <div><b>描述</b><span>{detailElement.description || "-"}</span></div>
            {detailElement.artifact_path && <div><b>关联文件</b><span>{detailElement.artifact_path}</span></div>}
          </div>
        )}
      </Drawer>
    </PageShell>
  );
}

export function UiCasePage() {
  const { projectId } = useProject();
  const toast = useToast();
  const cases = useAutomationData(() => automationApi.ui.listCases(projectId), [projectId, toast]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editingCase, setEditingCase] = useState(null);
  const [drawerCase, setDrawerCase] = useState(null);
  const [caseArtifact, setCaseArtifact] = useState(null);
  const [historyCase, setHistoryCase] = useState(null);
  const [caseHistory, setCaseHistory] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [scriptReviewBusy, setScriptReviewBusy] = useState(false);
  const [selfHealingTasks, setSelfHealingTasks] = useState({});
  const selfHealingTimersRef = useRef({});
  const [form, setForm] = useState(uiCaseDraft);
  const [query, setQuery] = useState("");

  useEffect(() => () => {
    Object.values(selfHealingTimersRef.current).forEach((timer) => window.clearTimeout(timer));
  }, []);

  async function submit() {
    if (!form.name.trim()) return toast.show("用例名称必填");
    try {
      const payload = uiCasePayload(form);
      if (editingCase) await automationApi.ui.updateCase(projectId, editingCase.id, payload);
      else await automationApi.ui.createCase(projectId, payload);
      setForm(uiCaseDraft);
      setEditingCase(null);
      setDrawerOpen(false);
      await cases.refresh();
      toast.show(editingCase ? "用例已更新" : "用例已保存", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存用例失败");
    }
  }

  function openCreate() {
    setEditingCase(null);
    setForm(uiCaseDraft);
    setDrawerOpen(true);
  }

  function openEdit(row) {
    setEditingCase(row);
    setForm(toUiCaseDraft(row));
    setDrawerOpen(true);
  }

  async function viewScript(row) {
    try {
      const result = await automationApi.ui.getCaseScript(projectId, row.id);
      setCaseArtifact({
        title: `生成脚本：${row.name}`,
        type: "script",
        caseId: row.id,
        content: result.content,
        path: result.script_path,
        reviewStatus: result.script_review_status || row.script_review_status,
        reviewMessage: result.review_message,
      });
      await cases.refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "读取脚本失败");
    }
  }

  async function reviewCaseScript(action) {
    if (!caseArtifact?.caseId) return;
    setScriptReviewBusy(true);
    try {
      const apiCall = action === "reject"
        ? automationApi.ui.rejectCaseScriptReview
        : automationApi.ui.confirmCaseScriptReview;
      await apiCall(projectId, caseArtifact.caseId);
      const result = await automationApi.ui.getCaseScript(projectId, caseArtifact.caseId);
      setCaseArtifact((current) => current ? {
        ...current,
        content: result.content,
        path: result.script_path,
        reviewStatus: result.script_review_status,
        reviewMessage: result.review_message,
      } : current);
      await cases.refresh({ keepCurrent: true });
      toast.show(action === "reject" ? "脚本自愈已驳回，已恢复原脚本" : "脚本已确认", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "处理脚本审核失败");
    } finally {
      setScriptReviewBusy(false);
    }
  }

  async function debugCase(row) {
    try {
      cases.updateItems((current) => current.map((item) => (
        item.id === row.id ? { ...item, status: "debug_running" } : item
      )));
      const result = await automationApi.ui.debugCase(projectId, row.id);
      setCaseArtifact({ title: `调试结果：${row.name}`, type: "report", content: result });
      await cases.refresh({ keepCurrent: true });
      toast.show(result.status === "passed" ? "调试通过" : "调试失败", { type: result.status === "passed" ? "success" : "error" });
    } catch (error) {
      cases.updateItems((current) => current.map((item) => (
        item.id === row.id ? { ...item, status: row.status } : item
      )));
      toast.show(error instanceof ApiError ? error.message : "调试失败");
    }
  }

  function setSelfHealingTask(caseId, value) {
    setSelfHealingTasks((current) => ({ ...current, [caseId]: { ...(current[caseId] || {}), ...value } }));
  }

  async function pollCaseSelfHealing(caseId, healingId) {
    try {
      const result = await automationApi.ui.getCaseSelfHealing(projectId, caseId, healingId);
      setSelfHealingTask(caseId, result);
      if (["passed_pending_review", "failed", "skipped", "cancelled"].includes(result.status)) {
        delete selfHealingTimersRef.current[caseId];
        await cases.refresh({ keepCurrent: true });
        toast.show(selfHealingTerminalMessage(result), { type: selfHealingToastType(result.status) });
        return;
      }
      selfHealingTimersRef.current[caseId] = window.setTimeout(() => {
        pollCaseSelfHealing(caseId, healingId);
      }, 1000);
    } catch (error) {
      delete selfHealingTimersRef.current[caseId];
      setSelfHealingTask(caseId, { status: "failed", message: error instanceof ApiError ? error.message : "查询 AI 自愈状态失败" });
      toast.show(error instanceof ApiError ? error.message : "查询 AI 自愈状态失败");
    }
  }

  async function startCaseSelfHealing(row) {
    const currentTask = selfHealingTasks[row.id];
    if (["queued", "running"].includes(currentTask?.status)) return;
    try {
      setSelfHealingTask(row.id, { status: "queued", message: "正在创建 AI 自愈任务" });
      const task = await automationApi.ui.startCaseSelfHealing(projectId, row.id);
      setSelfHealingTask(row.id, task);
      if (["passed_pending_review", "failed", "cancelled"].includes(task.status)) {
        await cases.refresh({ keepCurrent: true });
        toast.show(task.message || "AI 自愈任务已结束", { type: task.status === "failed" ? "error" : "success" });
      } else {
        await pollCaseSelfHealing(row.id, task.task_id || task.id);
      }
    } catch (error) {
      const skipped = isSelfHealingNonHealableError(error);
      const message = error instanceof ApiError ? error.message : "AI 自愈启动失败";
      setSelfHealingTask(row.id, {
        status: skipped ? "skipped" : "failed",
        message,
        failure_reason: message,
      });
      toast.show(message, { type: skipped ? "warning" : "error" });
    }
  }

  async function viewCaseHistory(row) {
    setHistoryCase(row);
    setHistoryLoading(true);
    try {
      const result = await automationApi.ui.listCaseRuns(projectId, row.id);
      setCaseHistory(result);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "读取执行历史失败");
    } finally {
      setHistoryLoading(false);
    }
  }
  async function deleteCase(row) {
    if (!window.confirm(`确认删除用例「${row.name}」？`)) return;
    try {
      await automationApi.ui.deleteCase(projectId, row.id);
      await cases.refresh();
      toast.show("用例已删除", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除用例失败");
    }
  }

  const filteredCases = cases.items.filter((item) => {
    const keyword = query.trim().toLowerCase();
    if (!keyword) return true;
    return [item.name, item.project_name, item.natural_language || item.description]
      .some((value) => String(value || "").toLowerCase().includes(keyword));
  });

  return (
    <PageShell title="测试用例" description="通过自然语言维护 UI 自动化用例与断言。" stats={[{ label: "用例数", value: cases.items.length }, { label: "P0", value: cases.items.filter((item) => (item.priority || "P0") === "P0").length }, { label: "待调试", value: cases.items.filter((item) => ["pending_debug", "draft"].includes(item.status)).length }, { label: "模块", value: "智能UI" }]} actions={<button className="btn btn-primary" type="button" onClick={openCreate}>新增用例</button>}>
      <div className="automation-table-card">
        <FilterBar>
          <input className="form-input" placeholder="搜索用例名称、项目或自然语言用例" value={query} onChange={(event) => setQuery(event.target.value)} />
        </FilterBar>
        <DataTable loading={cases.loading} rows={filteredCases} pagination paginationResetKey={query} tableClassName="automation-fixed-table automation-ui-case-table" wrapClassName="automation-fixed-table-wrap automation-hide-scrollbar" columns={[
        { key: "name", title: "用例名称", width: "150px", ellipsis: true, tooltip: (row) => row.name || "", render: (row) => <span className="automation-case-name-cell"><button className="automation-link" type="button" title={row.name || ""} onClick={() => setDrawerCase(row)}>{row.name}</button><ScriptReviewBadge row={row} /></span> },
        { key: "project_name", title: "项目", width: "140px", ellipsis: true, tooltip: (row) => row.project_name || "", render: (row) => row.project_name || "-" },
        { key: "natural_language", title: "自然语言用例", width: "260px", ellipsis: true, tooltip: (row) => row.natural_language || row.description || "", render: (row) => row.natural_language || row.description || "-" },
        { key: "assertion_text", title: "断言", width: "210px", ellipsis: true, tooltip: (row) => row.assertion_text || "", render: (row) => row.assertion_text || "-" },
        { key: "priority", title: "优先级", width: "76px", ellipsis: true, tooltip: (row) => row.priority || "P0", render: (row) => row.priority || "P0" },
        { key: "status", title: "状态", width: "104px", ellipsis: true, tooltip: (row) => statusText(row.status), render: (row) => <StatusPill status={row.status} /> },
        { key: "created_at", title: "创建时间", width: "160px", ellipsis: true, tooltip: (row) => formatTime(row.created_at), render: (row) => formatTime(row.created_at) },
        { key: "actions", title: "操作", width: "320px", className: "automation-actions-cell automation-sticky-actions-cell", render: (row) => (
          <div className="automation-row-actions">
            {(() => {
              const healingTask = selfHealingTasks[row.id];
              const healingRunning = ["queued", "running"].includes(healingTask?.status);
              return (
                <>
                  <button className="automation-action primary automation-self-healing-action" type="button" disabled={healingRunning || needsScriptReview(row)} onClick={() => startCaseSelfHealing(row)}>{healingRunning ? "自愈中" : needsScriptReview(row) ? "待审核" : "AI 自愈"}</button>
                  {healingTask?.status === "skipped" && <span className="automation-self-healing-status warning" title={healingTask.message || healingTask.failure_reason}>已跳过自愈</span>}
                  {healingTask?.status === "failed" && <span className="automation-self-healing-status error" title={healingTask.message || healingTask.failure_reason}>{healingTask.attempt_count ? healingTask.attempt_count + "/3 次失败" : "自愈失败"}</span>}
                  {healingTask?.status === "passed_pending_review" && <span className="automation-self-healing-status success">验证通过待审核</span>}
                </>
              );
            })()}
            <button className="automation-action success" type="button" onClick={() => debugCase(row)}>调试</button>
            <button className="automation-action primary" type="button" onClick={() => openEdit(row)}>编辑</button>
            <button className="automation-action warn" type="button" disabled={!canViewCaseScript(row.status)} onClick={() => viewScript(row)}>查看脚本</button>
            <button className="automation-action" type="button" onClick={() => viewCaseHistory(row)}>执行历史</button>
            <button className="automation-action danger" type="button" onClick={() => deleteCase(row)}>删除</button>
          </div>
        ) },
        ]} />
      </div>
      <Drawer title={editingCase ? "编辑用例" : "新增用例"} open={drawerOpen} onClose={() => setDrawerOpen(false)} size="compact">
        <div className="automation-form-grid automation-plan-drawer-form">
          <FormRow label="用例名称" required full><input className="form-input automation-plan-name-input" placeholder="请输入用例名称" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></FormRow>
          <FormRow label="优先级" required full>
            <div className="automation-priority-options">
              {["P0", "P1", "P2", "P3"].map((priority) => (
                <label key={priority} className="automation-priority-option">
                  <input type="radio" name="ui-case-priority" value={priority} checked={form.priority === priority} onChange={(event) => setForm({ ...form, priority: event.target.value })} />
                  <span>{priority}</span>
                </label>
              ))}
            </div>
          </FormRow>
          <FormRow label="自然语言" required full><textarea className="form-input automation-natural-language-input" rows={8} placeholder="用自然语言描述 UI 操作步骤" value={form.natural_language} onChange={(event) => setForm({ ...form, natural_language: event.target.value })} /></FormRow>
          <FormRow label="断言" full><textarea className="form-input" rows={4} placeholder="输入期望结果或断言" value={form.assertion_text} onChange={(event) => setForm({ ...form, assertion_text: event.target.value })} /></FormRow>
          <div className="automation-drawer-footer">
            <button className="btn" type="button" onClick={() => setDrawerOpen(false)}>取消</button>
            <button className="btn btn-primary" type="button" onClick={submit}>保存</button>
          </div>
        </div>
      </Drawer>
      <Drawer title={drawerCase ? `用例详情：${drawerCase.name}` : "用例详情"} open={!!drawerCase} onClose={() => setDrawerCase(null)}>
        {drawerCase && (
          <div className="automation-detail-grid">
            <div><b>项目</b><span>{drawerCase.project_name || "-"}</span></div>
            <div><b>优先级</b><span>{drawerCase.priority || "P0"}</span></div>
            <div><b>脚本状态</b><span>{needsScriptReview(drawerCase) ? "自愈待审核" : "已确认"}</span></div>
            <div><b>自然语言用例</b><span>{drawerCase.natural_language || drawerCase.description || "-"}</span></div>
            <div><b>断言</b><span>{drawerCase.assertion_text || "-"}</span></div>
          </div>
        )}
      </Drawer>
      <Drawer title={historyCase ? `执行历史：${historyCase.name}` : "执行历史"} open={!!historyCase} onClose={() => { setHistoryCase(null); setCaseHistory(null); }} size="wide">
        {historyLoading && <div className="empty-state">正在加载执行历史...</div>}
        {!historyLoading && !(caseHistory?.items || []).length && <div className="empty-state">暂无执行历史</div>}
        {!historyLoading && (caseHistory?.items || []).map((run) => (
          <div key={run.id} className="automation-history-item">
            <div className="automation-history-item-main">
              <StatusPill status={run.status} />
              <span>运行 #{run.id}</span>
              <span>{formatTime(run.started_at)}</span>
              <button className="btn btn-outline btn-sm" type="button" onClick={() => setCaseArtifact({ title: `执行结果：${historyCase?.name || ""}`, type: "report", content: run })}>查看结果</button>
            </div>
            <small>步骤：{run.summary?.steps?.total_steps ?? run.summary?.total_steps ?? "-"}，失败：{run.summary?.failed_steps ?? run.summary?.failed ?? 0}</small>
          </div>
        ))}
      </Drawer>      <Drawer title={caseArtifact?.title || "执行证据"} open={!!caseArtifact} onClose={() => setCaseArtifact(null)} size="wide">
        {caseArtifact?.type === "script" && (
          <>
            {caseArtifact.reviewStatus === "pending_review" && (
              <div className="automation-script-review-banner">
                <span>{scriptReviewMessage(caseArtifact.reviewMessage)}</span>
                <div className="automation-script-review-actions">
                  <button className="btn btn-primary" type="button" disabled={scriptReviewBusy} onClick={() => reviewCaseScript("confirm")}>确认脚本</button>
                  <button className="btn" type="button" disabled={scriptReviewBusy} onClick={() => reviewCaseScript("reject")}>驳回脚本</button>
                </div>
              </div>
            )}
            {caseArtifact.path && <div className="automation-artifact-path">{caseArtifact.path}</div>}
            <pre className="automation-json">{caseArtifact.content}</pre>
          </>
        )}
        {caseArtifact?.type === "json" && <pre className="automation-json">{JSON.stringify(caseArtifact.content, null, 2)}</pre>}
        {caseArtifact?.type === "report" && (
          <>
            <div className="automation-debug-summary">
              <StatusPill status={caseArtifact.content.status} />
              <span>总数：{caseArtifact.content.summary?.total ?? "-"}</span>
              <span>通过：{caseArtifact.content.summary?.passed ?? "-"}</span>
              <span>失败：{caseArtifact.content.summary?.failed ?? "-"}</span>
            </div>
            <div className="automation-evidence-grid">
              {caseArtifact.content.script_path && (
                <section className="automation-evidence-section">
                  <h4>查看脚本</h4>
                  <code className="automation-evidence-path">{caseArtifact.content.script_path}</code>
                </section>
              )}
              {caseArtifact.content.plan_path && (
                <section className="automation-evidence-section">
                  <h4>结构化测试计划</h4>
                  <code className="automation-evidence-path">{caseArtifact.content.plan_path}</code>
                </section>
              )}
              <UiEvidenceSection title="截图" items={artifactList(caseArtifact.content, "screenshots")} />
              <UiEvidenceSection title="视频" items={artifactList(caseArtifact.content, "videos")} />
              <UiEvidenceSection title="Trace" items={artifactList(caseArtifact.content, "traces")} />
            </div>
            <UiAnalysisBlock title="AI 后置断言" value={caseArtifact.content.ai_assertion} />
            <UiAnalysisBlock title="失败原因分析" value={caseArtifact.content.failure_analysis} />
            <UiAnalysisBlock title="执行日志" value={caseArtifact.content.logs} />
            {caseArtifact.content.report?.content && <MarkdownReport content={caseArtifact.content.report.content} />}
            <pre className="automation-json">{JSON.stringify(caseArtifact.content, null, 2)}</pre>
          </>
        )}
      </Drawer>
    </PageShell>
  );
}

export function UiPlanPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const cases = useAutomationData(() => automationApi.ui.listCases(projectId), [projectId, toast]);
  const eligibleCases = useAutomationData(() => automationApi.ui.listEligibleUiCases(projectId), [projectId, toast]);
  const plans = useAutomationData(() => automationApi.ui.listPlans(projectId), [projectId, toast]);
  const authProfiles = useAutomationData(() => automationApi.ui.listAuthProfiles(projectId), [projectId, toast]);
  const [modalOpen, setModalOpen] = useState(false);
  const [reportRun, setReportRun] = useState(null);
  const [editingPlan, setEditingPlan] = useState(null);
  const [form, setForm] = useState({ name: "", case_ids: [], environment: "chrome", auth_profile_id: "", auth_mode: "none" });
  const [runningPlanIds, setRunningPlanIds] = useState(() => new Set());
  const [planStatusOverrides, setPlanStatusOverrides] = useState({});
  const caseMap = useMemo(() => new Map(cases.items.map((item) => [item.id, item])), [cases.items]);
  const authProfileMap = useMemo(() => new Map(authProfiles.items.map((item) => [item.id, item])), [authProfiles.items]);

  function togglePlanCase(caseId) {
    setForm((current) => ({
      ...current,
      case_ids: current.case_ids.includes(caseId)
        ? current.case_ids.filter((id) => id !== caseId)
        : [...current.case_ids, caseId],
    }));
  }
  function openCreatePlan() {
    setEditingPlan(null);
    setForm({ name: "", case_ids: [], environment: "chrome", auth_profile_id: "", auth_mode: "none" });
    setModalOpen(true);
  }

  function openEditPlan(row) {
    setEditingPlan(row);
    setForm({ name: row.name || "", case_ids: (row.case_ids || []).map(Number), environment: row.environment || "chrome", auth_profile_id: row.auth_profile_id ? String(row.auth_profile_id) : "", auth_mode: row.auth_mode || "none" });
    setModalOpen(true);
  }

  async function submit() {
    try {
      const payload = {
        ...form,
        auth_profile_id: form.auth_profile_id ? Number(form.auth_profile_id) : null,
        auth_mode: form.auth_profile_id ? form.auth_mode : "none",
      };
      if (editingPlan) await automationApi.ui.updatePlan(projectId, editingPlan.id, payload);
      else await automationApi.ui.createPlan(projectId, payload);
      setForm({ name: "", case_ids: [], environment: "chrome", auth_profile_id: "", auth_mode: "none" });
      setEditingPlan(null);
      setModalOpen(false);
      await plans.refresh();
      toast.show(editingPlan ? "\u6d4b\u8bd5\u8ba1\u5212\u5df2\u66f4\u65b0" : "\u6d4b\u8bd5\u8ba1\u5212\u5df2\u521b\u5efa", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "\u4fdd\u5b58\u6d4b\u8bd5\u8ba1\u5212\u5931\u8d25");
    }
  }

  async function runPlan(row) {
    if (runningPlanIds.has(row.id) || row.status === "running") return;
    setRunningPlanIds((current) => new Set(current).add(row.id));
    setPlanStatusOverrides((current) => ({ ...current, [row.id]: "running" }));
    try {
      const result = await automationApi.ui.runPlan(projectId, row.id);
      if (result?.status) {
        setPlanStatusOverrides((current) => ({ ...current, [row.id]: result.status }));
      }
      if (result?.report) setReportRun(result.report);
      toast.show(result?.status === "passed" ? "\u6d4b\u8bd5\u8ba1\u5212\u6267\u884c\u901a\u8fc7" : "\u6d4b\u8bd5\u8ba1\u5212\u6267\u884c\u5b8c\u6210", {
        type: result?.status === "passed" ? "success" : "info",
      });
      await plans.refresh({ keepCurrent: true });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "\u6267\u884c\u6d4b\u8bd5\u8ba1\u5212\u5931\u8d25");
    } finally {
      setRunningPlanIds((current) => {
        const next = new Set(current);
        next.delete(row.id);
        return next;
      });
    }
  }

  const displayPlans = useMemo(() => plans.items.map((item) => ({
    ...item,
    status: planStatusOverrides[item.id] || item.status || "pending",
  })), [plans.items, planStatusOverrides]);

  async function syncPlan(row) {
    try {
      await automationApi.ui.syncPlan(projectId, row.id);
      await plans.refresh({ keepCurrent: true });
      toast.show("\u6d4b\u8bd5\u8ba1\u5212\u5df2\u540c\u6b65", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "\u540c\u6b65\u6d4b\u8bd5\u8ba1\u5212\u5931\u8d25");
    }
  }

  async function deletePlan(row) {
    if (!window.confirm(`\u786e\u5b9a\u5220\u9664\u6d4b\u8bd5\u8ba1\u5212\u201c${row.name}\u201d\u5417\uff1f\u5173\u8054\u62a5\u544a\u4e5f\u4f1a\u4e00\u5e76\u89e3\u9664\u5173\u8054\u3002`)) return;
    try {
      await automationApi.ui.deletePlan(projectId, row.id);
      await plans.refresh({ keepCurrent: true });
      toast.show("\u6d4b\u8bd5\u8ba1\u5212\u5df2\u5220\u9664", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "????????");
    }
  }

  return (
    <PageShell title="测试计划" description="编排 UI 用例集合并生成执行报告。" stats={[{ label: "计划数", value: plans.items.length }, { label: "可选用例", value: cases.items.length }, { label: "最近状态", value: statusText(reportRun?.status || displayPlans[0]?.status) }, { label: "模块", value: "智能UI" }]} actions={<button className="btn btn-primary" type="button" onClick={() => setModalOpen(true)}>新增计划</button>}>
      <DataTable loading={plans.loading} rows={displayPlans} pagination tableClassName="automation-fixed-table automation-ui-plan-table" wrapClassName="automation-ui-plan-table-wrap" columns={[
        { key: "name", title: "计划名称", width: 170, ellipsis: true, tooltip: (row) => row.name || "-" },
        { key: "case_count", title: "\u7528\u4f8b\u6570", width: 72, className: "automation-nowrap-cell" },
        { key: "case_ids", title: "\u7528\u4f8b", width: 250, ellipsis: true, tooltip: (row) => (row.case_ids || []).map((id) => caseMap.get(id)?.name || `#${id}`).join("\u3001") || "-", render: (row) => (row.case_ids || []).map((id) => caseMap.get(id)?.name || `#${id}`).join("\u3001") || "-" },
        { key: "environment", title: "环境", width: 90, ellipsis: true, tooltip: (row) => row.environment || "-" },
        { key: "auth_profile_id", title: "\u767b\u5f55\u8eab\u4efd", width: 160, ellipsis: true, tooltip: (row) => row.auth_profile_id ? (authProfileMap.get(row.auth_profile_id)?.name || `#${row.auth_profile_id}`) : "\u65e0\u9700\u767b\u5f55", render: (row) => row.auth_profile_id ? (authProfileMap.get(row.auth_profile_id)?.name || `#${row.auth_profile_id}`) : "\u65e0\u9700\u767b\u5f55" },
        { key: "quality", title: "\u8ba1\u5212\u8d28\u91cf", width: 150, className: "automation-nowrap-cell", render: (row) => {
          const quality = planQualityGate(row, caseMap);
          const blocked = quality.status === "blocked";
          const coverage = Math.round((quality.critical_step_coverage ?? quality.coverage_rate ?? 1) * 100);
          return <div className={`automation-quality-cell`}><span className={`automation-quality-badge ${blocked ? "blocked" : "passed"}`}>{blocked ? "\u5f85\u5b8c\u5584" : "\u53ef\u6267\u884c"}</span><span>{coverage}%</span>{blocked && <small title={qualityIssueText(quality)}>{qualityIssueText(quality)}</small>}</div>;
        } },
        { key: "binding_status", title: "\u7ed1\u5b9a\u72b6\u6001", width: 105, className: "automation-nowrap-cell", render: (row) => {
          const bindingStatus = planBindingState(row, caseMap);
          return <span className={`automation-quality-badge ${bindingStatus === "synced" ? "passed" : "blocked"}`} title={bindingStatus === "needs_sync" ? "\u7528\u4f8b\u811a\u672c\u7248\u672c\u5df2\u53d8\u5316" : ""}>{planBindingText(bindingStatus)}</span>;
        } },
        { key: "status", title: "状态", width: 100, className: "automation-nowrap-cell", render: (row) => <StatusPill status={row.status || "pending"} /> },
        { key: "created_at", title: "创建时间", width: 155, ellipsis: true, tooltip: (row) => formatTime(row.created_at), render: (row) => formatTime(row.created_at) },
        { key: "actions", title: "\u64cd\u4f5c", width: 165, className: "automation-nowrap-cell", render: (row) => {
          const quality = planQualityGate(row, caseMap);
          const bindingStatus = planBindingState(row, caseMap);
          const runnable = canRunUiItem({ ...row, quality_gate: quality }) && bindingStatus === "synced";
          const running = row.status === "running";
          return (
            <div className="automation-row-actions">
              {bindingStatus === "needs_sync" && <button aria-label={"\u540c\u6b65"} className="automation-action warn" type="button" onClick={() => syncPlan(row)}>{"\u540c\u6b65"}</button>}
              <button aria-label={"\u7f16\u8f91"} className="automation-action primary" type="button" onClick={() => openEditPlan(row)}>{"\u7f16\u8f91"}</button>
              <button aria-label={"\u6267\u884c"} className="automation-action success" type="button" disabled={!runnable || running || runningPlanIds.has(row.id)} title={bindingStatus === "needs_sync" ? "\u8bf7\u5148\u540c\u6b65\u6d4b\u8bd5\u8ba1\u5212" : !runnable ? "\u6d4b\u8bd5\u8ba1\u5212\u5b58\u5728\u672a\u8986\u76d6\u7684\u5173\u952e\u6b65\u9aa4" : "\u6267\u884c\u6d4b\u8bd5\u8ba1\u5212"} onClick={() => runPlan(row)}>{running || runningPlanIds.has(row.id) ? "\u6267\u884c\u4e2d" : "\u6267\u884c"}</button>
              <button aria-label={"\u5220\u9664"} className="automation-action danger" type="button" disabled={running} onClick={() => deletePlan(row)}>{"\u5220\u9664"}</button>
            </div>
          );
        } },
      ]} />
      <Drawer title={editingPlan ? "\u7f16\u8f91\u6d4b\u8bd5\u8ba1\u5212" : "\u65b0\u589e\u6d4b\u8bd5\u8ba1\u5212"} open={modalOpen} onClose={() => setModalOpen(false)} size="compact">
        <div className="automation-form-grid automation-plan-drawer-form">
          <FormRow label="计划名称" required full><input aria-label="计划名称" className="form-input automation-plan-name-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></FormRow>
          <FormRow label="运行环境" full><input aria-label="运行环境" className="form-input" value={form.environment} onChange={(e) => setForm({ ...form, environment: e.target.value })} /></FormRow>
          <FormRow label="登录身份" full><select aria-label="登录身份" className="form-select" value={form.auth_profile_id} onChange={(event) => setForm((current) => ({ ...current, auth_profile_id: event.target.value, auth_mode: event.target.value ? (current.auth_mode === "none" ? "reuse_if_available" : current.auth_mode) : "none" }))}><option value="">不使用登录身份</option>{authProfiles.items.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}{profile.status === "valid" ? "（有效）" : "（需重新登录）"}</option>)}</select></FormRow>
          <FormRow label="认证方式" full><select aria-label="认证方式" className="form-select" disabled={!form.auth_profile_id} value={form.auth_mode} onChange={(event) => setForm({ ...form, auth_mode: event.target.value })}><option value="none">不使用认证</option><option value="reuse_if_available">复用登录状态</option><option value="force_login">强制执行用例登录</option></select><small>普通业务用例选择“复用登录状态”；需要验证登录流程的用例选择“强制执行用例登录”。</small></FormRow>
          <FormRow label="选择调试通过的用例" full>
            <div className="automation-plan-case-list">
              {cases.items.map((item) => {
                const selected = form.case_ids.includes(item.id);
                const selectable = eligibleCases.items.some((eligible) => eligible.id === item.id) || selected;
                return (
                  <button key={item.id} className={`automation-plan-case-option ${selected ? "selected" : ""}`} type="button" disabled={!selectable} onClick={() => togglePlanCase(item.id)}>
                    <span className={`automation-plan-case-check ${selected ? "checked" : ""}`}>{selected ? "✓" : ""}</span>
                    <span className="automation-plan-case-name">{item.name}</span>
                    <span className="automation-plan-case-meta">脚本 v{item.script_version || 0}</span>
                    <span className="automation-plan-case-state">{selected ? "已选择" : "可选择"}</span>
                  </button>
                );
              })}
              {!eligibleCases.loading && !eligibleCases.items.length && <small className="form-help">暂无调试通过且脚本已审核的用例</small>}
            </div>
          </FormRow>
          <div className="automation-drawer-footer">
            <button className="btn" type="button" onClick={() => setModalOpen(false)}>取消</button>
            <button className="btn btn-primary" type="button" onClick={submit}>{editingPlan ? "\u4fdd\u5b58\u8ba1\u5212" : "\u4fdd\u5b58"}</button>
          </div>
        </div>
      </Drawer>      <Drawer title="计划执行报告" open={!!reportRun} onClose={() => setReportRun(null)} size="wide">{reportRun?.report && <MarkdownReport content={reportRun.report.content} />}</Drawer>
    </PageShell>
  );
}

export function UiReportPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const reports = useAutomationData(() => automationApi.ui.listReports(projectId), [projectId, toast]);

  async function deleteReport(row) {
    try {
      await automationApi.ui.deleteReport(projectId, row.id);
      await reports.refresh({ keepCurrent: true });
      toast.show("报告已删除", { type: "success" });
      return true;
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除报告失败");
      return false;
    }
  }

  return <ReportListPage key={`ui:${projectId}`} title="测试报告" description="查看智能 UI 自动化执行报告。" reports={reports.items.filter((item) => item.plan_id != null)} loading={reports.loading} detailVariant="ui" loadDetail={(reportId) => automationApi.ui.getReport(projectId, reportId)} onDelete={deleteReport} />;
}

function ApiReportDetail({ report }) {
  const [activeTab, setActiveTab] = useState("summary");
  const [aiOpen, setAiOpen] = useState(false);
  const scenarios = reportScenarios(report);
  const failureRows = apiReportFailureRows(scenarios);
  const hasMarkdownReport = !!String(report.content || "").trim();
  const summary = report.summary || {};
  const scenarioTotal = Number(reportSummaryValue(summary, "scenario_total", scenarios.length));
  const scenarioPassed = Number(reportSummaryValue(
    summary,
    "scenario_passed",
    scenarios.filter((item) => String(item.status || "").toUpperCase() === "PASSED").length,
  ));
  const interfaceTotal = Number(reportSummaryValue(
    summary,
    "interface_total",
    scenarios.reduce((total, item) => total + Number(item.total_count || reportInterfaceRows(item).length || 0), 0),
  ));
  const interfacePassed = Number(reportSummaryValue(
    summary,
    "interface_passed",
    scenarios.reduce((total, item) => total + Number(item.passed_count || reportInterfaceRows(item).filter((api) => api.passed).length || 0), 0),
  ));
  const interfaceFailed = Number(reportSummaryValue(summary, "interface_failed", Math.max(interfaceTotal - interfacePassed, 0)));
  const aiAnalyses = reportAiAnalyses(scenarios);
  const durationText = summary.duration_text || formatDurationMs(summary.duration_ms);
  const statusClass = apiReportStatusClass(summary);

  return (
    <div className="automation-report-detail">
      <section className="automation-report-hero">
        <div>
          <h2>{report.title}</h2>
          <p>测试计划 · {formatTime(report.created_at)}</p>
        </div>
        <span className={`automation-report-status ${statusClass}`}>{apiReportStatusText(summary)}</span>
      </section>

      <section className="automation-report-stat-grid">
        <div><span>场景</span><strong>{scenarioPassed}/{scenarioTotal}</strong></div>
        <div><span>接口通过</span><strong>{interfacePassed}</strong></div>
        <div><span>接口失败</span><strong>{interfaceFailed}</strong></div>
        <div><span>执行耗时</span><strong>{durationText}</strong></div>
      </section>

      {aiAnalyses.length > 0 && (
        <section className="automation-report-ai">
          <button type="button" onClick={() => setAiOpen(!aiOpen)}>
            <span>AI错误分析汇总</span>
            <b>{aiAnalyses.length}条</b>
            <span>{aiOpen ? "⌃" : "⌄"}</span>
          </button>
          {aiOpen && (
            <div className="automation-report-ai-body">
              {aiAnalyses.map((item) => (
                <div key={item.key} className="automation-report-ai-item">
                  <div>{item.title}</div>
                  <MarkdownReport content={item.content} />
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {scenarios.length === 0 ? (
        <div className="automation-report-fallback">
          {report.content ? <MarkdownReport content={report.content} /> : <div className="automation-empty-row">暂无报告内容</div>}
        </div>
      ) : (
        <>
          <div className="automation-report-tabs" role="tablist">
            <button role="tab" aria-selected={activeTab === "summary"} className={activeTab === "summary" ? "active" : ""} type="button" onClick={() => setActiveTab("summary")}>摘要</button>
            {failureRows.length > 0 && <button role="tab" aria-selected={activeTab === "failures"} className={activeTab === "failures" ? "active" : ""} type="button" onClick={() => setActiveTab("failures")}>失败分析</button>}
            <button role="tab" aria-selected={activeTab === "steps"} className={activeTab === "steps" ? "active" : ""} type="button" onClick={() => setActiveTab("steps")}>步骤明细</button>
            <button role="tab" aria-selected={activeTab === "raw"} className={activeTab === "raw" ? "active" : ""} type="button" onClick={() => setActiveTab("raw")}>原始数据</button>
          </div>

          {activeTab === "summary" ? (
            <section className="automation-report-summary-panel">
              <div className="automation-report-scenes">
                {scenarios.map((scenario) => {
                  const scenarioStatus = String(scenario.status || "").toUpperCase();
                  const passedCount = Number(scenario.passed_count || 0);
                  const totalCount = Number(scenario.total_count || reportInterfaceRows(scenario).length || 0);
                  return <div key={scenario.scenario_id || scenario.scenario_name} className="automation-report-scene-row"><div><strong>{scenario.scenario_name || "-"}</strong><span>{scenario.scenario_module || "-"}</span></div><span className={`automation-report-result ${scenarioStatus === "PASSED" ? "passed" : "failed"}`}>{reportScenarioStatusText(scenario.status)}</span><span>接口 {passedCount}/{totalCount}</span></div>;
                })}
              </div>
            </section>
          ) : activeTab === "failures" ? (
            <section className="automation-report-failure-list">
              {failureRows.map(({ key, scenario, item, reason }) => (
                <article key={key} className="automation-report-failure-card">
                  <strong>{item.name || item.interface_name || "-"}</strong>
                  <span>{scenario.scenario_name || "-"} · {item.method || "-"} {item.path || item.url || "-"}</span>
                  <p title={reason}>{reason}</p>
                </article>
              ))}
            </section>
          ) : activeTab === "raw" || activeTab === "markdown" ? (
            <section className="automation-report-markdown">
              {hasMarkdownReport ? <MarkdownReport content={report.content} /> : <pre>{JSON.stringify(report, null, 2)}</pre>}
            </section>
          ) : (
            <section className="automation-report-log-list">
              {scenarios.map((scenario) => {
                const rows = reportInterfaceRows(scenario);
                return (
                  <div key={scenario.scenario_id || scenario.scenario_name} className="automation-report-log-group">
                    <div className="automation-report-log-title">{scenario.scenario_name || "-"}</div>
                    {!rows.length && <div className="automation-empty-row">暂无接口日志</div>}
                    {rows.map((item, index) => {
                    const elapsed = item.response_time ?? item.elapsed_ms ?? 0;
                    const assertionRows = item.assertions_results || item.assertions || [];
                    const extractedVariables = reportVariableEntries(item.extracted_variables);
                    const responsePreview = reportPreview(item.response_body || item.error);
                    return (
                      <div key={item.interface_id || `${scenario.scenario_id}-${index}`} className={`automation-log-item ${item.passed ? "pass" : "fail"}`}>
                        <div className="automation-report-log-head">
                          <b>{item.name || `接口 ${index + 1}`}</b>
                          <span className={`automation-report-result ${item.passed ? "passed" : "failed"}`}>{item.passed ? "通过" : "失败"}</span>
                        </div>
                        <div className="automation-report-request-line">
                          <MethodPill method={item.method} />
                          <span>{item.url || item.path || "-"}</span>
                        </div>
                        <div className="automation-report-log-meta">
                          <span>序号：{item.sequence ?? index + 1}</span>
                          <span>状态码：{item.status_code ?? "-"}</span>
                          <span>耗时：{elapsed}ms</span>
                          <span>断言：{reportAssertionSummary(assertionRows)}</span>
                        </div>
                        {extractedVariables.length > 0 && (
                          <div className="automation-report-variable-line">
                            <span>提取变量</span>
                            {extractedVariables.slice(0, 6).map(([key, value]) => (
                              <code key={key} title={`${key}: ${reportPreview(value, 120)}`}>{key}={reportPreview(value, 36)}</code>
                            ))}
                            {extractedVariables.length > 6 && <em>+{extractedVariables.length - 6}</em>}
                          </div>
                        )}
                        {assertionRows.length > 0 && (
                          <details className="automation-report-snippet">
                            <summary>断言明细</summary>
                            <pre>{JSON.stringify(assertionRows, null, 2)}</pre>
                          </details>
                        )}
                        {responsePreview && (
                          <details className="automation-report-snippet">
                            <summary>响应摘要</summary>
                            <pre>{responsePreview}</pre>
                          </details>
                        )}
                        {item.ai_error_analysis && (
                          <details className="automation-report-snippet danger">
                            <summary>AI错误分析</summary>
                            <MarkdownReport content={item.ai_error_analysis} />
                          </details>
                        )}
                      </div>
                    );
                    })}
                  </div>
                );
              })}
            </section>
          )}
        </>
      )}
    </div>
  );
}

function ReportListPage({ title, description, reports, loading, detailVariant = "markdown", loadDetail, onDelete }) {
  const [selected, setSelected] = useState(null);
  const [detailCache, setDetailCache] = useState({});
  const [detailLoadingId, setDetailLoadingId] = useState(null);
  const [detailError, setDetailError] = useState("");
  const requestRef = useRef(0);
  const reportGenerationRef = useRef({});
  const currentSummary = selected || reports[0] || null;
  const currentDetail = selected ? detailCache[selected.id] || null : null;
  const drawerTitle = detailVariant === "api" ? "测试报告详情" : (selected ? `报告详情：${selected.title}` : "报告详情");
  const drawerSize = detailVariant === "api" ? "medium" : "wide";

  async function openReport(row, { force = false } = {}) {
    const requestId = requestRef.current + 1;
    requestRef.current = requestId;
    setSelected(row);
    setDetailError("");
    if (!force && detailCache[row.id]) {
      setDetailLoadingId(null);
      return;
    }
    setDetailLoadingId(row.id);
    const reportGeneration = reportGenerationRef.current[row.id] ?? 0;
    try {
      const detail = await loadDetail(row.id);
      if ((reportGenerationRef.current[row.id] ?? 0) === reportGeneration) {
        setDetailCache((current) => ({ ...current, [row.id]: detail }));
      }
      if (requestRef.current === requestId) setDetailLoadingId(null);
    } catch (_error) {
      if (requestRef.current === requestId) {
        setDetailLoadingId(null);
        setDetailError("报告详情加载失败");
      }
    }
  }

  function closeReport() {
    requestRef.current += 1;
    setSelected(null);
    setDetailLoadingId(null);
    setDetailError("");
  }

  async function removeReport(row) {
    if (!window.confirm(`确定删除报告「${row.title}」吗？删除后无法恢复。`)) return;
    const deleted = await onDelete?.(row);
    if (!deleted) return;
    reportGenerationRef.current[row.id] = (reportGenerationRef.current[row.id] ?? 0) + 1;
    setDetailCache((current) => {
      const next = { ...current };
      delete next[row.id];
      return next;
    });
    if (selected?.id === row.id) closeReport();
  }
  const pageStats = detailVariant === "api"
    ? [
      { label: "报告数", value: reports.length },
      { label: "场景通过", value: currentSummary ? `${currentSummary.summary?.scenario_passed ?? 0}/${currentSummary.summary?.scenario_total ?? 0}` : "-" },
      { label: "接口失败", value: currentSummary?.summary?.interface_failed ?? "-" },
      { label: "执行耗时", value: formatDurationMs(currentSummary?.summary?.duration_ms) },
    ]
    : detailVariant === "ui"
      ? [
        { label: "报告数", value: reports.length },
        { label: "用例通过", value: currentSummary ? `${currentSummary.summary?.case_passed ?? 0}/${currentSummary.summary?.case_total ?? 0}` : "-" },
        { label: "步骤通过", value: currentSummary ? `${currentSummary.summary?.step_passed ?? 0}/${currentSummary.summary?.step_total ?? 0}` : "-" },
        { label: "通过率", value: currentSummary?.summary?.pass_rate !== undefined ? `${currentSummary.summary.pass_rate}%` : "-" },
      ]
    : [
      { label: "报告数", value: reports.length },
      { label: "通过", value: currentSummary?.summary?.passed ?? "-" },
      { label: "失败", value: currentSummary?.summary?.failed ?? "-" },
      { label: "总数", value: currentSummary?.summary?.total ?? "-" },
    ];
  return (
    <PageShell title={title} description={description} stats={pageStats}>
      <DataTable loading={loading} rows={reports} pagination columns={[
        { key: "title", title: "报告名称", render: (row) => <button className="automation-link" type="button" onClick={() => openReport(row)}>{row.title}</button> },
        { key: "summary", title: "结果", render: (row) => reportResultText(row.summary) },
            { key: "created_at", title: "创建时间", render: (row) => formatTime(row.created_at) },
        { key: "actions", title: "操作", render: (row) => (
          <div className="automation-row-actions">
            <button className="automation-action primary" type="button" onClick={() => openReport(row)}>详情</button>
            <button className="automation-action danger" type="button" onClick={() => removeReport(row)}>删除</button>
          </div>
        ) },
      ]} />
      <Drawer title={drawerTitle} open={!!selected} onClose={closeReport} size={drawerSize}>
        {selected && detailLoadingId === selected.id && !currentDetail && <div className="automation-empty-row">正在加载报告详情...</div>}
        {selected && detailError && (
          <div className="automation-empty-row">
            <p>{detailError}</p>
            <button className="btn btn-primary btn-sm" type="button" onClick={() => openReport(selected, { force: true })}>重试</button>
          </div>
        )}
        {currentDetail && !detailError && (
          detailVariant === "api"
            ? <ApiReportDetail report={currentDetail} />
            : detailVariant === "ui"
              ? <UiReportDetail report={currentDetail} />
              : <MarkdownReport content={currentDetail.content} />
        )}
      </Drawer>
    </PageShell>
  );
}
