import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RequirementsPage from "./RequirementsPage.jsx";

const mocks = vi.hoisted(() => ({
  navigate: vi.fn(),
  showToast: vi.fn(),
  toast: null,
  getProject: vi.fn(),
  listPipelines: vi.fn(),
  listRequirements: vi.fn(),
  requirementStats: vi.fn(),
  bindPipeline: vi.fn(),
  createWorkflowRun: vi.fn(),
  createRequirement: vi.fn(),
  updateRequirement: vi.fn(),
  deleteRequirement: vi.fn(),
  uploadMaterial: vi.fn(),
  getRuns: vi.fn(),
  listRunBatches: vi.fn(),
  listChatMessages: vi.fn(),
  setExecutionMode: vi.fn(),
  route: { pid: "42" },
  teamCycleRequirement: {
    id: 77,
    source: "teamcycle",
    teamcycle_requirement_id: 26606,
    teamcycle_project_id: 596,
    title: "支持 TeamCycle 需求同步",
    project_name: "自动化测试平台",
    manager: "李需求",
    test_manager: "李测试",
    status_name: "方案评审中",
    pipeline_id: 9,
    pipeline_name: "质量验证工作流",
    pipeline_status: "执行中",
    latest_workflow_run_id: 501,
    latest_workflow_pipeline_id: 9,
    latest_workflow_status: "running",
    execution_mode: "workflow",
  },
  localRequirement: {
    id: 12,
    source: "local",
    display_id: "RZ-00012",
    project_id: 42,
    title: "历史本地需求",
    priority: "高",
    status: "测试中",
    manager: "本地负责人",
    create_date: "2026-07-20",
    type: "功能需求",
    prd_filename: "projects/42/requirements/12/local-prd.docx",
    commit_id: null,
    stage_outputs: { analyze: "范围分析完成" },
    pipeline_id: 9,
    pipeline_name: "本地工作流",
    pipeline_status: "已绑定",
    latest_workflow_run_id: null,
    latest_workflow_status: null,
    execution_mode: "chat",
  },
}));
mocks.toast = { show: mocks.showToast };

vi.mock("react-router-dom", async (importOriginal) => ({
  ...(await importOriginal()),
  useNavigate: () => mocks.navigate,
  useParams: () => ({ pid: mocks.route.pid }),
}));

vi.mock("../components/Toast.jsx", () => ({
  useToast: () => mocks.toast,
}));

vi.mock("../components/Breadcrumb.jsx", () => ({
  default: () => null,
}));

vi.mock("../api.js", () => ({
  ApiError: class ApiError extends Error {
    constructor(message, status) {
      super(message);
      this.status = status;
    }
  },
  api: {
    getProject: mocks.getProject,
    listPipelines: mocks.listPipelines,
  },
  requirementsApi: {
    list: mocks.listRequirements,
    stats: mocks.requirementStats,
    bindPipeline: mocks.bindPipeline,
    createWorkflowRun: mocks.createWorkflowRun,
    create: mocks.createRequirement,
    update: mocks.updateRequirement,
    delete: mocks.deleteRequirement,
    uploadMaterial: mocks.uploadMaterial,
    getRuns: mocks.getRuns,
    listRunBatches: mocks.listRunBatches,
    listChatMessages: mocks.listChatMessages,
    setExecutionMode: mocks.setExecutionMode,
  },
}));

describe("RequirementsPage TeamCycle read-only listing", () => {
  const pageResult = (records, page = 1, total = records.length) => ({
    records,
    total,
    page,
    page_size: 10,
    total_pages: total ? Math.ceil(total / 10) : 0,
  });

  beforeEach(() => {
    vi.clearAllMocks();
    mocks.route.pid = "42";
    mocks.setExecutionMode.mockResolvedValue({});
    mocks.getProject.mockResolvedValue({
      id: 42,
      name: "自动化测试平台",
      source: "teamcycle",
    });
    mocks.listPipelines.mockResolvedValue([]);
    mocks.listRequirements.mockResolvedValue(
      pageResult([mocks.teamCycleRequirement]),
    );
    mocks.requirementStats.mockResolvedValue({
      total: 1,
      by_status: { "方案评审中": 1 },
    });
    mocks.getRuns.mockResolvedValue([]);
    mocks.listRunBatches.mockResolvedValue([]);
  });

  it("renders arbitrary TeamCycle status and preserves workflow actions on local IDs", async () => {
    const user = userEvent.setup();
    render(<RequirementsPage />);

    expect(await screen.findByText("26606")).toBeInTheDocument();
    expect(screen.getByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    const header = screen
      .getByText("TeamCycle 需求 ID")
      .closest(".project-table-row");
    expect(Array.from(header.children, (column) => column.textContent)).toEqual([
      "TeamCycle 需求 ID",
      "标题",
      "测试负责人",
      "状态",
      "主需求文档",
      "工作流类型",
      "最近执行",
      "操作",
    ]);
    expect(
      within(screen.getByText("26606").closest(".project-table-row")).getByText(
        "节点类型",
      ),
    ).toBeInTheDocument();
    const tableScroll = header.parentElement;
    expect(tableScroll).toHaveClass("requirements-table-scroll");
    expect(
      screen.getByText("26606").closest(".project-table-row").parentElement,
    ).toBe(tableScroll);
    expect(within(header).getByText("测试负责人")).toBeInTheDocument();
    expect(within(header).queryByText("项目")).not.toBeInTheDocument();
    expect(within(header).queryByText("负责人")).not.toBeInTheDocument();
    expect(screen.getByText("李测试")).toBeInTheDocument();
    expect(screen.getAllByText("方案评审中").length).toBeGreaterThan(0);

    expect(screen.queryByRole("button", { name: "新建需求" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "编辑" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "删除" })).not.toBeInTheDocument();
    expect(screen.queryByText("需求材料")).not.toBeInTheDocument();
    expect(screen.queryByText(/PRD 文档|commit ID/)).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "调整绑定" }));
    expect(mocks.navigate).toHaveBeenLastCalledWith("/projects/42/requirements/77/pipeline");

    await user.click(screen.getByRole("button", { name: "继续执行" }));
    expect(mocks.navigate).toHaveBeenLastCalledWith(
      "/projects/42/requirements/77/workflow-runs/501",
    );

    await user.click(screen.getByRole("button", { name: "查看报告" }));
    expect(mocks.navigate).toHaveBeenLastCalledWith(
      "/projects/42/requirements/77/workflow-runs/501",
    );
  });

  it("uploads and replaces the TeamCycle primary requirement document", async () => {
    const user = userEvent.setup();
    let documentPath = null;
    mocks.uploadMaterial.mockImplementation(async () => {
      documentPath =
        "projects/自动化测试平台-42/2026-07-24/支持-TeamCycle-需求同步-77/requirement.md";
      return { filename: "requirement.md", path: documentPath };
    });
    mocks.listRequirements.mockImplementation(() =>
      Promise.resolve(
        pageResult([
          {
            ...mocks.teamCycleRequirement,
            prd_filename: documentPath,
          },
        ]),
      ),
    );
    render(<RequirementsPage />);

    expect(await screen.findByText("未上传")).toBeInTheDocument();
    const file = new File(["# requirement"], "requirement.md", {
      type: "text/markdown",
    });
    const uploadButton = screen.getByRole("button", {
      name: "上传主需求文档",
    });
    expect(uploadButton).toHaveAttribute("title", "上传主需求文档");
    expect(uploadButton).toHaveAccessibleName("上传主需求文档");
    expect(uploadButton).not.toHaveTextContent("↑");
    expect(screen.queryByText("上传文档")).not.toBeInTheDocument();
    await user.upload(
      uploadButton.parentElement.querySelector('input[type="file"]'),
      file,
    );

    await waitFor(() =>
      expect(mocks.uploadMaterial).toHaveBeenCalledWith("42", 77, file),
    );
    expect(await screen.findByText("requirement.md")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "替换主需求文档" }),
    ).toBeInTheDocument();
  });

  it("shows unbound when no execution mode has been selected", async () => {
    mocks.listRequirements.mockResolvedValue(
      pageResult([
        {
          ...mocks.teamCycleRequirement,
          execution_mode: null,
          pipeline_id: null,
          pipeline_name: null,
        },
      ]),
    );
    render(<RequirementsPage />);

    const row = (await screen.findByText("26606")).closest(
      ".project-table-row",
    );
    expect(within(row).getByText("未绑定")).toBeInTheDocument();
  });

  it("navigates to the standalone requirement chat without mounting the legacy modal", async () => {
    const user = userEvent.setup();
    render(<RequirementsPage />);

    expect(await screen.findByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    const chatButton = screen.getByRole("button", { name: "需求对话" });
    expect(chatButton).toHaveAttribute("title", "需求对话");
    expect(chatButton).toHaveAccessibleName("需求对话");
    expect(chatButton).not.toHaveTextContent("需求对话");
    expect(screen.queryByText("需求对话")).not.toBeInTheDocument();
    await user.click(chatButton);
    const switchDialog = await screen.findByRole("dialog", {
      name: "切换执行方式",
    });
    expect(within(switchDialog).getByText(/删除当前节点流程产生的数据/))
      .toBeInTheDocument();
    await user.click(
      within(switchDialog).getByRole("button", { name: "确认切换" }),
    );

    await waitFor(() =>
      expect(mocks.setExecutionMode).toHaveBeenCalledWith(
        "42",
        77,
        "chat",
        true,
      ),
    );
    expect(mocks.navigate).toHaveBeenLastCalledWith(
      "/projects/42/requirements/77/chat",
    );
    expect(mocks.listChatMessages).not.toHaveBeenCalled();
    expect(
      screen.queryByRole("dialog", { name: "需求对话" }),
    ).not.toBeInTheDocument();
  });

  it("keeps the current workflow when chat mode switching is cancelled", async () => {
    const user = userEvent.setup();
    render(<RequirementsPage />);

    await user.click(
      await screen.findByRole("button", { name: "需求对话" }),
    );
    const switchDialog = await screen.findByRole("dialog", {
      name: "切换执行方式",
    });
    await user.click(
      within(switchDialog).getByRole("button", { name: "取消" }),
    );

    expect(mocks.setExecutionMode).not.toHaveBeenCalled();
    expect(mocks.navigate).not.toHaveBeenCalled();
  });

  it("uses the project dialog when switching chat execution to workflow", async () => {
    const user = userEvent.setup();
    mocks.getProject.mockResolvedValue({
      id: 42,
      name: "历史本地项目",
      source: "local",
    });
    mocks.listRequirements.mockResolvedValue(pageResult([mocks.localRequirement]));
    render(<RequirementsPage />);

    await user.click(await screen.findByRole("button", { name: "执行" }));
    const switchDialog = await screen.findByRole("dialog", {
      name: "切换执行方式",
    });
    expect(
      within(switchDialog).getByRole("button", { name: "确认切换" })
        .closest("footer"),
    ).toHaveClass("modal-footer", "execution-mode-switch-actions");
    expect(
      within(switchDialog).getByText(/删除当前对话产生的全部消息、Skill 产物和执行日志/),
    ).toBeInTheDocument();
    expect(mocks.setExecutionMode).not.toHaveBeenCalled();

    await user.click(
      within(switchDialog).getByRole("button", { name: "确认切换" }),
    );
    await waitFor(() =>
      expect(mocks.setExecutionMode).toHaveBeenCalledWith(
        "42", 12, "workflow", true,
      ),
    );
    expect(mocks.navigate).toHaveBeenLastCalledWith(
      "/projects/42/requirements/12/pipeline",
    );
  });

  it("requests fixed-size pages and renders the shared pagination", async () => {
    const secondRequirement = {
      ...mocks.teamCycleRequirement,
      id: 88,
      teamcycle_requirement_id: 30008,
      title: "第二页需求",
    };
    mocks.listRequirements.mockImplementation((_pid, options) =>
      Promise.resolve(
        options.page === 2
          ? pageResult([secondRequirement], 2, 12)
          : pageResult([mocks.teamCycleRequirement], 1, 12),
      ),
    );
    render(<RequirementsPage />);

    expect(await screen.findByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    expect(mocks.listRequirements).toHaveBeenCalledWith("42", {
      page: 1,
      pageSize: 10,
    });
    expect(screen.getByText("共 12 条")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "第 2 页" }));

    expect(await screen.findByText("第二页需求")).toBeInTheDocument();
    expect(mocks.listRequirements).toHaveBeenCalledWith("42", {
      page: 2,
      pageSize: 10,
    });
  });

  it("retries page one after a filter reset fails on a later page", async () => {
    const user = userEvent.setup();
    const secondRequirement = {
      ...mocks.teamCycleRequirement,
      id: 88,
      teamcycle_requirement_id: 30008,
      title: "第二页需求",
    };
    let pageOneCalls = 0;
    mocks.listRequirements.mockImplementation((_pid, options) => {
      if (options.page === 2) {
        return Promise.resolve(pageResult([secondRequirement], 2, 12));
      }
      pageOneCalls += 1;
      if (pageOneCalls === 2) return Promise.reject(new Error("offline"));
      return Promise.resolve(pageResult([mocks.teamCycleRequirement], 1, 12));
    });
    render(<RequirementsPage />);

    expect(await screen.findByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "第 2 页" }));
    expect(await screen.findByText("第二页需求")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "方案评审中" }));
    expect(await screen.findByText("需求刷新失败，请稍后重试")).toBeInTheDocument();
    mocks.listRequirements.mockClear();
    await user.click(screen.getByRole("button", { name: "重试" }));

    await waitFor(() => expect(mocks.listRequirements).toHaveBeenCalledTimes(1));
    expect(mocks.listRequirements).toHaveBeenCalledWith("42", {
      page: 1,
      pageSize: 10,
    });
    expect(await screen.findByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
  });

  it("restores legacy local create edit delete material status and workflow controls", async () => {
    mocks.getProject.mockResolvedValue({
      id: 42,
      name: "历史本地项目",
      source: "local",
    });
    mocks.listRequirements.mockResolvedValue(pageResult([mocks.localRequirement]));
    mocks.requirementStats.mockResolvedValue({
      total: 1,
      pending: 0,
      testing: 1,
      completed: 0,
    });
    render(<RequirementsPage />);

    expect(await screen.findByText("历史本地需求")).toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: "需求管理" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "新建需求" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "编辑" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "删除" })).toBeInTheDocument();
    expect(screen.getByText("需求材料")).toBeInTheDocument();
    expect(screen.getByText("工作流类型")).toBeInTheDocument();
    expect(
      within(
        screen.getByText("历史本地需求").closest(".project-table-row"),
      ).getByText("对话类型"),
    ).toBeInTheDocument();
    expect(screen.getByText("local-prd.docx")).toBeInTheDocument();
    expect(screen.getAllByText("测试中").length).toBeGreaterThan(0);
    expect(screen.getByText("本地负责人")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "编排" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "执行" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "查看历史" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "查看报告" }),
    ).toBeDisabled();
  });

  it("keeps requirements visible and offers retry when refresh fails", async () => {
    const user = userEvent.setup();
    mocks.listRequirements
      .mockResolvedValueOnce(pageResult([mocks.teamCycleRequirement]))
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce(pageResult([mocks.teamCycleRequirement]));
    render(<RequirementsPage />);

    expect(await screen.findByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "刷新" }));

    expect(screen.getByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    expect(await screen.findByText("需求刷新失败，请稍后重试")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重试" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "重试" }));
    await waitFor(() => expect(mocks.listRequirements).toHaveBeenCalledTimes(3));
    expect(screen.queryByText("需求刷新失败，请稍后重试")).not.toBeInTheDocument();
  });

  it("clears rows on project route change and ignores a late response from the previous project", async () => {
    const staleRefresh = deferred();
    const secondProject = deferred();
    let firstProjectCalls = 0;
    const secondRequirement = {
      ...mocks.teamCycleRequirement,
      id: 88,
      teamcycle_requirement_id: 30008,
      title: "新项目需求",
      project_name: "新项目",
      latest_workflow_run_id: 802,
    };
    mocks.listRequirements.mockImplementation((pid) => {
      if (String(pid) === "42") {
        firstProjectCalls += 1;
        return firstProjectCalls === 1
          ? Promise.resolve(pageResult([mocks.teamCycleRequirement]))
          : staleRefresh.promise;
      }
      return secondProject.promise;
    });
    mocks.getProject.mockImplementation((pid) =>
      Promise.resolve({ id: pid, name: `项目 ${pid}` })
    );

    const { rerender } = render(<RequirementsPage />);
    expect(await screen.findByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "刷新" }));
    await waitFor(() => expect(firstProjectCalls).toBe(2));

    mocks.route.pid = "84";
    rerender(<RequirementsPage />);

    expect(screen.queryByText("支持 TeamCycle 需求同步")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "调整绑定" })).not.toBeInTheDocument();
    await waitFor(() =>
      expect(mocks.listRequirements).toHaveBeenCalledWith("84", {
        page: 1,
        pageSize: 10,
      }),
    );

    secondProject.resolve(pageResult([secondRequirement]));
    expect(await screen.findByText("新项目需求")).toBeInTheDocument();

    staleRefresh.resolve(pageResult([mocks.teamCycleRequirement]));
    await waitFor(() =>
      expect(screen.queryByText("支持 TeamCycle 需求同步")).not.toBeInTheDocument()
    );

    await userEvent.click(screen.getByRole("button", { name: "调整绑定" }));
    expect(mocks.navigate).toHaveBeenLastCalledWith(
      "/projects/84/requirements/88/pipeline",
    );
  });

  it("disables refresh until the initial requirement request settles", async () => {
    const initialRequest = deferred();
    mocks.listRequirements.mockReturnValueOnce(initialRequest.promise);
    render(<RequirementsPage />);

    const refreshButton = screen.getByRole("button", { name: "刷新" });
    expect(refreshButton).toBeDisabled();
    await userEvent.click(refreshButton);
    expect(mocks.listRequirements).toHaveBeenCalledTimes(1);

    initialRequest.resolve(pageResult([mocks.teamCycleRequirement]));
    expect(await screen.findByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    await waitFor(() => expect(refreshButton).toBeEnabled());
  });

  it("clears a stale local save state when the project route changes", async () => {
    const user = userEvent.setup();
    const pendingCreate = deferred();
    mocks.getProject.mockImplementation((pid) =>
      Promise.resolve({ id: pid, name: `本地项目 ${pid}`, source: "local" }),
    );
    mocks.listRequirements.mockResolvedValue(pageResult([mocks.localRequirement]));
    mocks.createRequirement.mockReturnValueOnce(pendingCreate.promise);

    const { rerender } = render(<RequirementsPage />);
    expect(await screen.findByText("历史本地需求")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "新建需求" }));
    await user.type(
      screen.getByPlaceholderText("请输入需求标题"),
      "待切换需求",
    );
    await user.selectOptions(screen.getAllByRole("combobox")[0], "接口需求");
    await user.type(screen.getByPlaceholderText("请输入 commit ID"), "abc123");
    await user.click(screen.getByRole("button", { name: "新建" }));
    expect(screen.getByRole("button", { name: "保存中…" })).toBeDisabled();

    mocks.route.pid = "84";
    rerender(<RequirementsPage />);
    await waitFor(() =>
      expect(mocks.listRequirements).toHaveBeenCalledWith("84", {
        page: 1,
        pageSize: 10,
      }),
    );
    await user.click(screen.getByRole("button", { name: "新建需求" }));
    expect(screen.getByRole("button", { name: "新建" })).toBeEnabled();

    await act(async () => {
      pendingCreate.resolve({ id: 99 });
      await pendingCreate.promise;
    });
  });

  it("lists workflow runs separately from stage batches and opens only an older workflow run", async () => {
    const user = userEvent.setup();
    mocks.getRuns.mockResolvedValue([
      {
        id: 501,
        status: "running",
        workflow_status: "running",
        pipeline_name: "当前工作流",
        started_at: "2026-07-23T10:00:00",
        finished_at: null,
      },
      {
        id: 305,
        status: "done",
        workflow_status: "ready_to_archive",
        pipeline_name: "历史工作流",
        started_at: "2026-07-20T09:00:00",
        finished_at: "2026-07-20T09:30:00",
      },
      {
        id: 201,
        status: "done",
        workflow_status: null,
        pipeline_name: "分析流水线",
        started_at: "2026-07-18T08:00:00",
        finished_at: "2026-07-18T08:10:00",
      },
    ]);
    mocks.listRunBatches.mockResolvedValue([
      {
        batch_id: "batch-older",
        status: "done",
        started_at: "2026-07-18T08:00:00",
        stages: {
          analyze: {
            run_id: 201,
            stage_name: "分析阶段",
            pipeline_name: "分析流水线",
            status: "done",
          },
        },
      },
    ]);
    render(<RequirementsPage />);

    expect(await screen.findByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "查看历史" }));

    expect(mocks.getRuns).toHaveBeenCalledWith("42", 77);
    expect(mocks.listRunBatches).toHaveBeenCalledWith("42", 77);
    expect(await screen.findByText("运行 #501")).toBeInTheDocument();
    expect(screen.getByText("运行 #305")).toBeInTheDocument();
    expect(screen.queryByText("待归档")).toBeInTheDocument();
    expect(screen.queryByText("运行 #201")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "打开运行 #201" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText("批次 batch-older")).toBeInTheDocument();
    expect(screen.getByText("分析流水线")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "打开运行 #305" }));
    expect(mocks.navigate).toHaveBeenLastCalledWith(
      "/projects/42/requirements/77/workflow-runs/305",
    );
  });

  it("gives history modal dialog semantics and restores trigger focus on Escape", async () => {
    const user = userEvent.setup();
    render(<RequirementsPage />);

    expect(await screen.findByText("支持 TeamCycle 需求同步")).toBeInTheDocument();
    const historyButton = screen.getByRole("button", { name: "查看历史" });
    await user.click(historyButton);

    await waitFor(() =>
      expect(
        screen.queryByRole("dialog", { name: "运行历史" }),
      ).toBeInTheDocument(),
    );
    const dialog = screen.getByRole("dialog", { name: "运行历史" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(screen.getByRole("button", { name: "关闭" })).toHaveFocus();

    await user.keyboard("{Escape}");

    expect(screen.queryByRole("dialog", { name: "运行历史" })).not.toBeInTheDocument();
    expect(historyButton).toHaveFocus();
  });
});

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}
