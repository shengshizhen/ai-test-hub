import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const uiApi = vi.hoisted(() => ({
  listCases: vi.fn(),
  listEligibleUiCases: vi.fn(),
  getCase: vi.fn(),
  planCase: vi.fn(),
  createCase: vi.fn(),
  updateCase: vi.fn(),
  deleteCase: vi.fn(),
  compileCase: vi.fn(),
  getCasePlan: vi.fn(),
  getCaseScript: vi.fn(),
  confirmCaseScriptReview: vi.fn(),
  rejectCaseScriptReview: vi.fn(),
  debugCase: vi.fn(),
  startCaseSelfHealing: vi.fn(),
  getCaseSelfHealing: vi.fn(),
  listElements: vi.fn(),
  listElementsForReview: vi.fn(),
  reviewElement: vi.fn(),
  batchAcceptElements: vi.fn(),
  batchDeleteElements: vi.fn(),
  createElement: vi.fn(),
  getElement: vi.fn(),
  updateElement: vi.fn(),
  deleteElement: vi.fn(),
  importElements: vi.fn(),
  importElementsFromUrl: vi.fn(),
  getElementImport: vi.fn(),
  listElementImports: vi.fn(),
  getElementImportSource: vi.fn(),
  getElementImportResult: vi.fn(),
  listAuthProfiles: vi.fn(),
  listLocalCollectors: vi.fn(),
  createLocalCollector: vi.fn(),
  rotateLocalCollectorToken: vi.fn(),
  deleteLocalCollector: vi.fn(),
  listStateExplorations: vi.fn(),
  createStateExploration: vi.fn(),
  listPageStates: vi.fn(),
  createAuthProfile: vi.fn(),
  updateAuthProfile: vi.fn(),
  deleteAuthProfile: vi.fn(),
  startAuthLogin: vi.fn(),
  saveAuthLogin: vi.fn(),
  cancelAuthLogin: vi.fn(),
  verifyAuthProfile: vi.fn(),
  listPlans: vi.fn(),
  getPlan: vi.fn(),
  createPlan: vi.fn(),
  updatePlan: vi.fn(),
  deletePlan: vi.fn(),
  runPlan: vi.fn(),
  syncPlan: vi.fn(),
  listReports: vi.fn(),
  getReport: vi.fn(),
  deleteReport: vi.fn(),
}));

const toast = vi.hoisted(() => ({ show: vi.fn() }));

const projectContext = vi.hoisted(() => ({
  projectId: 1,
  projects: [{ id: 1, name: "Automation UI Project" }],
}));

vi.mock("../../api.js", () => ({
  ApiError: class ApiError extends Error {
    constructor(message, status) {
      super(message);
      this.status = status;
    }
  },
  automationApi: {
    api: {
      listScenarios: vi.fn(),
      listEnvironments: vi.fn(),
      createEnvironment: vi.fn(),
      updateEnvironment: vi.fn(),
      deleteEnvironment: vi.fn(),
      listReports: vi.fn(),
      getReport: vi.fn(),
      deleteReport: vi.fn(),
      getScenario: vi.fn(),
      getInterface: vi.fn(),
      listInterfaces: vi.fn(),
      listScenarioRuns: vi.fn(),
      getScenarioRun: vi.fn(),
      getRun: vi.fn(),
      cancelRun: vi.fn(),
      debugScenario: vi.fn(),
      preflightScenario: vi.fn(),
      variableizeScenario: vi.fn(),
      variableizeInterface: vi.fn(),
      batchScenarios: vi.fn(),
      updateInterface: vi.fn(),
      deleteInterface: vi.fn(),
      listTestPlans: vi.fn(),
      createTestPlan: vi.fn(),
      getTestPlan: vi.fn(),
      updateTestPlan: vi.fn(),
      batchTestPlans: vi.fn(),
      deleteTestPlan: vi.fn(),
      runTestPlan: vi.fn(),
    },
    ui: uiApi,
  },
}));

vi.mock("../../context/ProjectContext.jsx", () => ({
  useProject: () => projectContext,
}));

vi.mock("../../components/Toast.jsx", () => ({
  useToast: () => toast,
}));

import { ApiError, automationApi } from "../../api.js";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { ApiEnvironmentPage, ApiReportPage, ApiScenarioDetailPage, ApiScenarioPage, ApiTestingPage, UiCasePage, UiElementPage, UiPlanPage, UiReportPage } from "./AutomationWorkbenchPages.jsx";

beforeEach(() => {
  vi.clearAllMocks();
  projectContext.projectId = 1;
  projectContext.projects = [{ id: 1, name: "Automation UI Project" }];
  uiApi.listElementImports.mockResolvedValue([]);
  uiApi.listEligibleUiCases.mockResolvedValue([]);
  uiApi.listElementsForReview.mockResolvedValue([]);
  uiApi.listAuthProfiles.mockResolvedValue([]);
  uiApi.listLocalCollectors.mockResolvedValue([]);
  uiApi.listStateExplorations.mockResolvedValue([]);
});

describe("UiElementPage element dialogs", () => {
  it("paginates element rows with ten items by default", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue(Array.from({ length: 11 }, (_, index) => ({
      id: index + 1,
      name: `Element ${index + 1}`,
      selector_type: "css",
      selector: `#element-${index + 1}`,
      page_name: "Home",
      source_kind: "imported",
      created_at: "2026-07-31T10:00:00Z",
    })));

    render(<UiElementPage />);

    expect(await screen.findByText("Element 1")).toBeInTheDocument();
    expect(screen.queryByText("Element 11")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "下一页" }));
    expect(await screen.findByText("Element 11")).toBeInTheDocument();
    expect(screen.queryByText("Element 1")).not.toBeInTheDocument();
  });

  it("shows latest import and history review tabs", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listElementsForReview.mockImplementation((_projectId, group) => Promise.resolve(group === "latest"
      ? [{ id: 21, name: "Latest parsed element", selector: "#latest", confidence_score: 90, confidence_details: {}, review_status: "pending_review" }]
      : [{ id: 20, name: "Historical element", selector: "#history", confidence_score: 70, confidence_details: {}, review_status: "pending_review", page_name: "", page_url: "" }]));
    uiApi.reviewElement.mockResolvedValue({ id: 20, review_status: "accepted" });
    render(<UiElementPage />);
    await user.click(await screen.findByRole("button", { name: new RegExp("\u5f85\u5ba1\u6838") }));
    expect(screen.getByText(/请每次只选择一个页面的元素/)).toBeInTheDocument();
    expect(await screen.findByText("Latest parsed element")).toBeInTheDocument();
    expect(screen.queryByText("Historical element")).not.toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: new RegExp("\u5386\u53f2\u5143\u7d20") }));
    expect(await screen.findByText("Historical element")).toBeInTheDocument();
    expect(screen.getByText("未设置")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "\u91c7\u7eb3" }));
    expect(screen.getByRole("heading", { name: "确认元素页面归属" })).toBeInTheDocument();
    expect(uiApi.reviewElement).not.toHaveBeenCalled();
    await user.type(screen.getByLabelText(/页面名称/), "登录页");
    await user.type(screen.getByLabelText(/页面地址/), "https://example.test/login");
    await user.click(screen.getByRole("button", { name: "确认审核通过" }));
    await waitFor(() => expect(uiApi.reviewElement).toHaveBeenCalledWith(1, 20, {
      action: "accept",
      page_name: "登录页",
      page_url: "https://example.test/login",
    }));
  });

  it("batch accepts selected review elements after confirming one page", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listElementsForReview.mockImplementation((_projectId, group) => Promise.resolve(group === "latest" ? [{ id: 11, name: "Pending element", selector: "#pending", confidence_score: 88, confidence_details: {}, review_status: "pending_review", page_name: "", page_url: "" }] : []));
    uiApi.batchAcceptElements.mockResolvedValue({ accepted_count: 1 });
    render(<UiElementPage />);
    await user.click(await screen.findByRole("button", { name: new RegExp("\u5f85\u5ba1\u6838") }));
    await user.click(screen.getByRole("checkbox", { name: "\u9009\u62e9 Pending element" }));
    await user.click(screen.getByRole("button", { name: "\u6279\u91cf\u5ba1\u6838\u901a\u8fc7" }));
    expect(screen.getByRole("heading", { name: "确认元素页面归属" })).toBeInTheDocument();
    expect(screen.getByText("本次将审核通过 1 个元素")).toBeInTheDocument();
    await user.type(screen.getByLabelText(/页面名称/), "登录页");
    await user.click(screen.getByRole("button", { name: "确认审核通过" }));
    await waitFor(() => expect(uiApi.batchAcceptElements).toHaveBeenCalledWith(1, {
      element_ids: [11],
      page_name: "登录页",
      page_url: "",
    }));
  });

  it("edits only the name of a pending review element", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listElementsForReview.mockImplementation((_projectId, group) => Promise.resolve(group === "latest"
      ? [{ id: 31, name: "旧元素名称", selector: "#save", confidence_score: 88, confidence_details: {}, review_status: "pending_review" }]
      : []));
    uiApi.updateElement.mockResolvedValue({ id: 31, name: "新元素名称", review_status: "pending_review" });

    render(<UiElementPage />);
    await user.click(await screen.findByRole("button", { name: new RegExp("待审核") }));
    await user.click(await screen.findByRole("button", { name: "编辑" }));
    const input = screen.getByDisplayValue("旧元素名称");
    await user.clear(input);
    await user.type(input, "新元素名称");
    await user.click(screen.getByRole("button", { name: "保存名称" }));

    await waitFor(() => expect(uiApi.updateElement).toHaveBeenCalledWith(1, 31, { name: "新元素名称" }));
    expect(uiApi.reviewElement).not.toHaveBeenCalled();
  });

  it("batch deletes selected pending review elements", async () => {
    const user = userEvent.setup();
    const confirmSpy = vi.spyOn(window, "confirm").mockReturnValue(true);
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listElementsForReview.mockResolvedValue([{ id: 41, name: "待删除元素", selector: "#remove", confidence_score: 72, confidence_details: {}, review_status: "pending_review" }]);
    uiApi.batchDeleteElements.mockResolvedValue({ deleted_count: 1, element_ids: [41] });

    render(<UiElementPage />);
    await user.click(await screen.findByRole("button", { name: new RegExp("待审核") }));
    await user.click(screen.getByRole("checkbox", { name: "选择 待删除元素" }));
    await user.click(screen.getByRole("button", { name: "批量删除" }));

    await waitFor(() => expect(uiApi.batchDeleteElements).toHaveBeenCalledWith(1, [41]));
    expect(screen.getByText("已选择 0 项")).toBeInTheDocument();
    confirmSpy.mockRestore();
  });

  it("supports Playwright selector type in the element editor", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.createElement.mockResolvedValue({ id: 51, name: "保存按钮", selector_type: "playwright" });

    render(<UiElementPage />);
    await user.click(await screen.findByRole("button", { name: "新增元素" }));
    expect(screen.getByRole("option", { name: "Playwright 定位器" })).toHaveValue("playwright");
    await user.selectOptions(screen.getByDisplayValue("CSS 选择器"), "playwright");
    await user.type(screen.getByPlaceholderText("请输入元素的中文名称，如：登录按钮"), "保存按钮");
    await user.type(screen.getByPlaceholderText("例如：#login-btn、.submit、//div/button"), "page.getByRole('button')");
    await user.type(screen.getByPlaceholderText("例如：登录页、首页"), "编辑页");
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() => expect(uiApi.createElement).toHaveBeenCalledWith(1, expect.objectContaining({
      selector_type: "playwright",
      selector: "page.getByRole('button')",
    })));
  });
  it("uses the dedicated fixed element table layout", async () => {
    uiApi.listElements.mockResolvedValue([{ id: 1, name: "Long element name", selector_type: "css", selector: "#very-long-selector", page_name: "Workbench", source_kind: "imported", confidence_score: 92 }]);
    render(<UiElementPage />);
    await waitFor(() => expect(uiApi.listElements).toHaveBeenCalledWith(1));
    expect(document.querySelector(".automation-ui-element-table")).toBeInTheDocument();
    expect(document.querySelector(".automation-ui-element-table-wrap")).toBeInTheDocument();
  });
  it("creates manual elements and imports HTML without an AI model field", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.createElement.mockResolvedValue({ id: 1, name: "登录按钮" });
    uiApi.importElements.mockResolvedValue({
      id: 9,
      status: "completed",
      page_name: "登录页",
      summary: { element_count: 1 },
    });
    uiApi.getElementImport.mockResolvedValue({
      id: 9,
      status: "completed",
      page_name: "登录页",
      summary: { element_count: 1 },
    });

    render(<UiElementPage />);

    await waitFor(() => expect(uiApi.listElements).toHaveBeenCalledWith(1));
    await user.click(screen.getByRole("button", { name: "新增元素" }));
    expect(screen.getByRole("heading", { name: "新增元素" })).toBeInTheDocument();
    expect(screen.getByPlaceholderText("请输入元素的中文名称，如：登录按钮")).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText("请输入元素的中文名称，如：登录按钮"), "登录按钮");
    await user.type(screen.getByPlaceholderText("例如：#login-btn、.submit、//div/button"), "#login");
    await user.type(screen.getByPlaceholderText("例如：登录页、首页"), "登录页");
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() => expect(uiApi.createElement).toHaveBeenCalledWith(1, expect.objectContaining({
      name: "登录按钮",
      page_name: "登录页",
      selector: "#login",
    })));

    await user.click(screen.getByRole("button", { name: "导入元素" }));
    expect(screen.getByRole("heading", { name: "导入元素" })).toBeInTheDocument();
    expect(screen.queryByText("AI 模型")).not.toBeInTheDocument();

    await user.type(screen.getByPlaceholderText("例如：登录页、首页"), "登录页");
    const file = new File(["<button id=\"login\">Login</button>"], "login.html", { type: "text/html" });
    const input = document.querySelector('input[type="file"]');
    await user.upload(input, file);
    await user.click(screen.getByRole("button", { name: "保存并解析" }));

    await waitFor(() => expect(uiApi.importElements).toHaveBeenCalledWith(1, expect.objectContaining({
      page_name: "登录页",
      htmlFile: file,
    })));
    expect(screen.queryByRole("heading", { name: "导入元素" })).not.toBeInTheDocument();
  });

  it("shows upload history with source and formatted result previews", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listElementImports.mockResolvedValue([
      {
        id: 12,
        page_name: "工作台",
        file_name: "workspace.html",
        status: "failed",
        summary: { element_count: 0 },
        error: "未解析到可操作元素，请上传包含完整页面 DOM 的 HTML 文件",
        extracted_md_path: "extracted-elements.md",
        extracted_json_path: "extracted-elements.json",
        created_at: "2026-07-30T10:00:00Z",
      },
    ]);
    uiApi.getElementImportSource.mockResolvedValue({
      file_name: "workspace.html",
      content: "<html><body></body></html>",
    });
    uiApi.getElementImportResult.mockResolvedValue({
      markdown: "# 工作台解析结果\n\n未提取到元素",
      json: { summary: { testableElementCount: 0 } },
    });

    render(<UiElementPage />);

    await user.click(await screen.findByRole("button", { name: "上传记录" }));
    const drawer = within(screen.getByRole("complementary"));
    expect(drawer.getByRole("heading", { name: "上传记录" })).toBeInTheDocument();
    expect(drawer.getByText("workspace.html")).toBeInTheDocument();
    expect(drawer.getByText("解析失败")).toBeInTheDocument();
    expect(drawer.getByText(/未解析到可操作元素/)).toBeInTheDocument();

    await user.click(drawer.getByRole("button", { name: "查看文档" }));
    expect(await screen.findByRole("heading", { name: "上传文档：workspace.html" })).toBeInTheDocument();
    expect(screen.getByText("<html><body></body></html>")).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "×" }).at(-1));

    await user.click(drawer.getByRole("button", { name: "查看结果" }));
    expect(await screen.findByRole("heading", { name: "解析结果：workspace.html" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "工作台解析结果" })).toBeInTheDocument();
    expect(screen.getByText(/testableElementCount/)).toBeInTheDocument();
  });

  it("imports elements from a URL with a saved login identity", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listAuthProfiles.mockResolvedValue([
      { id: 7, name: "测试环境登录态", status: "valid", has_storage_state: true },
    ]);
    uiApi.importElementsFromUrl.mockResolvedValue({ id: 18, status: "completed" });

    render(<UiElementPage />);

    await user.click(await screen.findByRole("button", { name: "导入元素" }));
    await user.click(screen.getByRole("button", { name: "URL 在线采集" }));
    await user.type(screen.getByPlaceholderText("例如：工作台、首页"), "工作台");
    await user.type(screen.getByPlaceholderText("https://example.com/workbench"), "https://example.com/workbench");
    await user.selectOptions(screen.getByLabelText("登录身份"), "7");
    await user.click(screen.getByRole("button", { name: "采集并解析" }));

    await waitFor(() => expect(uiApi.importElementsFromUrl).toHaveBeenCalledWith(1, {
      page_name: "工作台",
      page_url: "https://example.com/workbench",
      auth_profile_id: 7,
    }));
  });

  it("creates and saves a project login identity", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listAuthProfiles.mockResolvedValue([
      { id: 9, name: "内网身份", environment: "test", login_url: "https://example.com/login", target_url: "https://example.com/workbench", status: "valid", has_storage_state: true },
    ]);
    uiApi.createAuthProfile.mockResolvedValue({ id: 9 });
    uiApi.startAuthLogin.mockResolvedValue({ session_id: "session-1" });
    uiApi.saveAuthLogin.mockResolvedValue({ id: 9, status: "valid", has_storage_state: true });
    let resolveVerify;
    uiApi.verifyAuthProfile.mockImplementation(() => new Promise((resolve) => { resolveVerify = resolve; }));

    render(<UiElementPage />);

    await user.click(await screen.findByRole("button", { name: "登录身份" }));
    const drawer = within(screen.getByRole("complementary"));
    expect(drawer.getByText("内网身份")).toBeInTheDocument();
    await user.click(drawer.getByRole("button", { name: "新增身份" }));
    await user.type(drawer.getByPlaceholderText("例如：测试环境管理员"), "测试身份");
    await user.type(drawer.getByPlaceholderText("https://example.com/login"), "https://example.com/login");
    await user.type(drawer.getByPlaceholderText("https://example.com/workbench"), "https://example.com/workbench");
    await user.click(drawer.getByRole("button", { name: "保存身份" }));

    await waitFor(() => expect(uiApi.createAuthProfile).toHaveBeenCalledWith(1, expect.objectContaining({
      name: "测试身份",
      login_url: "https://example.com/login",
      target_url: "https://example.com/workbench",
    })));

    await user.click(drawer.getByRole("button", { name: "打开登录窗口" }));
    await waitFor(() => expect(uiApi.startAuthLogin).toHaveBeenCalledWith(1, 9));
    await user.click(drawer.getByRole("button", { name: "保存登录态" }));
    await waitFor(() => expect(uiApi.saveAuthLogin).toHaveBeenCalledWith(1, 9, "session-1"));
    await user.click(drawer.getByRole("button", { name: "验证" }));
    expect(drawer.getByRole("button", { name: "验证中" })).toBeDisabled();
    resolveVerify({ valid: true, final_url: "https://example.com/workbench" });
    await waitFor(() => expect(uiApi.verifyAuthProfile).toHaveBeenCalledWith(1, 9));
  });

  it("uploads an optional screenshot for DOM and image fusion", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.importElements.mockResolvedValue({ id: 22, status: "completed", summary: { element_count: 1 } });

    render(<UiElementPage />);

    await user.click(await screen.findByRole("button", { name: "导入元素" }));
    await user.type(screen.getByPlaceholderText("例如：登录页、首页"), "工作台");
    const htmlFile = new File(["<button id='create'>Create</button>"], "workbench.html", { type: "text/html" });
    const screenshotFile = new File(["image"], "workbench.png", { type: "image/png" });
    await user.upload(document.querySelector('input[accept*=".html"]'), htmlFile);
    await user.upload(document.querySelector('input[accept*="image/png"]'), screenshotFile);
    await user.click(screen.getByRole("button", { name: "保存并解析" }));

    await waitFor(() => expect(uiApi.importElements).toHaveBeenCalledWith(1, expect.objectContaining({
      page_name: "工作台",
      htmlFile,
      screenshotFile,
    })));
  });

  it("manages local collectors and shows the one-time connection token", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listLocalCollectors.mockResolvedValue([
      { id: 5, name: "开发机 Edge", status: "offline", browser: "", version: "", last_seen_at: null, last_capture_at: null },
    ]);
    uiApi.createLocalCollector.mockResolvedValue({
      id: 6,
      name: "办公机 Chrome",
      status: "offline",
      token: "collector-secret-token",
    });
    uiApi.rotateLocalCollectorToken.mockResolvedValue({
      id: 5,
      name: "开发机 Edge",
      status: "offline",
      token: "rotated-secret-token",
    });

    render(<UiElementPage />);

    await user.click(await screen.findByRole("button", { name: "本地采集器" }));
    const drawer = within(screen.getByRole("complementary"));
    expect(drawer.getAllByText(/点选元素/).length).toBeGreaterThan(0);
    expect(drawer.getAllByText(/待审核/).length).toBeGreaterThan(0);
    expect(drawer.getByText(/PageObject/)).toBeInTheDocument();
    expect(await drawer.findByText("开发机 Edge")).toBeInTheDocument();
    expect(drawer.getByText("离线")).toBeInTheDocument();

    await user.click(drawer.getByRole("button", { name: "新增采集器" }));
    await user.type(screen.getByPlaceholderText("例如：办公机 Chrome"), "办公机 Chrome");
    await user.click(screen.getByRole("button", { name: "创建采集器" }));

    await waitFor(() => expect(uiApi.createLocalCollector).toHaveBeenCalledWith(1, { name: "办公机 Chrome" }));
    expect(screen.getByText("collector-secret-token")).toBeInTheDocument();
    expect(screen.getByText(/令牌只显示一次/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "关闭连接信息" }));
    await user.click(drawer.getByRole("button", { name: "轮换令牌" }));
    await waitFor(() => expect(uiApi.rotateLocalCollectorToken).toHaveBeenCalledWith(1, 5));
    expect(screen.getByText("rotated-secret-token")).toBeInTheDocument();
  });

  it("starts page state exploration with a saved login identity", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listAuthProfiles.mockResolvedValue([{ id: 7, name: "测试身份", status: "valid", has_storage_state: true }]);
    uiApi.createStateExploration.mockResolvedValue({ id: 31, status: "completed", state_count: 4 });

    render(<UiElementPage />);

    await user.click(await screen.findByRole("button", { name: "状态探索" }));
    await user.type(screen.getByPlaceholderText("例如：首页、工作台"), "工作台");
    await user.type(screen.getByPlaceholderText("https://example.com/home"), "https://example.com/home");
    await user.selectOptions(screen.getByLabelText("探索登录身份"), "7");
    await user.click(screen.getByRole("button", { name: "开始探索" }));

    await waitFor(() => expect(uiApi.createStateExploration).toHaveBeenCalledWith(1, {
      page_name: "工作台",
      page_url: "https://example.com/home",
      auth_profile_id: 7,
      max_states: 30,
    }));
  });

  it("shows multi-page state exploration results", async () => {
    const user = userEvent.setup();
    uiApi.listElements.mockResolvedValue([]);
    uiApi.listStateExplorations.mockResolvedValue([{ id: 31, page_name: "工作台", page_url: "https://example.com/home", status: "completed", state_count: 3, created_at: "2026-07-31T10:00:00Z" }]);
    uiApi.listPageStates.mockResolvedValue([
      { id: 1, state_name: "默认状态", state_type: "default", page_url: "https://example.com/home", trigger_action: "navigate", metadata: { element_count: 8 } },
      { id: 2, state_name: "用户菜单展开", state_type: "dropdown", page_url: "https://example.com/home", trigger_action: "click", metadata: { element_count: 11 } },
      { id: 3, state_name: "设置页面", state_type: "page", page_url: "https://example.com/settings", trigger_action: "click", metadata: { element_count: 4 } },
    ]);

    render(<UiElementPage />);

    await user.click(await screen.findByRole("button", { name: "状态管理" }));
    const drawer = within(screen.getByRole("complementary"));
    expect(await drawer.findByText("工作台")).toBeInTheDocument();
    await user.click(drawer.getByRole("button", { name: "查看状态" }));
    await waitFor(() => expect(uiApi.listPageStates).toHaveBeenCalledWith(1, 31));
    expect(drawer.getByText("用户菜单展开")).toBeInTheDocument();
    expect(drawer.getByText("设置页面")).toBeInTheDocument();
    expect(drawer.getByText("下拉框")).toBeInTheDocument();
  });
});
describe("UiCasePage intelligent UI actions", () => {
  it("shows planned case status in Chinese", async () => {
    uiApi.listCases.mockResolvedValue([
      {
        id: 1,
        name: "????",
        natural_language: "?????",
        assertion_text: "????",
        priority: "P0",
        status: "planned",
        created_at: "2026-08-05T11:00:00Z",
      },
    ]);

    render(<UiCasePage />);

    expect(await screen.findByText("\u5df2\u89c4\u5212")).toBeInTheDocument();
    expect(screen.queryByText("planned")).not.toBeInTheDocument();
  });

  it("clears current project data immediately when selected project changes", async () => {
    uiApi.listCases.mockImplementation((pid) => {
      if (pid === 1) {
        return Promise.resolve([
          {
            id: 7,
            name: "Project 1 Case",
            target_url: "https://project-one.test",
            steps: [],
            status: "draft",
            created_at: "2026-07-28T10:00:00Z",
          },
        ]);
      }
      return new Promise(() => {});
    });

    const { rerender } = render(<UiCasePage />);

    expect(await screen.findByRole("button", { name: "Project 1 Case" })).toBeInTheDocument();

    projectContext.projectId = 2;
    projectContext.projects = [{ id: 2, name: "Automation UI Project 2" }];
    rerender(<UiCasePage />);

    await waitFor(() => expect(uiApi.listCases).toHaveBeenCalledWith(2));
    expect(screen.queryByRole("button", { name: "Project 1 Case" })).not.toBeInTheDocument();
    expect(screen.getByText("加载中...")).toBeInTheDocument();
  });

  it("does not restore previous project rows when the next project load fails", async () => {
    uiApi.listCases.mockImplementation((pid) => {
      if (pid === 1) {
        return Promise.resolve([
          {
            id: 7,
            name: "Project 1 Case",
            target_url: "https://project-one.test",
            steps: [],
            status: "draft",
            created_at: "2026-07-28T10:00:00Z",
          },
        ]);
      }
      return Promise.reject(new Error("project 2 load failed"));
    });

    const { rerender } = render(<UiCasePage />);

    expect(await screen.findByRole("button", { name: "Project 1 Case" })).toBeInTheDocument();

    projectContext.projectId = 2;
    projectContext.projects = [{ id: 2, name: "Automation UI Project 2" }];
    rerender(<UiCasePage />);

    await waitFor(() => expect(toast.show).toHaveBeenCalledWith("加载失败"));
    expect(screen.queryByRole("button", { name: "Project 1 Case" })).not.toBeInTheDocument();
    expect(screen.getByText("暂无数据")).toBeInTheDocument();
  });

  it("clears scenario detail when selected project cannot access the current scenario", async () => {
    automationApi.api.getScenario.mockImplementation((pid) => {
      if (pid === 1) {
        return Promise.resolve({
          id: 3,
          name: "Project 1 Scenario",
          module: "Module A",
          status: "pending_debug",
          interface_count: 0,
          latest_run: null,
        });
      }
      return Promise.reject(new Error("forbidden"));
    });
    automationApi.api.listInterfaces.mockResolvedValue([]);
    automationApi.api.listEnvironments.mockResolvedValue([]);
    automationApi.api.listScenarioRuns.mockResolvedValue([]);

    const { rerender } = render(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Project 1 Scenario")).toBeInTheDocument();

    projectContext.projectId = 2;
    projectContext.projects = [{ id: 2, name: "Automation UI Project 2" }];
    rerender(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => expect(toast.show).toHaveBeenCalledWith("加载场景详情失败"));
    expect(screen.queryByText("Project 1 Scenario")).not.toBeInTheDocument();
    expect(screen.getByText("场景不存在")).toBeInTheDocument();
  });
  it("renders searchable case columns and runs case actions", async () => {
    const user = userEvent.setup();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    uiApi.listCases.mockResolvedValue([
      {
        id: 7,
        name: "Login success",
        project_name: "Automation UI Project",
        natural_language: "click login and open home",
        assertion_text: "home page visible",
        priority: "P1",
        steps: [],
        status: "passed",
        script_review_status: "pending_review",
        created_at: "2026-07-28T10:00:00Z",
      },
      {
        id: 8,
        name: "Billing checkout",
        project_name: "Billing Project",
        natural_language: "submit order",
        assertion_text: "order created",
        priority: "P2",
        steps: [],
        status: "pending_debug",
        created_at: "2026-07-28T10:01:00Z",
      },
    ]);
    uiApi.getCaseScript.mockResolvedValue({
      case_id: 7,
      script_path: "backend/app/modules/automation/ui_automation/generated_cases/login/test_login.py",
      content: "from app.modules.automation.framework import AutomationRuntime",
      script_review_status: "pending_review",
      review_message: "脚本已自愈，待人工审核",
    });
    uiApi.debugCase.mockResolvedValue({
      id: 1,
      status: "passed",
      summary: { total: 1, passed: 1, failed: 0 },
      report: { content: "# report", summary: { total: 1, passed: 1, failed: 0 } },
    });
    uiApi.deleteCase.mockResolvedValue({});

    render(<UiCasePage />);

    await waitFor(() => expect(uiApi.listCases).toHaveBeenCalledWith(1));
    expect(await screen.findByRole("button", { name: "Login success" })).toBeInTheDocument();
    expect(screen.getByText("Automation UI Project")).toBeInTheDocument();
    expect(screen.getByText("click login and open home")).toBeInTheDocument();
    expect(screen.getByText("home page visible")).toBeInTheDocument();
    expect(screen.getByText("P1")).toBeInTheDocument();
    expect(screen.getByText("click login and open home").closest("table")).toHaveClass("automation-fixed-table");
    expect(screen.getByText("click login and open home").closest("td")).toHaveClass("automation-ellipsis-cell");
    expect(screen.getByText("click login and open home").closest("td")).toHaveAttribute("title", "click login and open home");
    expect(screen.getByRole("button", { name: "Login success" }).closest("td")).toHaveAttribute("title", "Login success");
    expect(screen.getByText("click login and open home").closest(".automation-table-wrap")).toHaveClass("automation-hide-scrollbar");
    expect(screen.getByRole("button", { name: "Login success" }).closest("tr").querySelector("td:last-child")).toHaveClass("automation-sticky-actions-cell");
    const loginRow = screen.getByRole("button", { name: "Login success" }).closest("tr");
    const billingRow = screen.getByRole("button", { name: "Billing checkout" }).closest("tr");
    expect(within(loginRow).getByText("自愈待审核")).toBeInTheDocument();
    expect(within(loginRow).getByRole("button", { name: "查看脚本" })).not.toBeDisabled();
    expect(within(billingRow).getByRole("button", { name: "查看脚本" })).toBeDisabled();

    const search = screen.getByPlaceholderText("搜索用例名称、项目或自然语言用例");
    await user.type(search, "billing");
    expect(screen.queryByRole("button", { name: "Login success" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Billing checkout" })).toBeInTheDocument();

    await user.clear(search);
    await user.click(screen.getAllByRole("button", { name: "查看脚本" })[0]);
    await waitFor(() => expect(uiApi.getCaseScript).toHaveBeenCalledWith(1, 7));
    expect(await screen.findByText("脚本已自愈，待人工审核")).toBeInTheDocument();
    expect(await screen.findByText(/AutomationRuntime/)).toBeInTheDocument();

    await user.click(screen.getAllByRole("button", { name: "删除" })[0]);
    await waitFor(() => expect(uiApi.deleteCase).toHaveBeenCalledWith(1, 7));
  });

  it("allows confirming a healed UI case script from the script drawer", async () => {
    const user = userEvent.setup();
    uiApi.listCases.mockResolvedValue([
      {
        id: 7,
        name: "Login success",
        project_name: "Automation UI Project",
        natural_language: "click login",
        assertion_text: "home page visible",
        priority: "P0",
        steps: [],
        status: "failed",
        script_review_status: "pending_review",
        created_at: "2026-07-28T10:00:00Z",
      },
    ]);
    uiApi.getCaseScript
      .mockResolvedValueOnce({
        case_id: 7,
        script_path: "backend/app/modules/automation/ui_automation/projects/project_1/cases/case_7/generated_scripts/test_login.py",
        content: "print('healed script')",
        script_review_status: "pending_review",
        review_message: "脚本已自愈，待人工审核",
      })
      .mockResolvedValueOnce({
        case_id: 7,
        script_path: "backend/app/modules/automation/ui_automation/projects/project_1/cases/case_7/generated_scripts/test_login.py",
        content: "print('healed script')",
        script_review_status: "confirmed",
        review_message: "",
      });
    uiApi.confirmCaseScriptReview.mockResolvedValue({ id: 7, script_review_status: "confirmed" });
    uiApi.rejectCaseScriptReview.mockResolvedValue({ id: 7, script_review_status: "confirmed" });

    render(<UiCasePage />);

    await waitFor(() => expect(uiApi.listCases).toHaveBeenCalledWith(1));
    await user.click(screen.getByRole("button", { name: "查看脚本" }));
    expect(await screen.findByText("脚本已自愈，待人工审核")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "确认脚本" }));

    await waitFor(() => expect(uiApi.confirmCaseScriptReview).toHaveBeenCalledWith(1, 7));
    await waitFor(() => expect(screen.queryByText("脚本已自愈，待人工审核")).not.toBeInTheDocument());
    expect(uiApi.rejectCaseScriptReview).not.toHaveBeenCalled();
  });

  it("marks a UI case as debug running while the debug request is in flight", async () => {
    const user = userEvent.setup();
    let resolveDebug;
    uiApi.listCases
      .mockResolvedValueOnce([
        {
          id: 7,
          name: "Login success",
          project_name: "Automation UI Project",
          natural_language: "click login",
          assertion_text: "home page visible",
          priority: "P0",
          steps: [],
          status: "pending_debug",
          created_at: "2026-07-28T10:00:00Z",
        },
      ])
      .mockResolvedValueOnce([
        {
          id: 7,
          name: "Login success",
          project_name: "Automation UI Project",
          natural_language: "click login",
          assertion_text: "home page visible",
          priority: "P0",
          steps: [],
          status: "passed",
          created_at: "2026-07-28T10:00:00Z",
        },
      ]);
    uiApi.debugCase.mockReturnValue(new Promise((resolve) => { resolveDebug = resolve; }));

    render(<UiCasePage />);

    expect(await screen.findByRole("button", { name: "Login success" })).toBeInTheDocument();
    let row = screen.getByRole("button", { name: "Login success" }).closest("tr");
    expect(within(row).getByText("待调试")).toBeInTheDocument();
    expect(within(row).getByRole("button", { name: "查看脚本" })).toBeDisabled();

    await user.click(within(row).getByRole("button", { name: "调试" }));

    await waitFor(() => {
      row = screen.getByRole("button", { name: "Login success" }).closest("tr");
      expect(within(row).getByText("调试中")).toBeInTheDocument();
    });
    expect(within(row).getByRole("button", { name: "查看脚本" })).not.toBeDisabled();

    resolveDebug({
      id: 1,
      status: "passed",
      summary: { total: 1, passed: 1, failed: 0 },
      report: { content: "# report", summary: { total: 1, passed: 1, failed: 0 } },
    });

    await waitFor(() => expect(uiApi.listCases).toHaveBeenCalledTimes(2));
    row = screen.getByRole("button", { name: "Login success" }).closest("tr");
    expect(within(row).getByText("通过")).toBeInTheDocument();
    expect(within(row).getByRole("button", { name: "查看脚本" })).not.toBeDisabled();
  });

  it("creates UI cases from a compact drawer and persists requested fields", async () => {
    const user = userEvent.setup();
    uiApi.listCases.mockResolvedValue([]);
    uiApi.createCase.mockResolvedValue({ id: 9, name: "Drawer case" });

    render(<UiCasePage />);

    await waitFor(() => expect(uiApi.listCases).toHaveBeenCalledWith(1));
    await user.click(screen.getByRole("button", { name: "新增用例" }));
    expect(document.querySelector(".automation-drawer-compact")).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText("请输入用例名称"), "Drawer case");
    expect(screen.getByLabelText("P0")).toBeChecked();
    await user.click(screen.getByLabelText("P2"));
    await user.type(screen.getByPlaceholderText("用自然语言描述 UI 操作步骤"), "open login and submit");
    await user.type(screen.getByPlaceholderText("输入期望结果或断言"), "login succeeds");
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() => expect(uiApi.createCase).toHaveBeenCalledWith(1, expect.objectContaining({
      name: "Drawer case",
      priority: "P2",
      natural_language: "open login and submit",
      description: "open login and submit",
      assertion_text: "login succeeds",
    })));
  });

  it("starts AI self-healing from the case list and shows validation result", async () => {
    const user = userEvent.setup();
    uiApi.listCases.mockResolvedValue([{
      id: 21,
      name: "Changed login",
      natural_language: "click login",
      assertion_text: "home page",
      priority: "P0",
      status: "passed",
      script_review_status: "confirmed",
      script_path: "test_login.py",
      created_at: "2026-08-07T10:00:00Z",
    }]);
    uiApi.startCaseSelfHealing.mockResolvedValue({ task_id: 8, id: 8, status: "queued", max_attempts: 3 });
    uiApi.getCaseSelfHealing.mockResolvedValue({
      task_id: 8,
      status: "passed_pending_review",
      attempt_count: 2,
      message: "AI \u81ea\u6108\u5b8c\u6210\uff0c\u811a\u672c\u9a8c\u8bc1\u901a\u8fc7\uff0c\u7b49\u5f85\u5ba1\u6838",
    });

    render(<UiCasePage />);
    const row = await screen.findByRole("button", { name: "Changed login" });
    const tableRow = row.closest("tr");
    await user.click(within(tableRow).getByRole("button", { name: /AI/ }));

    await waitFor(() => expect(uiApi.startCaseSelfHealing).toHaveBeenCalledWith(1, 21));
    expect(await screen.findByText("\u9a8c\u8bc1\u901a\u8fc7\u5f85\u5ba1\u6838")).toBeInTheDocument();
    expect(toast.show).toHaveBeenCalledWith("AI \u81ea\u6108\u5b8c\u6210\uff0c\u811a\u672c\u9a8c\u8bc1\u901a\u8fc7\uff0c\u7b49\u5f85\u5ba1\u6838", { type: "success" });
  });

  it("shows skipped status when self-healing is blocked by infrastructure failures", async () => {
    const user = userEvent.setup();
    uiApi.listCases.mockResolvedValue([{
      id: 22,
      name: "Broken browser startup",
      natural_language: "click login",
      assertion_text: "home page",
      priority: "P0",
      status: "failed",
      script_review_status: "confirmed",
      script_path: "test_login.py",
      created_at: "2026-08-07T10:00:00Z",
    }]);
    uiApi.startCaseSelfHealing.mockRejectedValue(
      new ApiError("检测到浏览器启动/崩溃类基础设施异常，已跳过 AI 自愈；请先修复 Playwright/浏览器运行环境后重试。", 409),
    );

    render(<UiCasePage />);
    const row = await screen.findByRole("button", { name: "Broken browser startup" });
    const tableRow = row.closest("tr");
    await user.click(within(tableRow).getByRole("button", { name: /AI/ }));

    await waitFor(() => expect(uiApi.startCaseSelfHealing).toHaveBeenCalledWith(1, 22));
    expect(await screen.findByText("已跳过自愈")).toBeInTheDocument();
    expect(toast.show).toHaveBeenCalledWith(
      "检测到浏览器启动/崩溃类基础设施异常，已跳过 AI 自愈；请先修复 Playwright/浏览器运行环境后重试。",
      { type: "warning" },
    );
  });

});

describe("ApiTestingPage test plans", () => {
  it("batch variableizes selected API scenarios and adds them to a test plan", async () => {
    const user = userEvent.setup();
    automationApi.api.listScenarios.mockResolvedValue([
      { id: 3, name: "Login", module: "Auth", interface_count: 2, status: "pending_debug" },
    ]);
    automationApi.api.listEnvironments.mockResolvedValue([{ id: 8, name: "QA" }]);
    automationApi.api.listTestPlans.mockResolvedValue([{ id: 5, name: "Smoke plan", scenario_ids: [] }]);
    automationApi.api.batchScenarios.mockResolvedValue({ succeeded_ids: [3], failed: [] });

    render(
      <MemoryRouter>
        <ApiScenarioPage />
      </MemoryRouter>,
    );

    await user.click(await screen.findByLabelText("选择 Login"));
    await user.selectOptions(screen.getByLabelText("批量变量化环境"), "8");
    await user.click(screen.getByRole("button", { name: "批量变量化" }));

    await waitFor(() => expect(automationApi.api.batchScenarios).toHaveBeenCalledWith(1, {
      ids: [3],
      action: "variableize",
      environment_id: 8,
    }));

    await user.click(screen.getByLabelText("选择 Login"));
    await user.selectOptions(screen.getByLabelText("批量加入计划目标"), "5");
    await user.click(screen.getByRole("button", { name: "批量加入计划" }));

    await waitFor(() => expect(automationApi.api.batchScenarios).toHaveBeenCalledWith(1, {
      ids: [3],
      action: "add_to_plan",
      target_plan_id: 5,
    }));
  });

  it("batch variableizes selected API test plans and merges them into a target plan", async () => {
    const user = userEvent.setup();
    automationApi.api.listTestPlans.mockResolvedValue([
      { id: 5, name: "Login plan", scenario_count: 1, status: "pending", scenarios: [], scenario_ids: [3], last_report: null },
      { id: 6, name: "Regression plan", scenario_count: 1, status: "pending", scenarios: [], scenario_ids: [4], last_report: null },
    ]);
    automationApi.api.listScenarios.mockResolvedValue([]);
    automationApi.api.listEnvironments.mockResolvedValue([{ id: 8, name: "QA" }]);
    automationApi.api.batchTestPlans.mockResolvedValue({ succeeded_ids: [5], failed: [] });

    render(<ApiTestingPage />);

    await user.click(await screen.findByLabelText("选择 Login plan"));
    await user.selectOptions(screen.getByLabelText("批量变量化环境"), "8");
    await user.click(screen.getByRole("button", { name: "批量变量化" }));

    await waitFor(() => expect(automationApi.api.batchTestPlans).toHaveBeenCalledWith(1, {
      ids: [5],
      action: "variableize",
      environment_id: 8,
    }));

    await user.click(screen.getByLabelText("选择 Login plan"));
    await user.selectOptions(screen.getByLabelText("批量加入计划目标"), "6");
    await user.click(screen.getByRole("button", { name: "批量加入计划" }));

    await waitFor(() => expect(automationApi.api.batchTestPlans).toHaveBeenCalledWith(1, {
      ids: [5],
      action: "add_to_plan",
      target_plan_id: 6,
    }));
  });

  it("renders API test plans and creates a plan from selected scenarios", async () => {
    const user = userEvent.setup();
    automationApi.api.listTestPlans.mockResolvedValue([
      {
        id: 5,
        name: "Login plan",
        scenario_count: 1,
        status: "pending",
        scenarios: [],
        last_report: null,
        created_at: "2026-07-28T10:00:00Z",
      },
    ]);
    automationApi.api.listScenarios.mockResolvedValue([
      { id: 3, name: "Login", module: "Auth", interface_count: 2, status: "pending_debug" },
      { id: 4, name: "Billing", module: "Payments", interface_count: 5, status: "pending_debug" },
    ]);
    automationApi.api.listEnvironments.mockResolvedValue([]);
    automationApi.api.createTestPlan.mockResolvedValue({ id: 6, name: "Smoke plan" });

    const { container } = render(<ApiTestingPage />);

    await waitFor(() => expect(automationApi.api.listTestPlans).toHaveBeenCalledWith(1));
    expect(await screen.findByText("Login plan")).toBeInTheDocument();
    expect(screen.getAllByText("场景数").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "查看报告" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "新建测试计划" }));
    expect(container.querySelector(".automation-drawer")).toBeInTheDocument();
    await user.type(screen.getByPlaceholderText("请输入测试计划名称"), "Smoke plan");
    await user.type(screen.getByPlaceholderText("按场景名称或所属模块筛选"), "Auth");
    expect(screen.getByText("Login")).toBeInTheDocument();
    expect(screen.queryByText("Billing")).not.toBeInTheDocument();
    await user.click(screen.getByLabelText("选择 Login"));
    await user.click(screen.getByRole("button", { name: "保存测试计划" }));

    await waitFor(() => expect(automationApi.api.createTestPlan).toHaveBeenCalledWith(1, {
      name: "Smoke plan",
      scenario_ids: [3],
    }));
  });

  it("marks a plan as running and disables execute while the run is pending", async () => {
    const user = userEvent.setup();
    let resolveRun;
    automationApi.api.listTestPlans.mockResolvedValue([
      {
        id: 5,
        name: "Login plan",
        scenario_count: 1,
        status: "pending",
        scenarios: [],
        last_report: null,
        created_at: "2026-07-28T10:00:00Z",
      },
    ]);
    automationApi.api.listScenarios.mockResolvedValue([]);
    automationApi.api.runTestPlan.mockReturnValue(new Promise((resolve) => { resolveRun = resolve; }));

    render(<ApiTestingPage />);

    const executeButton = await screen.findByRole("button", { name: "执行" });
    await user.click(executeButton);

    expect(executeButton).toBeDisabled();
    expect(screen.getByText("运行中")).toBeInTheDocument();

    resolveRun({ status: "failed", report: null });
    await waitFor(() => expect(automationApi.api.runTestPlan).toHaveBeenCalledWith(1, 5, { environment_id: null, async_execute: true }));
  });

  it("cancels a background API test plan run", async () => {
    const user = userEvent.setup();
    automationApi.api.listTestPlans.mockResolvedValue([{
      id: 5,
      name: "Cancelable plan",
      scenario_count: 1,
      status: "pending",
      scenarios: [],
      last_report: null,
      created_at: "2026-07-28T10:00:00Z",
    }]);
    automationApi.api.listScenarios.mockResolvedValue([]);
    automationApi.api.listEnvironments.mockResolvedValue([]);
    automationApi.api.runTestPlan.mockResolvedValue({ id: 31, status: "queued", summary: { stage: "queued", progress: 0 } });
    automationApi.api.getRun.mockReturnValue(new Promise(() => {}));
    automationApi.api.cancelRun.mockResolvedValue({ id: 31, status: "cancelled", summary: { stage: "cancelled" } });

    render(<ApiTestingPage />);

    await user.click(await screen.findByRole("button", { name: "执行" }));
    const cancelButton = await screen.findByRole("button", { name: "取消" });
    await user.click(cancelButton);

    expect(automationApi.api.cancelRun).toHaveBeenCalledWith(1, 31);
  });
  it("renders plan reports without run id and uses plan summary for result", async () => {
    automationApi.api.listReports.mockResolvedValue([
      {
        id: 9,
        run_id: 7,
        plan_id: 5,
        title: "Login plan 测试报告",
        content: "# report",
        summary: { scenario_passed: 2, scenario_total: 3, scenario_failed: 1, status: "FAILED" },
        created_at: "2026-07-28T10:00:00Z",
      },
    ]);

    render(<ApiReportPage />);

    expect(await screen.findByText("Login plan 测试报告")).toBeInTheDocument();
    expect(screen.queryByText("#7")).not.toBeInTheDocument();
    expect(screen.getByText("通过 2 / 3")).toBeInTheDocument();
    expect(automationApi.api.getReport).not.toHaveBeenCalled();
  });


  it("deletes an API report and closes its detail drawer", async () => {
    const user = userEvent.setup();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const report = {
      id: 19,
      run_id: 17,
      plan_id: 15,
      title: "API report to delete",
      content: "# report",
      summary: { scenario_passed: 1, scenario_total: 1, status: "PASSED" },
      created_at: "2026-07-31T10:00:00Z",
    };
    automationApi.api.listReports.mockResolvedValueOnce([report]).mockResolvedValueOnce([]);
    automationApi.api.getReport.mockResolvedValue(report);
    automationApi.api.deleteReport.mockResolvedValue(undefined);

    render(<ApiReportPage />);

    await user.click(await screen.findByRole("button", { name: report.title }));
    expect(screen.getByRole("heading", { name: "测试报告详情" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "删除" }));

    await waitFor(() => expect(automationApi.api.deleteReport).toHaveBeenCalledWith(1, 19));
    await waitFor(() => expect(screen.queryByRole("heading", { name: "测试报告详情" })).not.toBeInTheDocument());
    expect(window.confirm).toHaveBeenCalledWith("确定删除报告「API report to delete」吗？删除后无法恢复。");
    expect(toast.show).toHaveBeenCalledWith("报告已删除", { type: "success" });
  });

  it("renders API report detail with scenario results and full logs tabs", async () => {
    const user = userEvent.setup();
    const details = [
      {
        id: 10,
        run_id: 8,
        plan_id: 5,
        title: "Login plan 测试报告",
        content: "# markdown fallback",
        summary: {
          status: "FAILED",
          scenario_total: 1,
          scenario_passed: 0,
          scenario_failed: 1,
          interface_total: 29,
          interface_passed: 28,
          interface_failed: 1,
          duration_ms: 8600,
        },
        logs: [
          {
            scenario_id: 3,
            scenario_name: "登陆",
            scenario_module: "Auth",
            status: "FAILED",
            total_count: 29,
            passed_count: 28,
            failed_count: 1,
            interfaces: [
              {
                interface_id: 99,
                sequence: 29,
                name: "Login API",
                method: "POST",
                url: "https://api.example.com/login",
                status_code: 500,
                response_time: 8600,
                passed: false,
                ai_error_analysis: "### 失败原因\n服务端返回 500",
              },
            ],
          },
        ],
        created_at: "2026-07-28T10:00:00Z",
      },
    ];
    automationApi.api.listReports.mockResolvedValue([{
      id: 10,
      run_id: 8,
      plan_id: 5,
      title: "Login plan 测试报告",
      summary: details[0].summary,
      created_at: "2026-07-28T10:00:00Z",
    }]);
    automationApi.api.getReport.mockResolvedValue(details[0]);

    render(<ApiReportPage />);

    await user.click(await screen.findByRole("button", { name: "Login plan 测试报告" }));

    const drawer = within(screen.getByRole("complementary"));
    expect(screen.getByRole("complementary")).toHaveClass("automation-drawer-medium");
    expect(drawer.getByRole("heading", { name: "测试报告详情" })).toBeInTheDocument();
    expect(drawer.getByText("测试计划 · 2026/7/28 18:00:00")).toBeInTheDocument();
    expect(drawer.getByText("测试失败")).toBeInTheDocument();
    expect(drawer.getByText("0/1")).toBeInTheDocument();
    expect(drawer.getByText("28")).toBeInTheDocument();
    expect(drawer.getByText("1")).toBeInTheDocument();
    expect(drawer.getByText("8.6s")).toBeInTheDocument();
    expect(drawer.getByText("AI错误分析汇总")).toBeInTheDocument();
    expect(drawer.getByText("1条")).toBeInTheDocument();
    expect(drawer.getByText("登陆")).toBeInTheDocument();
    expect(drawer.getByText("接口 28/29")).toBeInTheDocument();

    await user.click(drawer.getByRole("tab", { name: "步骤明细" }));
    expect(drawer.getByText("Login API")).toBeInTheDocument();
    expect(drawer.getByText("POST")).toBeInTheDocument();
    expect(drawer.getByText("https://api.example.com/login")).toBeInTheDocument();
    expect(drawer.getByText("序号：29")).toBeInTheDocument();
    expect(drawer.getByText("状态码：500")).toBeInTheDocument();
    expect(drawer.getByText("耗时：8600ms")).toBeInTheDocument();
    expect(drawer.getByText("断言：无断言")).toBeInTheDocument();
    expect(drawer.getByText("AI错误分析")).toBeInTheDocument();

    await user.click(drawer.getByRole("button", { name: /AI错误分析汇总/ }));
    expect(drawer.getAllByText("失败原因").length).toBeGreaterThanOrEqual(1);

    await user.click(drawer.getByRole("tab", { name: "原始数据" }));
    expect(drawer.getByRole("heading", { name: "markdown fallback" })).toBeInTheDocument();
  });

  it("opens report detail immediately, then caches a successful detail response", async () => {
    const user = userEvent.setup();
    let resolveDetail;
    const summary = {
      id: 31,
      plan_id: 8,
      title: "Cached API report",
      summary: { scenario_passed: 1, scenario_total: 1, interface_failed: 0 },
      created_at: "2026-08-03T10:00:00Z",
    };
    const detail = {
      ...summary,
      content: "# cached detail",
      logs: [{ scenario_id: 1, scenario_name: "Cached Scenario", status: "PASSED", interfaces: [] }],
    };
    automationApi.api.listReports.mockResolvedValue([summary]);
    automationApi.api.getReport.mockReturnValue(new Promise((resolve) => { resolveDetail = resolve; }));

    render(<ApiReportPage />);

    await user.click(await screen.findByRole("button", { name: summary.title }));
    expect(screen.getByRole("heading", { name: "测试报告详情" })).toBeInTheDocument();
    expect(screen.getByText("正在加载报告详情...")).toBeInTheDocument();

    resolveDetail(detail);
    expect(await screen.findByText("Cached Scenario")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "×" }));
    await user.click(screen.getByRole("button", { name: summary.title }));

    expect(screen.getByText("Cached Scenario")).toBeInTheDocument();
    expect(automationApi.api.getReport).toHaveBeenCalledTimes(1);
  });

  it("clears deleted report cache even when an in-flight detail returns late", async () => {
    const user = userEvent.setup();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    let resolveDeletedDetail;
    const summary = {
      id: 36,
      plan_id: 8,
      title: "Deleted cached report",
      summary: { scenario_total: 1 },
      created_at: "2026-08-03T10:00:00Z",
    };
    const detail = {
      ...summary,
      content: "# deleted detail",
      logs: [{ scenario_id: 1, scenario_name: "Fresh Scenario", interfaces: [] }],
    };
    automationApi.api.listReports.mockResolvedValue([summary]);
    automationApi.api.getReport
      .mockReturnValueOnce(new Promise((resolve) => { resolveDeletedDetail = resolve; }))
      .mockResolvedValueOnce(detail);
    automationApi.api.deleteReport.mockResolvedValue(undefined);

    render(<ApiReportPage />);

    await user.click(await screen.findByRole("button", { name: summary.title }));
    await user.click(screen.getByRole("button", { name: "删除" }));
    await waitFor(() => expect(screen.queryByRole("heading", { name: "测试报告详情" })).not.toBeInTheDocument());
    resolveDeletedDetail(detail);
    await waitFor(() => expect(automationApi.api.deleteReport).toHaveBeenCalledWith(1, 36));

    await user.click(screen.getByRole("button", { name: summary.title }));
    expect(await screen.findByText("Fresh Scenario")).toBeInTheDocument();
    expect(automationApi.api.getReport).toHaveBeenCalledTimes(2);
  });
  it("ignores stale report detail when switching reports quickly", async () => {
    const user = userEvent.setup();
    let resolveFirst;
    let resolveSecond;
    const reports = [
      { id: 41, plan_id: 8, title: "Report A", summary: { scenario_total: 1 }, created_at: "2026-08-03T10:00:00Z" },
      { id: 42, plan_id: 8, title: "Report B", summary: { scenario_total: 1 }, created_at: "2026-08-03T10:01:00Z" },
    ];
    automationApi.api.listReports.mockResolvedValue(reports);
    automationApi.api.getReport.mockImplementation((_pid, reportId) => new Promise((resolve) => {
      if (reportId === 41) resolveFirst = resolve;
      if (reportId === 42) resolveSecond = resolve;
    }));

    render(<ApiReportPage />);

    await user.click(await screen.findByRole("button", { name: "Report A" }));
    await user.click(screen.getByRole("button", { name: "Report B" }));
    resolveFirst({ ...reports[0], content: "# A", logs: [{ scenario_id: 1, scenario_name: "Scenario A", interfaces: [] }] });

    await waitFor(() => expect(automationApi.api.getReport).toHaveBeenCalledTimes(2));
    expect(screen.queryByText("Scenario A")).not.toBeInTheDocument();
    expect(screen.getByText("正在加载报告详情...")).toBeInTheDocument();

    resolveSecond({ ...reports[1], content: "# B", logs: [{ scenario_id: 2, scenario_name: "Scenario B", interfaces: [] }] });
    expect(await screen.findByText("Scenario B")).toBeInTheDocument();
    expect(screen.queryByText("Scenario A")).not.toBeInTheDocument();
  });

  it("retries a failed report detail request", async () => {
    const user = userEvent.setup();
    const summary = {
      id: 51,
      plan_id: 8,
      title: "Retry API report",
      summary: { scenario_total: 1 },
      created_at: "2026-08-03T10:00:00Z",
    };
    automationApi.api.listReports.mockResolvedValue([summary]);
    automationApi.api.getReport
      .mockRejectedValueOnce(new Error("network unavailable"))
      .mockResolvedValueOnce({
        ...summary,
        content: "# retry detail",
        logs: [{ scenario_id: 3, scenario_name: "Retry Scenario", interfaces: [] }],
      });

    render(<ApiReportPage />);

    await user.click(await screen.findByRole("button", { name: summary.title }));
    expect(await screen.findByText("报告详情加载失败")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "重试" }));

    expect(await screen.findByText("Retry Scenario")).toBeInTheDocument();
    expect(automationApi.api.getReport).toHaveBeenCalledTimes(2);
  });
  it("deletes a UI report from the shared report list", async () => {
    const user = userEvent.setup();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const report = {
      id: 29,
      plan_id: 3,
      title: "UI report to delete",
      content: "# UI report",
      summary: { case_passed: 1, case_total: 1, step_passed: 2, step_total: 2, pass_rate: 100 },
      created_at: "2026-07-31T11:00:00Z",
    };
    uiApi.listReports.mockResolvedValueOnce([report]).mockResolvedValueOnce([]);
    uiApi.getReport.mockResolvedValue(report);
    uiApi.deleteReport.mockResolvedValue(undefined);

    render(<UiReportPage />);

    expect(await screen.findByText(report.title)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "删除" }));

    await waitFor(() => expect(uiApi.deleteReport).toHaveBeenCalledWith(1, 29));
    await waitFor(() => expect(screen.queryByText(report.title)).not.toBeInTheDocument());
    expect(toast.show).toHaveBeenCalledWith("报告已删除", { type: "success" });
  });

  it("renders UI reports as a dashboard with a readable report body", async () => {
    const user = userEvent.setup();
    const details = [
      {
        id: 11,
        project_id: 18,
        title: "UI Smoke Report",
        content: "# UI execution report\n\n| Step | Status |\n| --- | --- |\n| login | passed |",
        summary: {
          status: "PASSED",
          status_text: "执行通过",
          case_total: 1,
          case_passed: 1,
          step_total: 3,
          step_passed: 3,
          screenshot_total: 2,
          video_total: 1,
          trace_total: 1,
          pass_rate: 100,
          duration_ms: 12500,
        },
        failure_analysis: "### 失败原因分析\n页面加载成功，当前样例无失败项。",
        test_plan: { name: "Login Plan", project_name: "Automation UI Project" },
        report: {
          started_at: "2026-07-28T10:00:00Z",
          ended_at: "2026-07-28T10:00:12Z",
        },
        cases: [
          {
            case_id: 7,
            case_name: "UI Smoke Case",
            status: "passed",
            status_text: "通过",
            task_description: "open login and assert home",
            step_total: 3,
            step_passed: 3,
            final_title: "Home",
            final_url: "https://example.com/home",
            artifacts: {
              screenshots: ["screenshots/login.png"],
              videos: ["videos/login.webm"],
              traces: ["traces/login.zip"],
            },
          },
        ],
        created_at: "2026-07-28T10:00:00Z",
      },
    ];
    uiApi.listReports.mockResolvedValue([{
      id: 11,
      project_id: 18,
      plan_id: 3,
      title: "UI Smoke Report",
      summary: details[0].summary,
      created_at: "2026-07-28T10:00:00Z",
    }]);
    uiApi.getReport.mockResolvedValue(details[0]);

    render(<UiReportPage />);

    expect(await screen.findByText("UI Smoke Report")).toBeInTheDocument();
    expect(screen.getByText("1/1")).toBeInTheDocument();
    expect(screen.getByText("3/3")).toBeInTheDocument();
    expect(screen.getByText("100%")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "UI Smoke Report" }));

    const drawerElement = screen.getAllByRole("complementary").find((element) => element.classList.contains("automation-drawer"));
    expect(drawerElement).toBeTruthy();
    const drawer = within(drawerElement);
    expect(drawerElement).toHaveClass("automation-drawer-wide");
    expect(drawerElement.querySelector(".automation-ui-report-detail")).toBeInTheDocument();
    const aiSection = drawerElement.querySelector(".automation-report-ai--ui");
    const layout = drawerElement.querySelector(".automation-report-ui-layout");
    expect(aiSection).toBeInTheDocument();
    expect(layout).toBeInTheDocument();
    expect(aiSection.nextElementSibling).toBe(layout);
    expect(drawerElement.querySelector(".automation-report-ui-side")).not.toBeInTheDocument();
    expect(drawer.queryByRole("button", { name: "用例结果" })).not.toBeInTheDocument();
    expect(drawer.queryByRole("button", { name: "完整日志" })).not.toBeInTheDocument();
    expect(drawer.queryByRole("button", { name: "Trace" })).not.toBeInTheDocument();
    expect(drawer.getByText("执行通过")).toBeInTheDocument();
    expect(drawer.getAllByText("1/1").length).toBeGreaterThanOrEqual(1);
    expect(drawer.getAllByText("3/3").length).toBeGreaterThanOrEqual(1);
    expect(drawer.getAllByText("100%").length).toBeGreaterThanOrEqual(1);
    expect(drawer.getAllByText("12.5s").length).toBeGreaterThanOrEqual(1);
    expect(drawer.getByRole("button", { name: /AI 错误分析/ })).toBeInTheDocument();
    expect(drawer.getByRole("heading", { name: "失败原因分析" })).toBeInTheDocument();
    expect(drawer.getByRole("img", { name: "UI Smoke Case - login.png" }).getAttribute("src")).toContain("/api/projects/18/automation/ui/artifacts/file?path=");

    await user.click(drawer.getByRole("button", { name: "视频" }));
    const video = drawerElement.querySelector("video.automation-report-media-video");
    expect(video).toBeInTheDocument();
    expect(video.getAttribute("src")).toContain("videos%2Flogin.webm");

    await user.click(drawer.getByRole("button", { name: "Markdown报告" }));
    expect(drawer.getByRole("heading", { name: "UI execution report" })).toBeInTheDocument();
    expect(drawer.getByRole("table")).toBeInTheDocument();
  });
});

describe("ApiEnvironmentPage environments", () => {
  it("filters environments and manages variables in a compact drawer", async () => {
    const user = userEvent.setup();
    automationApi.api.listEnvironments.mockResolvedValue([
      {
        id: 8,
        name: "Pre Environment",
        base_url: "https://saibotan-pre.100credit.cn",
        description: "pre description",
        variables: {
          base_url: "https://saibotan-pre.100credit.cn",
          token: { value: "secret-token-value-that-is-long", description: "登录令牌" },
        },
        is_default: false,
        created_at: "2026-07-28T10:00:00Z",
      },
      {
        id: 9,
        name: "Production",
        base_url: "https://prod.example.com",
        description: "",
        variables: { base_url: "https://prod.example.com" },
        is_default: false,
        created_at: "2026-07-28T10:00:00Z",
      },
    ]);
    automationApi.api.updateEnvironment.mockResolvedValue({ id: 8 });
    automationApi.api.deleteEnvironment.mockResolvedValue(null);
    automationApi.api.createEnvironment.mockResolvedValue({ id: 10 });

    render(<ApiEnvironmentPage />);

    await waitFor(() => expect(automationApi.api.listEnvironments).toHaveBeenCalledWith(1));
    expect(await screen.findByText("Pre Environment")).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText("搜索环境名称或地址"), "pre");
    expect(screen.getByText("Pre Environment")).toBeInTheDocument();
    expect(screen.queryByText("Production")).not.toBeInTheDocument();
    expect(screen.getByTitle("https://saibotan-pre.100credit.cn")).toHaveAttribute("data-tooltip", "https://saibotan-pre.100credit.cn");

    await user.click(screen.getByRole("button", { name: "查看变量" }));
    expect(screen.getByRole("heading", { name: "环境变量：Pre Environment" })).toBeInTheDocument();
    expect(screen.getByText("base_url")).toBeInTheDocument();
    expect(screen.getByTitle("secret-token-value-that-is-long")).toHaveAttribute("data-tooltip", "secret-token-value-that-is-long");

    await user.click(screen.getByRole("button", { name: "新增变量" }));
    expect(screen.getByRole("button", { name: "保存变量" })).toHaveClass("btn-sm");
    const variableNames = screen.getAllByPlaceholderText("变量名");
    const variableValues = screen.getAllByPlaceholderText("变量值");
    const variableDescriptions = screen.getAllByPlaceholderText("描述");
    await user.type(variableNames[variableNames.length - 1], "tenant");
    await user.type(variableValues[variableValues.length - 1], "baigong");
    await user.type(variableDescriptions[variableDescriptions.length - 1], "租户");
    await user.click(screen.getByRole("button", { name: "保存变量" }));

    await waitFor(() => expect(automationApi.api.updateEnvironment).toHaveBeenCalledWith(1, 8, expect.objectContaining({
      variables: expect.objectContaining({
        tenant: expect.objectContaining({ value: "baigong", description: "租户" }),
      }),
    })));

    await user.click(screen.getByRole("button", { name: "新增环境" }));
    expect(document.querySelector(".automation-modal-compact")).toBeInTheDocument();
    expect(document.querySelector(".automation-environment-form")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("请输入环境名称")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("请输入环境地址，如 https://api.example.com")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("请输入环境描述")).toBeInTheDocument();
    await user.type(screen.getByLabelText(/环境名称/), "QA");
    await user.type(screen.getByLabelText(/环境地址/), "https://qa.example.com");
    await user.type(screen.getByLabelText(/描述/), "qa desc");
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() => expect(automationApi.api.createEnvironment).toHaveBeenCalledWith(1, expect.objectContaining({
      name: "QA",
      base_url: "https://qa.example.com",
      description: "qa desc",
    })));
  });
});

describe("ApiScenarioDetailPage assignment layout", () => {
  it("loads full failed run logs in the background and keeps AI error analysis visible", async () => {
    automationApi.api.getScenario.mockResolvedValue({
      id: 3,
      name: "AI analysis scenario",
      module: "Articles",
      status: "debug_failed",
      interface_count: 1,
    });
    automationApi.api.listInterfaces.mockResolvedValue([{
      id: 11,
      name: "Create article",
      method: "POST",
      path: "/api/articles",
      debug_status: "failed",
      position: 0,
    }]);
    automationApi.api.listEnvironments.mockResolvedValue([]);
    automationApi.api.listScenarioRuns.mockResolvedValue([{
      id: 25,
      status: "failed",
      summary: { total: 1, completed: 1, progress: 100, failed: 1 },
    }]);
    automationApi.api.getScenarioRun.mockResolvedValue({
      id: 25,
      status: "failed",
      summary: { total: 1, completed: 1, progress: 100, failed: 1 },
      logs: [{
        interface_id: 11,
        name: "Create article",
        passed: false,
        ai_error_analysis: "The request contains an invalid HTTP/2 pseudo header.",
      }],
    });

    render(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText("AI analysis scenario");
    await waitFor(() => expect(automationApi.api.getScenarioRun).toHaveBeenCalledWith(1, "3", 25));
    const aiButton = await screen.findByRole("button", { name: /AI/ });
    await userEvent.click(aiButton);
    expect(await screen.findByText("The request contains an invalid HTTP/2 pseudo header.")).toBeInTheDocument();
  });

  it("renders interface rows while scenario metadata is still loading", async () => {
    let resolveScenario;
    automationApi.api.getScenario.mockReturnValue(new Promise((resolve) => { resolveScenario = resolve; }));
    automationApi.api.listInterfaces.mockResolvedValue([
      {
        id: 11,
        name: "Create order",
        method: "POST",
        path: "/api/orders",
        url: "https://qa.example.com/api/orders",
        debug_status: "pending_debug",
        created_at: "2026-07-28T10:00:00Z",
        position: 0,
      },
    ]);
    automationApi.api.listEnvironments.mockResolvedValue([]);
    automationApi.api.listScenarioRuns.mockResolvedValue([]);

    render(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText("https://qa.example.com/api/orders")).toBeInTheDocument();
    expect(screen.queryByText("加载中...")).not.toBeInTheDocument();

    resolveScenario({
      id: 3,
      name: "HAR 场景",
      module: "订单",
      status: "pending_debug",
      interface_count: 1,
      latest_run: null,
    });
    expect(await screen.findByText("HAR 场景")).toBeInTheDocument();
  });

  it("uses navigation state immediately and refreshes scenario metadata in the background", async () => {
    automationApi.api.getScenario.mockReturnValue(new Promise(() => {}));
    automationApi.api.listInterfaces.mockResolvedValue([]);
    automationApi.api.listEnvironments.mockResolvedValue([]);
    automationApi.api.listScenarioRuns.mockResolvedValue([]);

    render(
      <MemoryRouter initialEntries={[{
        pathname: "/workspace/api/scenarios/3",
        state: { scenario: { id: 3, name: "即时场景", module: "订单", status: "active" }, projectId: 1 },
      }]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.getByText("即时场景")).toBeInTheDocument();
    expect(screen.getByText("所属模块：订单")).toBeInTheDocument();
    expect(automationApi.api.getScenario).toHaveBeenCalledWith(1, "3");
  });

  it("renders compact scenario detail shell and simplified assignment rules", async () => {
    const user = userEvent.setup();
    let resolveDebug;
    automationApi.api.getScenario.mockResolvedValue({
      id: 3,
      name: "HAR 场景",
      module: "登录",
      status: "pending_debug",
      interface_count: 1,
      latest_run_summary: {
        id: 21,
        status: "failed",
        summary: { total: 1, passed: 0, failed: 1 },
        environment_id: null,
      },
    });
    automationApi.api.listInterfaces.mockResolvedValue([
      {
        id: 11,
        name: "GET /api/token",
        method: "GET",
        path: "/api/token",
        url: "https://example.test/api/token/with/a/very/long/path/that/should/collapse?robot_id=9652&agent_type=1",
        assertions: [
          { type: "status_code", op: "eq", value: 200 },
          { type: "json_path", path: "$.code", op: "eq", value: "0", enabled: true, name: "old" },
        ],
        parameter_extractors: [{ name: "token", json_path: "$.data.token", enabled: true }],
        ai_assertion_params: { enabled: false, path: "$.ok", op: "eq", value: true },
        debug_status: "pending_debug",
        last_run_id: 21,
        last_executed_at: "2026-07-29T02:30:00Z",
        created_at: "2026-07-28T10:00:00Z",
        position: 0,
      },
    ]);
    automationApi.api.listEnvironments.mockResolvedValue([]);
    automationApi.api.listScenarioRuns.mockReturnValue(new Promise(() => {}));
    automationApi.api.getScenarioRun.mockResolvedValue({
      id: 21,
      status: "failed",
      started_at: "2026-07-29T02:30:00Z",
      finished_at: "2026-07-29T02:30:02Z",
      logs: [{
        interface_id: 11,
        passed: false,
        method: "GET",
        url: "https://example.test/api/token",
        request_snapshot: { headers: { Authorization: "Bearer ***" }, params: { robot_id: 9652 }, body: null },
        status_code: 500,
        response_preview: '{"message":"upstream failed"}',
        error_type: "http_5xx",
        assertions: [{ type: "status_code", passed: false, message: "状态码不匹配" }],
      }],
    });
    automationApi.api.debugScenario.mockReturnValue(new Promise((resolve) => { resolveDebug = resolve; }));

    const { container } = render(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => expect(automationApi.api.listInterfaces).toHaveBeenCalledWith(1, "3", { summary: true }));
    expect(automationApi.api.listScenarioRuns).toHaveBeenCalledWith(1, "3", { includeLogs: false });
    expect(container.querySelector(".automation-scenario-page")).toBeInTheDocument();
    expect(container.querySelector(".automation-scenario-panel")).toBeInTheDocument();
    expect(container.querySelector(".automation-scenario-interface-wrap")).toBeInTheDocument();
    expect(container.querySelector(".automation-scenario-interface-table")).toBeInTheDocument();
    expect(container.querySelector("th.automation-sticky-actions-cell")).toBeInTheDocument();
    expect(container.querySelector("td.automation-sticky-actions-cell")).toBeInTheDocument();
    expect(container.querySelector("th.automation-sticky-actions-cell")).toHaveStyle({ width: "420px" });
    expect(container.querySelector(".automation-detail-meta").textContent).not.toMatch(/\u63a5\u53e3\u6570\u91cf/);
    expect(container.querySelector(".automation-run-summary")).not.toBeInTheDocument();
    expect(container.querySelector(".automation-detail-run-summary").textContent).toContain("总数：1");
    expect(container.querySelector(".automation-detail-run-summary").textContent).not.toContain("9");
    expect(screen.queryByText("latest run log")).not.toBeInTheDocument();
    expect(screen.queryByText("old run log")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("重试次数")).not.toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "最近执行时间" })).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "最近执行结果" })).not.toBeInTheDocument();
    expect(container.querySelector("tbody .automation-execution-status-cell")).toHaveTextContent("待调试");
    expect(container.querySelector(".automation-page-actions .btn-primary")).toHaveClass("btn-sm");
    expect(container.querySelector(".automation-interface-address")).toHaveAttribute(
      "title",
      "https://example.test/api/token/with/a/very/long/path/that/should/collapse?robot_id=9652&agent_type=1",
    );

    await user.click(screen.getByRole("button", { name: "查看结果" }));
    await waitFor(() => expect(automationApi.api.getScenarioRun).toHaveBeenCalledWith(1, "3", 21));
    expect(screen.getByText("最近执行结果：GET /api/token")).toBeInTheDocument();
    expect(container.querySelector(".automation-interface-result-drawer")).toBeInTheDocument();
    expect(screen.getByText("请求信息")).toBeInTheDocument();
    expect(screen.getByText("响应信息")).toBeInTheDocument();
    expect(screen.getByText("断言结果")).toBeInTheDocument();
    expect(screen.getByText(/upstream failed/)).toBeInTheDocument();
    expect(container.querySelector(".automation-interface-result-drawer > .automation-json")).not.toBeInTheDocument();
    expect(container.querySelector(".automation-result-section .automation-json")).toBeInTheDocument();
    expect(container.querySelector(".automation-scenario-interface-table tbody td:nth-child(6)")).toHaveTextContent("2026/7/29 10:30:00");

    await user.click(container.querySelector(".automation-page-actions .btn-primary"));
    expect(container.querySelector(".status.running, .status.debug_running")).toBeInTheDocument();

    automationApi.api.getInterface.mockResolvedValue(automationApi.api.listInterfaces.mock.results[0].value.then ? await automationApi.api.listInterfaces.mock.results[0].value.then((rows) => rows[0]) : automationApi.api.listInterfaces.mock.results[0].value[0]);
    await user.click(container.querySelector(".automation-row-actions .automation-action.primary"));
    await waitFor(() => expect(automationApi.api.getInterface).toHaveBeenCalledWith(1, 11));
    const assignDrawer = container.querySelector(".automation-interface-assign-drawer");
    expect(assignDrawer).toBeInTheDocument();
    expect(assignDrawer.querySelector(".api-request-tab-list")).toBeInTheDocument();
    expect(screen.getByText("编辑接口")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "编辑" })).toBeInTheDocument();
    expect(assignDrawer.querySelector('[data-tab="assertions"] .automation-ai-section')).not.toBeInTheDocument();
    expect(assignDrawer.querySelector('[data-tab="extractors"] .automation-ai-section')).toBeInTheDocument();
    expect(assignDrawer.querySelector(".automation-interface-assign-footer .btn:first-child")).toHaveClass("btn-sm");
    expect(assignDrawer.querySelector(".automation-interface-assign-footer .btn-primary")).toHaveClass("btn-sm");

    await user.click(screen.getByRole("tab", { name: "断言" }));
    const assertionPanel = assignDrawer.querySelector('[data-tab="assertions"]');
    expect(assertionPanel.querySelector(".automation-assertion-row")).toBeInTheDocument();
    expect(assertionPanel.querySelector(".automation-assertion-row .automation-switch")).not.toBeInTheDocument();
    expect(container.querySelector(".automation-extractor-row .automation-switch")).not.toBeInTheDocument();
    expect(assertionPanel.querySelector(".automation-ai-rule-card")).not.toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "提取器" }));
    const extractorPanel = assignDrawer.querySelector('[data-tab="extractors"]');
    expect(extractorPanel.querySelector(".automation-ai-section .automation-switch input")).not.toBeChecked();
    expect(extractorPanel.querySelector(".automation-ai-section .automation-switch")).toHaveClass("small");
    expect(screen.getByText("开启后会重复调用当前接口，直至 AI 断言通过后再执行下一步，最多调用 5 轮。")).toBeVisible();

    resolveDebug({
      id: 9,
      status: "passed",
      summary: { total: 1, passed: 1, failed: 0 },
      logs: [{ interface_id: 11, passed: true }],
      report: { content: "# ok" },
    });
  });

  it("preflights a scenario and blocks debug when unresolved variables exist", async () => {
    const user = userEvent.setup();
    automationApi.api.getScenario.mockResolvedValue({
      id: 3,
      name: "Preflight scenario",
      module: "订单",
      status: "pending_debug",
      interface_count: 1,
    });
    automationApi.api.listInterfaces.mockResolvedValue([{
      id: 11,
      name: "Create order",
      method: "POST",
      path: "/api/orders",
      url: "https://example.test/api/orders",
      debug_status: "pending_debug",
      position: 0,
    }]);
    automationApi.api.listEnvironments.mockResolvedValue([{ id: 7, name: "QA" }]);
    automationApi.api.listScenarioRuns.mockResolvedValue([]);
    automationApi.api.preflightScenario.mockResolvedValue({
      status: "blocked",
      total: 1,
      blocking_count: 1,
      blocking_issues: [{ code: "unresolved_variables", message: "存在未解析变量" }],
      items: [{
        interface_id: 11,
        interface_name: "Create order",
        request: { method: "POST", url: "https://example.test/api/orders/{{order_id}}" },
        variables: { order_id: { value: "{{order_id}}", source: "unresolved" } },
        unresolved_variables: ["order_id"],
        issues: [{ code: "unresolved_variables", message: "order_id" }],
        blocking: true,
      }],
    });

    const { container } = render(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText("Preflight scenario");
    await user.selectOptions(container.querySelector(".automation-page-actions select"), "7");
    await user.click(screen.getByRole("button", { name: /执行检查/ }));

    await waitFor(() => expect(automationApi.api.preflightScenario).toHaveBeenCalledWith(1, "3", { environment_id: 7 }));
    expect(screen.getByText("存在阻断问题")).toBeInTheDocument();
    expect(screen.getByText("https://example.test/api/orders/{{order_id}}")).toBeInTheDocument();
    expect(screen.getByText("order_id")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /运行调试/ }));
    await waitFor(() => expect(automationApi.api.preflightScenario).toHaveBeenCalledTimes(2));
    expect(automationApi.api.debugScenario).not.toHaveBeenCalled();
  });
  it("runs API debugging in the background and reruns failed interfaces", async () => {
    const user = userEvent.setup();
    automationApi.api.getScenario.mockResolvedValue({ id: 3, name: "Async scenario", module: "订单", status: "debug_failed", interface_count: 1 });
    automationApi.api.listInterfaces.mockResolvedValue([{
      id: 11,
      name: "Broken API",
      method: "GET",
      path: "/broken",
      url: "https://example.test/broken",
      debug_status: "failed",
      position: 0,
    }]);
    automationApi.api.listEnvironments.mockResolvedValue([]);
    automationApi.api.listScenarioRuns.mockResolvedValue([{
      id: 21,
      status: "failed",
      summary: { total: 1, completed: 1, progress: 100, failed: 1 },
      logs: [{ interface_id: 11, passed: false }],
    }]);
    automationApi.api.preflightScenario.mockResolvedValue({ status: "ready", total: 1, blocking_count: 0, blocking_issues: [], items: [] });
    automationApi.api.debugScenario.mockResolvedValue({ id: 22, status: "queued", summary: { stage: "queued", total: 1, completed: 0, progress: 0 }, logs: [] });
    automationApi.api.getScenarioRun.mockResolvedValue({
      id: 22,
      status: "failed",
      summary: { stage: "completed", total: 1, completed: 1, progress: 100, failed: 1 },
      logs: [{ interface_id: 11, passed: false }],
    });

    const { container } = render(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes><Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} /></Routes>
      </MemoryRouter>,
    );

    await screen.findByText("Async scenario");
    await user.click(screen.getByRole("button", { name: "重跑失败接口" }));
    await waitFor(() => expect(automationApi.api.debugScenario).toHaveBeenCalledWith(1, "3", expect.objectContaining({
      async_execute: true,
      retry_count: 1,
      rerun_run_id: 21,
      failed_only: true,
    })));
    expect(automationApi.api.getScenarioRun).toHaveBeenCalledWith(1, "3", 22);
  });
  it("shows one-based row numbers and execution progress statuses", async () => {
    const user = userEvent.setup();
    let resolveDebug;
    const initialInterfaces = [
      { id: 11, name: "First", method: "GET", path: "/first", position: 1, debug_status: "passed" },
      { id: 12, name: "Second", method: "GET", path: "/second", position: 2, debug_status: "failed" },
    ];
    const completedInterfaces = initialInterfaces.map((item) => ({ ...item, debug_status: item.id === 11 ? "passed" : "failed" }));
    automationApi.api.getScenario.mockResolvedValue({
      id: 3,
      name: "Execution progress scenario",
      module: "Orders",
      status: "pending_debug",
      interface_count: 2,
    });
    automationApi.api.listInterfaces
      .mockResolvedValueOnce(initialInterfaces)
      .mockResolvedValue(completedInterfaces);
    automationApi.api.listEnvironments.mockResolvedValue([]);
    automationApi.api.listScenarioRuns.mockResolvedValue([]);
    automationApi.api.preflightScenario.mockResolvedValue({
      status: "ready",
      total: 2,
      blocking_count: 0,
      blocking_issues: [],
      items: [],
    });
    automationApi.api.debugScenario.mockReturnValue(new Promise((resolve) => { resolveDebug = resolve; }));

    const { container } = render(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText("Execution progress scenario");
    await waitFor(() => expect(container.querySelectorAll(".automation-scenario-interface-table tbody tr")).toHaveLength(2));
    let rows = container.querySelectorAll(".automation-scenario-interface-table tbody tr");
    expect(rows[0].querySelector("td")?.textContent).toBe("1");
    expect(rows[1].querySelector("td")?.textContent).toBe("2");

    await user.click(screen.getByRole("button", { name: /运行调试/ }));
    await waitFor(() => {
      const statuses = [...container.querySelectorAll("tbody .automation-execution-status-cell")].map((cell) => cell.textContent);
      expect(statuses).toEqual(["运行中", "运行中"]);
    });

    resolveDebug({
      id: 22,
      status: "passed",
      summary: { total: 2, completed: 2, progress: 100, passed: 1, failed: 1 },
      logs: [
        { interface_id: 11, passed: true },
        { interface_id: 12, passed: false },
      ],
    });

    await waitFor(() => {
      const statuses = [...container.querySelectorAll("tbody .automation-execution-status-cell")].map((cell) => cell.textContent);
      expect(statuses).toEqual(["通过", "失败"]);
    });
  });  it("automatically uses the default environment when starting scenario debug", async () => {
    const user = userEvent.setup();
    automationApi.api.getScenario.mockResolvedValue({
      id: 3,
      name: "Default environment scenario",
      module: "Orders",
      status: "pending_debug",
      interface_count: 1,
    });
    automationApi.api.listInterfaces.mockResolvedValue([{
      id: 11,
      name: "Health",
      method: "GET",
      path: "/health",
      debug_status: "pending_debug",
      position: 0,
    }]);
    automationApi.api.listEnvironments.mockResolvedValue([
      { id: 8, name: "Pre", is_default: true },
      { id: 9, name: "QA", is_default: false },
    ]);
    automationApi.api.listScenarioRuns.mockResolvedValue([]);
    automationApi.api.preflightScenario.mockResolvedValue({
      status: "ready",
      total: 1,
      blocking_count: 0,
      blocking_issues: [],
      items: [],
    });
    automationApi.api.debugScenario.mockResolvedValue({
      id: 22,
      status: "passed",
      summary: { total: 1, completed: 1, progress: 100 },
      logs: [{ interface_id: 11, passed: true }],
    });

    render(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText("Default environment scenario");
    await user.click(screen.getByRole("button", { name: /运行调试/ }));

    await waitFor(() => expect(automationApi.api.debugScenario).toHaveBeenCalledWith(1, "3", expect.objectContaining({
      environment_id: 8,
      async_execute: true,
    })));
  });
  it("previews and applies scenario variableization from selected environment", async () => {
    const user = userEvent.setup();
    automationApi.api.getScenario.mockResolvedValue({
      id: 3,
      name: "HAR 场景",
      module: "登录",
      status: "pending_debug",
      interface_count: 1,
      latest_run_summary: {
        id: 21,
        status: "failed",
        summary: { total: 1, passed: 0, failed: 1 },
        environment_id: null,
      },
    });
    automationApi.api.listInterfaces.mockResolvedValue([
      {
        id: 11,
        name: "Create order",
        method: "POST",
        path: "https://qa.example.com/api/orders",
        headers: { Authorization: "Bearer secret-token" },
        request_params: {},
        body: {},
        assertions: [],
        debug_status: "pending_debug",
        created_at: "2026-07-28T10:00:00Z",
        position: 0,
      },
    ]);
    automationApi.api.listEnvironments.mockResolvedValue([{ id: 8, name: "QA" }]);
    automationApi.api.listScenarioRuns.mockResolvedValue([]);
    automationApi.api.variableizeScenario.mockResolvedValueOnce({
      applied: false,
      replacement_count: 2,
      replacements: [
        {
          interface_id: 11,
          interface_name: "Create order",
          field_path: "path",
          variable: "base_url",
          from_value: "https://qa.example.com/api/orders",
          to_value: "{{base_url}}/api/orders",
          sensitive: false,
        },
        {
          interface_id: 11,
          interface_name: "Create order",
          field_path: "headers.Authorization",
          variable: "authToken",
          from_value: "sec***ken",
          to_value: "Bearer {{authToken}}",
          sensitive: true,
        },
      ],
    }).mockResolvedValueOnce({
      applied: true,
      replacement_count: 2,
      replacements: [],
    });

    render(
      <MemoryRouter initialEntries={["/workspace/api/scenarios/3"]}>
        <Routes>
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ApiScenarioDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => expect(automationApi.api.listEnvironments).toHaveBeenCalledWith(1));
    await user.selectOptions(screen.getByRole("combobox"), "8");
    await user.click(screen.getAllByRole("button", { name: "变量化" })[0]);

    await waitFor(() => expect(automationApi.api.variableizeScenario).toHaveBeenCalledWith(1, "3", {
      environment_id: 8,
      apply: false,
    }));
    expect(await screen.findByText("变量化预览")).toBeInTheDocument();
    expect(screen.getByText("headers.Authorization")).toBeInTheDocument();
    expect(screen.getByText("Bearer {{authToken}}")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "确认保存" }));
    await waitFor(() => expect(automationApi.api.variableizeScenario).toHaveBeenLastCalledWith(1, "3", {
      environment_id: 8,
      apply: true,
    }));
    expect(toast.show).toHaveBeenCalledWith("变量化已保存", { type: "success" });
  });
});

it("disables UI plan execution when an associated case is incomplete", async () => {
  uiApi.listCases.mockResolvedValue([
    {
      id: 3,
      name: "登录用例",
      status: "plan_incomplete",
      quality_gate: {
        status: "blocked",
        critical_step_coverage: 0.5,
        blocking_issues: [{ text: "验证码图片未匹配" }],
      },
    },
  ]);
  uiApi.listPlans.mockResolvedValue([
    { id: 7, name: "登录计划", case_ids: [3], case_count: 1, environment: "chrome" },
  ]);

  render(<UiPlanPage />);

  expect(await screen.findByText("待完善")).toBeInTheDocument();
  expect(screen.getByText("验证码图片未匹配")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "执行" })).toBeDisabled();
});


it("keeps UI plan table data on one line with overflow tooltips", async () => {
  const longPlanName = "??-?????????????";
  const longCaseName = "??????agent???????";
  const longAuthName = "??????????";
  uiApi.listCases.mockResolvedValue([
    { id: 3, name: longCaseName, status: "passed", script_version: 1, quality_gate: { status: "passed" } },
  ]);
  uiApi.listPlans.mockResolvedValue([
    { id: 7, name: longPlanName, case_ids: [3], case_count: 1, environment: "chrome", auth_profile_id: 9, status: "pending", case_bindings: [{ case_id: 3, script_version: 1 }] },
  ]);
  uiApi.listAuthProfiles.mockResolvedValue([
    { id: 9, name: longAuthName, status: "valid", has_storage_state: true },
  ]);

  render(<UiPlanPage />);

  const planCell = (await screen.findByText(longPlanName)).closest("td");
  const caseCell = screen.getByText(longCaseName).closest("td");
  const authCell = screen.getByText(longAuthName).closest("td");
  const table = planCell.closest("table");

  expect(table).toHaveClass("automation-fixed-table", "automation-ui-plan-table");
  expect(planCell).toHaveClass("automation-ellipsis-cell");
  expect(caseCell).toHaveClass("automation-ellipsis-cell");
  expect(authCell).toHaveClass("automation-ellipsis-cell");
  expect(planCell).toHaveAttribute("title", longPlanName);
  expect(caseCell).toHaveAttribute("title", longCaseName);
  expect(authCell).toHaveAttribute("title", longAuthName);
});

it("runs an intelligent UI plan through the UI automation endpoint", async () => {
  const user = userEvent.setup();
  uiApi.listCases.mockResolvedValue([
    { id: 3, name: "Login case", status: "passed", quality_gate: { status: "passed" } },
  ]);
  uiApi.listPlans.mockResolvedValue([
    { id: 7, name: "Login plan", case_ids: [3], case_count: 1, environment: "chrome", status: "pending", case_bindings: [{ case_id: 3, script_version: 0 }] },
  ]);
  uiApi.runPlan.mockResolvedValue({ id: 21, status: "passed", report: null });

  render(<UiPlanPage />);

  await user.click(await screen.findByRole("button", { name: "执行" }));

  await waitFor(() => expect(uiApi.runPlan).toHaveBeenCalledWith(1, 7));
  expect(automationApi.api.runTestPlan).not.toHaveBeenCalled();
});

it("shows the UI plan execution status in the list", async () => {
  const user = userEvent.setup();
  let resolveRun;
  uiApi.listCases.mockResolvedValue([
    { id: 3, name: "Login case", status: "passed", quality_gate: { status: "passed" } },
  ]);
  uiApi.listPlans.mockResolvedValue([
    { id: 7, name: "Login plan", case_ids: [3], case_count: 1, environment: "chrome", status: "pending", case_bindings: [{ case_id: 3, script_version: 0 }] },
  ]);
  uiApi.runPlan.mockReturnValue(new Promise((resolve) => {
    resolveRun = resolve;
  }));

  render(<UiPlanPage />);

  await user.click(await screen.findByRole("button", { name: /执行/ }));
  expect((await screen.findAllByText("\u8fd0\u884c\u4e2d")).length).toBeGreaterThan(0);

  resolveRun({ id: 21, status: "passed", report: null });
  await waitFor(() => expect(screen.getAllByText("\u901a\u8fc7").length).toBeGreaterThan(0));
});

it("creates a UI plan with a reusable login identity", async () => {
  const user = userEvent.setup();
  uiApi.listCases.mockResolvedValue([
    { id: 3, name: "Business case", status: "passed", script_version: 1, quality_gate: { status: "passed" } },
  ]);
  uiApi.listEligibleUiCases.mockResolvedValue([
    { id: 3, name: "Business case", script_version: 1 },
  ]);
  uiApi.listPlans.mockResolvedValue([]);
  uiApi.listAuthProfiles.mockResolvedValue([
    { id: 9, name: "Saved login", status: "valid", has_storage_state: true },
  ]);
  uiApi.createPlan.mockResolvedValue({ id: 7 });

  render(<UiPlanPage />);

  await user.click(await screen.findByRole("button", { name: "新增计划" }));
  await user.type(screen.getByLabelText("计划名称"), "Authenticated plan");
  await user.selectOptions(screen.getByLabelText("登录身份"), "9");
  await user.selectOptions(screen.getByLabelText("认证方式"), "reuse_if_available");
  await user.click(screen.getByText("Business case").closest("button"));
  await user.click(screen.getByRole("button", { name: "保存" }));

  await waitFor(() => expect(uiApi.createPlan).toHaveBeenCalledWith(1, {
    name: "Authenticated plan",
    case_ids: [3],
    environment: "chrome",
    auth_profile_id: 9,
    auth_mode: "reuse_if_available",
  }));
});

it("edits a UI plan and adds or removes cases", async () => {
  const user = userEvent.setup();
  uiApi.listCases.mockResolvedValue([
    { id: 3, name: "Login case", status: "passed", script_version: 1, quality_gate: { status: "passed" } },
    { id: 4, name: "Create agent", status: "passed", script_version: 2, quality_gate: { status: "passed" } },
  ]);
  uiApi.listEligibleUiCases.mockResolvedValue([
    { id: 3, name: "Login case", script_version: 1 },
    { id: 4, name: "Create agent", script_version: 2 },
  ]);
  uiApi.listPlans.mockResolvedValue([
    { id: 7, name: "Smoke plan", case_ids: [3], case_count: 1, environment: "chrome", status: "pending" },
  ]);
  uiApi.updatePlan.mockResolvedValue({ id: 7, case_ids: [3, 4] });

  render(<UiPlanPage />);

  await user.click(await screen.findByRole("button", { name: "\u7f16\u8f91" }));
  const createCaseButton = screen.getAllByRole("button").find((button) => button.textContent.includes("Create agent"));
  await user.click(createCaseButton);
  await user.click(screen.getByRole("button", { name: "\u4fdd\u5b58\u8ba1\u5212" }));

  await waitFor(() => expect(uiApi.updatePlan).toHaveBeenCalledWith(1, 7, {
    name: "Smoke plan",
    case_ids: [3, 4],
    environment: "chrome",
    auth_profile_id: null,
    auth_mode: "none",
  }));
});

it("syncs a UI plan when a bound case script version changes", async () => {
  const user = userEvent.setup();
  uiApi.listCases.mockResolvedValue([
    { id: 3, name: "Login case", status: "passed", script_version: 2, quality_gate: { status: "passed" } },
  ]);
  uiApi.listPlans.mockResolvedValue([
    { id: 7, name: "Smoke plan", case_ids: [3], case_count: 1, environment: "chrome", status: "pending", case_bindings: [{ case_id: 3, script_version: 1 }] },
  ]);
  uiApi.syncPlan.mockResolvedValue({ id: 7, case_bindings: [{ case_id: 3, script_version: 2 }] });

  render(<UiPlanPage />);

  expect(await screen.findByText("\u5f85\u540c\u6b65")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "\u540c\u6b65" }));

  await waitFor(() => expect(uiApi.syncPlan).toHaveBeenCalledWith(1, 7));
});
