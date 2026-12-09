import { NavLink, Outlet } from "react-router-dom";
import { useApiCenter } from "./ApiCenterContext.jsx";

const NAV = [
  { to: "/apicenter", label: "仪表盘", end: true },
  { to: "/apicenter/projects", label: "项目" },
  { to: "/apicenter/operations", label: "接口契约" },
  { to: "/apicenter/scenarios", label: "场景" },
  { to: "/apicenter/environments", label: "环境" },
  { to: "/apicenter/variables", label: "变量集" },
  { to: "/apicenter/datasets", label: "数据集" },
  { to: "/apicenter/fixtures", label: "夹具" },
  { to: "/apicenter/runs", label: "执行记录" },
  { to: "/apicenter/coverage", label: "覆盖率" },
];

// 接口中心作为 AI 测试中心内的一个工作区挂载在全局 Sidebar 的"接口中心"分组下；
// 这里只提供内容区内的水平子导航 + 项目切换，不再独立成一套侧栏，避免割裂感。
export default function ApiCenterLayout() {
  const { projects, pid, setPid, loading } = useApiCenter();
  return (
    <div className="ac-pagewrap">
      <div className="ac-subnav">
        {NAV.map((n) => (
          <NavLink
            key={n.to}
            to={n.to}
            end={n.end}
            className={({ isActive }) => (isActive ? "active" : "")}
          >
            {n.label}
          </NavLink>
        ))}
        <div className="ac-projsel">
          <label>项目</label>
          <select value={pid || ""} onChange={(e) => setPid(e.target.value)} disabled={loading}>
            {projects.length === 0 && <option value="">（暂无项目）</option>}
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
        </div>
      </div>
      <div className="ac-content">
        <Outlet />
      </div>
    </div>
  );
}
