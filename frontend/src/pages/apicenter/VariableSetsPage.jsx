import { useEffect, useState } from "react";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { Drawer, Field, Empty } from "./ApiCenterUI.jsx";

export default function VariableSetsPage() {
  const { pid, notify } = useApiCenter();
  const [items, setItems] = useState([]);
  const [edit, setEdit] = useState(null);

  async function load() { if (!pid) return; try { setItems(await apicenter.listVariableSets(pid)); } catch (e) { notify(e.message, "err"); } }
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [pid]);
  if (!pid) return <Empty>请先选择或创建一个项目。</Empty>;

  async function del(id) { if (!window.confirm("确认删除变量集？")) return; try { await apicenter.deleteVariableSet(pid, id); notify("已删除"); load(); } catch (e) { notify(e.message, "err"); } }

  return (
    <div>
      <div className="ac-topbar">
        <div><div className="ac-title">变量集</div><div className="ac-sub">跨接口共享的键值变量，支持 {"{{变量}}"} 引用</div></div>
        <div className="ac-spacer" />
        <button className="ac-btn primary" onClick={() => setEdit({ name: "", scope: "project", entries: [] })}>＋ 新建变量集</button>
      </div>
      <div className="ac-card">
        <table className="ac-table">
          <thead><tr><th>名称</th><th>作用域</th><th>条目</th><th></th></tr></thead>
          <tbody>
            {items.length === 0 && <tr><td colSpan={4}><Empty>暂无变量集。</Empty></td></tr>}
            {items.map((v) => (
              <tr key={v.id}>
                <td>{v.name}</td>
                <td><span className="ac-tag">{v.scope}</span></td>
                <td>{v.entries.length}</td>
                <td className="ac-row" style={{ justifyContent: "flex-end" }}>
                  <button className="ac-btn sm ghost" onClick={() => setEdit(v)}>编辑</button>
                  <button className="ac-btn sm danger" onClick={() => del(v.id)}>删</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {edit && <VsDrawer pid={pid} data={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); }} notify={notify} />}
    </div>
  );
}

function VsDrawer({ pid, data, onClose, onSaved, notify }) {
  const [d, setD] = useState(data);
  const isNew = !d.id;
  async function save() {
    try {
      if (isNew) { const created = await apicenter.createVariableSet(pid, { name: d.name, scope: d.scope, entries: d.entries }); await saveEntries(created.id); }
      else { await apicenter.updateVariableSet(pid, d.id, { name: d.name, scope: d.scope }); await saveEntries(d.id); }
      notify("已保存"); onSaved();
    } catch (e) { notify(e.message, "err"); }
  }
  async function saveEntries(vid) {
    const existing = isNew ? [] : (await apicenter.getVariableSet(pid, vid)).entries;
    const names = new Set();
    for (const e of d.entries) {
      if (!e.name) continue;
      names.add(e.name);
      await apicenter.putEntry(pid, vid, e.name, e.value, e.value_type || "text");
    }
    for (const e of existing) if (!names.has(e.name)) await apicenter.deleteEntry(pid, vid, e.name);
  }
  return (
    <Drawer title={isNew ? "新建变量集" : "编辑变量集"} onClose={onClose} wide>
      <div className="ac-inline">
        <Field label="名称"><input className="ac-input" value={d.name} onChange={(e) => setD({ ...d, name: e.target.value })} /></Field>
        <Field label="作用域"><select className="ac-select" value={d.scope} onChange={(e) => setD({ ...d, scope: e.target.value })}>
          <option value="project">project</option><option value="global">global</option></select></Field>
      </div>
      <div className="ac-card">
        <div className="ac-card-h"><span className="bar" /><h3>条目</h3>
          <button className="ac-btn sm primary" style={{ marginLeft: "auto" }} onClick={() => setD({ ...d, entries: [...d.entries, { name: "", value: "", value_type: "text" }] })}>＋ 添加</button></div>
        {d.entries.length === 0 && <div className="ac-muted">暂无条目。</div>}
        {d.entries.map((e, i) => (
          <div key={i} className="ac-flex" style={{ marginBottom: 8, gap: 8 }}>
            <input className="ac-input" style={{ width: 200 }} placeholder="变量名" value={e.name} onChange={(ev) => setD({ ...d, entries: d.entries.map((x, j) => j === i ? { ...x, name: ev.target.value } : x) })} />
            <input className="ac-input" placeholder="值" value={e.value} onChange={(ev) => setD({ ...d, entries: d.entries.map((x, j) => j === i ? { ...x, value: ev.target.value } : x) })} />
            <select className="ac-select" style={{ width: 110 }} value={e.value_type} onChange={(ev) => setD({ ...d, entries: d.entries.map((x, j) => j === i ? { ...x, value_type: ev.target.value } : x) })}>
              <option value="text">text</option><option value="secret">secret</option><option value="number">number</option></select>
            <button className="ac-btn sm danger" onClick={() => setD({ ...d, entries: d.entries.filter((_, j) => j !== i) })}>删</button>
          </div>
        ))}
      </div>
      <div className="ac-row">
        <button className="ac-btn primary" onClick={save}>保存</button>
        <button className="ac-btn ghost" onClick={onClose}>取消</button>
      </div>
    </Drawer>
  );
}
