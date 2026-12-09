import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const dataSource = readFileSync(resolve("src/pages/workspace/regression/data/RegressionDataPage.jsx"), "utf8");
const taskSource = readFileSync(resolve("src/pages/workspace/regression/RegressionTaskPages.jsx"), "utf8");
const reportSource = readFileSync(resolve("src/pages/workspace/regression/RegressionReportPage.jsx"), "utf8");
const environmentSource = readFileSync(resolve("src/pages/workspace/regression/environments/RegressionEnvironmentPage.jsx"), "utf8");
const filterSource = readFileSync(resolve("src/pages/workspace/regression/shared/RegressionFilters.jsx"), "utf8");
const itemDetailSource = readFileSync(resolve("src/pages/workspace/regression/shared/RegressionItemResultDetail.jsx"), "utf8");
const stylesheet = readFileSync(resolve("src/index.css"), "utf8");

it("uses virtual rendering for high-volume reports and task items", () => {
  expect(taskSource).toContain("virtualized");
  expect(taskSource).toContain("virtualRowHeight={48}");
  expect(reportSource).toContain("virtualized");
  expect(reportSource).toContain("pageSizeOptions={[20, 50, 100]}");
});
describe("regression workspace UI contract", () => {
  it("keeps regression filters and lists inside the same card", () => {
    expect(filterSource).toContain("regression-filter-bar");
    expect(dataSource).toContain('className="automation-table-card regression-table-card"');
    expect(taskSource).toContain('className="automation-table-card regression-table-card"');
    expect(reportSource).toContain('className="automation-table-card regression-table-card"');
    expect(environmentSource).toContain('className="automation-table-card regression-table-card"');
    expect(stylesheet).toContain(".regression-table-card .regression-filter-bar");
    expect(stylesheet).toContain("width: 360px");
    expect(stylesheet).toContain("height: 40px");
  });

  it("keeps regression data and task filters scoped to environment", () => {
    expect(dataSource).not.toContain("filters.data_type");
    expect(dataSource).not.toContain("filters.verification_method");
    expect(dataSource).not.toContain("filters.search");
    expect(taskSource).not.toContain("filters.status");
    expect(taskSource).not.toContain("filters.search");
  });

  it("uses coordinated drawers for regression imports and task creation", () => {
    expect(dataSource).toContain('title="瀵煎叆鍘嗗彶" open={historyOpen} onClose={() => setHistoryOpen(false)} size="compact"');
    expect(dataSource).toContain('title="涓婁紶瀵煎叆" open={importOpen} onClose={closeImport} size="compact"');
    expect(taskSource).toContain('title="鏂板缓鍥炲綊浠诲姟" open={creating} onClose={() => setCreating(false)} size="compact"');
  });

  it("shows task item details in a compact drawer without skipped stats or execution number", () => {
    expect(taskSource).not.toContain('label: "璺宠繃", value: task.skipped_count');
    // 鏄庣粏鎶藉眽缁勪欢鏈韩涓嶅簲鍑虹幇鎵ц缂栧彿鎴栬烦杩囩粺璁★紙椤甸潰澶撮儴灞曠ず鎵ц缂栧彿灞炴甯革級
    expect(itemDetailSource).not.toContain("鎵ц缂栧彿");
    expect(itemDetailSource).not.toContain("skipped_count");
    expect(taskSource).toContain('className="regression-item-detail-drawer"');
    expect(taskSource).toContain('size="compact"');
  });
});
it("regression routes are split into lazy chunks", () => {
  const appSource = readFileSync(resolve("src/App.jsx"), "utf8");
  expect(appSource).toMatch(/lazy\(\(\) => import\("\.\/pages\/workspace\/regression\/RegressionTaskPages\.jsx"\)/);
  expect(appSource).toMatch(/lazy\(\(\) => import\("\.\/pages\/workspace\/regression\/RegressionReportPage\.jsx"\)/);
  expect(appSource).toContain('<Suspense fallback={<div className="content">鍔犺浇涓€?/div>}>');
});

