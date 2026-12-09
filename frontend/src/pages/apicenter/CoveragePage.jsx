import { useEffect, useState } from "react";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { MethodTag, Empty } from "./ApiCenterUI.jsx";

export default function CoveragePage() {
  const { pid, notify } = useApiCenter();
  const [cov, setCov] = useState(null);
  const [domains, setDomains] = useState([]);
  useEffect(() => {
    if (!pid) return;
    (async () => {
      try { setCov(await apicenter.coverage(pid)); setDomains(await apicenter.domains(pid)); }
      catch (e) { notify(e.message, "err"); }
    })();
  }, [pid]);
  if (!pid) return <Empty>请先选择或创建一个项目。</Empty>;
  if (!cov) return <div className="ac-card">加载中…</div>;

  return (
    <div>
      <div className="ac-topbar">
        <div><div className="ac-title">覆盖率</div>
          <div className="ac-sub">活跃场景覆盖的接口 / 全量契约接口（双分母）</div></div>
      </div>
      <div className="ac-stats ac-section">
        <div className="ac-stat"><div className="num">{cov.operations_total}</div><div className="lbl">接口总数</div></div>
        <div className="ac-stat"><div className="num">{cov.scenarios_active}</div><div className="lbl">活跃场景</div></div>
        <div className="ac-stat"><div className="num">{cov.covered_operations}</div><div className="lbl">已覆盖</div></div>
        <div className="ac-stat"><div className="num">{cov.coverage_pct}%</div><div className="lbl">覆盖率</div></div>
      </div>

      <div className="ac-flex ac-section" style={{ alignItems: "stretch" }}>
        <div className="ac-card" style={{ flex: 1 }}>
          <div className="ac-card-h"><span className="bar" /><h3>业务域分布</h3></div>
          {domains.length === 0 ? <Empty>暂无接口。</Empty> : domains.map((d) => (
            <div key={d.domain} className="ac-line"><span>{d.domain}</span><span className="ac-spacer" /><span className="ac-pill">{d.count}</span></div>
          ))}
        </div>
        <div className="ac-card" style={{ flex: 2 }}>
          <div className="ac-card-h"><span className="bar" /><h3>契约缺口（{cov.gaps.length}）</h3></div>
          {cov.gaps.length === 0 ? <div className="ac-muted">所有接口均已被活跃场景覆盖 🎉</div> : (
            <table className="ac-table">
              <thead><tr><th>方法</th><th>路径</th><th>摘要</th><th>域</th></tr></thead>
              <tbody>
                {cov.gaps.map((g) => (
                  <tr key={g.id}><td><MethodTag m={g.method} /></td><td className="ac-mono">{g.raw_path}</td>
                    <td>{g.summary || "—"}</td><td>{g.domain}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
