import { useState } from "react";
import { NavLink } from "react-router-dom";
import { useProject } from "../context/ProjectContext.jsx";

/* ── minimal inline SVG icons (18×18, viewBox 0 0 24 24, Feather-style) ── */

const iconPaths = {
  overview:
    "M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z M9 22V12h6v10",
  projects:
    "M22 19a2 2 0 01-2 2H4a2 2 0 01-2-2V5a2 2 0 012-2h5l2 3h9a2 2 0 012 2z",
  skills:
    "M13 2L3 14h9l-1 8 10-12h-9l1-8z",
  models:
    "M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z",
  pipeline:
    "M5 12h3 M16 12h3 M11 6h2v12h-2 M11 6l-3 6h8l-3-6",
  release:
    "M22 2L11 13 M22 2l-7 20-4-9-9-4 20-7z",
  suites:
    "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  chat:
    "M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z",
  runHistory:
    "M12 2a10 10 0 100 20 10 10 0 000-20z M12 6v6l4 2",
  skillUsage:
    "M3 3v18h18 M7 15l4-5 3 3 5-7",
  apiTest:
    "M4 7h16 M4 12h16 M4 17h10",
  smartUi:
    "M4 5h16v11H4z M8 21h8 M12 16v5",
  scenarios:
    "M4 4h16v5H4z M4 15h7v5H4z M15 15h5v5h-5z",
  apiTesting:
    "M8 9l-4 3 4 3 M16 9l4 3-4 3 M14 5l-4 14",
  environments:
    "M12 2v4 M12 18v4 M4.93 4.93l2.83 2.83 M16.24 16.24l2.83 2.83 M2 12h4 M18 12h4 M4.93 19.07l2.83-2.83 M16.24 7.76l2.83-2.83",
  testReports:
    "M6 2h9l5 5v15H6z M14 2v6h6 M9 13h6 M9 17h6",
  uiElements:
    "M4 4h16v5H4z M7 14h10 M7 18h6",
  uiCases:
    "M9 11l3 3L22 4 M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11",
  uiPlans:
    "M8 2v4 M16 2v4 M3 10h18 M5 4h14a2 2 0 012 2v14H3V6a2 2 0 012-2z",
  uiReports:
    "M4 19.5A2.5 2.5 0 016.5 17H20 M4 4.5A2.5 2.5 0 016.5 2H20v20H6.5A2.5 2.5 0 014 19.5z M8 7h8 M8 11h8 M8 15h5",
  apiAssets:
    "M4 6h16 M4 12h16 M4 18h10 M7 6v12 M17 6v8",
  regression:
    "M21 12a9 9 0 11-3-6.7 M21 3v6h-6",
  regressionOverview:
    "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  regressionEnvironments:
    "M12 2v4 M12 18v4 M4.93 4.93l2.83 2.83 M16.24 16.24l2.83 2.83 M2 12h4 M18 12h4 M4.93 19.07l2.83-2.83 M16.24 7.76l2.83-2.83",
  regressionData:
    "M7 3h10v18H7z M10 7h4 M10 11h4 M10 15h4",
  regressionTasks:
    "M8 2v4 M16 2v4 M3 10h18 M5 4h14a2 2 0 012 2v14H3V6a2 2 0 012-2z",
  regressionReports:
    "M6 2h9l5 5v15H6z M14 2v6h6 M9 13h6 M9 17h6",
  regressionOps:
    "M12 2a10 10 0 100 20 10 10 0 000-20z M12 6v6l4 2 M12 2a2 2 0 110 4 2 2 0 010-4",
};

function NavIcon({ name }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={iconPaths[name]} />
    </svg>
  );
}

/* ── nav definition ── */

const NAV_GROUPS = [
  {
    label: "主导航",
    items: [
      { key: "overview", label: "概览", to: "/", needsProject: false },
      { key: "projects", label: "项目管理", to: "/projects", needsProject: false },
    ],
  },
  {
    label: "工作台",
    items: [
      {
        key: "apiTest",
        label: "接口测试",
        needsProject: true,
        children: [
          { key: "apiAssets", label: "接口管理", to: "/workspace/api/assets", needsProject: true },
          { key: "scenarios", label: "场景管理", to: "/workspace/api/scenarios", needsProject: true },
          { key: "apiTesting", label: "接口测试", to: "/workspace/api/testing", needsProject: true },
          { key: "environments", label: "环境管理", to: "/workspace/api/environments", needsProject: true },
          { key: "testReports", label: "测试报告", to: "/workspace/api/reports", needsProject: true },
        ],
      },
      {
        key: "smartUi",
        label: "智能UI",
        needsProject: true,
        children: [
          { key: "uiElements", label: "元素管理", to: "/workspace/ui/elements", needsProject: true },
          { key: "uiCases", label: "测试用例", to: "/workspace/ui/cases", needsProject: true },
          { key: "uiPlans", label: "测试计划", to: "/workspace/ui/plans", needsProject: true },
          { key: "uiReports", label: "测试报告", to: "/workspace/ui/reports", needsProject: true },
          { key: "uiStability", label: "稳定性看板", to: "/workspace/ui/stability", needsProject: true },
        ],
      },
      {
        key: "regression",
        label: "回归测试",
        needsProject: true,
        children: [
          { key: "regressionOverview", label: "回归概览", to: "/workspace/regression/overview", needsProject: true },
          { key: "regressionEnvironments", label: "回归环境", to: "/workspace/regression/environments", needsProject: true },
          { key: "regressionData", label: "回归数据", to: "/workspace/regression/data", needsProject: true },
          { key: "regressionTasks", label: "回归任务", to: "/workspace/regression/tasks", needsProject: true },
          { key: "regressionReports", label: "回归报告", to: "/workspace/regression/reports", needsProject: true },
          { key: "regressionOps", label: "回归运维", to: "/workspace/regression/operations", needsProject: true },
        ],
      },
    ],
  },
  {
    label: "接口中心",
    items: [
      { key: "apiCenter", label: "接口中心", to: "/apicenter", needsProject: false, icon: "apiTest" },
    ],
  },
  {
    label: "系统设置",
    items: [
      { key: "skills", label: "技能管理", to: "/skills", needsProject: true },
      { key: "models", label: "模型管理", to: "/config", needsProject: false },
      { key: "pipeline", label: "流程编排", to: "/pipelines", needsProject: true },
      { key: "release", label: "版本发布", to: "/release", needsProject: false, icon: "release" },
      // { key: "suites", label: "测试套件", to: "/suites", needsProject: true },
      { key: "chat", label: "对话", to: "/chat", needsProject: true },
      { key: "runHistory", label: "运行历史", to: "/runs", needsProject: true },
      { key: "skillUsage", label: "Skills 统计", to: "/settings/skill-usage", needsProject: false },
    ],
  },
];

/* ── single nav item ── */

function NavItem({ item, hasProject, projectId, level = 0 }) {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const isDisabled = item.needsProject && !hasProject;
  const to = typeof item.to === "function" ? item.to(projectId) : item.to;
  const childrenId = `sidebar-nav-children-${item.key}`;

  const inner = (
    <>
      <NavIcon name={item.key} />
      <span className="sidebar-nav-label">{item.label}</span>
    </>
  );

  if (item.children?.length) {
    return (
      <div className="sidebar-nav-tree">
        <button
          type="button"
          className={`sidebar-nav-item sidebar-nav-parent level-${level}${isDisabled ? " disabled" : ""}`}
          title={isDisabled ? "请先选择一个项目" : undefined}
          aria-expanded={!isCollapsed}
          aria-controls={childrenId}
          disabled={isDisabled}
          onClick={() => setIsCollapsed((current) => !current)}
        >
          {inner}
          <span className="sidebar-nav-toggle-indicator" aria-hidden="true">
            {isCollapsed ? "›" : "⌄"}
          </span>
        </button>
        {!isCollapsed && (
          <div className="sidebar-nav-children" id={childrenId}>
            {item.children.map((child) => (
              <NavItem
                key={child.key}
                item={child}
                hasProject={hasProject}
                projectId={projectId}
                level={level + 1}
              />
            ))}
          </div>
        )}
      </div>
    );
  }

  if (isDisabled) {
    return (
      <span className={`sidebar-nav-item disabled level-${level}`} title="请先选择一个项目">
        {inner}
      </span>
    );
  }

  return (
    <NavLink
      to={to}
      end={to === "/"}
      className={({ isActive }) =>
        `sidebar-nav-item level-${level}` + (isActive ? " active" : "")
      }
    >
      {inner}
    </NavLink>
  );
}

/* ── Sidebar ── */

export default function Sidebar() {
  const { projects, projectId, setCurrent } = useProject();
  const hasProject = projectId != null;

  function handleProjectChange(e) {
    const val = e.target.value;
    if (val) setCurrent(Number(val));
  }

  return (
    <aside className="sidebar">
      {/* logo */}
      <div className="sidebar-logo">
        <svg
          width="28"
          height="28"
          viewBox="0 0 28 28"
          fill="none"
          aria-hidden="true"
        >
          <path
            d="M14 2L24.4 8v12L14 26 3.6 20V8L14 2z"
            stroke="var(--primary)"
            strokeWidth="2"
            strokeLinejoin="round"
          />
          <circle cx="14" cy="14" r="4" fill="var(--primary)" />
        </svg>
        <span className="sidebar-logo-text">AI 测试中心</span>
      </div>

      {/* project switcher */}
      <div className="sidebar-project-switcher">
        <select
          value={projectId ?? ""}
          onChange={handleProjectChange}
          className="project-select"
        >
          <option value="" disabled>
            选择项目...
          </option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>

      {/* navigation */}
      <nav className="sidebar-nav">
        {NAV_GROUPS.map((group) => (
          <div key={group.label} className="sidebar-nav-group">
            <div className="sidebar-nav-group-label">{group.label}</div>
            {(group.items || []).map((item) => (
              <NavItem
                key={item.key}
                item={item}
                hasProject={hasProject}
                projectId={projectId}
              />
            ))}
          </div>
        ))}
      </nav>
    </aside>
  );
}
