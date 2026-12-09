import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { Drawer, Field, Empty } from "./ApiCenterUI.jsx";

export default function ProjectsPage() {
  const { projects, refresh, setPid, pid, notify } = useApiCenter();
  const nav = useNavigate();
  const [edit, setEdit] = useState(null); // {id?, name, slug, description}

  async function save() {
    try {
      if (edit.id) {
        await apicenter.updateProject(edit.id, { name: edit.name, description: edit.description });
        notify("项目已更新");
      } else {
        const p = await apicenter.createProject({ name: edit.name, description: edit.description, slug: edit.slug || undefined });
        setPid(String(p.id));
        notify("项目已创建");
      }
      setEdit(null);
      await refresh();
    } catch (e) { notify(e.message, "err"); }
  }

  async function del(id) {
    if (!window.confirm("删除项目会级联删除其下全部接口/场景/数据，确认？")) return;
    try { await apicenter.deleteProject(id); notify("已删除"); await refresh(); }
    catch (e) { notify(e.message, "err"); }
  }

  return (
    <div>
      <div className="ac-topbar">
        <div><div className="ac-title">项目</div>
          <div className="ac-sub">接口中心的自有项目体系（区别于 TeamCycle 项目）</div></div>
        <div className="ac-spacer" />
        <button className="ac-btn primary" onClick={() => setEdit({ name: "", slug: "", description: "" })}>＋ 新建项目</button>
      </div>

      {projects.length === 0 ? <Empty>还没有项目，点击右上角新建。</Empty> : (
        <div className="ac-stats">
          {projects.map((p) => (
            <div key={p.id} className="ac-stat" style={{ cursor: "pointer" }}
              onClick={() => { setPid(String(p.id)); nav("/apicenter"); }}>
              <div className="num" style={{ fontSize: 20 }}>{p.name}</div>
              <div className="lbl">{p.description || p.slug}</div>
              <div className="ac-row" style={{ marginTop: 10, gap: 6 }}>
                <span className="ac-pill">接口 {p.counts?.operations ?? 0}</span>
                <span className="ac-pill">场景 {p.counts?.scenarios ?? 0}</span>
                <span className="ac-pill">环境 {p.counts?.environments ?? 0}</span>
              </div>
              <div className="ac-row" style={{ marginTop: 10 }}>
                {String(p.id) === String(pid)
                  ? <span className="ac-tag ac-cyan">● 当前</span>
                  : <button className="ac-btn sm" onClick={(e) => { e.stopPropagation(); setPid(String(p.id)); }}>切换</button>}
                <button className="ac-btn sm ghost" onClick={(e) => { e.stopPropagation(); setEdit({ id: p.id, name: p.name, description: p.description }); }}>编辑</button>
                <button className="ac-btn sm danger" onClick={(e) => { e.stopPropagation(); del(p.id); }}>删除</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {edit && (
        <Drawer title={edit.id ? "编辑项目" : "新建项目"} onClose={() => setEdit(null)}>
          <Field label="项目名称"><input className="ac-input" value={edit.name}
            onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
          <Field label="Slug（可选，留空自动生成）"><input className="ac-input" value={edit.slug}
            onChange={(e) => setEdit({ ...edit, slug: e.target.value })} /></Field>
          <Field label="描述"><textarea className="ac-textarea" value={edit.description}
            onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></Field>
          <div className="ac-row">
            <button className="ac-btn primary" onClick={save}>保存</button>
            <button className="ac-btn ghost" onClick={() => setEdit(null)}>取消</button>
          </div>
        </Drawer>
      )}
    </div>
  );
}
