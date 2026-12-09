import { useEffect, useState } from "react";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { Drawer, Field, StatusTag, MethodTag, JsonView, Empty } from "./ApiCenterUI.jsx";

export default function RunsPage() {
  const { pid, notify } = useApiCenter();
  const [tab, setTab] = useState("runs");
  if (!pid) return <Empty>请先选择或创建一个项目。</Empty>;
  return (
    <div>
      <div className="ac-topbar">
        <div className="ac-row" style={{ gap: 8 }}>
          <button className={`ac-chip ${tab === "runs" ? "on" : ""}`} onClick={() => setTab("runs")}>执行记录</button>
          <button className={`ac-chip ${tab === "tasks" ? "on" : ""}`} onClick={() => setTab("tasks")}>回归任务</button>
        </div>
        <div className="ac-spacer" />
      </div>
      {tab === "runs" ? <RunsTab pid={pid} notify={notify} /> : <TasksTab pid={pid} notify={notify} />}
    </div>
  );
}

function RunsTab({ pid, notify }) {
  const [items, setItems] = useState([]);
  const [filter, setFilter] = useState({ kind: "", status: "" });
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  async function load() { try { setItems(await apicenter.listRuns(pid, filter)); } catch (e) { notify(e.message, "err"); } }
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [pid, filter]);
  async function del(id) { if (!window.confirm("确认删除执行记录？")) return; try { await apicenter.deleteRun(pid, id); notify("已删除"); load(); } catch (e) { notify(e.message, "err"); } }
  async function openDetail(id) {
    setDetailLoading(true); setDetail(null);
    try { setDetail(await apicenter.getRun(pid, id)); }
    catch (e) { notify(e.message, "err"); }
    finally { setDetailLoading(false); }
  }
  return (
    <div>
      {detail ? (
        <RunDetail detail={detail} onBack={() => setDetail(null)} onDeleted={() => { setDetail(null); load(); }} onDelete={async () => { if (window.confirm("确认删除该执行记录？")) { await apicenter.deleteRun(pid, detail.id); notify("已删除"); setDetail(null); load(); } }} />
      ) : (
        <div>
          <div className="ac-toolbar">
            <span className="ac-chip">全部</span>
            {["operation", "scenario", "batch", "task"].map((k) => (
              <span key={k} className={`ac-chip ${filter.kind === k ? "on" : ""}`} onClick={() => setFilter({ ...filter, kind: filter.kind === k ? "" : k })}>{k}</span>
            ))}
          </div>
          <div className="ac-card">
            <table className="ac-table">
              <thead><tr><th>ID</th><th>类型</th><th>名称</th><th>状态</th><th>通过/失败</th><th>时间</th><th>操作</th></tr></thead>
              <tbody>
                {items.length === 0 && <tr><td colSpan={7}><Empty>暂无执行记录。</Empty></td></tr>}
                {items.map((r) => (
                  <tr key={r.id} style={{ cursor: "pointer" }} onClick={() => openDetail(r.id)}>
                    <td className="ac-mono">{r.id}</td>
                    <td><span className="ac-pill">{r.kind}</span></td>
                    <td>{r.label}</td>
                    <td><StatusTag s={r.status} /></td>
                    <td>{r.stats?.passed ?? 0} / {r.stats?.failed ?? 0}{(r.stats?.error ?? 0) ? ` (${r.stats.error})` : ""}</td>
                    <td className="ac-muted">{new Date(r.started_at).toLocaleString()}</td>
                    <td className="ac-row ac-actions" style={{ justifyContent: "flex-end" }} onClick={(e) => e.stopPropagation()}>
                      <button className="ac-linkbtn" onClick={() => openDetail(r.id)}>查看</button>
                      <button className="ac-linkbtn danger" onClick={() => del(r.id)}>删除</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {detailLoading && <div className="ac-muted" style={{ padding: 12 }}>加载执行详情…</div>}
    </div>
  );
}

function RunDetail({ detail, onBack, onDelete }) {
  const stats = detail.stats || {};
  const steps = detail.steps || [];
  return (
    <div>
      <div className="ac-topbar">
        <button className="ac-btn" onClick={onBack}>← 返回</button>
        <div className="ac-title" style={{ margin: 0 }}>执行 #{detail.id} · {detail.label}</div>
        <div className="ac-spacer" />
        <button className="ac-linkbtn danger" onClick={onDelete}>删除</button>
      </div>

      <div className="ac-card" style={{ marginBottom: 14 }}>
        <div className="ac-row ac-summary">
          <div className="ac-stat"><div className="num">{stats.passed ?? 0}</div><div className="lbl">通过</div></div>
          <div className="ac-stat"><div className="num" style={{ color: "var(--error)" }}>{stats.failed ?? 0}</div><div className="lbl">失败</div></div>
          <div className="ac-stat"><div className="num" style={{ color: "var(--warning)" }}>{stats.skipped ?? 0}</div><div className="lbl">跳过</div></div>
          <div className="ac-stat"><div className="num" style={{ color: "var(--primary)" }}>{stats.error ?? 0}</div><div className="lbl">错误</div></div>
        </div>
        <div className="ac-kv" style={{ marginTop: 12 }}>
          <span>状态</span><span className="v"><StatusTag s={detail.status} /></span>
          <span>类型</span><span className="v">{detail.kind}</span>
          <span>环境</span><span className="v">{detail.environment_id ?? "—"}</span>
          <span>变量集</span><span className="v">{detail.variable_set_id ?? "—"}</span>
          <span>开始时间</span><span className="v">{new Date(detail.started_at).toLocaleString()}</span>
          {detail.finished_at && <><span>结束时间</span><span className="v">{new Date(detail.finished_at).toLocaleString()}</span></>}
        </div>
      </div>

      <div className="ac-card">
        <div className="ac-card-h"><span className="bar" /><h3>步骤（{steps.length}）</h3></div>
        {steps.length === 0 && <Empty>该执行无步骤记录。</Empty>}
        <div className="ac-steplist">
          {steps.map((s, i) => (
            <StepBlock key={i} s={s} idx={i} />
          ))}
        </div>
      </div>
    </div>
  );
}

function StepBlock({ s, idx }) {
  const [open, setOpen] = useState(false);
  const req = s.request || {};
  const method = req.method;
  const url = req.url || req.path;
  return (
    <div className={`ac-stepblock ${s.status}${open ? " open" : ""}`}>
      <div className="ac-stepblock-h" onClick={() => setOpen(!open)}>
        <span className="ac-step-chev">{open ? "▾" : "▸"}</span>
        <span className="ac-step-seq">#{idx + 1}</span>
        {method && <MethodTag m={method} />}
        {url && <span className="ac-mono" style={{ fontSize: 12 }}>{url}</span>}
        <span className="ac-step-name">{s.name}</span>
        <StatusTag s={s.status} />
        {s.duration_ms != null && <span className="ac-muted">{s.duration_ms}ms</span>}
        {s.status === "skipped" && <span className="ac-muted">（跳过）</span>}
      </div>
      {s.error && <div className="ac-status ac-status-error" style={{ padding: 8, marginTop: 8 }}>{s.error}</div>}
      {open && (
        <div className="ac-stepblock-body">
          {s.request && Object.keys(s.request).length > 0 && (
            <Field label="请求"><JsonView data={s.request} dark /></Field>
          )}
          {s.response && Object.keys(s.response).length > 0 && (
            <Field label="响应"><JsonView data={s.response} dark /></Field>
          )}
          <AssertionList ars={s.assertions_result} />
        </div>
      )}
    </div>
  );
}

function AssertionList({ ars }) {
  if (!ars || ars.length === 0) return null;
  return (
    <div style={{ marginTop: 8 }}>
      <div className="ac-tip" style={{ marginBottom: 6 }}>断言（{ars.filter((a) => a.passed).length}/{ars.length} 通过）</div>
      <div className="ac-assertlist">
        {ars.map((a, i) => (
          <div key={i} className={`ac-assert ${a.passed ? "pass" : "fail"}`}>
            <span className="mk">{a.passed ? "✓" : "✗"}</span>
            <span className="mono">{a.path || a.target}</span>
            <span className="op">{a.op}</span>
            <span className="vals">期望 {fmt(a.expect)}{a.actual !== undefined ? ` / 实际 ${fmt(a.actual)}` : ""}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

const fmt = (v) => (typeof v === "object" ? JSON.stringify(v) : String(v));

function TasksTab({ pid, notify }) {
  const [items, setItems] = useState([]);
  const [scenarios, setScenarios] = useState([]);
  const [envs, setEnvs] = useState([]);
  const [vsets, setVs] = useState([]);
  const [create, setCreate] = useState(null);
  const [report, setReport] = useState(null);
  async function load() { try { const [t, s, e, v] = await Promise.all([apicenter.listTasks(pid), apicenter.listScenarios(pid), apicenter.listEnvironments(pid), apicenter.listVariableSets(pid)]); setItems(t); setScenarios(s); setEnvs(e); setVs(v); } catch (e) { notify(e.message, "err"); } }
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [pid]);
  async function del(id) { if (!window.confirm("确认删除任务？")) return; try { await apicenter.deleteTask(pid, id); notify("已删除"); load(); } catch (e) { notify(e.message, "err"); } }
  return (
    <div>
      <div className="ac-toolbar">
        <button className="ac-btn primary" onClick={() => setCreate({ name: "", environment_id: envs[0]?.id || null, variable_set_id: vsets[0]?.id || null, targets: [] })}>＋ 新建回归任务</button>
      </div>
      <div className="ac-card">
        <table className="ac-table">
          <thead><tr><th>名称</th><th>环境</th><th>状态</th><th>统计</th><th>操作</th></tr></thead>
          <tbody>
            {items.length === 0 && <tr><td colSpan={5}><Empty>暂无任务，把多个场景打包成回归任务。</Empty></td></tr>}
            {items.map((t) => (
              <tr key={t.id}>
                <td>{t.name}</td>
                <td>{t.environment_id || "—"}</td>
                <td><StatusTag s={t.status} /></td>
                <td className="ac-mono">{JSON.stringify(t.stats || {})}</td>
                <td className="ac-row ac-actions" style={{ justifyContent: "flex-end" }}>
                  <button className="ac-btn sm primary" onClick={async () => { await apicenter.runTask(pid, t.id); notify("已运行"); load(); }}>运行</button>
                  <button className="ac-btn sm" onClick={() => setReport({ tid: t.id })}>报告</button>
                  <button className="ac-linkbtn danger" onClick={() => del(t.id)}>删除</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {create && <TaskDrawer pid={pid} data={create} scenarios={scenarios} envs={envs} vsets={vsets} onClose={() => setCreate(null)} onSaved={() => { setCreate(null); load(); }} notify={notify} />}
      {report && <ReportDrawer pid={pid} tid={report.tid} onClose={() => setReport(null)} />}
    </div>
  );
}

function TaskDrawer({ pid, data, scenarios, envs, vsets, onClose, onSaved, notify }) {
  const [d, setD] = useState(data);
  async function save() {
    try { await apicenter.createTask(pid, d); notify("任务已创建"); onSaved(); }
    catch (e) { notify(e.message, "err"); }
  }
  function toggle(id) { setD({ ...d, targets: d.targets.includes(id) ? d.targets.filter((x) => x !== id) : [...d.targets, id] }); }
  return (
    <Drawer title="新建回归任务" onClose={onClose} wide>
      <Field label="名称"><input className="ac-input" value={d.name} onChange={(e) => setD({ ...d, name: e.target.value })} /></Field>
      <div className="ac-inline">
        <Field label="环境"><select className="ac-select" value={d.environment_id || ""} onChange={(e) => setD({ ...d, environment_id: e.target.value ? Number(e.target.value) : null })}>
          <option value="">（无）</option>{envs.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select></Field>
        <Field label="变量集"><select className="ac-select" value={d.variable_set_id || ""} onChange={(e) => setD({ ...d, variable_set_id: e.target.value ? Number(e.target.value) : null })}>
          <option value="">（无）</option>{vsets.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select></Field>
      </div>
      <Field label={`选择场景（已选 ${d.targets.length}）`}>
        <div style={{ maxHeight: 260, overflow: "auto", border: "1px solid var(--border)", borderRadius: 9, padding: 10 }}>
          {scenarios.map((s) => (
            <label key={s.id} style={{ display: "flex", gap: 8, alignItems: "center", padding: 5 }}>
              <input type="checkbox" className="ac-check" checked={d.targets.includes(s.id)} onChange={() => toggle(s.id)} />
              {s.name} <span className="ac-muted">（{s.status}）</span>
            </label>
          ))}
        </div>
      </Field>
      <div className="ac-row">
        <button className="ac-btn primary" onClick={save}>创建</button>
        <button className="ac-btn ghost" onClick={onClose}>取消</button>
      </div>
    </Drawer>
  );
}

function ReportDrawer({ pid, tid, onClose }) {
  const [r, setR] = useState(null);
  useEffect(() => { apicenter.taskReport(pid, tid).then(setR).catch(() => setR({ failed: [] })); }, [pid, tid]);
  return (
    <Drawer title="任务报告" onClose={onClose}>
      {!r ? <div>加载中…</div> : (
        <>
          <div className="ac-kv"><span>任务</span><span className="v">{r.task?.name}</span></div>
          <div className="ac-kv"><span>状态</span><StatusTag s={r.task?.status} /></div>
          <div className="ac-kv"><span>统计</span><span className="v">{JSON.stringify(r.task?.stats)}</span></div>
          <div className="ac-card-h" style={{ marginTop: 14 }}><span className="bar" /><h3>异常接口（{r.failed?.length || 0}）</h3></div>
          {(r.failed || []).length === 0 ? <div className="ac-muted">无异常。</div> : r.failed.map((f, i) => (
            <div key={i} className="ac-card" style={{ marginBottom: 8, padding: 10 }}>
              <div className="ac-row" style={{ justifyContent: "space-between" }}><span>{f.name}</span><StatusTag s={f.status} /></div>
              {f.error && <div className="ac-tip">{f.error}</div>}
              <JsonView data={f.assertions} />
            </div>
          ))}
        </>
      )}
    </Drawer>
  );
}
