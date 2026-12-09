import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { Field, MethodTag, StatusTag, JsonView, Empty } from "./ApiCenterUI.jsx";

export default function ScenarioDetailPage() {
  const { sid } = useParams();
  const isNew = sid === "new";
  const { pid, notify } = useApiCenter();
  const nav = useNavigate();
  const [sc, setSc] = useState(null);
  const [ops, setOps] = useState([]);
  const [vsets, setVs] = useState([]);
  const [envs, setEnvs] = useState([]);
  const [editMode, setEditMode] = useState(isNew);
  const [running, setRunning] = useState(false);
  const [runEx, setRunEx] = useState(null);
  const [runEnv, setRunEnv] = useState("");
  const [runVs, setRunVs] = useState("");
  const [openSteps, setOpenSteps] = useState({});
  const [stepDetails, setStepDetails] = useState({}); // 按 order 缓存已展开步骤的完整定义
  const toggleStep = (i) => {
    const willOpen = !openSteps[i];
    setOpenSteps((m) => ({ ...m, [i]: willOpen }));
    if (willOpen && !editMode) {
      const st = sc.steps[i];
      if (st && stepDetails[st.order] === undefined) {
        apicenter.getStep(pid, sid, st.order)
          .then((d) => setStepDetails((m) => ({ ...m, [st.order]: d })))
          .catch(() => {});
      }
    }
  };
  const expandAll = async () => {
    if (editMode) { setOpenSteps(Object.fromEntries((sc.steps || []).map((_, i) => [i, true]))); return; }
    try {
      const full = await apicenter.getScenario(pid, sid, { full: 1 });
      const map = {};
      (full.steps || []).forEach((s) => { map[s.order] = s; });
      setStepDetails(map);
      setOpenSteps(Object.fromEntries((sc.steps || []).map((_, i) => [i, true])));
    } catch (err) { notify(err.message, "err"); }
  };
  const collapseAll = () => setOpenSteps({});
  const fmtDur = (ex) => (ex && ex.duration_ms != null ? `${ex.duration_ms}ms` : "—");

  useEffect(() => {
    if (!pid) return;
    (async () => {
      try {
        const [o, v, e] = await Promise.all([
          apicenter.listOperations(pid, { page_size: 500, summary: 1 }),
          apicenter.listVariableSets(pid), apicenter.listEnvironments(pid),
        ]);
        setOps(o.items || []); setVs(v); setEnvs(e);
        if (!isNew) { setSc(await apicenter.getScenario(pid, sid)); setRunEnv(e[0]?.id || ""); setRunVs(v[0]?.id || ""); }
        else setSc({ name: "", description: "", variable_set_id: null, status: "draft", steps: [] });
      } catch (err) { notify(err.message, "err"); }
    })();
  }, [pid, sid]);

  if (!pid) return <Empty>请先选择或创建一个项目。</Empty>;
  if (!sc) return <div className="ac-card">加载中…</div>;

  const opById = (id) => ops.find((o) => o.id === id);
  const editable = sc.status === "draft";

  function setStep(i, patch) {
    setSc({ ...sc, steps: sc.steps.map((s, idx) => idx === i ? { ...s, ...patch } : s) });
  }
  function addStep() {
    const order = sc.steps.length + 1;
    setSc({ ...sc, steps: [...sc.steps, { order, kind: "operation", operation_id: ops[0]?.id || null, name: "", enabled: true, args: {}, query: {}, header: {}, body: null, form: {}, auth_override: "", assertions: [], extract: [], depends_on: [], dataset_id: null }] });
  }
  function removeStep(i) { setSc({ ...sc, steps: sc.steps.filter((_, idx) => idx !== i) }); }

  async function save() {
    try {
      const payload = { name: sc.name, description: sc.description, variable_set_id: sc.variable_set_id || null, steps: sc.steps };
      if (isNew) { const created = await apicenter.createScenario(pid, payload); notify("场景已创建"); nav(`/apicenter/scenarios/${created.id}`); }
      else { await apicenter.updateScenario(pid, sid, payload); notify("场景已保存"); setEditMode(false); setSc(await apicenter.getScenario(pid, sid)); }
    } catch (e) { notify(e.message, "err"); }
  }

  async function run() {
    if (!runEnv) { notify("请先选择运行环境", "err"); return; }
    setRunning(true); setRunEx(null);
    try {
      const ex = await apicenter.runScenario(pid, sid, { environment_id: Number(runEnv) || null, variable_set_id: runVs ? Number(runVs) : null });
      setRunEx(ex);
      notify("运行完成");
    } catch (e) { notify(e.message, "err"); }
    finally { setRunning(false); }
  }

  async function setStatus(action) {
    try {
      const fn = action === "review" ? apicenter.reviewScenario : action === "activate" ? apicenter.activateScenario : apicenter.revertScenario;
      await fn(pid, sid); notify("状态已更新"); setSc(await apicenter.getScenario(pid, sid));
    } catch (e) { notify(e.message, "err"); }
  }

  async function enterEdit() {
    try {
      // 编辑需要完整步骤定义（含 body/query/header/assertions），单独拉取全量
      const full = await apicenter.getScenario(pid, sid, { full: 1 });
      setSc(full); setEditMode(true);
    } catch (e) { notify(e.message, "err"); }
  }

  async function del() {
    if (!window.confirm("确认删除该场景？")) return;
    try { await apicenter.deleteScenario(pid, sid); notify("已删除"); nav("/apicenter/scenarios"); }
    catch (e) { notify(e.message, "err"); }
  }

  // 运行结果按 step_order 匹配
  const exByOrder = {};
  (runEx?.steps || []).forEach((s) => { exByOrder[s.step_order] = s; });

  return (
    <div>
      <div className="ac-topbar">
        <div><div className="ac-title">{isNew ? "新建场景" : sc.name}</div>
          <div className="ac-sub">步骤编排 · 变量替换 {"{{var}}"} · 登录令牌 · 断言 · 数据驱动</div></div>
        <div className="ac-spacer" />
        {!isNew && !editMode && <StatusTag s={sc.status} />}
        {!isNew && !editMode && sc.status === "draft" && sc.steps.length > 0 && <button className="ac-btn" onClick={() => setStatus("review")}>评审</button>}
        {!isNew && !editMode && sc.status === "reviewed" && <button className="ac-btn primary" onClick={() => setStatus("activate")}>激活</button>}
        {!isNew && !editMode && sc.status !== "draft" && <button className="ac-btn" onClick={() => setStatus("revert")}>退回</button>}
        {!isNew && !editMode && <button className="ac-btn" onClick={enterEdit}>编辑</button>}
        {!isNew && !editMode && <button className="ac-linkbtn danger" onClick={del}>删除</button>}
        {!isNew && !editMode && (
          <>
            <select className="ac-select" style={{ width: 160 }} value={runEnv} onChange={(e) => setRunEnv(e.target.value)}>
              <option value="">选择环境</option>{envs.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select>
            <select className="ac-select" style={{ width: 140 }} value={runVs} onChange={(e) => setRunVs(e.target.value)}>
              <option value="">变量集（无）</option>{vsets.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select>
            <button className="ac-btn primary" disabled={running} onClick={run}>{running ? "运行中…" : "▶ 运行"}</button>
          </>
        )}
        {editMode && <button className="ac-btn primary" onClick={save}>保存</button>}
        {editMode && !isNew && <button className="ac-btn ghost" onClick={() => setEditMode(false)}>取消</button>}
        <button className="ac-btn ghost" onClick={() => nav("/apicenter/scenarios")}>← 返回</button>
      </div>

      {running && (
        <div className="ac-status ac-status-running" style={{ padding: 10, marginBottom: 14, textAlign: "center", fontSize: 14 }}>
          运行中，请稍候…
        </div>
      )}

      {!editMode && (
        <>
          <div className="ac-scenario-card">
            <div className="sc-ico">{sc.name ? sc.name.slice(0, 1) : "场"}</div>
            <div className="sc-main">
              <div className="sc-name">{sc.name || "(未命名)"} <StatusTag s={sc.status} /></div>
              <div className="sc-tags">
                <span className="ac-tag ac-tag-muted">场景ID：<b className="ac-mono">{sc.id}</b></span>
                <span className="ac-tag ac-tag-muted">变量集：{vsets.find((v) => v.id === sc.variable_set_id)?.name || "—"}</span>
                <span className="ac-tag ac-tag-muted">步骤数：{sc.steps.length}</span>
                <span className="ac-tag ac-tag-muted">创建：{new Date(sc.created_at).toLocaleString()}</span>
                {runEx && <span className="ac-tag ac-tag-ok">最近运行 #{runEx.id}</span>}
              </div>
            </div>
            <div className="sc-cost">耗时<br /><b>{fmtDur(runEx)}</b></div>
          </div>

          {runEx && (
            <div className="ac-card" style={{ marginBottom: 14 }}>
              <div className="ac-card-h"><span className="bar" /><h3>运行结果 #{runEx.id}</h3></div>
              <div className="ac-row ac-summary">
                <div className="ac-stat"><div className="num">{runEx.stats?.passed ?? 0}</div><div className="lbl">通过</div></div>
                <div className="ac-stat"><div className="num" style={{ color: "var(--error)" }}>{runEx.stats?.failed ?? 0}</div><div className="lbl">失败</div></div>
                <div className="ac-stat"><div className="num" style={{ color: "var(--warning)" }}>{runEx.stats?.skipped ?? 0}</div><div className="lbl">跳过</div></div>
                <div className="ac-stat"><div className="num" style={{ color: "var(--primary)" }}>{runEx.stats?.error ?? 0}</div><div className="lbl">错误</div></div>
              </div>
              <div className="ac-kv" style={{ marginTop: 10 }}>
                <span>状态</span><span className="v"><StatusTag s={runEx.status} /></span>
                <span>开始时间</span><span className="v">{new Date(runEx.started_at).toLocaleString()}</span>
              </div>
            </div>
          )}

          <div className="ac-card">
            <div className="ac-card-h"><span className="bar" /><h3>步骤（{sc.steps.length}）</h3>
              <div className="ac-spacer" />
              <button className="ac-btn sm" onClick={expandAll}>全部展开</button>
              <button className="ac-btn sm" onClick={collapseAll}>全部折叠</button>
            </div>
            {sc.steps.length === 0 && <Empty>还没有步骤。</Empty>}
            <ol className="ac-steplist">
              {sc.steps.map((st, i) => {
                const op = opById(st.operation_id);
                const ex = exByOrder[st.order];
                // 展开时按需拉取完整步骤定义（含 body/query/header/assertions），默认用轻量摘要
                const sd = editMode ? st : (stepDetails[st.order] || st);
                return (
                  <li key={i} className={`ac-stepblock ${ex ? ex.status : (st.enabled ? "pending" : "skipped")}${openSteps[i] ? " open" : ""}`}>
                    <div className="ac-stepblock-h" onClick={() => toggleStep(i)}>
                      <span className="ac-step-chev">{openSteps[i] ? "▾" : "▸"}</span>
                      <span className="ac-step-seq">#{st.order}</span>
                      {op && <MethodTag m={op.method} />}
                      <span className="ac-mono" style={{ fontSize: 12 }}>{op ? op.raw_path : "未选接口"}</span>
                      <span className="ac-step-name">{st.name || "(未命名)"}</span>
                      {ex && <StatusTag s={ex.status} />}
                      {!st.enabled && <span className="ac-muted">（禁用）</span>}
                    </div>
                    {openSteps[i] && (
                      <div className="ac-stepblock-body">
                        {ex?.error && <div className="ac-status ac-status-error" style={{ padding: 8, marginBottom: 10 }}>{ex.error}</div>}
                        {op && <div className="ac-tip">接口：{op.method} {op.raw_path} {op.summary ? `· ${op.summary}` : ""}</div>}
                        {sd.query && Object.keys(sd.query).length > 0 && <Field label="查询参数"><JsonView data={sd.query} /></Field>}
                        {sd.header && Object.keys(sd.header).length > 0 && <Field label="请求头"><JsonView data={sd.header} /></Field>}
                        {sd.body != null && <Field label="请求体"><JsonView data={sd.body} /></Field>}
                        {sd.assertions && sd.assertions.length > 0 && <Field label="断言"><JsonView data={sd.assertions} /></Field>}
                        {ex && (ex.request && Object.keys(ex.request).length > 0) && <Field label="实际请求"><JsonView data={ex.request} dark /></Field>}
                        {ex && (ex.response && Object.keys(ex.response).length > 0) && <Field label="实际响应"><JsonView data={ex.response} dark /></Field>}
                        {ex && <AssertionList ars={ex.assertions_result} />}
                      </div>
                    )}
                  </li>
                );
              })}
            </ol>
          </div>
        </>
      )}

      {editMode && (
        <div className="ac-card ac-section">
          <Field label="场景名称"><input className="ac-input" value={sc.name} onChange={(e) => setSc({ ...sc, name: e.target.value })} /></Field>
          <Field label="描述"><textarea className="ac-textarea" value={sc.description || ""} onChange={(e) => setSc({ ...sc, description: e.target.value })} /></Field>
          <Field label="绑定变量集"><select className="ac-select" value={sc.variable_set_id || ""} onChange={(e) => setSc({ ...sc, variable_set_id: e.target.value ? Number(e.target.value) : null })}>
            <option value="">（无）</option>{vsets.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select></Field>
        </div>
      )}

      {editMode && (
        <div className="ac-card">
          <div className="ac-card-h"><span className="bar" /><h3>步骤（{sc.steps.length}）</h3>
            <button className="ac-btn sm primary" style={{ marginLeft: "auto" }} onClick={addStep}>＋ 添加步骤</button></div>
          {sc.steps.length === 0 && <Empty>还没有步骤，点击「添加步骤」。</Empty>}
          {sc.steps.map((st, i) => (
            <StepEditor key={i} index={i} st={st} ops={ops} onChange={(p) => setStep(i, p)} onRemove={() => removeStep(i)} />
          ))}
        </div>
      )}
    </div>
  );
}

function StepEditor({ index, st, ops, onChange, onRemove }) {
  const [open, setOpen] = useState(false);
  const op = ops.find((o) => o.id === st.operation_id);
  return (
    <div className="ac-stepblock pending" style={{ marginBottom: 10 }}>
      <div className="ac-stepblock-h">
        <span className="ac-step-seq">#{st.order}</span>
        {op && <MethodTag m={op.method} />}
        <span className="ac-mono" style={{ fontSize: 12 }}>{op ? op.raw_path : "未选接口"}</span>
        <span className="ac-step-name">{st.name || "(未命名)"}</span>
        <div className="ac-row" style={{ marginLeft: "auto", gap: 6 }}>
          <label style={{ fontSize: 12 }}><input type="checkbox" className="ac-check" checked={st.enabled} onChange={(e) => onChange({ enabled: e.target.checked })} /> 启用</label>
          <button className="ac-linkbtn" onClick={() => setOpen(!open)}>{open ? "收起" : "展开"}</button>
          <button className="ac-linkbtn danger" onClick={onRemove}>删除</button>
        </div>
      </div>
      {open && (
        <div className="ac-stepblock-body">
          <div className="ac-inline">
            <Field label="接口"><select className="ac-select" value={st.operation_id || ""} onChange={(e) => onChange({ operation_id: e.target.value ? Number(e.target.value) : null })}>
              <option value="">（无）</option>{ops.map((o) => <option key={o.id} value={o.id}>{o.method} {o.raw_path} {o.summary}</option>)}</select></Field>
            <Field label="步骤名"><input className="ac-input" value={st.name || ""} onChange={(e) => onChange({ name: e.target.value })} /></Field>
          </div>
          <Field label="查询参数 JSON"><textarea className="ac-textarea ac-mono" value={JSON.stringify(st.query || {}, null, 2)} onChange={(e) => { try { onChange({ query: JSON.parse(e.target.value) }); } catch {} }} /></Field>
          <Field label="请求头 JSON"><textarea className="ac-textarea ac-mono" value={JSON.stringify(st.header || {}, null, 2)} onChange={(e) => { try { onChange({ header: JSON.parse(e.target.value) }); } catch {} }} /></Field>
          <Field label="请求体 JSON（支持 {{变量}}）"><textarea className="ac-textarea ac-mono" value={JSON.stringify(st.body ?? {}, null, 2)} onChange={(e) => { try { const v = JSON.parse(e.target.value); onChange({ body: v }); } catch {} }} /></Field>
          <Field label="断言 JSON"><textarea className="ac-textarea ac-mono" value={JSON.stringify(st.assertions || [], null, 2)} onChange={(e) => { try { onChange({ assertions: JSON.parse(e.target.value) }); } catch {} }} /></Field>
          <Field label="提取 JSON（写入变量）"><textarea className="ac-textarea ac-mono" value={JSON.stringify(st.extract || [], null, 2)} onChange={(e) => { try { onChange({ extract: JSON.parse(e.target.value) }); } catch {} }} /></Field>
        </div>
      )}
    </div>
  );
}

function AssertionList({ ars }) {
  if (!ars || ars.length === 0) return null;
  return (
    <div style={{ marginTop: 8 }}>
      <div className="ac-tip" style={{ marginBottom: 6 }}>断言结果（{ars.filter((a) => a.passed).length}/{ars.length} 通过）</div>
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
