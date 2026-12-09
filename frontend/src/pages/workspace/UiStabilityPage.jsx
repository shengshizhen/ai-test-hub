import { useCallback, useEffect, useMemo, useState } from "react";
import { automationApi } from "../../api.js";
import { useProject } from "../../context/ProjectContext.jsx";

const windows = [7, 30, 90];
const categoryLabels = {
  locator_failure: "定位失败",
  assertion_failure: "断言失败",
  captcha_failure: "验证码失败",
  timeout_failure: "超时失败",
  browser_environment: "浏览器/环境",
  plan_script_failure: "计划/脚本",
  other: "其他",
};

function HealthPill({ score }) {
  const value = Number(score || 0);
  const label = value >= 80 ? "健康" : value >= 60 ? "风险" : "高风险";
  return <span className={`ui-stability-pill ${value >= 80 ? "healthy" : value >= 60 ? "risk" : "critical"}`}>{label} {value}</span>;
}

function HealthTable({ title, columns, rows, empty }) {
  return (
    <section className="card ui-stability-card">
      <div className="ui-stability-card-heading"><h3>{title}</h3><span>{rows.length} 项</span></div>
      {!rows.length ? <div className="automation-empty-row">{empty}</div> : (
        <div className="automation-table-wrap">
          <table className="automation-table ui-stability-table">
            <thead><tr>{columns.map((column) => <th key={column.key}>{column.title}</th>)}</tr></thead>
            <tbody>{rows.map((row, index) => <tr key={row.id || row.page_name || `${title}-${index}`}>{columns.map((column) => <td key={column.key} title={column.tooltip ? column.tooltip(row) : undefined}>{column.render ? column.render(row) : row[column.key] ?? "-"}</td>)}</tr>)}</tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function UiStabilityPage() {
  const { projectId } = useProject();
  const [days, setDays] = useState(30);
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (projectId == null) return;
    setLoading(true);
    setError("");
    try {
      setPayload(await automationApi.ui.getStability(projectId, days));
    } catch (err) {
      setError(err?.message || "稳定性数据加载失败");
    } finally {
      setLoading(false);
    }
  }, [days, projectId]);

  useEffect(() => { load(); }, [load]);

  const summary = payload?.summary || {};
  const trends = payload?.trends || [];
  const categories = payload?.failure_categories || [];
  const maxFailures = Math.max(1, ...categories.map((item) => Number(item.count || 0)));
  const recentTrends = useMemo(() => trends.filter((item) => item.run_total > 0).slice(-14), [trends]);

  return (
    <div className="page automation-page ui-stability-page">
      <div className="automation-page-header">
        <div><h2>稳定性看板</h2><p>从项目运行、失败、自愈和元素审核数据实时聚合稳定性指标。</p></div>
        <div className="automation-page-actions">
          <select value={days} onChange={(event) => setDays(Number(event.target.value))} aria-label="统计时间窗口">
            {windows.map((value) => <option key={value} value={value}>近 {value} 天</option>)}
          </select>
          <button type="button" className="btn btn-primary" onClick={load} disabled={loading}>{loading ? "刷新中…" : "刷新数据"}</button>
        </div>
      </div>

      {error && <div className="retry-state" role="alert">{error}</div>}
      <div className="stats-row automation-stats ui-stability-summary">
        <div className="stat-card"><div className="label">运行次数</div><div className="value">{summary.run_total ?? 0}</div><div className="sub">统计窗口内</div></div>
        <div className="stat-card"><div className="label">通过率</div><div className="value">{summary.pass_rate ?? 0}%</div><div className="sub">通过 {summary.passed ?? 0} / 失败 {summary.failed ?? 0}</div></div>
        <div className="stat-card"><div className="label">待审核</div><div className="value">{summary.pending_review ?? 0}</div><div className="sub">脚本与元素</div></div>
        <div className="stat-card"><div className="label">高频告警</div><div className="value">{summary.alert_count ?? 0}</div><div className="sub">低于健康阈值自动提示</div></div>
      </div>

      <div className="ui-stability-grid ui-stability-grid-top">
        <section className="card ui-stability-card"><div className="ui-stability-card-heading"><h3>运行趋势</h3><span>有运行的日期 {recentTrends.length}</span></div>{!recentTrends.length ? <div className="automation-empty-row">暂无运行数据</div> : <div className="ui-stability-trend">{recentTrends.map((item) => <div className="ui-stability-trend-row" key={item.date}><span>{item.date.slice(5)}</span><div className="ui-stability-bar"><i className="passed" style={{ width: `${item.pass_rate}%` }} /><i className="failed" style={{ width: `${100 - item.pass_rate}%` }} /></div><b>{item.run_total}</b><em>{item.pass_rate}%</em></div>)}</div>}</section>
        <section className="card ui-stability-card"><div className="ui-stability-card-heading"><h3>失败分类</h3><span>{summary.failed ?? 0} 次</span></div>{!categories.length ? <div className="automation-empty-row">暂无失败数据</div> : <div className="ui-stability-category-list">{categories.map((item) => <div className="ui-stability-category" key={item.category}><div><b>{categoryLabels[item.category] || item.category}</b><span>{item.count} 次 · {item.rate}%</span></div><div className="ui-stability-category-track"><i style={{ width: `${(item.count / maxFailures) * 100}%` }} /></div></div>)}</div>}</section>
      </div>

      <section className="card ui-stability-card"><div className="ui-stability-card-heading"><h3>稳定性告警</h3><span>阈值：健康度低于 80</span></div>{!(payload?.alerts || []).length ? <div className="automation-empty-row">暂无告警，当前项目运行稳定</div> : <div className="ui-stability-alert-list">{payload.alerts.map((alert, index) => <div className={`ui-stability-alert ${alert.level}`} key={`${alert.dimension}-${alert.identifier}-${index}`}><span className="ui-stability-alert-level">{alert.level === "critical" ? "高风险" : "风险"}</span><div><b>{alert.name}</b><p>{alert.reason}</p></div><strong>{alert.score}</strong></div>)}</div>}</section>

      <div className="ui-stability-grid">
        <HealthTable title="用例健康度" rows={payload?.case_health || []} empty="暂无用例运行数据" columns={[{ key: "name", title: "用例", tooltip: (row) => row.name }, { key: "run_total", title: "运行" }, { key: "failed", title: "失败" }, { key: "score", title: "健康度", render: (row) => <HealthPill score={row.score} /> }]} />
        <HealthTable title="页面健康度" rows={payload?.page_health || []} empty="暂无页面元素数据" columns={[{ key: "page_name", title: "页面", tooltip: (row) => row.page_url || row.page_name }, { key: "element_total", title: "元素" }, { key: "pending_review", title: "待审核" }, { key: "score", title: "健康度", render: (row) => <HealthPill score={row.score} /> }]} />
      </div>
      <HealthTable title="元素健康度" rows={payload?.element_health || []} empty="暂无元素数据" columns={[{ key: "name", title: "元素", tooltip: (row) => `${row.page_name} · ${row.selector}` }, { key: "page_name", title: "页面" }, { key: "selector_type", title: "定位类型" }, { key: "confidence_score", title: "置信度" }, { key: "review_status", title: "审核状态" }, { key: "score", title: "健康度", render: (row) => <HealthPill score={row.score} /> }]} />
    </div>
  );
}
