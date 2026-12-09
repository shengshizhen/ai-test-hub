import { useMemo, useState } from "react";
import { getResponseDiagnostics, summarizeResultData } from "../../../../utils/regressionResultSummary.js";
import RegressionStatus from "./RegressionStatus.jsx";

const TAB_ITEMS = [
  { key: "result", label: "执行结果" },
  { key: "request", label: "请求信息" },
  { key: "response", label: "响应信息" },
  { key: "logs", label: "执行日志" },
  { key: "raw", label: "原始 JSON" },
];

function stringifyJson(value) {
  try { return JSON.stringify(value ?? {}, null, 2); } catch { return String(value ?? ""); }
}

function addSection(sections, label, value) {
  if (value !== undefined && value !== null) sections.push({ label, value });
}

function collectSections(summary, type) {
  const sections = [];
  const responseKeys = type === "response" ? ["final_response", "response"] : ["request"];
  const addFromResult = (label, result) => {
    if (!result || typeof result !== "object") return;
    responseKeys.forEach((key) => addSection(sections, `${label} · ${key === "final_response" ? "最终响应" : type === "request" ? "请求" : "响应"}`, result[key]));
    (result.steps || []).forEach((step, index) => {
      responseKeys.forEach((key) => addSection(sections, `${label} · 步骤 ${index + 1} · ${step.label || step.name || key}`, step[key]));
    });
  };
  (summary?.questions || []).forEach((question, index) => addFromResult(`问题 ${question.index || index + 1}`, question.result));
  addFromResult("本次执行", summary);
  return sections;
}

function ResponseDiagnostics({ response, passed }) {
  const diagnostics = getResponseDiagnostics(response, passed, "ws");
  if (!diagnostics) return null;
  const items = [
    [diagnostics.statusLabel, diagnostics.statusCode],
    ["业务状态码", diagnostics.businessCode],
    ["业务含义", diagnostics.businessMeaning],
    ["执行结论", diagnostics.conclusion],
  ].filter(([, value]) => value);
  if (!items.length) return null;
  return (
    <div className="regression-response-diagnostics" aria-label="响应状态诊断">
      {items.map(([label, value]) => (
        <div key={label}>
          <span>{label}</span>
          <b>{value}</b>
        </div>
      ))}
    </div>
  );
}

function AssertionResult({ assertions }) {
  if (!assertions?.length) return null;
  return (
    <div className="regression-assertion-results">
      <div className="regression-assertion-title">内容断言</div>
      {assertions.map((a, i) => (
        <div key={i} className={`regression-assertion-item ${a.passed ? "assertion-passed" : "assertion-failed"}`}>
          <span className="regression-assertion-status">{a.passed ? "✅" : "❌"}</span>
          <span className="regression-assertion-operator">{a.operator === "similarity" ? "相似度" : "AI 判定"}</span>
          {a.passed ? (
            <span className="text-success">通过</span>
          ) : (
            <span className="text-error">不通过</span>
          )}
          <details className="regression-assertion-detail">
            <summary>查看详情</summary>
            <div className="regression-assertion-compare">
              <div className="regression-assertion-field"><span>期望</span><pre>{a.expected}</pre></div>
              <div className="regression-assertion-field"><span>实际</span><pre>{a.actual}</pre></div>
            </div>
          </details>
        </div>
      ))}
    </div>
  );
}

function collectLogEntries(item) {
  const result = item?.result_data;
  if (!result || typeof result !== "object") return item?.error_message ? [{ label: "错误", value: item.error_message }] : [];

  const entries = [];
  const append = (label, value) => {
    if (value === undefined || value === null || value === "") return;
    if (Array.isArray(value)) {
      value.forEach((entry, index) => entries.push({ label: `${label} ${index + 1}`, value: entry }));
      return;
    }
    entries.push({ label, value });
  };

  append("执行日志", result.logs ?? result.log);
  append("执行步骤", result.steps);
  append("WS 消息", result.raw_messages);
  append("WS 初始化消息", result.init_messages);
  append("WS 上传消息", result.upload_messages);
  if (item?.error_message) append("错误", item.error_message);
  return entries;
}

function ExecutionLogs({ item }) {
  const entries = useMemo(() => collectLogEntries(item), [item]);
  if (!entries.length) return <div className="automation-empty">暂无执行日志</div>;
  return (
    <div className="regression-execution-logs">
      {entries.map((entry, index) => (
        <section className="regression-execution-log-entry" key={`${entry.label}-${index}`}>
          <strong>{entry.label}</strong>
          <pre className="regression-execution-log">{typeof entry.value === "string" ? entry.value : stringifyJson(entry.value)}</pre>
        </section>
      ))}
    </div>
  );
}
function ResultQuestions({ summary }) {
  const questions = summary?.questions || [];
  if (!questions.length) return <pre className="regression-debug-json regression-result-fallback">{stringifyJson(summary)}</pre>;
  return (
    <div className="regression-result-questions">
      {questions.map((question, index) => {
        const failed = question.passed === false;
        const response = question.result?.final_response || question.result?.response;
        return (
          <section key={`${question.index || index}-${question.question || "question"}`} className={`regression-result-question${failed ? " failed" : ""}`}>
            <div className="regression-result-question-head"><strong>问题 {question.index || index + 1}</strong><span className={`regression-result-outcome ${failed ? "failed" : "passed"}`}>{failed ? "失败" : "通过"}</span></div>
            <p className="regression-result-question-text">{question.question || "未记录问题内容"}</p>
            {response !== undefined && <ResponseDiagnostics response={response} passed={question.passed} />}
            <AssertionResult assertions={question.assertions} />
            {question.reason && <p className={`regression-result-reason${failed ? "" : " muted"}`}>{failed ? "失败原因" : "说明"}：{question.reason}</p>}
            {response !== undefined && <details className="regression-result-inline-json"><summary>查看关键响应</summary><pre>{stringifyJson(response)}</pre></details>}
          </section>
        );
      })}
    </div>
  );
}

function RequestResponseSections({ summary, type }) {
  const sections = collectSections(summary, type);
  if (!sections.length) return <div className="automation-empty">暂无{type === "request" ? "请求" : "响应"}信息</div>;
  return (
    <div className="regression-result-json-sections">
      {sections.map((section, index) => <details key={`${section.label}-${index}`} className="regression-result-json-section" open={index === 0}><summary>{section.label}</summary><pre className="regression-debug-json">{stringifyJson(section.value)}</pre></details>)}
    </div>
  );
}

function RawJson({ rawJson }) {
  const [copyState, setCopyState] = useState("");
  async function copyRawJson() {
    try { await navigator.clipboard?.writeText(rawJson); setCopyState("已复制"); } catch { setCopyState("复制失败"); }
  }
  return <div className="regression-result-raw"><div className="regression-result-raw-head"><span>完整原始数据</span><button type="button" className="btn btn-sm regression-result-copy" onClick={copyRawJson}>复制 JSON</button>{copyState && <span className="text-muted">{copyState}</span>}</div><pre className="regression-debug-json">{rawJson}</pre></div>;
}

export default function RegressionItemResultDetail({ item }) {
  const [activeTab, setActiveTab] = useState("result");
  const summary = useMemo(() => summarizeResultData(item?.result_data), [item?.result_data]);
  const rawJson = useMemo(() => stringifyJson(item?.result_data), [item?.result_data]);
  const displaySummary = summary && typeof summary === "object" && Object.keys(summary).length ? summary : item?.result_data;
  const questions = displaySummary?.questions || [];
  const passedCount = questions.filter((question) => question.passed === true).length;
  const failedCount = questions.filter((question) => question.passed === false).length;
  return (
    <div className="regression-result-detail">
      <section className="regression-result-summary-grid" aria-label="执行结果摘要">
        <div><span>状态</span><RegressionStatus status={item?.status} /></div><div><span>接口类型</span><b>{item?.api_type_display || item?.api_type || summary?.api_type || "-"}</b></div><div><span>耗时</span><b>{item?.duration_ms == null ? "-" : `${item.duration_ms} ms`}</b></div><div><span>问题总数</span><b>{questions.length}</b></div><div><span>通过</span><b className="text-success">{passedCount}</b></div><div><span>失败</span><b className={failedCount ? "text-error" : ""}>{failedCount}</b></div>
      </section>
      {item?.error_message && <div className="regression-result-error">执行失败原因：{item.error_message}</div>}
      <div className="regression-result-tabs" role="tablist" aria-label="结果详情">{TAB_ITEMS.map((tab) => <button key={tab.key} type="button" role="tab" aria-selected={activeTab === tab.key} className={`regression-result-tab${activeTab === tab.key ? " active" : ""}`} onClick={() => setActiveTab(tab.key)}>{tab.label}</button>)}</div>
      <div className="regression-result-tab-panel" role="tabpanel">
        {activeTab === "result" && <ResultQuestions summary={displaySummary} />}
        {activeTab === "request" && <RequestResponseSections summary={displaySummary} type="request" />}
        {activeTab === "response" && <RequestResponseSections summary={displaySummary} type="response" />}
         {activeTab === "logs" && <ExecutionLogs item={item} />}
        {activeTab === "raw" && <RawJson rawJson={rawJson} />}
      </div>
    </div>
  );
}
