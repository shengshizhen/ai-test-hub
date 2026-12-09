import { useMemo, useState } from "react";
import { Copy } from "lucide-react";
import { RegressionDrawer } from "./RegressionPrimitives.jsx";
import { getResponseDiagnostics } from "../../../../utils/regressionResultSummary.js";
import RegressionStatus from "./RegressionStatus.jsx";

// 请求地址：各链路存放位置不同——
//   WS 类（问答/初始化/上传）：result.ws_url 或 result_data.ws_url
//   HTTP 类（上传/离线/业务接口）：request.url 或接口条目自身的 url
function pickRequestUrl(...candidates) {
  for (const candidate of candidates) {
    if (typeof candidate === "string" && candidate.trim()) return candidate;
    if (candidate && typeof candidate === "object" && typeof candidate.url === "string" && candidate.url.trim()) {
      return candidate.url;
    }
  }
  return "";
}

// 从 result_data 提取所有接口步骤（业务接口 / 问答 / 上传 / 内网 API），保持真实调用顺序
function extractInterfaces(resultData) {
  if (!resultData || typeof resultData !== "object") return [];
  const steps = [];
  const dataWsUrl = resultData.ws_url;

  // 1. 分享页业务接口
  if (Array.isArray(resultData.business?.identity)) {
    resultData.business.identity.forEach((entry) => {
      steps.push({
        name: entry.name,
        requestUrl: pickRequestUrl(entry.url, entry.request),
        request: entry.params || entry.request,
        response: entry.response,
        transport: "http",
      });
    });
  }

  // 2. 问答（分享页 / 智能体 / 对话流）
  if (Array.isArray(resultData.questions)) {
    resultData.questions.forEach((q) => {
      steps.push({
        name: `问答${q.index}：${q.question}`,
        requestUrl: pickRequestUrl(q.result?.ws_url, dataWsUrl),
        request: q.result?.request,
        response: q.result?.final_response,
        status: q.passed ? "passed" : "failed",
        passed: q.passed,
        reason: q.reason,
        transport: "ws",
        assertions: q.assertions || [],
        questionIndex: q.index,
        questionText: q.question,
      });
    });
  }

  // 3. 上传 / 离线 / 内网 API 各步骤
  const stepKeys = ["upload", "offline_start", "offline_status", "chatflow_upload", "chatflow_file_content"];
  stepKeys.forEach((key) => {
    const step = resultData[key];
    if (step && typeof step === "object") {
      steps.push({
        name: key,
        requestUrl: pickRequestUrl(step.request),
        request: step.request,
        response: step.response,
        transport: "http",
      });
    }
  });
  if (resultData.init_request !== undefined) {
    steps.push({
      name: "WS 初始化",
      requestUrl: pickRequestUrl(dataWsUrl, resultData.init_request),
      request: resultData.init_request,
      response: resultData.init_final_response,
      transport: "ws",
    });
  }
  if (resultData.upload_request !== undefined) {
    steps.push({
      name: "WS 上传",
      requestUrl: pickRequestUrl(dataWsUrl, resultData.upload_request),
      request: resultData.upload_request,
      response: resultData.upload_final_response,
      transport: "ws",
    });
  }

  return steps;
}

function InterfaceUrl({ url }) {
  const [copied, setCopied] = useState(false);

  async function copyUrl() {
    try {
      await navigator.clipboard?.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  return (
    <details className="regression-debug-url-section">
      <summary>
        <span>请求地址</span>
        <button
          type="button"
          aria-label="复制请求地址"
          className="btn btn-sm regression-debug-copy"
          onClick={(event) => { event.preventDefault(); copyUrl(); }}
        >
          <Copy aria-hidden="true" size={13} /> {copied ? "已复制" : "复制"}
        </button>
      </summary>
      <code className="regression-debug-url">{url || "—"}</code>
    </details>
  );
}

function ResponseDiagnostics({ response, passed, transport = "ws" }) {
  const diagnostics = getResponseDiagnostics(response, passed, transport);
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

function AssertionResults({ assertions }) {
  if (!assertions?.length) return null;
  return (
    <div className="regression-assertion-results">
      <div className="regression-assertion-title">内容断言</div>
      {assertions.map((a, i) => (
        <div key={i} className={`regression-assertion-item ${a.passed ? "assertion-passed" : "assertion-failed"}`}>
          <span className="regression-assertion-status">{a.passed ? "✅" : "❌"}</span>
          <span className="regression-assertion-operator">{a.operator === "similarity" ? "相似度" : "AI 判定"}</span>
          {a.passed ? <span className="text-success">通过</span> : <span className="text-error">不通过</span>}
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

function JsonSection({ label, value, defaultOpen = false }) {
  const serialized = JSON.stringify(value, null, 2);
  const [copied, setCopied] = useState(false);

  async function copyJson() {
    try {
      await navigator.clipboard?.writeText(serialized);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  return (
    <details className="regression-debug-json-section" open={defaultOpen}>
      <summary>
        <span>{label}</span>
        <button type="button" aria-label="复制" className="btn btn-sm regression-debug-copy" onClick={(event) => { event.preventDefault(); copyJson(); }}>
          <Copy aria-hidden="true" size={13} /> {copied ? "已复制" : "复制"}
        </button>
      </summary>
      <pre className="regression-debug-json">{serialized}</pre>
    </details>
  );
}

function InterfaceBlock({ step, index, onSaveAsExpected }) {
  return (
    <div className={"automation-card regression-debug-item regression-debug-interface" + (step.status === "failed" ? " failed" : "")}>
      <div className="regression-debug-item-head">
        <span className="regression-debug-step-index">{String(index + 1).padStart(2, "0")}</span>
        <b>{step.name || "-"}</b>
        <span className="regression-debug-transport">{step.transport === "http" ? "HTTP" : "WS"}</span>
        {step.status ? <RegressionStatus status={step.status} /> : null}
      </div>
      {step.reason ? <div className={step.status === "failed" ? "regression-debug-reason text-error" : "text-muted"}>{step.reason}</div> : null}
      {step.response !== undefined && <ResponseDiagnostics response={step.response} passed={step.passed} transport={step.transport} />}
      <AssertionResults assertions={step.assertions} />
      {step.passed && step.response && onSaveAsExpected && (
        <button type="button" className="btn btn-sm" onClick={() => onSaveAsExpected(step)} style={{ marginTop: 8 }}>
          📋 保存为预期断言
        </button>
      )}
      {/* 顺序固定：请求地址 → 请求参数 → 响应 */}
      <InterfaceUrl url={step.requestUrl} />
      {step.request !== undefined && <JsonSection label="请求参数" value={step.request} />}
      <JsonSection label="响应" value={step.response} defaultOpen={step.status === "failed"} />
    </div>
  );
}
function DebugItem({ item, index, onSaveAsExpected }) {
  const resultData = item.result_data || {};
  const interfaces = extractInterfaces(resultData);
  return (
    <div className="regression-debug-item">
      <div className="automation-card regression-debug-item-card">
        <div className="regression-debug-item-head">
          <span className="regression-debug-step-index">数据 {index + 1}</span>
          <RegressionStatus status={item.status} />
          <span className="automation-method">{item.api_type}</span>
          {item.error_message ? <span className="text-error regression-debug-error">{item.error_message}</span> : null}
        </div>
      </div>
      {interfaces.map((step, stepIndex) => <InterfaceBlock key={stepIndex} step={step} index={stepIndex} onSaveAsExpected={onSaveAsExpected} />)}
      {interfaces.length === 0 && <JsonSection label="请求参数" value={resultData} defaultOpen={item.status === "failed"} />}
    </div>
  );
}

export default function RegressionDebugResultDrawer({ open, onClose, loading, result, onSaveAsExpected }) {
  const [filter, setFilter] = useState("all");
  const items = result?.items || [];
  const passedCount = items.filter((item) => item.status === "passed").length;
  const failedCount = items.filter((item) => item.status === "failed").length;
  const visibleItems = useMemo(() => filter === "failed" ? items.filter((item) => item.status === "failed") : items, [filter, items]);

  return (
    <RegressionDrawer title="调试结果" open={open} onClose={onClose} size="medium">
      {loading ? (
        <div className="automation-empty">调试执行中，请稍候...</div>
      ) : result ? (
        <div className="regression-debug-result">
          <div className="regression-debug-summary">
            <div className="regression-debug-summary-head">
              <div><span className="regression-debug-summary-label">调试结论</span> <RegressionStatus status={result.status} /></div>
              {result.environment_name ? <span className="text-muted">环境：{result.environment_name}</span> : null}
            </div>
            <div className="regression-debug-summary-grid">
              <div><span>步骤</span><b>{items.length}</b></div>
              <div><span>通过</span><b className="text-success">{passedCount}</b></div>
              <div><span>失败</span><b className={failedCount ? "text-error" : "text-success"}>{failedCount}</b></div>
            </div>
          </div>
          <div className="regression-debug-toolbar" role="toolbar" aria-label="调试结果筛选">
            <button type="button" className={"btn btn-sm" + (filter === "all" ? " btn-primary" : "")} onClick={() => setFilter("all")}>全部</button>
            <button type="button" className={"btn btn-sm" + (filter === "failed" ? " btn-primary" : "")} onClick={() => setFilter("failed")}>仅失败</button>
            {filter === "failed" && passedCount > 0 ? <span className="text-muted">已过滤 {passedCount} 个成功项</span> : null}
          </div>
          {visibleItems.map((item, index) => <DebugItem key={item.id ?? index} item={item} index={index} onSaveAsExpected={onSaveAsExpected} />)}
          {visibleItems.length === 0 ? <div className="automation-empty">暂无失败步骤</div> : null}
        </div>
      ) : (
        <div className="automation-empty">暂无调试</div>
      )}
    </RegressionDrawer>
  );
}
