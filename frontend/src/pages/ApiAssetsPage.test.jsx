import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  toast: { show: vi.fn() },
  project: { projectId: 1 },
  api: {
    listApiAssets: vi.fn(),
    listApiAssetScenarios: vi.fn(),
    listApiAssetTasks: vi.fn(),
    apiAssetStats: vi.fn(),
    getApiAsset: vi.fn(),
    listApiAssetVersions: vi.fn(),
    variableizeApiAsset: vi.fn(),
    updateApiAssetTask: vi.fn(),
    reanalyzeApiAssetTask: vi.fn(),
    generateApiAssetTaskRepair: vi.fn(),
    applyApiAssetTaskRepair: vi.fn(),
    batchApiAssetTasks: vi.fn(),
    batchApiAssets: vi.fn(),
    createApiAsset: vi.fn(),
    updateApiAsset: vi.fn(),
  },
  automationApi: {
    api: {
      listEnvironments: vi.fn(),
      listTestPlans: vi.fn(),
    },
  },
}));

vi.mock("../api.js", () => ({
  ApiError: class ApiError extends Error {},
  api: mocks.api,
  automationApi: mocks.automationApi,
}));

vi.mock("../components/Toast.jsx", () => ({
  useToast: () => mocks.toast,
}));

vi.mock("../context/ProjectContext.jsx", () => ({
  useProject: () => mocks.project,
}));

import ApiAssetsPage from "./ApiAssetsPage.jsx";

beforeEach(() => {
  vi.clearAllMocks();
  const listedAssets = [
    {
      id: 7,
      project_id: 1,
      module: "订单",
      name: "Create order",
      method: "POST",
      path: "/api/orders",
      url: "https://qa.example.com/api/orders",
      description: "",
      status: "active",
      latest_version: 1,
      request_schema: { headers: { Authorization: "Bearer secret-token" } },
      response_schema: {},
      scenario_count: 0,
      updated_at: "2026-07-30T10:00:00Z",
    },
  ];
  mocks.api.listApiAssets.mockResolvedValue(listedAssets);  mocks.api.listApiAssetScenarios.mockResolvedValue([]);
  mocks.api.listApiAssetTasks.mockResolvedValue([]);
  mocks.api.apiAssetStats.mockResolvedValue({
    total_assets: 1,
    active_assets: 1,
    scenario_refs: 0,
    open_tasks: 0,
  });
  mocks.api.getApiAsset.mockImplementation(async (_projectId, assetId) => ({
    ...listedAssets.find((asset) => asset.id === assetId),
  }));
  mocks.api.listApiAssetVersions.mockResolvedValue([]);
  mocks.automationApi.api.listEnvironments.mockResolvedValue([{ id: 8, name: "QA" }]);
  mocks.automationApi.api.listTestPlans.mockResolvedValue([{ id: 4, name: "Smoke plan" }]);
});

describe("ApiAssetsPage progressive detail", () => {
  it("opens immediately and loads versions only after selecting the version tab", async () => {
    const user = userEvent.setup();
    mocks.api.getApiAsset.mockResolvedValue({
      id: 7,
      project_id: 1,
      module: "Orders",
      name: "Create order",
      method: "POST",
      path: "/api/orders",
      url: "https://qa.example.com/api/orders",
      description: "full detail",
      status: "active",
      latest_version: 1,
      request_schema: {},
      response_schema: {},
      updated_at: "2026-07-30T10:00:00Z",
    });

    render(<ApiAssetsPage />);

    const name = await screen.findByText("Create order");
    await user.click(name.closest("tr"));

    expect(screen.getByRole("heading", { name: "\u63a5\u53e3\u8be6\u60c5" })).toBeInTheDocument();
    expect(mocks.api.getApiAsset).toHaveBeenCalledWith(1, 7);
    expect(mocks.api.listApiAssetVersions).not.toHaveBeenCalled();

    await user.click(screen.getByRole("tab", { name: "\u7248\u672c\u8bb0\u5f55" }));

    await waitFor(() => expect(mocks.api.listApiAssetVersions).toHaveBeenCalledWith(1, 7));
  });
});


describe("ApiAssetsPage variableization", () => {
  it("batch disables, variableizes, adds to plan, and deletes selected API assets", async () => {
    const user = userEvent.setup();
    vi.spyOn(window, "confirm").mockReturnValueOnce(true);
    mocks.api.batchApiAssets.mockResolvedValue({ succeeded_ids: [7], failed: [] });

    render(<ApiAssetsPage />);

    expect(await screen.findByText("Create order")).toBeInTheDocument();
    await user.click(screen.getByLabelText("选择 Create order"));

    await user.click(screen.getByRole("button", { name: "批量禁用" }));
    await waitFor(() => expect(mocks.api.batchApiAssets).toHaveBeenCalledWith(1, {
      ids: [7],
      action: "disable",
    }));

    await user.click(screen.getByLabelText("选择 Create order"));
    await user.selectOptions(screen.getByLabelText("批量变量化环境"), "8");
    await user.click(screen.getByRole("button", { name: "批量变量化" }));
    await waitFor(() => expect(mocks.api.batchApiAssets).toHaveBeenCalledWith(1, {
      ids: [7],
      action: "variableize",
      environment_id: 8,
    }));

    await user.click(screen.getByLabelText("选择 Create order"));
    await user.selectOptions(screen.getByLabelText("批量加入计划目标"), "4");
    await user.click(screen.getByRole("button", { name: "批量加入计划" }));
    await waitFor(() => expect(mocks.api.batchApiAssets).toHaveBeenCalledWith(1, {
      ids: [7],
      action: "add_to_plan",
      target_plan_id: 4,
    }));

    await user.click(screen.getByLabelText("选择 Create order"));
    await user.click(screen.getByRole("button", { name: "批量删除" }));
    await waitFor(() => expect(mocks.api.batchApiAssets).toHaveBeenCalledWith(1, {
      ids: [7],
      action: "delete",
    }));
  });

  it("paginates API assets with ten rows by default", async () => {
    const user = userEvent.setup();
    mocks.api.listApiAssets.mockResolvedValue(Array.from({ length: 11 }, (_, index) => ({
      id: index + 1,
      project_id: 1,
      module: "Orders",
      name: `API Asset ${index + 1}`,
      method: "GET",
      path: `/api/assets/${index + 1}`,
      url: `https://qa.example.com/api/assets/${index + 1}`,
      description: "",
      status: "active",
      latest_version: 1,
      request_schema: {},
      response_schema: {},
      scenario_count: 0,
      updated_at: "2026-07-31T10:00:00Z",
    })));

    render(<ApiAssetsPage />);

    expect(await screen.findByText("API Asset 1")).toBeInTheDocument();
    expect(screen.queryByText("API Asset 11")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "下一页" }));
    expect(await screen.findByText("API Asset 11")).toBeInTheDocument();
    expect(screen.queryByText("API Asset 1")).not.toBeInTheDocument();
  });

  it("previews and applies environment variables to an API asset", async () => {
    const user = userEvent.setup();
    mocks.api.variableizeApiAsset
      .mockResolvedValueOnce({
        applied: false,
        replacement_count: 2,
        replacements: [
          {
            interface_id: 7,
            interface_name: "Create order",
            field_path: "url",
            variable: "base_url",
            from_value: "https://qa.example.com/api/orders",
            to_value: "{{base_url}}/api/orders",
            sensitive: false,
          },
          {
            interface_id: 7,
            interface_name: "Create order",
            field_path: "request_schema.headers.Authorization",
            variable: "authToken",
            from_value: "Bea***ken",
            to_value: "Bearer {{authToken}}",
            sensitive: true,
          },
        ],
      })
      .mockResolvedValueOnce({ applied: true, replacement_count: 2, replacements: [] });

    render(<ApiAssetsPage />);

    expect(await screen.findByText("Create order")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "变量化" }));
    expect(await screen.findByRole("heading", { name: "接口变量化" })).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("选择环境"), "8");
    await user.click(screen.getByRole("button", { name: "生成预览" }));

    await waitFor(() => expect(mocks.api.variableizeApiAsset).toHaveBeenCalledWith(1, 7, {
      environment_id: 8,
      apply: false,
    }));
    expect(screen.getByText("request_schema.headers.Authorization")).toBeInTheDocument();
    expect(screen.getByText("Bearer {{authToken}}")).toBeInTheDocument();
    const previewTable = screen.getByText("request_schema.headers.Authorization").closest("table");
    expect(previewTable).toHaveClass("api-variableize-table");
    expect(previewTable.closest(".automation-table-wrap")).toHaveClass("api-variableize-table-wrap");

    await user.click(screen.getByRole("button", { name: "确认保存" }));
    await waitFor(() => expect(mocks.api.variableizeApiAsset).toHaveBeenLastCalledWith(1, 7, {
      environment_id: 8,
      apply: true,
    }));
    expect(mocks.toast.show).toHaveBeenCalledWith("接口变量化已保存", { type: "success" });
  });
});


describe("ApiAssetsPage maintenance workspace", () => {
  it("shows open maintenance tasks in a dedicated tab and opens task details", async () => {
    const user = userEvent.setup();
    const openTask = {
      id: 31,
      project_id: 1,
      asset_id: 7,
      title: "Create order changed",
      status: "open",
      created_at: "2026-07-30T09:00:00Z",
      resolved_at: null,
      analysis: {
        change_type: "update",
        asset: { id: 7, name: "Create order", method: "POST", path: "/api/orders", version: 2 },
        diff: {
          identity: { path: { before: "/api/orders", after: "/api/v2/orders" } },
          request_schema: { added: ["body.tenant"], removed: [], modified: [] },
          response_schema: { added: [], removed: ["body.data.id"], modified: [] },
        },
        impacts: {
          asset_scenarios: [{ id: 4, name: "Order asset scenario" }],
          automation_scenarios: [{ id: 8, name: "Create order scenario" }],
          test_plans: [{ id: 9, name: "Order regression" }],
          risky_rules: [{ interface_id: 12, scenario_name: "Create order scenario", interface_name: "Create order API", type: "response_rules", message: "Response assertion may be invalid" }],
        },
        repair_suggestions: [],
      },
    };
    mocks.api.listApiAssetTasks.mockResolvedValue([
      openTask,
      { ...openTask, id: 32, title: "Resolved task", status: "resolved", resolved_at: "2026-07-30T10:00:00Z" },
    ]);
    mocks.api.apiAssetStats.mockResolvedValue({ total_assets: 1, active_assets: 1, scenario_refs: 1, open_tasks: 1 });

    render(<ApiAssetsPage />);

    expect(await screen.findByText("Create order")).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: /\u5f85\u7ef4\u62a4\u4efb\u52a1\s*1/ }));

    expect(screen.getByPlaceholderText("\u641c\u7d22\u4efb\u52a1\u540d\u79f0\u6216\u63a5\u53e3")).toBeInTheDocument();
    expect(screen.getByLabelText("\u4efb\u52a1\u72b6\u6001")).toHaveValue("open");
    expect(screen.getByText("Create order changed")).toBeInTheDocument();
    expect(screen.queryByText("Resolved task")).not.toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "\u5f71\u54cd\u8303\u56f4" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "\u98ce\u9669\u7b49\u7ea7" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "\u8be6\u60c5" }));
    expect(await screen.findByRole("heading", { name: "\u7ef4\u62a4\u4efb\u52a1\u8be6\u60c5" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "\u53d8\u66f4\u8be6\u60c5" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "\u5f71\u54cd\u5206\u6790" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "\u4fee\u590d\u5efa\u8bae" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "\u5904\u7406\u8bb0\u5f55" })).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "\u5f71\u54cd\u5206\u6790" }));
    expect(screen.getByText("Create order scenario")).toBeInTheDocument();
    expect(screen.getByText("Response assertion may be invalid")).toBeInTheDocument();
  });
});


describe("ApiAssetsPage maintenance task actions", () => {
  it("reuses the existing APIs for repair, completion, ignore, and reanalysis", async () => {
    const user = userEvent.setup();
    const task = {
      id: 31,
      project_id: 1,
      asset_id: 7,
      title: "Create order changed",
      status: "open",
      created_at: "2026-07-30T09:00:00Z",
      resolved_at: null,
      analysis: {
        change_type: "update",
        asset: { id: 7, name: "Create order", method: "POST", path: "/api/orders", version: 2 },
        diff: {},
        impacts: { asset_scenarios: [], automation_scenarios: [], test_plans: [], risky_rules: [] },
        repair_suggestions: [],
      },
    };
    const repairedTask = {
      ...task,
      analysis: {
        ...task.analysis,
        repair_source: "ai",
        repair_suggestions: [{ id: "repair-1", interface_id: 7, interface_name: "Create order", reason: "Update path", patch: { path: "/api/v2/orders" } }],
      },
    };
    mocks.api.listApiAssetTasks.mockResolvedValue([task]);
    mocks.api.apiAssetStats.mockResolvedValue({ total_assets: 1, active_assets: 1, scenario_refs: 0, open_tasks: 1 });
    mocks.api.generateApiAssetTaskRepair.mockResolvedValue(repairedTask);
    mocks.api.applyApiAssetTaskRepair.mockResolvedValue({ ...repairedTask, status: "resolved" });
    mocks.api.reanalyzeApiAssetTask.mockResolvedValue({ ...task, analysis: { ...task.analysis, change_type: "reanalyze" } });
    mocks.api.updateApiAssetTask.mockImplementation((_projectId, _taskId, payload) => Promise.resolve({ ...task, status: payload.status }));

    render(<ApiAssetsPage />);

    expect(await screen.findByText("Create order")).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: /\u5f85\u7ef4\u62a4\u4efb\u52a1\s*1/ }));

    await user.click(screen.getByRole("button", { name: "\u0041\u0049 \u4fee\u590d" }));
    await waitFor(() => expect(mocks.api.generateApiAssetTaskRepair).toHaveBeenCalledWith(1, 31));
    expect(await screen.findByRole("heading", { name: "\u0041\u0049 \u4fee\u590d\u5efa\u8bae" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "\u786e\u8ba4\u5e94\u7528" }));
    await waitFor(() => expect(mocks.api.applyApiAssetTaskRepair).toHaveBeenCalledWith(1, 31, { suggestion_ids: ["repair-1"] }));

    await user.click(screen.getByRole("button", { name: "\u91cd\u65b0\u5206\u6790" }));
    await waitFor(() => expect(mocks.api.reanalyzeApiAssetTask).toHaveBeenCalledWith(1, 31));

    await user.click(screen.getByRole("button", { name: "\u5b8c\u6210" }));
    await waitFor(() => expect(mocks.api.updateApiAssetTask).toHaveBeenCalledWith(1, 31, { status: "resolved" }));

    await user.click(screen.getByRole("button", { name: "\u5ffd\u7565" }));
    await waitFor(() => expect(mocks.api.updateApiAssetTask).toHaveBeenCalledWith(1, 31, { status: "ignored" }));
  });
});


describe("ApiAssetsPage maintenance phase two", () => {
  it("loads a server page, batches selected tasks, and renders persisted history", async () => {
    const user = userEvent.setup();
    const task = {
      id: 41, project_id: 1, asset_id: 7, title: "A very long maintenance task title for order creation compatibility",
      status: "open", created_at: "2026-07-30T09:00:00Z", resolved_at: null,
      analysis: {
        change_type: "update", asset: { id: 7, name: "Create order", method: "POST", path: "/api/orders", version: 3 },
        diff: {}, impacts: { asset_scenarios: [], automation_scenarios: [], test_plans: [], risky_rules: [] },
        repair_suggestions: [], history: [{ action: "created", at: "2026-07-30T09:00:00Z", to_status: "open" }],
      },
    };
    mocks.api.listApiAssetTasks.mockResolvedValue({ items: [task], total: 1, page: 1, page_size: 20, pages: 1 });
    mocks.api.apiAssetStats.mockResolvedValue({ total_assets: 1, active_assets: 1, scenario_refs: 0, open_tasks: 1 });
    mocks.api.batchApiAssetTasks.mockResolvedValue({ updated: 1, tasks: [{ ...task, status: "resolved" }] });

    const { container } = render(<ApiAssetsPage />);
    expect(await screen.findByText("Create order")).toBeInTheDocument();
    await waitFor(() => expect(mocks.api.listApiAssetTasks).toHaveBeenCalledWith(1, {
      paged: true, q: "", status: "open", page: 1, page_size: 20,
    }));
    await user.click(screen.getByRole("tab", { name: /\u5f85\u7ef4\u62a4\u4efb\u52a1\s*1/ }));
    expect(container.querySelector(".api-maintenance-overview")).not.toBeInTheDocument();
    const taskButton = screen.getByRole("button", { name: task.title });
    expect(taskButton.closest("td")).toHaveClass("api-maintenance-title-cell");

    await user.click(screen.getByRole("checkbox", { name: "\u9009\u62e9\u4efb\u52a1 " + task.title }));
    await user.click(screen.getByRole("button", { name: "\u6279\u91cf\u5b8c\u6210" }));
    await waitFor(() => expect(mocks.api.batchApiAssetTasks).toHaveBeenCalledWith(1, { task_ids: [41], action: "resolved" }));

    await user.click(screen.getByRole("button", { name: task.title }));
    await user.click(screen.getByRole("tab", { name: "\u5904\u7406\u8bb0\u5f55" }));
    expect(screen.getByText("\u4efb\u52a1\u521b\u5efa" )).toBeInTheDocument();
  });
});


describe("ApiAssetsPage request parameter editor", () => {
  it("splits address query and submits canonical request sections", async () => {
    const user = userEvent.setup();
    mocks.api.createApiAsset.mockResolvedValue({ id: 9 });

    render(<ApiAssetsPage />);

    expect(await screen.findByText("Create order")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "新增接口" }));
    await user.type(screen.getByLabelText("接口名称"), "User detail");
    await user.click(screen.getByLabelText("接口路径"));
    await user.paste("/users/{user_id}?page=1&tag=api&tag=smoke");
    await user.tab();

    expect(screen.getByRole("tab", { name: /Path/ })).toBeInTheDocument();
    await user.click(screen.getByLabelText("Path参数值1"));
    await user.paste("{{userId}}");
    await user.click(screen.getByRole("tab", { name: /Query/ }));
    expect(screen.getByDisplayValue("page")).toBeInTheDocument();
    expect(screen.getAllByDisplayValue("tag")).toHaveLength(2);

    await user.click(screen.getByRole("tab", { name: /Body/ }));
    expect(screen.getByRole("radio", { name: "none" })).toBeChecked();
    expect(screen.getByRole("radio", { name: "form-data" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "urlencoded" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "binary" })).toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: "raw" }));
    await user.selectOptions(screen.getByLabelText("Raw 格式"), "json");
    await user.clear(screen.getByLabelText("JSON 内容"));
    await user.click(screen.getByLabelText("JSON 内容"));
    await user.paste('{"enabled":true}');
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() => expect(mocks.api.createApiAsset).toHaveBeenCalledWith(1, expect.objectContaining({
      name: "User detail",
      method: "GET",
      path: "/users/{user_id}",
      request_schema: {
        schema_version: 2,
        path: [expect.objectContaining({ name: "user_id", value: "{{userId}}", required: true, enabled: true })],
        query: [
          expect.objectContaining({ name: "page", value: "1" }),
          expect.objectContaining({ name: "tag", value: "api" }),
          expect.objectContaining({ name: "tag", value: "smoke" }),
        ],
        headers: [],
        body: { type: "json", content: { enabled: true } },
      },
    })));
  });

  it("shows canonical request sections in the detail drawer", async () => {
    const user = userEvent.setup();
    render(<ApiAssetsPage />);

    await user.click(await screen.findByText("Create order"));
    expect(await screen.findByRole("heading", { name: "接口详情" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /Header/ })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: /Header/ }));
    expect(screen.getByText("Authorization")).toBeInTheDocument();
  });
});