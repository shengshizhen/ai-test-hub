import { useEffect, useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { Drawer, Field, Modal, MethodTag, StatusTag, JsonView, Empty } from "./ApiCenterUI.jsx";

const METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"];

export default function OperationsPage() {
  const { pid, notify } = useApiCenter();
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [q, setQ] = useState({ search: "", method: "", domain: "", page: 1, page_size: 50 });
  const [domains, setDomains] = useState([]);
  const [envs, setEnvs] = useState([]);
  const [vsets, setVsets] = useState([]);
  const [selected, setSelected] = useState(new Set());
  const [edit, setEdit] = useState(null);
  const [run, setRun] = useState(null); // {oid}
  const [batch, setBatch] = useState(false);
  const [opHist, setOpHist] = useState(null); // {oid}
  const [opRef, setOpRef] = useState(null); // {oid}
  const fileRef = useRef(null);
  const nav = useNavigate();

  async function load() {
    if (!pid) return;
    try {
      const r = await apicenter.listOperations(pid, q);
      setItems(r.items || []); setTotal(r.total || 0);
      setDomains(await apicenter.domains(pid));
      setEnvs(await apicenter.listEnvironments(pid));
      setVsets(await apicenter.listVariableSets(pid));
    } catch (e) { notify(e.message, "err"); }
  }
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [pid, q]);

  function toggle(id) {
    setSelected((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; });
  }

  async function del(id) {
    if (!window.confirm("确认删除该接口？")) return;
    try { await apicenter.deleteOperation(pid, id); notify("已删除"); load(); }
    catch (e) { notify(e.message, "err"); }
  }

  async function ingest(file) {
    try { const r = await apicenter.ingestSpec(pid, file); notify(`摄取完成：${r.message}`); load(); }
    catch (e) { notify(e.message, "err"); }
  }

  async function doBatch(env, vs) {
    try {
      const ex = await apicenter.batchExecuteOperations(pid, [...selected], env || null, vs || null);
      notify(`批量执行已提交，结果 #${ex.id}`); setBatch(false); setSelected(new Set());
      window.open(`#/apicenter/runs`, "_self");
    } catch (e) { notify(e.message, "err"); }
  }

  if (!pid) return <Empty>请先选择或创建一个项目。</Empty>;

  return (
    <div>
      <div className="ac-topbar">
        <div><div className="ac-title">接口契约</div>
          <div className="ac-sub">共 {total} 个接口 · 支持手工录入与 Swagger 摄取</div></div>
        <div className="ac-spacer" />
        <button className="ac-btn" onClick={() => fileRef.current?.click()}>⇪ 摄取 Swagger</button>
        <button className="ac-btn" onClick={() => setEdit({ method: "GET", raw_path: "/", summary: "", domain: "", auth: "", params: [], headers: [], request_body: {}, source: "manual" })}>＋ 新建接口</button>
        <input ref={fileRef} type="file" accept=".json,.yaml,.yml" style={{ display: "none" }}
          onChange={(e) => e.target.files[0] && ingest(e.target.files[0])} />
      </div>

      <div className="ac-toolbar">
        <input className="ac-input ac-search" placeholder="搜索摘要 / 路径…" value={q.search}
          onChange={(e) => setQ({ ...q, search: e.target.value, page: 1 })} />
        {METHODS.map((m) => (
          <span key={m} className={`ac-chip ${q.method === m ? "on" : ""}`} onClick={() => setQ({ ...q, method: q.method === m ? "" : m, page: 1 })}>{m}</span>
        ))}
        <select className="ac-select" style={{ width: 160 }} value={q.domain} onChange={(e) => setQ({ ...q, domain: e.target.value, page: 1 })}>
          <option value="">全部域</option>
          {domains.map((d) => <option key={d.domain} value={d.domain}>{d.domain} ({d.count})</option>)}
        </select>
        {selected.size > 0 && (
          <button className="ac-btn primary" onClick={() => setBatch(true)}>▶ 批量执行 ({selected.size})</button>
        )}
      </div>

      <div className="ac-card">
        <table className="ac-table">
          <thead><tr>
            <th style={{ width: 36 }}></th><th>方法</th><th>路径</th><th>摘要</th><th>域</th><th>鉴权</th><th>操作</th>
          </tr></thead>
          <tbody>
            {items.length === 0 && <tr><td colSpan={7}><Empty>暂无接口，点击「新建接口」或「摄取 Swagger」。</Empty></td></tr>}
            {items.map((o) => (
              <tr key={o.id} className={selected.has(o.id) ? "sel" : ""}>
                <td><input type="checkbox" className="ac-check" checked={selected.has(o.id)} onChange={() => toggle(o.id)} /></td>
                <td><MethodTag m={o.method} /></td>
                <td className="ac-mono">{o.raw_path}</td>
                <td>{o.summary || <span className="ac-muted">—</span>}</td>
                <td>{o.domain || <span className="ac-muted">—</span>}</td>
                <td>{o.auth || <span className="ac-muted">—</span>}</td>
                <td className="ac-row ac-actions" style={{ justifyContent: "flex-end" }}>
                  <button className="ac-btn sm primary" onClick={() => setRun({ oid: o.id })}>运行</button>
                  <button className="ac-linkbtn" onClick={() => setOpHist({ oid: o.id })}>运行历史</button>
                  <button className="ac-linkbtn" onClick={() => setOpRef({ oid: o.id })}>关联</button>
                  <button className="ac-linkbtn ghost" onClick={() => setEdit(o)}>编辑</button>
                  <button className="ac-linkbtn danger" onClick={() => del(o.id)}>删除</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {edit && <OpEditDrawer pid={pid} data={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); }} notify={notify} envs={envs} vsets={vsets} />}
      {run && <OpRunDrawer pid={pid} oid={run.oid} onClose={() => setRun(null)} envs={envs} vsets={vsets} />}
      {opHist && <OpHistoryDrawer pid={pid} oid={opHist.oid} onClose={() => setOpHist(null)} />}
      {opRef && <OpRefDrawer pid={pid} oid={opRef.oid} onClose={() => setOpRef(null)} nav={nav} />}
      {batch && <BatchModal envs={envs} vsets={vsets} onClose={() => setBatch(false)} onGo={doBatch} />}
    </div>
  );
}

function OpEditDrawer({ pid, data, onClose, onSaved, notify, envs, vsets }) {
  const [d, setD] = useState(data);
  const isNew = !d.id;
  async function save() {
    try {
      if (isNew) await apicenter.createOperation(pid, d);
      else await apicenter.updateOperation(pid, d.id, d);
      notify(isNew ? "已创建接口" : "已保存");
      onSaved();
    } catch (e) { notify(e.message, "err"); }
  }
  return (
    <Drawer title={isNew ? "新建接口" : "编辑接口"} onClose={onClose}>
      <div className="ac-inline">
        <Field label="方法"><select className="ac-select" value={d.method} onChange={(e) => setD({ ...d, method: e.target.value })}>
          {METHODS.map((m) => <option key={m}>{m}</option>)}</select></Field>
        <Field label="路径"><input className="ac-input ac-mono" value={d.raw_path} onChange={(e) => setD({ ...d, raw_path: e.target.value })} /></Field>
      </div>
      <div className="ac-inline">
        <Field label="摘要"><input className="ac-input" value={d.summary || ""} onChange={(e) => setD({ ...d, summary: e.target.value })} /></Field>
        <Field label="业务域"><input className="ac-input" value={d.domain || ""} onChange={(e) => setD({ ...d, domain: e.target.value })} /></Field>
      </div>
      <Field label="鉴权方案"><input className="ac-input" value={d.auth || ""} onChange={(e) => setD({ ...d, auth: e.target.value })} tip="如 bearer / token；非空时运行自动注入 Authorization" /></Field>
      <Field label="请求头（JSON 数组）"><textarea className="ac-textarea ac-mono" value={JSON.stringify(d.headers || [], null, 2)}
        onChange={(e) => { try { setD({ ...d, headers: JSON.parse(e.target.value) }); } catch {} }} /></Field>
      <Field label="请求体 Schema（JSON）"><textarea className="ac-textarea ac-mono" value={JSON.stringify(d.request_body || {}, null, 2)}
        onChange={(e) => { try { setD({ ...d, request_body: JSON.parse(e.target.value) }); } catch {} }} /></Field>
      <div className="ac-row">
        <button className="ac-btn primary" onClick={save}>保存</button>
        <button className="ac-btn ghost" onClick={onClose}>取消</button>
      </div>
    </Drawer>
  );
}

function OpRunDrawer({ pid, oid, onClose, envs, vsets }) {
  const [env, setEnv] = useState(envs[0]?.id || "");
  const [vs, setVs] = useState(vsets[0]?.id || "");
  const [body, setBody] = useState("{}");
  const [assertions, setAssertions] = useState("[]");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  async function run() {
    setBusy(true);
    try {
      let b = null, a = [];
      try { b = body ? JSON.parse(body) : null; } catch { b = null; }
      try { a = JSON.parse(assertions); } catch { a = []; }
      const ex = await apicenter.executeOperation(pid, oid, {
        environment_id: env || null, variable_set_id: vs || null,
        overrides: { body: b, assertions: a },
      });
      setRes(ex);
    } catch (e) { setRes({ error: e.message }); }
    finally { setBusy(false); }
  }
  return (
    <Drawer title="运行接口" onClose={onClose} wide>
      <div className="ac-inline">
        <Field label="环境"><select className="ac-select" value={env} onChange={(e) => setEnv(e.target.value)}>
          <option value="">（无，仅构造 URL）</option>{envs.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select></Field>
        <Field label="变量集"><select className="ac-select" value={vs} onChange={(e) => setVs(e.target.value)}>
          <option value="">（无）</option>{vsets.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select></Field>
      </div>
      <Field label="请求体（JSON，支持 {{变量}}）"><textarea className="ac-textarea ac-mono" value={body} onChange={(e) => setBody(e.target.value)} /></Field>
      <Field label="断言（JSON 数组，可选）" tip='例：[{"target":"status","op":"lt","expect":400}]'><textarea className="ac-textarea ac-mono" value={assertions}
        onChange={(e) => setAssertions(e.target.value)} /></Field>
      <div className="ac-row">
        <button className="ac-btn primary" disabled={busy} onClick={run}>{busy ? "运行中…" : "▶ 运行"}</button>
        <span className="ac-tip">变量来自变量集 + 环境密钥 + 登录令牌</span>
      </div>
      {res && (
        <div className="ac-section">
          {res.error ? <div className="ac-status ac-status-error" style={{ padding: 10 }}>{res.error}</div> : (
            <>
              <div className="ac-kv"><span>状态</span><span className="v">{res.status}</span></div>
              {res.steps?.[0] && <>
                <div className="ac-kv"><span>步骤结果</span><StatusTag s={res.steps[0].status} /></div>
                <Field label="请求"><JsonView data={res.steps[0].request} /></Field>
                <Field label="响应"><JsonView data={res.steps[0].response} /></Field>
                <Field label="断言"><JsonView data={res.steps[0].assertions_result} /></Field>
              </>}
            </>
          )}
        </div>
      )}
    </Drawer>
  );
}

function BatchModal({ envs, vsets, onClose, onGo }) {
  const [env, setEnv] = useState(envs[0]?.id || "");
  const [vs, setVs] = useState(vsets[0]?.id || "");
  return (
    <Modal title="批量执行接口" onClose={onClose}>
      <Field label="环境"><select className="ac-select" value={env} onChange={(e) => setEnv(e.target.value)}>
        <option value="">（无）</option>{envs.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select></Field>
      <Field label="变量集"><select className="ac-select" value={vs} onChange={(e) => setVs(e.target.value)}>
        <option value="">（无）</option>{vsets.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select></Field>
      <div className="ac-row">
        <button className="ac-btn primary" onClick={() => onGo(env || null, vs || null)}>执行</button>
        <button className="ac-btn ghost" onClick={onClose}>取消</button>
      </div>
    </Modal>
  );
}

function OpHistoryDrawer({ pid, oid, onClose }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    apicenter.operationRuns(pid, oid).then(setItems).catch(() => setItems([])).finally(() => setLoading(false));
  }, [pid, oid]);
  return (
    <Drawer title="运行历史" onClose={onClose}>
      {loading ? <div className="ac-muted">加载中…</div> :
        items.length === 0 ? <Empty>该接口暂无运行记录。</Empty> : (
          <div className="ac-card">
            <table className="ac-table">
              <thead><tr><th>执行 ID</th><th>状态</th><th>通过/失败</th><th>时间</th></tr></thead>
              <tbody>
                {items.map((e) => (
                  <tr key={e.id}>
                    <td className="ac-mono">#{e.id}</td>
                    <td><StatusTag s={e.status} /></td>
                    <td>{e.stats?.passed ?? 0} / {e.stats?.failed ?? 0}</td>
                    <td className="ac-muted">{new Date(e.started_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
    </Drawer>
  );
}

function OpRefDrawer({ pid, oid, onClose, nav }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    apicenter.operationScenarios(pid, oid).then(setItems).catch(() => setItems([])).finally(() => setLoading(false));
  }, [pid, oid]);
  return (
    <Drawer title="关联场景" onClose={onClose}>
      {loading ? <div className="ac-muted">加载中…</div> :
        items.length === 0 ? <Empty>暂无场景引用该接口。</Empty> : (
          <div className="ac-card">
            <table className="ac-table">
              <thead><tr><th>场景 ID</th><th>名称</th><th>状态</th><th>步骤</th><th>操作</th></tr></thead>
              <tbody>
                {items.map((s) => (
                  <tr key={s.id}>
                    <td className="ac-mono">#{s.id}</td>
                    <td>{s.name}</td>
                    <td><StatusTag s={s.status} /></td>
                    <td>{s.step_count}</td>
                    <td className="ac-row" style={{ justifyContent: "flex-end" }}>
                      <button className="ac-linkbtn" onClick={() => { onClose(); nav(`/apicenter/scenarios/${s.id}`); }}>打开</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
    </Drawer>
  );
}
