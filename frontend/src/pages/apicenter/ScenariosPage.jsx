import { useEffect, useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { Drawer, Field, Modal, StatusTag, Empty } from "./ApiCenterUI.jsx";

export default function ScenariosPage() {
  const { pid, projects, notify } = useApiCenter();
  const nav = useNavigate();
  const [items, setItems] = useState([]);
  const [envs, setEnvs] = useState([]);
  const [vsets, setVsets] = useState([]);
  const [run, setRun] = useState(null);
  const [skeleton, setSkeleton] = useState(false);
  const [copyOf, setCopyOf] = useState(null);
  const fileRef = useRef(null);

  async function load() {
    if (!pid) return;
    try {
      setItems(await apicenter.listScenarios(pid));
      setEnvs(await apicenter.listEnvironments(pid));
      setVsets(await apicenter.listVariableSets(pid));
    } catch (e) { notify(e.message, "err"); }
  }
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [pid]);

  if (!pid) return <Empty>请先选择或创建一个项目。</Empty>;

  async function act(id, fn) { try { await fn(); notify("操作成功"); load(); } catch (e) { notify(e.message, "err"); } }
  async function del(id) { if (!window.confirm("确认删除场景？")) return; act(id, () => apicenter.deleteScenario(pid, id)); }
  async function exp(ids) {
    try {
      const data = await apicenter.exportScenarios(pid, ids);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob);
      a.download = "scenarios-bundle.json"; a.click();
    } catch (e) { notify(e.message, "err"); }
  }
  async function imp(file) {
    try {
      const text = await file.text();
      const bundle = JSON.parse(text);
      const r = await apicenter.importScenarios(pid, bundle, true);
      notify(`导入成功：${JSON.stringify(r)}`); load();
    } catch (e) { notify(e.message, "err"); }
  }

  return (
    <div>
      <div className="ac-topbar">
        <div><div className="ac-title">场景</div>
          <div className="ac-sub">编排多接口执行流 · 支持草稿→评审→纳入回归</div></div>
        <div className="ac-spacer" />
        <button className="ac-btn" onClick={() => nav("/apicenter/scenarios/new")}>＋ 新建场景</button>
        <button className="ac-btn" onClick={() => setSkeleton(true)}>⚙ 生成骨架</button>
        <button className="ac-btn" onClick={() => fileRef.current?.click()}>⇪ 导入</button>
      </div>

      <div className="ac-card">
        <table className="ac-table">
          <thead><tr><th>场景ID</th><th>名称</th><th>状态</th><th>步骤</th><th>更新</th><th>操作</th></tr></thead>
          <tbody>
            {items.length === 0 && <tr><td colSpan={6}><Empty>暂无场景。</Empty></td></tr>}
            {items.map((s) => (
              <tr key={s.id} style={{ cursor: "pointer" }} onClick={() => nav(`/apicenter/scenarios/${s.id}`)}>
                <td className="ac-mono">#{s.id}</td>
                <td>{s.name}</td>
                <td><StatusTag s={s.status} /></td>
                <td>{s.step_count}</td>
                <td className="ac-muted">{new Date(s.created_at).toLocaleString()}</td>
                <td className="ac-row ac-actions" style={{ justifyContent: "flex-end" }} onClick={(e) => e.stopPropagation()}>
                  <button className="ac-btn sm primary" onClick={() => setRun({ sid: s.id })}>运行</button>
                  {s.status === "draft" && <button className="ac-linkbtn" onClick={() => act(s.id, () => apicenter.reviewScenario(pid, s.id))}>评审</button>}
                  {s.status === "reviewed" && <button className="ac-linkbtn" onClick={() => act(s.id, () => apicenter.activateScenario(pid, s.id))}>激活</button>}
                  {s.status !== "draft" && <button className="ac-linkbtn" onClick={() => act(s.id, () => apicenter.revertScenario(pid, s.id))}>退回</button>}
                  <button className="ac-linkbtn ghost" onClick={() => nav(`/apicenter/scenarios/${s.id}`)}>编辑</button>
                  <button className="ac-linkbtn ghost" onClick={() => setCopyOf(s.id)}>复制</button>
                  <button className="ac-linkbtn danger" onClick={() => del(s.id)}>删除</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {run && <RunModal pid={pid} sid={run.sid} envs={envs} vsets={vsets} onClose={() => setRun(null)} notify={notify} nav={nav} />}
      {skeleton && <SkeletonModal pid={pid} onClose={() => setSkeleton(false)} notify={notify} onDone={load} />}
      {copyOf && <CopyModal pid={pid} sid={copyOf} projects={projects} onClose={() => setCopyOf(null)} notify={notify} onDone={load} />}
      <input ref={fileRef} type="file" accept=".json" style={{ display: "none" }} onChange={(e) => e.target.files[0] && imp(e.target.files[0])} />
    </div>
  );
}

function RunModal({ pid, sid, envs, vsets, onClose, notify, nav }) {
  const [env, setEnv] = useState(envs[0]?.id || "");
  const [vs, setVs] = useState(vsets[0]?.id || "");
  const [busy, setBusy] = useState(false);
  async function run() {
    setBusy(true);
    try {
      const ex = await apicenter.runScenario(pid, sid, { environment_id: env || null, variable_set_id: vs || null });
      notify(`运行完成 #${ex.id}：${ex.status}`); onClose(); nav("/apicenter/runs");
    } catch (e) { notify(e.message, "err"); }
    finally { setBusy(false); }
  }
  return (
    <Modal title="运行场景" onClose={onClose}>
      <Field label="环境"><select className="ac-select" value={env} onChange={(e) => setEnv(e.target.value)}>
        <option value="">（无）</option>{envs.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select></Field>
      <Field label="变量集"><select className="ac-select" value={vs} onChange={(e) => setVs(e.target.value)}>
        <option value="">（无）</option>{vsets.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select></Field>
      <div className="ac-row">
        <button className="ac-btn primary" disabled={busy} onClick={run}>{busy ? "运行中…" : "▶ 运行"}</button>
        <button className="ac-btn ghost" onClick={onClose}>取消</button>
      </div>
    </Modal>
  );
}

function SkeletonModal({ pid, onClose, notify, onDone }) {
  const [domain, setDomain] = useState("");
  async function go() {
    try { const s = await apicenter.generateSkeleton(pid, domain || null); notify(`已生成骨架场景 #${s.id}`); onDone(); onClose(); }
    catch (e) { notify(e.message, "err"); }
  }
  return (
    <Modal title="生成骨架场景" onClose={onClose}>
      <Field label="业务域（可选，留空取全部）"><input className="ac-input" value={domain} onChange={(e) => setDomain(e.target.value)} /></Field>
      <div className="ac-tip">将按接口契约自动生成一个草稿场景，每个接口作为一个步骤。</div>
      <div className="ac-row">
        <button className="ac-btn primary" onClick={go}>生成</button>
        <button className="ac-btn ghost" onClick={onClose}>取消</button>
      </div>
    </Modal>
  );
}

function CopyModal({ pid, sid, projects, onClose, notify, onDone }) {
  const [target, setTarget] = useState(pid);
  async function go() {
    try { await apicenter.copyScenario(pid, sid, target); notify("已复制"); onDone(); onClose(); }
    catch (e) { notify(e.message, "err"); }
  }
  return (
    <Modal title="复制场景" onClose={onClose}>
      <Field label="目标项目"><select className="ac-select" value={target} onChange={(e) => setTarget(e.target.value)}>
        {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></Field>
      <div className="ac-row">
        <button className="ac-btn primary" onClick={go}>复制</button>
        <button className="ac-btn ghost" onClick={onClose}>取消</button>
      </div>
    </Modal>
  );
}
