import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError, api, automationApi } from "../api.js";
import PaginationControls from "../components/Pagination.jsx";
import {
  normalizeAddressFields,
  normalizeRequestSchema,
  RequestSchemaTabs,
  requestPreview,
  serializeRequestSchema,
} from "../components/ApiRequestSchemaEditor.jsx";
import { useToast } from "../components/Toast.jsx";
import { useProject } from "../context/ProjectContext.jsx";

const EMPTY_ASSET = {
  module: "",
  name: "",
  method: "GET",
  path: "",
  url: "",
  description: "",
  status: "active",
  request_schema: {},
  response_schema: {},
  change_summary: "",
};

function formatTime(value) {
  if (!value) return "-";
  return new Date(value).toLocaleString();
}

function prettyJson(value) {
  return JSON.stringify(value ?? {}, null, 2);
}

function previewValueText(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  return JSON.stringify(value);
}
function parseJsonField(label, value) {
  if (!value.trim()) return {};
  try {
    return JSON.parse(value);
  } catch {
    throw new Error(`${label} 不是合法 JSON`);
  }
}

function methodClass(method) {
  return `api-method api-method-${String(method || "GET").toLowerCase()}`;
}

function TooltipText({ value, className = "" }) {
  const text = value || "-";
  return (
    <span className={`automation-ellipsis automation-tooltip ${className}`.trim()} title={text} data-tooltip={text}>
      {text}
    </span>
  );
}

function useCompactList(loader, deps = []) {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);

  async function refresh() {
    setLoading(true);
    try {
      setItems(await loader());
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, deps);

  return { items, loading, refresh, setItems };
}

function useTaskPage(loader, deps = []) {
  const toast = useToast();
  const [data, setData] = useState({ items: [], total: 0, page: 1, page_size: 20, pages: 1 });
  const [loading, setLoading] = useState(false);
  async function refresh() {
    setLoading(true);
    try {
      const result = await loader();
      setData(Array.isArray(result) ? { items: result, total: result.length, page: 1, page_size: Math.max(result.length, 20), pages: 1 } : result);
    } catch (error) { toast.show(error instanceof ApiError ? error.message : "加载失败"); }
    finally { setLoading(false); }
  }
  useEffect(() => { refresh(); }, deps);
  return { ...data, loading, refresh, setItems: (items) => setData((current) => ({ ...current, items })) };
}

function AssetModal({ asset, onClose, onSubmit }) {
  const editing = Boolean(asset?.id);
  const initialRequest = normalizeAddressFields(asset?.path || "", asset?.url || "", asset?.request_schema || {});
  const [form, setForm] = useState({
    ...EMPTY_ASSET,
    ...asset,
    path: initialRequest.path,
    url: initialRequest.url,
    request_schema: initialRequest.request_schema,
    response_schema: prettyJson(asset?.response_schema || {}),
    change_summary: "",
  });
  const [addressNotice, setAddressNotice] = useState("");
  const [formError, setFormError] = useState("");

  function setField(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function setPath(value) {
    const pathWithoutQuery = String(value || "").split("?", 1)[0];
    setForm((current) => ({
      ...current,
      path: value,
      request_schema: normalizeRequestSchema(current.request_schema, pathWithoutQuery),
    }));
  }

  function normalizeAddresses() {
    setForm((current) => {
      const result = normalizeAddressFields(current.path, current.url, current.request_schema);
      setAddressNotice(result.movedQueryCount ? "已将地址中的请求参数移动到 Query" : "");
      return { ...current, path: result.path, url: result.url, request_schema: result.request_schema };
    });
  }

  function submit(event) {
    event.preventDefault();
    try {
      const normalized = normalizeAddressFields(form.path, form.url, form.request_schema);
      onSubmit({
        module: form.module,
        name: form.name,
        method: form.method,
        path: normalized.path,
        url: normalized.url,
        description: form.description,
        status: form.status,
        request_schema: serializeRequestSchema(normalized.request_schema),
        response_schema: parseJsonField("响应结构", form.response_schema),
        change_summary: form.change_summary,
      });
    } catch (error) {
      setFormError(error.message || "请求参数格式不正确");
    }
  }

  return (
    <div className="modal-mask">
      <form className="modal api-asset-modal" onSubmit={submit}>
        <header>
          <h3>{editing ? "编辑接口资产" : "新增接口资产"}</h3>
          <button type="button" className="modal-close" onClick={onClose}>×</button>
        </header>
        <div className="body api-asset-modal-body">
          <div className="form-row">
            <div className="form-field">
              <label>所属模块</label>
              <input aria-label="所属模块" value={form.module} onChange={(event) => setField("module", event.target.value)} placeholder="例如：订单中心" />
            </div>
            <div className="form-field">
              <label>接口名称</label>
              <input aria-label="接口名称" required value={form.name} onChange={(event) => setField("name", event.target.value)} placeholder="例如：查询订单详情" />
            </div>
            <div className="form-field">
              <label>请求方法</label>
              <select aria-label="请求方法" value={form.method} onChange={(event) => setField("method", event.target.value)}>
                {["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"].map((method) => (
                  <option key={method} value={method}>{method}</option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label>接口路径</label>
              <input aria-label="接口路径" required value={form.path} onChange={(event) => setPath(event.target.value)} onBlur={normalizeAddresses} placeholder="/api/orders/{id}" />
            </div>
            <div className="form-field full">
              <label>完整 URL（可选）</label>
              <input aria-label="完整 URL" value={form.url} onChange={(event) => setField("url", event.target.value)} onBlur={normalizeAddresses} placeholder="https://example.com/api/orders/{id}" />
              {addressNotice && <span className="api-request-address-notice">{addressNotice}</span>}
            </div>
            <div className="form-field full">
              <label>描述</label>
              <textarea aria-label="描述" value={form.description} onChange={(event) => setField("description", event.target.value)} placeholder="接口用途、注意事项、约束说明" />
            </div>
            <div className="form-field full api-request-schema-field">
              <label>请求参数</label>
              <RequestSchemaTabs value={form.request_schema} onChange={(request_schema) => setField("request_schema", request_schema)} />
            </div>
            <div className="form-field full">
              <label>响应结构 JSON</label>
              <textarea aria-label="响应结构 JSON" className="json-editor" value={form.response_schema} onChange={(event) => setField("response_schema", event.target.value)} />
            </div>
            <div className="form-field full">
              <label>变更说明</label>
              <input aria-label="变更说明" value={form.change_summary} onChange={(event) => setField("change_summary", event.target.value)} placeholder={editing ? "例如：新增 pageSize 参数" : "默认：创建接口资产"} />
            </div>
            {formError && <div className="api-request-form-error">{formError}</div>}
          </div>
        </div>
        <footer className="modal-footer">
          <button type="button" className="btn" onClick={onClose}>取消</button>
          <button type="submit" className="btn btn-primary">保存</button>
        </footer>
      </form>
    </div>
  );
}

function HarImportModal({ onClose, onSubmit }) {
  const [scenarioName, setScenarioName] = useState("");
  const [file, setFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event) {
    event.preventDefault();
    if (submitting || !file || !scenarioName.trim()) return;
    setSubmitting(true);
    try {
      await onSubmit(file, scenarioName.trim());
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-mask">
      <form className="modal api-import-modal" onSubmit={submit}>
        <header>
          <h3>导入 HAR</h3>
          <button type="button" className="modal-close" onClick={onClose}>×</button>
        </header>
        <div className="body">
          <div className="form-field">
            <label>场景名称</label>
            <input
              required
              value={scenarioName}
              onChange={(event) => setScenarioName(event.target.value)}
              placeholder="例如：登录场景"
            />
          </div>
          <p className="hint" style={{ margin: "4px 0 0" }}>导入后会自动新建一个接口场景，并按 HAR 顺序生成接口步骤。</p>
          <div className="form-field">
            <label>HAR 文件</label>
            <input required type="file" accept=".har,application/json" onChange={(event) => setFile(event.target.files?.[0] || null)} />
          </div>
        </div>
        <footer className="modal-footer">
          <button type="button" className="btn" onClick={onClose}>取消</button>
          <button type="submit" className="btn btn-primary" disabled={submitting || !file || !scenarioName.trim()}>确认导入</button>
        </footer>
      </form>
    </div>
  );
}

function AssetDetailDrawer({
  asset,
  versions,
  scenarios,
  tasks,
  detailLoading,
  versionsLoading,
  onLoadVersions,
  onClose,
  onEdit,
}) {
  const [activeTab, setActiveTab] = useState("detail");

  useEffect(() => setActiveTab("detail"), [asset?.id]);

  if (!asset) return null;

  return (
    <div className="automation-drawer-mask" onClick={onClose}>
      <aside className="automation-drawer automation-drawer-medium api-asset-detail-drawer" onClick={(event) => event.stopPropagation()}>
        <header>
          <h3>接口详情</h3>
          <button className="modal-close" type="button" onClick={onClose}>×</button>
        </header>
        <div className="automation-drawer-body">
          <div className="api-maintenance-drawer-tabs" role="tablist" aria-label={"\u63a5\u53e3\u8be6\u60c5\u89c6\u56fe"}>
            <button type="button" role="tab" aria-selected={activeTab === "detail"} className={activeTab === "detail" ? "active" : ""} onClick={() => setActiveTab("detail")}>{"\u63a5\u53e3\u8be6\u60c5"}</button>
            <button type="button" role="tab" aria-selected={activeTab === "versions"} className={activeTab === "versions" ? "active" : ""} onClick={() => { setActiveTab("versions"); onLoadVersions(asset.id); }}>{"\u7248\u672c\u8bb0\u5f55"}</button>
          </div>
          {detailLoading && <div className="api-empty compact">{"\u6b63\u5728\u540c\u6b65\u6700\u65b0\u8be6\u60c5..."}</div>}
          {activeTab === "detail" && <>
          <section className="automation-detail-section">
            <div className="api-detail-heading">
              <div>
                <strong>{asset.name}</strong>
                <p><span className={methodClass(asset.method)}>{asset.method}</span> {asset.path}</p>
              </div>
              <button className="btn btn-sm" type="button" onClick={() => onEdit(asset)}>编辑接口</button>
            </div>
            <div className="automation-detail-grid">
              <div><span>所属模块</span><strong>{asset.module || "-"}</strong></div>
              <div><span>状态</span><strong>{asset.status || "-"}</strong></div>
              <div><span>当前版本</span><strong>v{asset.latest_version}</strong></div>
              <div><span>更新时间</span><strong>{formatTime(asset.updated_at)}</strong></div>
            </div>
            <div className="api-detail-url" title={asset.url || asset.path}>{asset.url || asset.path}</div>
            {asset.description && <p className="api-detail-description">{asset.description}</p>}
          </section>

          <section className="automation-detail-section">
            <div className="automation-section-title">请求参数</div>
            <div className="api-request-preview" title={requestPreview(asset)}>
              <span className={methodClass(asset.method)}>{asset.method}</span>
              <code>{requestPreview(asset)}</code>
            </div>
            <RequestSchemaTabs value={normalizeRequestSchema(asset.request_schema || {}, asset.path)} readOnly />
          </section>

          <section className="automation-detail-section">
            <div className="automation-section-title">响应结构</div>
            <pre className="drawer-pre">{prettyJson(asset.response_schema || {})}</pre>
          </section>

          </>}
          {activeTab === "versions" && <>
          <section className="automation-detail-section">
            <div className="automation-section-title">版本记录</div>
            <div className="api-version-list">
              {versions.map((version) => (
                <div className="api-version-item" key={version.id}>
                  <strong>v{version.version}</strong>
                  <span>{version.change_summary || version.change_type}</span>
                  <em>{formatTime(version.created_at)}</em>
                </div>
              ))}
              {versionsLoading && <div className="api-empty compact">{"\u6b63\u5728\u52a0\u8f7d\u7248\u672c..."}</div>}
              {!versionsLoading && !versions.length && <div className="api-empty compact">{"\u6682\u65e0\u7248\u672c\u8bb0\u5f55"}</div>}
            </div>
          </section>

          </>}
          {activeTab === "detail" && <>
          <section className="automation-detail-section">
            <div className="automation-section-title">影响场景</div>
            <div className="api-impact-list">
              {scenarios.map((scenario) => (
                <div key={`${scenario.source || "asset"}-${scenario.id}`} className="api-impact-item">
                  <div className="api-impact-main">
                    <strong>{scenario.name}</strong>
                    <span>{scenario.module || "未分组"}</span>
                  </div>
                  <div className="api-impact-meta">
                    <span className={`api-impact-source source-${scenario.source || "asset"}`}>{scenario.source === "automation" ? "工作台场景" : "资产场景"}</span>
                    <span>{scenario.step_count} 步</span>
                  </div>
                </div>
              ))}
              {!scenarios.length && <div className="api-empty compact">暂无场景引用</div>}
            </div>
          </section>

          <section className="automation-detail-section">
            <div className="automation-section-title">变更差异与影响清单</div>
            <div className="api-impact-list">
              {tasks.map((task) => {
                const diff = task.analysis?.diff || {};
                const summary = impactSummary(task);
                const requestDiff = diff.request_schema || {};
                const responseDiff = diff.response_schema || {};
                const identityCount = Object.keys(diff.identity || {}).length;
                return (
                  <div className="api-change-impact-item" key={task.id}>
                    <div className="api-task-head">
                      <strong>{task.title}</strong>
                      <span className={`api-task-status status-${task.status}`}>{statusText(task.status)}</span>
                    </div>
                    <div className="api-task-summary">
                      <span>基础信息 {identityCount}</span>
                      <span>请求新增 {requestDiff.added?.length || 0}</span>
                      <span>请求删除 {requestDiff.removed?.length || 0}</span>
                      <span>响应变更 {[
                        ...(responseDiff.added || []),
                        ...(responseDiff.removed || []),
                        ...(responseDiff.modified || []),
                      ].length}</span>
                      <span>测试计划 {summary.testPlans}</span>
                      <span>风险规则 {summary.riskyRules}</span>
                    </div>
                  </div>
                );
              })}
              {!tasks.length && <div className="api-empty compact">暂无变更影响记录</div>}
            </div>
          </section>
          </>}
        </div>
      </aside>
    </div>
  );
}

function AssetVariableizeDrawer({
  asset,
  environments,
  environmentId,
  preview,
  loading,
  onEnvironmentChange,
  onPreview,
  onApply,
  onClose,
}) {
  if (!asset) return null;
  const replacements = preview?.replacements || [];

  return (
    <div className="automation-drawer-mask" onClick={onClose}>
      <aside className="automation-drawer automation-drawer-wide api-asset-detail-drawer" onClick={(event) => event.stopPropagation()}>
        <header>
          <h3>接口变量化</h3>
          <button className="modal-close" type="button" onClick={onClose}>×</button>
        </header>
        <div className="automation-drawer-body">
          <section className="automation-detail-section">
            <div className="api-detail-heading">
              <div>
                <strong>{asset.name}</strong>
                <p><span className={methodClass(asset.method)}>{asset.method}</span> {asset.path}</p>
              </div>
            </div>
            <div className="form-field api-variableize-environment">
              <label htmlFor="api-asset-variable-environment">选择环境</label>
              <div className="api-variableize-environment-row">
                <select
                  id="api-asset-variable-environment"
                  className="form-select"
                  value={environmentId}
                  onChange={(event) => onEnvironmentChange(event.target.value)}
                >
                  <option value="">请选择环境</option>
                  {environments.map((environment) => (
                    <option key={environment.id} value={environment.id}>{environment.name}</option>
                  ))}
                </select>
                <button className="btn btn-outline" type="button" disabled={!environmentId || loading} onClick={onPreview}>
                  生成预览
                </button>
              </div>
            </div>
          </section>

          {preview && (
            <section className="automation-detail-section">
              <div className="automation-variableize-summary">
                <span>替换项：{preview.replacement_count || 0}</span>
                <span>仅修改完整 URL 和请求参数，不修改接口路径</span>
              </div>
              <div className="automation-table-wrap api-variableize-table-wrap">
                <table className="automation-table api-variableize-table">
                  <thead>
                    <tr>
                      <th>字段</th>
                      <th>变量</th>
                      <th>原值</th>
                      <th>替换后</th>
                    </tr>
                  </thead>
                  <tbody>
                    {replacements.length ? replacements.map((item, index) => (
                      <tr key={`${item.field_path}-${index}`}>
                        <td><code>{item.field_path}</code></td>
                        <td><code>{`{{${item.variable}}}`}</code></td>
                        <td><span className="automation-preview-value" title={previewValueText(item.from_value)}>{previewValueText(item.from_value)}</span></td>
                        <td><span className="automation-preview-value" title={previewValueText(item.to_value)}>{previewValueText(item.to_value)}</span></td>
                      </tr>
                    )) : (
                      <tr><td className="automation-empty" colSpan="4">暂无可变量化字段</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
        <footer className="automation-drawer-footer">
          <button className="btn" type="button" onClick={onClose}>取消</button>
          <button className="btn btn-primary" type="button" disabled={!preview?.replacement_count || loading} onClick={onApply}>确认保存</button>
        </footer>
      </aside>
    </div>
  );
}
function impactSummary(task) {
  const impacts = task.analysis?.impacts || {};
  return {
    assetScenarios: impacts.asset_scenarios?.length || 0,
    automationScenarios: impacts.automation_scenarios?.length || 0,
    testPlans: impacts.test_plans?.length || 0,
    riskyRules: impacts.risky_rules?.length || 0,
  };
}

function statusText(status) {
  if (status === "processing") return "处理中";
  if (status === "pending") return "待确认";
  if (status === "resolved") return "已处理";
  if (status === "ignored") return "已忽略";
  return "待处理";
}

function taskRiskLevel(task) {
  const summary = impactSummary(task);
  const identityChanges = Object.keys(task.analysis?.diff?.identity || {}).length;
  if (task.analysis?.change_type === "delete_blocked" || summary.riskyRules > 0 || identityChanges > 0) return "high";
  if (summary.automationScenarios > 0 || summary.testPlans > 0) return "medium";
  return "low";
}

function taskRiskText(level) {
  if (level === "high") return "高";
  if (level === "medium") return "中";
  return "低";
}

function taskChangeTypeText(type) {
  const labels = { update: "接口更新", variableize: "接口变量化", delete_blocked: "删除受阻", reanalyze: "重新分析" };
  return labels[type] || type || "接口变更";
}

function taskImpactText(task) {
  const summary = impactSummary(task);
  return "场景 " + (summary.assetScenarios + summary.automationScenarios) + " / 计划 " + summary.testPlans + " / 风险 " + summary.riskyRules;
}

function TaskDiffList({ title, value }) {
  const rows = Array.isArray(value) ? value : [];
  return (
    <div className="api-maintenance-diff-group">
      <strong>{title}</strong>
      {rows.length ? rows.map((item) => <code key={item}>{item}</code>) : <span>无变更</span>}
    </div>
  );
}

function TaskImpactList({ title, rows, render }) {
  const items = Array.isArray(rows) ? rows : [];
  return (
    <section className="automation-detail-section">
      <div className="automation-section-title">{title}<span>{items.length}</span></div>
      {items.length ? <div className="api-maintenance-impact-list">{items.map((item, index) => <div key={item.id || item.interface_id || index}>{render(item)}</div>)}</div> : <div className="api-empty compact">暂无影响</div>}
    </section>
  );
}

function MaintenanceTaskDrawer({ task, onClose, onRepair, onStatus, onReanalyze }) {
  const [tab, setTab] = useState("change");
  useEffect(() => setTab("change"), [task?.id]);
  if (!task) return null;
  const analysis = task.analysis || {};
  const impacts = analysis.impacts || {};
  const diff = analysis.diff || {};
  const identityRows = Object.entries(diff.identity || {});
  const suggestions = analysis.repair_suggestions || [];
  const risk = taskRiskLevel(task);
  return (
    <div className="automation-drawer-mask" onClick={onClose}>
      <aside className="automation-drawer automation-drawer-wide api-maintenance-drawer" onClick={(event) => event.stopPropagation()}>
        <header><div><h3>维护任务详情</h3><p>{task.title}</p></div><button className="modal-close" type="button" onClick={onClose}>×</button></header>
        <div className="automation-drawer-body">
          <div className="api-maintenance-meta">
            <span className={"api-task-status status-" + task.status}>{statusText(task.status)}</span>
            <span className={"api-maintenance-risk risk-" + risk}>{taskRiskText(risk)}风险</span>
            <span>{taskChangeTypeText(analysis.change_type)}</span>
            <span>{analysis.asset?.method || "-"} {analysis.asset?.path || "-"}</span>
            <span>版本 v{analysis.asset?.version || "-"}</span>
          </div>
          <div className="api-maintenance-drawer-tabs" role="tablist">
            {[["change", "变更详情"], ["impact", "影响分析"], ["repair", "修复建议"], ["history", "处理记录"]].map(([key, label]) => (
              <button key={key} type="button" role="tab" aria-selected={tab === key} className={tab === key ? "active" : ""} onClick={() => setTab(key)}>{label}</button>
            ))}
          </div>
          {tab === "change" && <div className="api-maintenance-tab-panel">
            <section className="automation-detail-section"><div className="automation-section-title">基础信息变更</div>
              {identityRows.length ? identityRows.map(([field, change]) => <div className="api-maintenance-identity-row" key={field}><code>{field}</code><span title={String(change?.before ?? "-")}>{String(change?.before ?? "-")}</span><b>→</b><span title={String(change?.after ?? "-")}>{String(change?.after ?? "-")}</span></div>) : <div className="api-empty compact">基础信息无变更</div>}
            </section>
            <section className="automation-detail-section"><div className="automation-section-title">请求结构变更</div><div className="api-maintenance-diff-grid"><TaskDiffList title="新增" value={diff.request_schema?.added} /><TaskDiffList title="删除" value={diff.request_schema?.removed} /><TaskDiffList title="修改" value={diff.request_schema?.modified} /></div></section>
            <section className="automation-detail-section"><div className="automation-section-title">响应结构变更</div><div className="api-maintenance-diff-grid"><TaskDiffList title="新增" value={diff.response_schema?.added} /><TaskDiffList title="删除" value={diff.response_schema?.removed} /><TaskDiffList title="修改" value={diff.response_schema?.modified} /></div></section>
          </div>}
          {tab === "impact" && <div className="api-maintenance-tab-panel">
            <TaskImpactList title="资产场景" rows={impacts.asset_scenarios} render={(item) => <strong>{item.name || "场景 #" + item.id}</strong>} />
            <TaskImpactList title="工作台场景" rows={impacts.automation_scenarios} render={(item) => <strong>{item.name || "场景 #" + item.id}</strong>} />
            <TaskImpactList title="测试计划" rows={impacts.test_plans} render={(item) => <><strong>{item.name || "计划 #" + item.id}</strong><span>{statusText(item.status)}</span></>} />
            <TaskImpactList title="风险规则" rows={impacts.risky_rules} render={(item) => <><strong>{item.scenario_name} / {item.interface_name}</strong><span>{item.message}</span></>} />
          </div>}
          {tab === "repair" && <div className="api-maintenance-tab-panel">
            <div className="api-maintenance-panel-actions"><span>{suggestions.length ? "已生成 " + suggestions.length + " 条建议" : "尚未生成修复建议"}</span><button className="btn btn-outline btn-sm" type="button" onClick={() => onRepair(task)}>生成 AI 修复</button></div>
            {suggestions.length ? suggestions.map((suggestion) => <div className="api-repair-item" key={suggestion.id || suggestion.interface_id}><div className="api-task-head"><strong>{suggestion.interface_name || "接口 #" + suggestion.interface_id}</strong><span className="api-task-status">待确认</span></div><p>{suggestion.reason || "根据接口变更生成修复建议"}</p><pre className="drawer-pre compact">{prettyJson(suggestion.patch || {})}</pre></div>) : <div className="api-empty">暂无修复建议</div>}
          </div>}
          {tab === "history" && <div className="api-maintenance-tab-panel api-maintenance-history">
            {(analysis.history || []).length ? (analysis.history || []).map((event, index) => {
              const labels = { created: "任务创建", status_changed: "状态变更", reanalyzed: "重新分析", ai_repair_generated: "生成 AI 修复建议", ai_repair_applied: "应用 AI 修复建议" };
              const detail = event.action === "status_changed" ? statusText(event.from_status) + " → " + statusText(event.to_status) : event.action === "ai_repair_generated" ? (event.suggestion_count || 0) + " 条建议" : event.action === "ai_repair_applied" ? "已应用 " + (event.applied_count || 0) + " 项" : event.source === "batch" ? "批量操作" : "";
              return <div key={(event.at || event.action) + index}><span>{labels[event.action] || event.action}</span><strong>{detail || formatTime(event.at)}</strong><time>{detail ? formatTime(event.at) : ""}</time></div>;
            }) : <div><span>任务创建</span><strong>{formatTime(task.created_at)}</strong></div>}
          </div>}
        </div>
        <footer className="automation-drawer-footer api-maintenance-footer"><button className="btn" type="button" onClick={() => onReanalyze(task)}>重新分析</button>{task.status === "open" && <button className="btn" type="button" onClick={() => onStatus(task, "processing")}>开始处理</button>}{task.status === "processing" && <button className="btn" type="button" onClick={() => onStatus(task, "pending")}>提交确认</button>}<button className="btn" type="button" onClick={() => onStatus(task, "ignored")} disabled={task.status === "ignored"}>忽略</button><button className="btn btn-primary" type="button" onClick={() => onStatus(task, "resolved")} disabled={task.status === "resolved"}>确认完成</button></footer>
      </aside>
    </div>
  );
}

function MaintenanceTaskWorkspace({ tasks, assets, loading, filter, onFilterChange, onSelect, onRepair, onStatus, onReanalyze, selectedIds, onSelectionChange, onBatch, total, page, pages }) {
  const assetMap = new Map(assets.map((asset) => [asset.id, asset]));
  const filteredTasks = tasks.filter((task) => {
    const asset = assetMap.get(task.asset_id) || task.analysis?.asset || {};
    const query = filter.q.trim().toLowerCase();
    const matchesQuery = !query || [task.title, asset.name, asset.path, asset.module].some((value) => String(value || "").toLowerCase().includes(query));
    return matchesQuery && (filter.status === "all" || task.status === filter.status) && (!filter.risk || taskRiskLevel(task) === filter.risk);
  });
  const allSelected = filteredTasks.length > 0 && filteredTasks.every((task) => selectedIds.includes(task.id));
  return <div className="api-maintenance-workspace">
    <div className="automation-filter-bar api-maintenance-filter-bar">
      <input className="form-input" value={filter.q} onChange={(event) => onFilterChange({ ...filter, q: event.target.value, page: 1 })} placeholder="搜索任务名称或接口" />
      <select className="form-select" aria-label="任务状态" value={filter.status} onChange={(event) => onFilterChange({ ...filter, status: event.target.value, page: 1 })}><option value="open">待处理</option><option value="processing">处理中</option><option value="pending">待确认</option><option value="resolved">已处理</option><option value="ignored">已忽略</option><option value="all">全部状态</option></select>
      <select className="form-select" aria-label="风险等级" value={filter.risk} onChange={(event) => onFilterChange({ ...filter, risk: event.target.value })}><option value="">全部风险</option><option value="high">高风险</option><option value="medium">中风险</option><option value="low">低风险</option></select>
      <select className="form-select" aria-label="每页数量" value={filter.page_size} onChange={(event) => onFilterChange({ ...filter, page_size: Number(event.target.value), page: 1 })}><option value="10">10 条/页</option><option value="20">20 条/页</option><option value="50">50 条/页</option></select>
    </div>
    {selectedIds.length > 0 && <div className="api-maintenance-batch"><span>已选择 {selectedIds.length} 项</span><button className="btn btn-sm" onClick={() => onBatch("resolved")}>批量完成</button><button className="btn btn-sm" onClick={() => onBatch("ignored")}>批量忽略</button><button className="btn btn-sm" onClick={() => onBatch("reanalyze")}>批量重新分析</button></div>}
    <div className="automation-table-wrap api-maintenance-table-wrap"><table className="automation-table api-maintenance-table"><thead><tr><th className="api-maintenance-check"><input type="checkbox" aria-label="选择本页任务" checked={allSelected} onChange={(event) => onSelectionChange(event.target.checked ? filteredTasks.map((task) => task.id) : [])} /></th><th>任务名称</th><th>关联接口</th><th>变更类型</th><th>影响范围</th><th>风险等级</th><th>状态</th><th>创建时间</th><th className="automation-sticky-actions-cell">操作</th></tr></thead><tbody>
      {loading ? <tr><td colSpan="9" className="automation-empty">加载中...</td></tr> : filteredTasks.length ? filteredTasks.map((task) => { const asset = assetMap.get(task.asset_id) || task.analysis?.asset || {}; const risk = taskRiskLevel(task); return <tr key={task.id}><td className="api-maintenance-check"><input type="checkbox" aria-label={"选择任务 " + task.title} checked={selectedIds.includes(task.id)} onChange={(event) => onSelectionChange(event.target.checked ? [...selectedIds, task.id] : selectedIds.filter((id) => id !== task.id))} /></td><td className="api-maintenance-title-cell"><button className="api-link-button automation-ellipsis" title={task.title} type="button" onClick={() => onSelect(task)}>{task.title}</button></td><td><div className="api-maintenance-asset-cell"><TooltipText value={asset.name || "接口 #" + task.asset_id} /><TooltipText value={(asset.method || "-") + " " + (asset.path || "-")} /></div></td><td>{taskChangeTypeText(task.analysis?.change_type)}</td><td><TooltipText value={taskImpactText(task)} /></td><td><span className={"api-maintenance-risk risk-" + risk}>{taskRiskText(risk)}</span></td><td><span className={"api-task-status status-" + task.status}>{statusText(task.status)}</span></td><td><TooltipText value={formatTime(task.created_at)} /></td><td className="automation-actions-cell automation-sticky-actions-cell"><div className="automation-row-actions"><button className="automation-action primary" onClick={() => onSelect(task)}>详情</button><button className="automation-action success" onClick={() => onRepair(task)}>AI 修复</button><button className="automation-action" onClick={() => onStatus(task, "resolved")} disabled={task.status === "resolved"}>完成</button><button className="automation-action" onClick={() => onStatus(task, "ignored")} disabled={task.status === "ignored"}>忽略</button><button className="automation-action" onClick={() => onReanalyze(task)}>重新分析</button></div></td></tr>; }) : <tr><td colSpan="9" className="automation-empty">暂无符合条件的维护任务</td></tr>}
    </tbody></table></div>
    <div className="api-maintenance-pagination"><span>共 {total} 条</span><button className="btn btn-sm" disabled={page <= 1} onClick={() => onFilterChange({ ...filter, page: page - 1 })}>上一页</button><span>{page} / {pages}</span><button className="btn btn-sm" disabled={page >= pages} onClick={() => onFilterChange({ ...filter, page: page + 1 })}>下一页</button></div>
  </div>;
}

function RepairDrawer({ task, onClose, onApply }) {
  if (!task) return null;
  const suggestions = task.analysis?.repair_suggestions || [];
  return (
    <div className="automation-drawer-mask" onClick={onClose}>
      <aside className="automation-drawer automation-drawer-medium api-asset-detail-drawer" onClick={(event) => event.stopPropagation()}>
        <header>
          <h3>AI 修复建议</h3>
          <button className="modal-close" type="button" onClick={onClose}>×</button>
        </header>
        <div className="automation-drawer-body">
          <section className="automation-detail-section">
            <div className="automation-section-title">建议来源</div>
            <div className="api-task-summary">
              <span>{task.analysis?.repair_source === "ai" ? "AI 生成" : "规则兜底"}</span>
              {task.analysis?.repair_model && <span>{task.analysis.repair_model}</span>}
              <span>{suggestions.length} 条建议</span>
            </div>
          </section>
          <section className="automation-detail-section">
            <div className="automation-section-title">修改建议</div>
            <div className="api-repair-list">
              {suggestions.map((suggestion) => (
                <div className="api-repair-item" key={suggestion.id || suggestion.interface_id}>
                  <div className="api-task-head">
                    <strong>{suggestion.interface_name || `接口 #${suggestion.interface_id}`}</strong>
                    <span className="api-task-status">待确认</span>
                  </div>
                  <p>{suggestion.reason || "根据接口资产变更生成建议"}</p>
                  <pre className="drawer-pre compact">{prettyJson(suggestion.patch || {})}</pre>
                </div>
              ))}
              {!suggestions.length && <div className="api-empty compact">暂无可安全应用的修复建议</div>}
            </div>
          </section>
        </div>
        <footer className="automation-drawer-footer">
          <button className="btn" type="button" onClick={onClose}>取消</button>
          <button className="btn btn-primary" type="button" onClick={() => onApply(task)} disabled={!suggestions.length}>确认应用</button>
        </footer>
      </aside>
    </div>
  );
}

export default function ApiAssetsPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const [filter, setFilter] = useState({ q: "", module: "" });
  const [assetPage, setAssetPage] = useState(1);
  const [assetPageSize, setAssetPageSize] = useState(10);
  const [assetModal, setAssetModal] = useState(null);
  const [selected, setSelected] = useState(null);
  const [versions, setVersions] = useState([]);
  const [assetDetailLoading, setAssetDetailLoading] = useState(false);
  const [versionsLoading, setVersionsLoading] = useState(false);
  const [versionsAssetId, setVersionsAssetId] = useState(null);
  const assetRequestRef = useRef(0);
  const [showImport, setShowImport] = useState(false);
  const [repairTask, setRepairTask] = useState(null);
  const [activeView, setActiveView] = useState("assets");
  const [taskFilter, setTaskFilter] = useState({ q: "", status: "open", risk: "", page: 1, page_size: 20 });
  const [selectedAssetIds, setSelectedAssetIds] = useState([]);
  const [batchEnvironmentId, setBatchEnvironmentId] = useState("");
  const [batchPlanId, setBatchPlanId] = useState("");
  const [selectedTaskIds, setSelectedTaskIds] = useState([]);
  const [selectedTask, setSelectedTask] = useState(null);
  const [variableAsset, setVariableAsset] = useState(null);
  const [variableEnvironmentId, setVariableEnvironmentId] = useState("");
  const [variablePreview, setVariablePreview] = useState(null);
  const [variableLoading, setVariableLoading] = useState(false);
  const [stats, setStats] = useState({ total_assets: 0, active_assets: 0, scenario_refs: 0, open_tasks: 0 });

  const assets = useCompactList(() => api.listApiAssets(projectId, filter), [projectId, filter.q, filter.module]);
  const scenarios = useCompactList(() => api.listApiAssetScenarios(projectId), [projectId]);
  const tasks = useTaskPage(() => api.listApiAssetTasks(projectId, { paged: true, q: taskFilter.q, status: taskFilter.status, page: taskFilter.page, page_size: taskFilter.page_size }), [projectId, taskFilter.q, taskFilter.status, taskFilter.page, taskFilter.page_size]);
  const environments = useCompactList(() => automationApi.api.listEnvironments(projectId), [projectId]);
  const testPlans = useCompactList(() => automationApi.api.listTestPlans(projectId), [projectId]);

  const modules = useMemo(
    () => [...new Set(assets.items.map((asset) => asset.module).filter(Boolean))],
    [assets.items],
  );
  const assetPageCount = Math.max(1, Math.ceil(assets.items.length / assetPageSize));
  const pagedAssets = useMemo(
    () => assets.items.slice((assetPage - 1) * assetPageSize, assetPage * assetPageSize),
    [assets.items, assetPage, assetPageSize],
  );
  const allPagedAssetsSelected = pagedAssets.length > 0 && pagedAssets.every((asset) => selectedAssetIds.includes(asset.id));

  useEffect(() => setAssetPage(1), [projectId, filter.q, filter.module]);
  useEffect(() => setAssetPage((current) => Math.min(current, assetPageCount)), [assetPageCount]);
  useEffect(() => setSelectedAssetIds([]), [projectId, filter.q, filter.module, assetPage]);

  useEffect(() => {
    if (!projectId) return;
    api.apiAssetStats(projectId)
      .then(setStats)
      .catch((error) => toast.show(error instanceof ApiError ? error.message : "加载统计失败"));
  }, [projectId, toast]);

  async function refreshApiAssetWorkspace({ includeTasks = true } = {}) {
    if (!projectId) return;
    const requests = [assets.refresh(), scenarios.refresh(), testPlans.refresh(), api.apiAssetStats(projectId).then(setStats)];
    if (includeTasks) requests.splice(2, 0, tasks.refresh());
    await Promise.all(requests);
  }

  function openAsset(asset) {
    const requestId = assetRequestRef.current + 1;
    assetRequestRef.current = requestId;
    setSelected(asset);
    setVersions([]);
    setVersionsAssetId(null);
    setAssetDetailLoading(true);
    api.getApiAsset(projectId, asset.id)
      .then((detail) => {
        if (assetRequestRef.current === requestId) setSelected(detail);
      })
      .catch((error) => {
        if (assetRequestRef.current === requestId) {
          toast.show(error instanceof ApiError ? error.message : "加载接口详情失败");
        }
      })
      .finally(() => {
        if (assetRequestRef.current === requestId) setAssetDetailLoading(false);
      });
  }

  async function loadAssetVersions(assetId) {
    if (versionsLoading || versionsAssetId === assetId) return;
    setVersionsLoading(true);
    try {
      const rows = await api.listApiAssetVersions(projectId, assetId);
      if (selected?.id === assetId) {
        setVersions(rows);
        setVersionsAssetId(assetId);
      }
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载版本失败");
    } finally {
      setVersionsLoading(false);
    }
  }

  function closeAssetDetail() {
    assetRequestRef.current += 1;
    setSelected(null);
    setVersions([]);
    setVersionsAssetId(null);
    setAssetDetailLoading(false);
    setVersionsLoading(false);
  }

  async function saveAsset(payload) {
    try {
      if (assetModal?.id) {
        await api.updateApiAsset(projectId, assetModal.id, payload);
      } else {
        await api.createApiAsset(projectId, payload);
      }
      setAssetModal(null);
      await refreshApiAssetWorkspace();
      toast.show("接口资产已保存", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存失败");
    }
  }

  function openVariableization(asset) {
    setVariableAsset(asset);
    setVariableEnvironmentId("");
    setVariablePreview(null);
  }

  function closeVariableization() {
    setVariableAsset(null);
    setVariableEnvironmentId("");
    setVariablePreview(null);
  }

  async function previewVariableization() {
    if (!variableAsset || !variableEnvironmentId) return;
    setVariableLoading(true);
    try {
      const result = await api.variableizeApiAsset(projectId, variableAsset.id, {
        environment_id: Number(variableEnvironmentId),
        apply: false,
      });
      setVariablePreview(result);
      toast.show(result.replacement_count ? "变量化预览已生成" : "没有发现可变量化字段", {
        type: result.replacement_count ? "success" : "info",
      });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "变量化预览失败");
    } finally {
      setVariableLoading(false);
    }
  }

  async function applyVariableization() {
    if (!variableAsset || !variableEnvironmentId) return;
    setVariableLoading(true);
    try {
      await api.variableizeApiAsset(projectId, variableAsset.id, {
        environment_id: Number(variableEnvironmentId),
        apply: true,
      });
      if (selected?.id === variableAsset.id) setSelected(null);
      closeVariableization();
      await refreshApiAssetWorkspace();
      toast.show("接口变量化已保存", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "变量化保存失败");
    } finally {
      setVariableLoading(false);
    }
  }
  async function removeAsset(asset) {
    if (!window.confirm(`确认删除接口「${asset.name}」？`)) return;
    try {
      await api.deleteApiAsset(projectId, asset.id);
      if (selected?.id === asset.id) setSelected(null);
      await refreshApiAssetWorkspace();
      toast.show("接口资产已删除", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除失败");
    }
  }

  async function importHar(file, scenarioName) {
    try {
      await api.importHarToApiAssets(projectId, file, scenarioName);
      setShowImport(false);
      await refreshApiAssetWorkspace({ includeTasks: false });
      toast.show(`HAR 导入完成，已新建接口场景「${scenarioName}」`, { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "HAR 导入失败");
    }
  }

  async function updateTaskStatus(task, status) {
    try {
      const updated = await api.updateApiAssetTask(projectId, task.id, { status });
      setSelectedTask((current) => current?.id === updated.id ? updated : current);
      await Promise.all([tasks.refresh(), api.apiAssetStats(projectId).then(setStats)]);
      toast.show(status === "resolved" ? "维护任务已完成" : "维护任务已忽略", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "更新任务失败");
    }
  }

  async function reanalyzeTask(task) {
    try {
      const updated = await api.reanalyzeApiAssetTask(projectId, task.id);
      setSelectedTask((current) => current?.id === updated.id ? updated : current);
      await tasks.refresh();
      toast.show("任务已重新分析", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "重新分析失败");
    }
  }

  async function openRepair(task) {
    try {
      const updated = await api.generateApiAssetTaskRepair(projectId, task.id);
      setSelectedTask((current) => current?.id === updated.id ? updated : current);
      await tasks.refresh();
      setRepairTask(updated);
      toast.show("已生成 AI 修复建议", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "生成 AI 修复建议失败");
    }
  }

  async function batchTasks(action) {
    if (!selectedTaskIds.length) return;
    try {
      await api.batchApiAssetTasks(projectId, { task_ids: selectedTaskIds, action });
      setSelectedTaskIds([]);
      await Promise.all([tasks.refresh(), api.apiAssetStats(projectId).then(setStats)]);
      toast.show("批量操作已完成", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "批量操作失败");
    }
  }

  function toggleAssetSelection(assetId, checked) {
    setSelectedAssetIds((current) =>
      checked ? [...new Set([...current, assetId])] : current.filter((id) => id !== assetId),
    );
  }

  async function batchAssets(action) {
    if (!selectedAssetIds.length) return toast.show("请先选择接口");
    if (action === "delete" && !window.confirm(`确认删除 ${selectedAssetIds.length} 个接口？`)) return;
    if (action === "variableize" && !batchEnvironmentId) return toast.show("请选择批量变量化环境");
    if (action === "add_to_plan" && !batchPlanId) return toast.show("请选择要加入的测试计划");
    const payload = { ids: selectedAssetIds, action };
    if (action === "variableize") payload.environment_id = Number(batchEnvironmentId);
    if (action === "add_to_plan") payload.target_plan_id = Number(batchPlanId);
    try {
      const result = await api.batchApiAssets(projectId, payload);
      const succeeded = result.succeeded_ids?.length || 0;
      const failed = result.failed?.length || 0;
      toast.show(failed ? `已处理 ${succeeded} 个接口，${failed} 个失败` : `已处理 ${succeeded} 个接口`, {
        type: failed ? "warning" : "success",
      });
      setSelectedAssetIds([]);
      await refreshApiAssetWorkspace();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "批量操作失败");
    }
  }

  async function applyRepair(task) {
    const suggestions = task.analysis?.repair_suggestions || [];
    try {
      const updated = await api.applyApiAssetTaskRepair(projectId, task.id, {
        suggestion_ids: suggestions.map((item) => item.id),
      });
      setSelectedTask((current) => current?.id === updated.id ? updated : current);
      await refreshApiAssetWorkspace();
      setRepairTask(null);
      toast.show("AI 修复建议已应用", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "应用修复失败");
    }
  }

  const selectedScenarios = selected
    ? scenarios.items.filter((scenario) => {
      const assetIds = scenario.asset_ids || scenario.steps?.map((step) => step.asset_id) || [];
      return assetIds.includes(selected.id);
    })
    : [];
  const selectedTasks = selected
    ? tasks.items.filter((task) => task.asset_id === selected.id)
    : [];

  return (
    <div className="page automation-page api-assets-page">
      <div className="automation-page-header">
        <div>
          <h2>接口管理</h2>
          <p>集中维护接口资产，场景步骤可直接引用资产，接口变更后可快速定位影响范围。</p>
        </div>
        <div className="automation-page-actions">
          <button className="btn" type="button" onClick={() => setShowImport(true)}>导入 HAR</button>
          <button className="btn btn-primary" type="button" onClick={() => setAssetModal({})}>新增接口</button>
        </div>
      </div>

      <div className="stats-row automation-stats">
        <div className="stat-card">
          <div className="label">接口资产</div>
          <div className="value">{stats.total_assets}</div>
          <div className="sub">已归档接口定义</div>
        </div>
        <div className="stat-card">
          <div className="label">启用接口</div>
          <div className="value">{stats.active_assets}</div>
          <div className="sub">可被场景引用</div>
        </div>
        <div className="stat-card">
          <div className="label">场景引用</div>
          <div className="value">{stats.scenario_refs}</div>
          <div className="sub">步骤引用次数</div>
        </div>
        <div className="stat-card">
          <div className="label">待维护任务</div>
          <div className="value">{stats.open_tasks}</div>
          <div className="sub">接口变更待确认</div>
        </div>
      </div>

      <section className="automation-table-card api-main-card">
        <div className="api-workspace-tabs" role="tablist" aria-label="接口管理视图">
          <button type="button" role="tab" aria-selected={activeView === "assets"} className={activeView === "assets" ? "active" : ""} onClick={() => setActiveView("assets")}>接口列表</button>
          <button type="button" role="tab" aria-selected={activeView === "tasks"} className={activeView === "tasks" ? "active" : ""} onClick={() => setActiveView("tasks")}>待维护任务 <span>{stats.open_tasks}</span></button>
        </div>
        {activeView === "assets" ? (<>

        <div className="automation-filter-bar">
          <input
            className="form-input"
            value={filter.q}
            onChange={(event) => setFilter((current) => ({ ...current, q: event.target.value }))}
            placeholder="搜索接口名称、路径、模块"
          />
          <select
            className="form-select"
            value={filter.module}
            onChange={(event) => setFilter((current) => ({ ...current, module: event.target.value }))}
          >
            <option value="">全部模块</option>
            {modules.map((module) => <option key={module} value={module}>{module}</option>)}
          </select>
          <button className="btn" type="button" onClick={() => assets.refresh()} disabled={assets.loading}>查询</button>
        </div>

        {selectedAssetIds.length > 0 && (
          <div className="automation-batch-toolbar api-asset-batch-toolbar">
            <span>已选择 {selectedAssetIds.length} 个接口</span>
            <button className="btn btn-sm" type="button" onClick={() => batchAssets("enable")}>批量启用</button>
            <button className="btn btn-sm" type="button" onClick={() => batchAssets("disable")}>批量禁用</button>
            <select
              className="form-select"
              aria-label="批量变量化环境"
              value={batchEnvironmentId}
              onChange={(event) => setBatchEnvironmentId(event.target.value)}
            >
              <option value="">选择环境</option>
              {environments.items.map((environment) => (
                <option key={environment.id} value={environment.id}>{environment.name}</option>
              ))}
            </select>
            <button className="btn btn-sm" type="button" onClick={() => batchAssets("variableize")}>批量变量化</button>
            <select
              className="form-select"
              aria-label="批量加入计划目标"
              value={batchPlanId}
              onChange={(event) => setBatchPlanId(event.target.value)}
            >
              <option value="">选择测试计划</option>
              {testPlans.items.map((plan) => (
                <option key={plan.id} value={plan.id}>{plan.name}</option>
              ))}
            </select>
            <button className="btn btn-sm" type="button" onClick={() => batchAssets("add_to_plan")}>批量加入计划</button>
            <button className="btn btn-sm btn-danger" type="button" onClick={() => batchAssets("delete")}>批量删除</button>
          </div>
        )}

        <div className="automation-table-wrap automation-fixed-table-wrap">
          <table className="automation-table automation-fixed-table api-asset-table">
            <thead>
              <tr>
                <th className="api-asset-select-cell">
                  <input
                    type="checkbox"
                    aria-label="选择本页接口"
                    checked={allPagedAssetsSelected}
                    onChange={(event) => {
                      setSelectedAssetIds((current) => {
                        const pageIds = pagedAssets.map((asset) => asset.id);
                        if (event.target.checked) return [...new Set([...current, ...pageIds])];
                        return current.filter((id) => !pageIds.includes(id));
                      });
                    }}
                  />
                </th>
                <th>接口名称</th>
                <th>方法</th>
                <th>接口地址</th>
                <th>所属模块</th>
                <th>版本</th>
                <th>影响场景</th>
                <th>更新时间</th>
                <th className="automation-actions-cell automation-sticky-actions-cell">操作</th>
              </tr>
            </thead>
            <tbody>
              {assets.loading ? (
                <tr><td colSpan="9" className="automation-empty">加载中...</td></tr>
              ) : assets.items.length === 0 ? (
                <tr><td colSpan="9" className="automation-empty">暂无接口资产，可先新增或导入 HAR。</td></tr>
              ) : pagedAssets.map((asset) => (
                <tr
                  key={asset.id}
                  className={selected?.id === asset.id ? "is-selected api-row-clickable" : "api-row-clickable"}
                  onClick={() => openAsset(asset)}
                >
                  <td className="api-asset-select-cell" onClick={(event) => event.stopPropagation()}>
                    <input
                      type="checkbox"
                      aria-label={`选择 ${asset.name}`}
                      checked={selectedAssetIds.includes(asset.id)}
                      onClick={(event) => event.stopPropagation()}
                      onChange={(event) => toggleAssetSelection(asset.id, event.target.checked)}
                    />
                  </td>
                  <td title={asset.name}>
                    <button
                      className="api-link-button automation-tooltip"
                      type="button"
                      title={asset.name}
                      data-tooltip={asset.name}
                      onClick={(event) => {
                        event.stopPropagation();
                        openAsset(asset);
                      }}
                    >
                      {asset.name}
                    </button>
                  </td>
                  <td><span className={methodClass(asset.method)}>{asset.method}</span></td>
                  <td className="api-url-cell"><TooltipText value={asset.path} className="api-path-text" /></td>
                  <td><TooltipText value={asset.module} /></td>
                  <td><TooltipText value={`v${asset.latest_version}`} /></td>
                  <td><TooltipText value={String(asset.scenario_count ?? 0)} /></td>
                  <td><TooltipText value={formatTime(asset.updated_at)} className="api-time-text" /></td>
                  <td className="api-row-actions automation-actions-cell automation-sticky-actions-cell">
                    <button
                      className="automation-action primary"
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        openAsset(asset);
                      }}
                    >
                      详情
                    </button>
                    <button
                      className="automation-action"
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        setAssetModal(asset);
                      }}
                    >
                      编辑
                    </button>
                    <button
                      className="automation-action"
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        openVariableization(asset);
                      }}
                    >
                      变量化
                    </button>                    <button
                      className="automation-action danger"
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        removeAsset(asset);
                      }}
                    >
                      删除
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <PaginationControls
          total={assets.items.length}
          page={assetPage}
          pageSize={assetPageSize}
          onPageChange={setAssetPage}
          onPageSizeChange={(size) => {
            setAssetPageSize(size);
            setAssetPage(1);
          }}
        />

        </>) : (
          <MaintenanceTaskWorkspace
            tasks={tasks.items}
            assets={assets.items}
            loading={tasks.loading}
            filter={taskFilter}
            onFilterChange={(next) => { setTaskFilter(next); setSelectedTaskIds([]); }}
            onSelect={setSelectedTask}
            onRepair={openRepair}
            onStatus={updateTaskStatus}
            onReanalyze={reanalyzeTask}
            selectedIds={selectedTaskIds}
            onSelectionChange={setSelectedTaskIds}
            onBatch={batchTasks}
            total={tasks.total}
            page={tasks.page}
            pages={tasks.pages}
          />
        )}
      </section>

      <AssetDetailDrawer
        asset={selected}
        versions={versions}
        scenarios={selectedScenarios}
        tasks={selectedTasks}
        detailLoading={assetDetailLoading}
        versionsLoading={versionsLoading}
        onLoadVersions={loadAssetVersions}
        onClose={closeAssetDetail}
        onEdit={(asset) => setAssetModal(asset)}
      />

      {assetModal && <AssetModal asset={assetModal.id ? assetModal : null} onClose={() => setAssetModal(null)} onSubmit={saveAsset} />}
      {showImport && <HarImportModal onClose={() => setShowImport(false)} onSubmit={importHar} />}
      <AssetVariableizeDrawer
        asset={variableAsset}
        environments={environments.items}
        environmentId={variableEnvironmentId}
        preview={variablePreview}
        loading={variableLoading}
        onEnvironmentChange={(value) => { setVariableEnvironmentId(value); setVariablePreview(null); }}
        onPreview={previewVariableization}
        onApply={applyVariableization}
        onClose={closeVariableization}
      />      <MaintenanceTaskDrawer task={selectedTask} onClose={() => setSelectedTask(null)} onRepair={openRepair} onStatus={updateTaskStatus} onReanalyze={reanalyzeTask} />
      <RepairDrawer task={repairTask} onClose={() => setRepairTask(null)} onApply={applyRepair} />
    </div>
  );
}
