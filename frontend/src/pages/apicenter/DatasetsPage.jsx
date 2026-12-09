import { useEffect, useState, useRef } from "react";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { Drawer, Field, Empty } from "./ApiCenterUI.jsx";

export default function DatasetsPage() {
  const { pid, notify } = useApiCenter();
  const [items, setItems] = useState([]);
  const [edit, setEdit] = useState(null);
  const csvRef = useRef(null);

  async function load() { if (!pid) return; try { setItems(await apicenter.listDatasets(pid)); } catch (e) { notify(e.message, "err"); } }
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [pid]);
  if (!pid) return <Empty>请先选择或创建一个项目。</Empty>;

  async function del(id) { if (!window.confirm("确认删除数据集？")) return; try { await apicenter.deleteDataset(pid, id); notify("已删除"); load(); } catch (e) { notify(e.message, "err"); } }

  return (
    <div>
      <div className="ac-topbar">
        <div><div className="ac-title">数据集</div><div className="ac-sub">数据驱动：场景步骤绑定数据集后按行展开执行</div></div>
        <div className="ac-spacer" />
        <button className="ac-btn" onClick={() => csvRef.current?.click()}>⇪ 导入 CSV</button>
        <button className="ac-btn primary" onClick={() => setEdit({ name: "", columns: [], rows: [] })}>＋ 新建数据集</button>
      </div>
      <div className="ac-card">
        <table className="ac-table">
          <thead><tr><th>名称</th><th>列</th><th>行数</th><th>被引用</th><th></th></tr></thead>
          <tbody>
            {items.length === 0 && <tr><td colSpan={5}><Empty>暂无数据集。</Empty></td></tr>}
            {items.map((d) => (
              <tr key={d.id}>
                <td>{d.name}</td>
                <td className="ac-mono">{(d.columns || []).join(", ") || "—"}</td>
                <td>{d.row_count}</td>
                <td>{d.used_by}</td>
                <td className="ac-row" style={{ justifyContent: "flex-end" }}>
                  <a className="ac-btn sm ghost" href={apicenter.exportCsv(pid, d.id)}>导出 CSV</a>
                  <button className="ac-btn sm ghost" onClick={() => setEdit(d)}>编辑</button>
                  <button className="ac-btn sm danger" onClick={() => del(d.id)}>删</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {edit && <DsDrawer pid={pid} data={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); }} notify={notify} />}
      <input ref={csvRef} type="file" accept=".csv" style={{ display: "none" }} onChange={async (e) => {
        const f = e.target.files[0]; if (!f) return;
        try { const r = await apicenter.importCsv(pid, edit?.id ?? items[0]?.id, f); notify("CSV 已导入"); load(); }
        catch (err) { notify(err.message, "err"); }
      }} />
    </div>
  );
}

function DsDrawer({ pid, data, onClose, onSaved, notify }) {
  const [d, setD] = useState(data);
  const isNew = !d.id;
  async function save() {
    try {
      const payload = { name: d.name, columns: d.columns, rows: d.rows };
      if (isNew) await apicenter.createDataset(pid, payload); else await apicenter.updateDataset(pid, d.id, payload);
      notify("已保存"); onSaved();
    } catch (e) { notify(e.message, "err"); }
  }
  return (
    <Drawer title={isNew ? "新建数据集" : "编辑数据集"} onClose={onClose} wide>
      <Field label="名称"><input className="ac-input" value={d.name} onChange={(e) => setD({ ...d, name: e.target.value })} /></Field>
      <Field label="列（逗号分隔）"><input className="ac-input" value={(d.columns || []).join(", ")}
        onChange={(e) => setD({ ...d, columns: e.target.value.split(",").map((c) => c.trim()).filter(Boolean) })} /></Field>
      <Field label="数据行（JSON 数组，每行一个对象）"><textarea className="ac-textarea ac-mono" style={{ minHeight: 240 }} value={JSON.stringify(d.rows || [], null, 2)}
        onChange={(e) => { try { setD({ ...d, rows: JSON.parse(e.target.value) }); } catch {} }} /></Field>
      <div className="ac-row">
        <button className="ac-btn primary" onClick={save}>保存</button>
        <button className="ac-btn ghost" onClick={onClose}>取消</button>
      </div>
    </Drawer>
  );
}
