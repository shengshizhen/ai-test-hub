import { useEffect, useState, useRef } from "react";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { Empty } from "./ApiCenterUI.jsx";

export default function FixturesPage() {
  const { pid, notify } = useApiCenter();
  const [items, setItems] = useState([]);
  const fileRef = useRef(null);
  const [name, setName] = useState("");

  async function load() { if (!pid) return; try { setItems(await apicenter.listFixtures(pid)); } catch (e) { notify(e.message, "err"); } }
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [pid]);
  if (!pid) return <Empty>请先选择或创建一个项目。</Empty>;

  async function upload(file) {
    try { await apicenter.uploadFixture(pid, file, name || undefined); notify("已上传"); setName(""); load(); }
    catch (e) { notify(e.message, "err"); }
  }
  async function del(id) { if (!window.confirm("确认删除夹具？")) return; try { await apicenter.deleteFixture(pid, id); notify("已删除"); load(); } catch (e) { notify(e.message, "err"); } }

  async function download(id, filename) {
    try {
      const resp = await fetch(`/api/apicenter/projects/${pid}/fixtures/${id}/content`, { credentials: "include" });
      if (!resp.ok) { notify(`下载失败：${resp.status}`, "err"); return; }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = filename || "download"; a.click();
      URL.revokeObjectURL(url);
    } catch (e) { notify(e.message, "err"); }
  }

  const fmt = (n) => n > 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)}MB` : n > 1024 ? `${(n / 1024).toFixed(1)}KB` : `${n}B`;

  return (
    <div>
      <div className="ac-topbar">
        <div><div className="ac-title">夹具</div><div className="ac-sub">上传文件资产，运行时随请求携带</div></div>
        <div className="ac-spacer" />
        <input className="ac-input" style={{ width: 200 }} placeholder="可选：夹具名" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="ac-btn primary" onClick={() => fileRef.current?.click()}>⇪ 上传夹具</button>
      </div>
      <div className="ac-card">
        <table className="ac-table">
          <thead><tr><th>名称</th><th>文件</th><th>类型</th><th>大小</th><th>时间</th><th>操作</th></tr></thead>
          <tbody>
            {items.length === 0 && <tr><td colSpan={6}><Empty>暂无夹具。</Empty></td></tr>}
            {items.map((f) => (
              <tr key={f.id}>
                <td>{f.name}</td>
                <td className="ac-mono">{f.filename || "—"}</td>
                <td>{f.content_type}</td>
                <td>{fmt(f.size)}</td>
                <td className="ac-muted">{new Date(f.created_at).toLocaleString()}</td>
                <td className="ac-row ac-actions" style={{ justifyContent: "flex-end" }}>
                  <button className="ac-linkbtn ghost" onClick={() => download(f.id, f.filename || f.name)}>下载</button>
                  <button className="ac-linkbtn danger" onClick={() => del(f.id)}>删除</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <input ref={fileRef} type="file" style={{ display: "none" }} onChange={(e) => e.target.files[0] && upload(e.target.files[0])} />
    </div>
  );
}
