import { useMemo, useState } from "react";

/* ── 发布看板 mock 数据（设计稿：百工-版本发布） ──
   阶段顺序与设计稿一致：代码检查 / 容器构建 / 预发-部署 / 预发-测试 /
   兆维-部署 / 兆维-测试 / 办庄-部署 / 办庄-测试 / 验收
   单元格状态：ok(成功) / none(—) / run(进行中) / fail(失败)
   任务状态由单元格推导：有 fail→失败；有 run→进行中；全 none→暂无流水线；其余→已完成
*/

const STAGES = [
  "代码检查",
  "容器构建",
  "预发-部署",
  "预发-测试",
  "兆维-部署",
  "兆维-测试",
  "办庄-部署",
  "办庄-测试",
  "验收",
];

const OK = "ok";
const NONE = "none";
const RUN = "run";
const FAIL = "fail";

// 9 个阶段全成功
const ALL_OK = Array(STAGES.length).fill(OK);
// 9 个阶段全无流水线
const ALL_NONE = Array(STAGES.length).fill(NONE);

const SERVICES = [
  { name: "agent-auth-g", cells: ALL_OK.slice() },
  { name: "agent-channel-gateway-g", cells: ALL_OK.slice() },
  { name: "agent-chatflow-build", cells: ALL_OK.slice() },
  { name: "agent-flow-server-g", cells: ALL_OK.slice() },
  { name: "agent-multi-g", cells: ALL_OK.slice() },
  { name: "agent-multi-modal-g", cells: [OK, RUN, NONE, NONE, NONE, NONE, NONE, NONE, NONE] },
  { name: "agent-task-gateway-g", cells: [OK, FAIL, NONE, NONE, NONE, NONE, NONE, NONE, NONE] },
  { name: "agent-chat-model-g", cells: ALL_NONE.slice() },
  { name: "agent-chat-server-g", cells: ALL_NONE.slice() },
  { name: "agent-server-g", cells: ALL_NONE.slice() },
  { name: "agent-knowledge-g", cells: ALL_OK.slice() },
  { name: "agent-vector-search-g", cells: ALL_OK.slice() },
  { name: "agent-tool-call-g", cells: ALL_OK.slice() },
  { name: "agent-memory-g", cells: ALL_OK.slice() },
  { name: "agent-gateway-billing-g", cells: ALL_OK.slice() },
  { name: "agent-config-center-g", cells: ALL_NONE.slice() },
  { name: "agent-notify-g", cells: ALL_NONE.slice() },
  { name: "agent-observability-g", cells: ALL_NONE.slice() },
];

function deriveStatus(cells) {
  if (cells.some((c) => c === FAIL)) return FAIL;
  if (cells.some((c) => c === RUN)) return RUN;
  if (cells.every((c) => c === NONE)) return NONE;
  return OK;
}

const CELL_TEXT = { [OK]: "成功", [NONE]: "—", [RUN]: "进行中", [FAIL]: "失败" };
const STATE_TEXT = { [OK]: "已完成", [NONE]: "暂无流水线", [RUN]: "进行中", [FAIL]: "失败" };

const OPS = [
  { label: "预发-测试", primary: true },
  { label: "兆维-部署", primary: true },
  { label: "兆维-测试", primary: true },
  { label: "办庄-部署", primary: true },
  { label: "办庄-测试", primary: true },
  { label: "验收", primary: false },
];

function Cell({ state }) {
  if (state === NONE) return <span className="cell-none">{CELL_TEXT[NONE]}</span>;
  return <span className={`cell-${state}`}>{CELL_TEXT[state]}</span>;
}

export default function ReleaseBoardPage() {
  const [version, setVersion] = useState("4.1.4");
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [account, setAccount] = useState("wenzheng.xu");
  const [remember, setRemember] = useState(true);
  const [queryTime] = useState("2026-11-11 16:02:01");
  const [search, setSearch] = useState("");

  const services = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = SERVICES.map((s) => ({ ...s, status: deriveStatus(s.cells) }));
    if (!q) return list;
    return list.filter((s) => s.name.toLowerCase().includes(q));
  }, [search]);

  const stats = useMemo(() => {
    const acc = { total: services.length, done: 0, running: 0, failed: 0, none: 0 };
    for (const s of services) {
      if (s.status === OK) acc.done += 1;
      else if (s.status === RUN) acc.running += 1;
      else if (s.status === FAIL) acc.failed += 1;
      else acc.none += 1;
    }
    return acc;
  }, [services]);

  return (
    <div className="release-page">
      <div className="board-head">
        <h2>百工发布进度看板</h2>
        <span className="meta">发布完成 · 查询于 {queryTime}</span>
        <span className="ver">
          版本 <input className="version" value={version} onChange={(e) => setVersion(e.target.value)} />
        </span>
        <button className="btn btn-primary" type="button">🔄 刷新一次</button>
        <label className="chk">
          <input type="checkbox" checked={autoRefresh} onChange={(e) => setAutoRefresh(e.target.checked)} />
          每 30 秒自动刷新
        </label>
        <span className="spacer" />
        <input
          className="search"
          placeholder="搜索服务名…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ width: 280, padding: "7px 12px", border: "1px solid var(--border)", borderRadius: "var(--radius)", background: "var(--bg)", fontSize: 13, color: "var(--muted)" }}
        />
      </div>

      <div className="acct-row">
        <input value={account} onChange={(e) => setAccount(e.target.value)} placeholder="账号" />
        <input type="password" placeholder="密码" />
        <label className="chk">
          <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
          记住（只存本机浏览器）
        </label>
        <div className="note">
          查询为只读；部署 / 放行仅在明确指令下由本机服务、按点触发。密码只在本机内存中转发，不落盘。
        </div>
      </div>

      <div className="stat-row">
        <div className="stat neutral"><div className="num">{stats.total}</div><div className="lbl">服务总数</div></div>
        <div className="stat ok"><div className="num">{stats.done}</div><div className="lbl">全部成功</div></div>
        <div className="stat info"><div className="num">{stats.running}</div><div className="lbl">进行中</div></div>
        <div className="stat err"><div className="num">{stats.failed}</div><div className="lbl">失败</div></div>
        <div className="stat warn"><div className="num">{stats.none}</div><div className="lbl">暂无流水线</div></div>
      </div>

      <div className="ops">
        {OPS.map((op) => (
          <button
            key={op.label}
            type="button"
            className={op.primary ? "btn btn-primary" : "btn btn-blue"}
          >
            {op.label}
          </button>
        ))}
      </div>

      <div className="board-table-scroll">
        <table className="board-table">
          <thead>
            <tr>
              <th style={{ textAlign: "left", paddingLeft: 14 }}>服务</th>
              {STAGES.map((s) => (
                <th key={s}>{s}</th>
              ))}
              <th>任务状态</th>
            </tr>
          </thead>
          <tbody>
            {services.map((s) => (
              <tr key={s.name}>
                <td className="svc">{s.name}</td>
                {s.cells.map((c, i) => (
                  <td key={STAGES[i]}><Cell state={c} /></td>
                ))}
                <td className={`state-${s.status}`}>{STATE_TEXT[s.status]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
