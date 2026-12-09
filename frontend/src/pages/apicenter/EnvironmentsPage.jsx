import { useEffect, useState } from "react";
import { apicenter } from "../../api/apicenter.js";
import { useApiCenter } from "./ApiCenterContext.jsx";
import { Drawer, Field, Empty } from "./ApiCenterUI.jsx";

export default function EnvironmentsPage() {
  const { pid, notify } = useApiCenter();
  const [items, setItems] = useState([]);
  const [edit, setEdit] = useState(null);

  async function load() { if (!pid) return; try { setItems(await apicenter.listEnvironments(pid)); } catch (e) { notify(e.message, "err"); } }
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [pid]);
  if (!pid) return <Empty>请先选择或创建一个项目。</Empty>;

  async function del(id) { if (!window.confirm("确认删除环境？")) return; try { await apicenter.deleteEnvironment(pid, id); notify("已删除"); load(); } catch (e) { notify(e.message, "err"); } }

  return (
    <div>
      <div className="ac-topbar">
        <div><div className="ac-title">环境</div>
          <div className="ac-sub">BaseURL · 登录令牌提取（租约续期）· 密钥变量</div></div>
        <div className="ac-spacer" />
        <button className="ac-btn primary" onClick={() => setEdit({ name: "", base_url: "", login_config: { enabled: false, method: "POST", path: "", body: {}, token_path: "", token_var: "login_token", lease_seconds: 3000 }, secrets: {} })}>＋ 新建环境</button>
      </div>
      <div className="ac-tip" style={{ marginBottom: 12 }}>编辑对齐原平台：登录配置以 JSON 形式填写（鉴权策略 + 配置），密钥变量以键值对形式填写。</div>
      <div className="ac-card">
        <table className="ac-table">
          <thead><tr><th>名称</th><th>BaseURL</th><th>登录</th><th>密钥</th><th>任务数</th><th>操作</th></tr></thead>
          <tbody>
            {items.length === 0 && <tr><td colSpan={6}><Empty>暂无环境。</Empty></td></tr>}
            {items.map((e) => (
              <tr key={e.id}>
                <td>{e.name}</td>
                <td className="ac-mono">{e.base_url || "—"}</td>
                <td>{e.login_config?.enabled ? <span className="ac-tag ac-tag-ok">● 启用</span> : "—"}</td>
                <td>{e.secret_keys?.length || 0} 项</td>
                <td>{e.task_count}</td>
                <td className="ac-row ac-actions" style={{ justifyContent: "flex-end" }}>
                  <button className="ac-linkbtn ghost" onClick={() => setEdit(e)}>编辑</button>
                  <button className="ac-linkbtn danger" onClick={() => del(e.id)}>删除</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {edit && <EnvDrawer pid={pid} data={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); }} notify={notify} />}
    </div>
  );
}

function EnvDrawer({ pid, data, onClose, onSaved, notify }) {
  const [d, setD] = useState(data);
  const isNew = !d.id;
  const secrets = Object.entries(d.secrets || {});
  const [loginJson, setLoginJson] = useState(JSON.stringify(d.login_config || {}, null, 2));
  function setSecret(k, v) { setD({ ...d, secrets: { ...d.secrets, [k]: v } }); }
  function delSecret(k) { const n = { ...d.secrets }; delete n[k]; setD({ ...d, secrets: n }); }
  async function save() {
    let login_config = d.login_config;
    try { login_config = JSON.parse(loginJson || "{}"); } catch { notify("登录配置不是合法 JSON", "err"); return; }
    const payload = { name: d.name, base_url: d.base_url, login_config, secrets: d.secrets };
    try { isNew ? await apicenter.createEnvironment(pid, payload) : await apicenter.updateEnvironment(pid, d.id, payload);
      notify("已保存"); onSaved(); } catch (e) { notify(e.message, "err"); }
  }
  return (
    <Drawer title={isNew ? "新建环境" : "编辑环境"} onClose={onClose} wide>
      <div className="ac-inline">
        <Field label="名称"><input className="ac-input" value={d.name} onChange={(e) => setD({ ...d, name: e.target.value })} /></Field>
        <Field label="BaseURL"><input className="ac-input ac-mono" value={d.base_url} onChange={(e) => setD({ ...d, base_url: e.target.value })} /></Field>
      </div>
      <Field label="登录配置（JSON）" tip='鉴权策略与令牌提取配置，如 {"enabled":true,"method":"POST","path":"/login","token_path":"data.token","token_var":"login_token"}'>
        <textarea className="ac-textarea ac-mono" value={loginJson}
          onChange={(e) => setLoginJson(e.target.value)} />
      </Field>
      <div className="ac-card">
        <div className="ac-card-h"><span className="bar" /><h3>密钥变量</h3>
          <button className="ac-btn sm primary" style={{ marginLeft: "auto" }} onClick={() => setSecret(`key${secrets.length + 1}`, "")}>＋ 添加</button></div>
        {secrets.length === 0 && <div className="ac-muted">暂无密钥，运行时会并入变量作用域。</div>}
        {secrets.map(([k, v]) => (
          <div key={k} className="ac-inline" style={{ marginBottom: 8 }}>
            <input className="ac-input" value={k} onChange={(e) => { const n = { ...d.secrets }; delete n[k]; n[e.target.value] = v; setD({ ...d, secrets: n }); }} />
            <input className="ac-input" type="password" value={v} onChange={(e) => setSecret(k, e.target.value)} />
            <button className="ac-linkbtn danger" onClick={() => delSecret(k)}>删除</button>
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
