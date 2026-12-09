import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { StatCard, StatusTag, MethodTag, Empty } from "./ApiCenterUI.jsx";

export default function DashboardPage() {
  const { pid, notify } = useApiCenter();
  const nav = useNavigate();
  const [digest, setDigest] = useState(null);
  const [runs, setRuns] = useState([]);
  const [cov, setCov] = useState(null);

  useEffect(() => {
    if (!pid) return;
    (async () => {
      try {
        const [d, r, c] = await Promise.all([
          apicenter.digest(pid),
          apicenter.listRuns(pid, { limit: 8 }),
          apicenter.coverage(pid),
        ]);
        setDigest(d); setRuns(r || []); setCov(c);
      } catch (e) { notify(e.message, "err"); }
    })();
  }, [pid]);

  if (!pid) {
    return <Empty>请先在右上角选择或到「项目」页创建一个接口中心项目。</Empty>;
  }

  const stats = digest ? [
    { num: digest.operations, label: "接口契约" },
    { num: digest.scenarios, label: "场景总数" },
    { num: digest.active_scenarios, label: "活跃场景" },
    { num: digest.environments, label: "环境" },
    { num: digest.variable_sets, label: "变量集" },
    { num: digest.datasets, label: "数据集" },
  ] : [];

  return (
    <div>
      <div className="ac-topbar">
        <div>
          <div className="ac-title">仪表盘</div>
          <div className="ac-sub">接口平台的全部能力已迁移至测试中心 · 实时概览</div>
        </div>
      </div>

      <div className="ac-stats ac-section">
        {stats.map((s) => <StatCard key={s.label} num={s.num} label={s.label} />)}
      </div>

      <div className="ac-flex ac-section" style={{ alignItems: "stretch" }}>
        <div className="ac-card" style={{ flex: 2 }}>
          <div className="ac-card-h"><span className="bar" /><h3>契约覆盖率</h3></div>
          {cov && (
            <div>
              <div className="ac-row" style={{ justifyContent: "space-between" }}>
                <span className="ac-sub">已覆盖 {cov.covered_operations} / {cov.operations_total} 接口</span>
                <span className="ac-cyan" style={{ fontWeight: 800 }}>{cov.coverage_pct}%</span>
              </div>
              <div className="ac-progress" style={{ marginTop: 10 }}>
                <i style={{ width: `${cov.coverage_pct}%` }} />
              </div>
              <div className="ac-tip" style={{ marginTop: 8 }}>
                活跃场景 {cov.scenarios_active} 个 · 缺口 {cov.gaps.length} 个（详见覆盖率页）
              </div>
            </div>
          )}
        </div>
        <div className="ac-card" style={{ flex: 1 }}>
          <div className="ac-card-h"><span className="bar" /><h3>快速入口</h3></div>
          <div className="ac-stack">
            <button className="ac-btn primary" onClick={() => nav("/apicenter/operations")}>接口契约</button>
            <button className="ac-btn" onClick={() => nav("/apicenter/scenarios")}>场景编排</button>
            <button className="ac-btn" onClick={() => nav("/apicenter/runs")}>执行记录</button>
          </div>
        </div>
      </div>

      <div className="ac-card">
        <div className="ac-card-h"><span className="bar" /><h3>最近执行</h3></div>
        {runs.length === 0 ? <Empty>暂无执行记录，去运行一个接口或场景吧。</Empty> : (
          <table className="ac-table">
            <thead><tr><th>类型</th><th>名称</th><th>状态</th><th>通过/失败</th><th>时间</th></tr></thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id} style={{ cursor: "pointer" }} onClick={() => nav(`/apicenter/runs`)}>
                  <td><span className="ac-pill">{r.kind}</span></td>
                  <td>{r.label}</td>
                  <td><StatusTag s={r.status} /></td>
                  <td>{r.stats?.passed ?? 0} / {r.stats?.failed ?? 0}{(r.stats?.error ?? 0) ? ` (${r.stats.error} 错误)` : ""}</td>
                  <td className="ac-muted">{new Date(r.started_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
