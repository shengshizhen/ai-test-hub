import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const apiMocks = vi.hoisted(() => ({
  request: vi.fn(),
  queryString: vi.fn(),
}));

vi.mock("../api.js", () => apiMocks);

import { downloadImportTemplate, regressionApi } from "./regression.js";

describe("regressionApi compatibility contract", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMocks.queryString.mockReturnValue("");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("keeps the overview endpoint project scoped", () => {
    regressionApi.overview(8);

    expect(apiMocks.request).toHaveBeenCalledWith(
      "GET",
      "/projects/8/automation/regression/overview",
    );
  });

  it("keeps environment list query serialization", () => {
    const filters = { page: 2, page_size: 20 };
    apiMocks.queryString.mockReturnValue("?page=2&page_size=20");

    regressionApi.environments.list(8, filters);

    expect(apiMocks.queryString).toHaveBeenCalledWith(filters);
    expect(apiMocks.request).toHaveBeenCalledWith(
      "GET",
      "/projects/8/automation/regression/environments?page=2&page_size=20",
    );
  });

  it("keeps task progress and report generation actions", () => {
    regressionApi.tasks.progress(8, 12);
    regressionApi.tasks.generateReport(8, 12);

    expect(apiMocks.request).toHaveBeenNthCalledWith(
      1,
      "GET",
      "/projects/8/automation/regression/tasks/12/progress",
    );
    expect(apiMocks.request).toHaveBeenNthCalledWith(
      2,
      "POST",
      "/projects/8/automation/regression/tasks/12/generate-report",
    );
  });

  it("keeps update bodies and delete methods unchanged", () => {
    const body = { name: "测试环境" };

    regressionApi.environments.update(8, 3, body);
    regressionApi.reports.remove(8, 34);

    expect(apiMocks.request).toHaveBeenNthCalledWith(
      1,
      "PATCH",
      "/projects/8/automation/regression/environments/3",
      { body },
    );
    expect(apiMocks.request).toHaveBeenNthCalledWith(
      2,
      "DELETE",
      "/projects/8/automation/regression/reports/34",
    );
  });

  it("keeps the markdown report download URL unchanged", () => {
    expect(regressionApi.reports.downloadUrl(8, 34)).toBe(
      "/api/projects/8/automation/regression/reports/34/download?format=md",
    );
  });

  it("forwards AbortSignal without changing list filters", () => {
    const controller = new AbortController();
    const filters = { status: "running" };
    apiMocks.queryString.mockReturnValue("?status=running");

    regressionApi.tasks.list(8, filters, { signal: controller.signal });

    expect(apiMocks.queryString).toHaveBeenCalledWith(filters);
    expect(apiMocks.request).toHaveBeenCalledWith(
      "GET",
      "/projects/8/automation/regression/tasks?status=running",
      { signal: controller.signal },
    );
  });

  it("uploads regression data as FormData with cancellation support", () => {
    const controller = new AbortController();
    const formData = new FormData();

    regressionApi.data.importExcel(8, formData, { signal: controller.signal });

    expect(apiMocks.request).toHaveBeenCalledWith(
      "POST",
      "/projects/8/automation/regression/data/import",
      { body: formData, signal: controller.signal },
    );
  });

  it("downloads the import template with credentials and AbortSignal", async () => {
    const controller = new AbortController();
    const click = vi.fn();
    const remove = vi.fn();
    const anchor = { click, remove, href: "", download: "" };
    vi.spyOn(document, "createElement").mockReturnValue(anchor);
    vi.spyOn(document.body, "appendChild").mockImplementation(() => anchor);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: true,
      blob: vi.fn().mockResolvedValue(new Blob(["xlsx"])),
    }));
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn().mockReturnValue("blob:template"),
      revokeObjectURL: vi.fn(),
    });

    await downloadImportTemplate(8, { signal: controller.signal });

    expect(fetch).toHaveBeenCalledWith(
      "/api/projects/8/automation/regression/data/import-template",
      { credentials: "include", signal: controller.signal },
    );
    expect(anchor.download).toBe("regression_data_import_template.xlsx");
    expect(click).toHaveBeenCalledTimes(1);
    expect(remove).toHaveBeenCalledTimes(1);
  });
});
