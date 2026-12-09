import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const appSource = readFileSync(resolve("src/App.jsx"), "utf8");
const sidebarSource = readFileSync(resolve("src/components/Sidebar.jsx"), "utf8");

const routes = [
  ["/workspace/regression/overview", "RegressionOverviewPage"],
  ["/workspace/regression/environments", "RegressionEnvironmentPage"],
  ["/workspace/regression/data", "RegressionDataPage"],
  ["/workspace/regression/tasks", "RegressionTaskPage"],
  ["/workspace/regression/tasks/:taskId", "RegressionTaskDetailPage"],
  ["/workspace/regression/reports", "RegressionReportPage"],
  ["/workspace/regression/operations", "RegressionOperationsPage"],
];

const menus = [
  ["回归概览", "/workspace/regression/overview"],
  ["回归环境", "/workspace/regression/environments"],
  ["回归数据", "/workspace/regression/data"],
  ["回归任务", "/workspace/regression/tasks"],
  ["回归报告", "/workspace/regression/reports"],
  ["回归运维", "/workspace/regression/operations"],
];

describe("regression route compatibility contract", () => {
  it.each(routes)("keeps %s protected and project scoped", (path, page) => {
    const route = `<Route path="${path}" element={<ProtectedRoute><RequireProject><${page} /></RequireProject></ProtectedRoute>} />`;

    expect(appSource).toContain(route);
  });

  it("keeps the regression root redirect protected and project scoped", () => {
    expect(appSource).toContain(
      '<Route path="/workspace/regression" element={<ProtectedRoute><RequireProject><Navigate to="/workspace/regression/overview" replace /></RequireProject></ProtectedRoute>} />',
    );
  });

  it.each(menus)("keeps the %s menu path", (label, path) => {
    expect(sidebarSource).toContain(`label: "${label}", to: "${path}"`);
  });
});
