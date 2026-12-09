import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RequirementWorkflowRunPage from "./RequirementWorkflowRunPage.jsx";

const mocks = vi.hoisted(() => ({
  getRequirement: vi.fn(),
  getWorkflowRun: vi.fn(),
  archiveWorkflowRun: vi.fn(),
  navigate: vi.fn(),
  showToast: vi.fn(),
  toast: null,
}));
mocks.toast = { show: mocks.showToast };

vi.mock("react-router-dom", () => ({
  useNavigate: () => mocks.navigate,
  useParams: () => ({ pid: "68", rid: "25743", runId: "91" }),
}));

vi.mock("../api.js", () => ({
  ApiError: Error,
  requirementsApi: {
    get: mocks.getRequirement,
    getWorkflowRun: mocks.getWorkflowRun,
    archiveWorkflowRun: mocks.archiveWorkflowRun,
  },
}));

vi.mock("../components/Toast.jsx", () => ({
  useToast: () => mocks.toast,
}));

vi.mock("../components/Breadcrumb.jsx", () => ({
  default: () => <div>面包屑</div>,
}));

vi.mock("../components/DataSourceDialog.jsx", () => ({
  default: () => null,
}));

vi.mock("../components/NodeReportPanel.jsx", () => ({
  default: () => <div>节点报告</div>,
}));

vi.mock("../components/NodeChatDrawer.jsx", () => ({
  default: () => null,
}));

vi.mock("../components/WorkflowNodeRail.jsx", () => ({
  default: ({ onArchive }) => (
    <button type="button" onClick={onArchive}>归档</button>
  ),
}));

const readyRun = {
  id: 91,
  status: "ready_to_archive",
  git_branch: null,
  git_commit_sha: null,
  nodes: [
    {
      node_id: "__start__",
      node_name: "开始",
      position: -1,
      status: "pass",
    },
    {
      node_id: "__end__",
      node_name: "结束",
      position: 0,
      status: "ready",
    },
  ],
};

describe("RequirementWorkflowRunPage Git archive result", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.getRequirement.mockResolvedValue({
      id: 25743,
      title: "归档测试需求",
      pipeline_name: "归档流程",
      status: "测试中",
    });
    mocks.getWorkflowRun.mockResolvedValue(readyRun);
  });

  it("shows the remote branch and short commit SHA after archive succeeds", async () => {
    const user = userEvent.setup();
    mocks.archiveWorkflowRun.mockResolvedValue({
      ...readyRun,
      status: "archived",
      git_branch: "archive/68-25743-email-trigger",
      git_commit_sha: "0123456789abcdef0123456789abcdef01234567",
      nodes: readyRun.nodes.map((node) => ({ ...node, status: "pass" })),
    });

    render(<RequirementWorkflowRunPage />);

    expect(await screen.findByText("归档测试需求")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "归档" }));
    await user.click(screen.getByRole("button", { name: "确认归档" }));

    expect(
      await screen.findByText("archive/68-25743-email-trigger"),
    ).toBeInTheDocument();
    expect(screen.getByText("0123456")).toBeInTheDocument();
    expect(screen.queryByText(/0123456789abcdef0123456789abcdef/)).not.toBeInTheDocument();
    expect(mocks.showToast).toHaveBeenCalledWith(
      "本次工作流已归档",
      { type: "success" },
    );
  });

  it("keeps a safe archive API error in the existing notification area", async () => {
    const user = userEvent.setup();
    mocks.archiveWorkflowRun.mockRejectedValue(
      new Error("请先在个人中心配置 Git Token"),
    );

    render(<RequirementWorkflowRunPage />);

    await screen.findByText("归档测试需求");
    await user.click(screen.getByRole("button", { name: "归档" }));
    await user.click(screen.getByRole("button", { name: "确认归档" }));

    await waitFor(() =>
      expect(mocks.showToast).toHaveBeenCalledWith(
        "请先在个人中心配置 Git Token",
      ),
    );
    expect(screen.queryByText("current-member-token")).not.toBeInTheDocument();
  });
});
