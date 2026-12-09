import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProjectsPage from "./ProjectsPage.jsx";

const mocks = vi.hoisted(() => {
  const teamCycleProject = {
    id: 42,
    name: "自动化测试平台",
    teamcycle_project_id: 596,
    project_key: "ATP",
    manager: "王经理",
    create_name: "赵创建",
    business: "质量平台",
    create_time: "2026-07-01 09:30:00",
    owner_id: 1,
    created_at: "2026-07-01T09:30:00",
    status: "active",
  };
  const setCurrent = vi.fn();
  const refresh = vi.fn();
  return {
    navigate: vi.fn(),
    setCurrent,
    refresh,
    showToast: vi.fn(),
    getProjectGitConfig: vi.fn(),
    updateProjectGitConfig: vi.fn(),
    teamCycleProject,
    projectContext: {
      projects: [teamCycleProject],
      projectId: null,
      setCurrent,
      refresh,
      loading: false,
      error: null,
    },
  };
});

vi.mock("react-router-dom", () => ({
  useNavigate: () => mocks.navigate,
}));

vi.mock("../context/ProjectContext.jsx", () => ({
  useProject: () => mocks.projectContext,
}));

vi.mock("../components/Toast.jsx", () => ({
  useToast: () => ({ show: mocks.showToast }),
}));

vi.mock("../api.js", () => ({
  ApiError: class ApiError extends Error {},
  api: {
    getProjectGitConfig: mocks.getProjectGitConfig,
    updateProjectGitConfig: mocks.updateProjectGitConfig,
  },
}));

describe("ProjectsPage TeamCycle read-only listing", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.refresh.mockResolvedValue();
    mocks.projectContext.projects = [mocks.teamCycleProject];
    mocks.projectContext.projectId = null;
    mocks.projectContext.loading = false;
    mocks.projectContext.error = null;
    mocks.getProjectGitConfig.mockResolvedValue({
      repository_url: null,
      base_branch: "main",
    });
    mocks.updateProjectGitConfig.mockResolvedValue({
      repository_url: "https://git.example.com/team/repository.git",
      base_branch: "main",
    });
  });

  it("renders TeamCycle metadata without project, member, or secret mutation controls", async () => {
    const user = userEvent.setup();
    render(<ProjectsPage />);

    expect(await screen.findByText("自动化测试平台")).toBeInTheDocument();
    expect(screen.getByText("ATP")).toBeInTheDocument();
    expect(screen.getByText("王经理")).toBeInTheDocument();
    expect(screen.getAllByText("赵创建")).toHaveLength(1);
    expect(screen.getByText("质量平台")).toBeInTheDocument();
    expect(screen.getByText("2026-07-01 09:30:00")).toBeInTheDocument();

    expect(screen.queryByRole("button", { name: /新建项目/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /重命名|编辑/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /删除/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /成员/ })).not.toBeInTheDocument();
    expect(screen.queryByText(/秘钥/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "配置 Git" })).toBeEnabled();
    expect(screen.getByText("Git 未配置")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "进入需求" }));
    expect(mocks.setCurrent).toHaveBeenCalledWith(42);
    expect(mocks.navigate).toHaveBeenCalledWith("/projects/42/requirements");
  });

  it("loads a safe Git configuration status for every visible project before a dialog is opened", async () => {
    mocks.projectContext.projects = [
      mocks.teamCycleProject,
      {
        ...mocks.teamCycleProject,
        id: 43,
        name: "发布平台",
        teamcycle_project_id: 597,
        project_key: "REL",
      },
    ];
    mocks.getProjectGitConfig.mockImplementation((projectId) =>
      Promise.resolve({
        repository_url:
          projectId === 42
            ? "https://git.example.com/team/repository.git"
            : null,
        base_branch: "main",
      }),
    );

    render(<ProjectsPage />);

    expect(await screen.findByText("Git 已配置")).toBeInTheDocument();
    expect(await screen.findByText("Git 未配置")).toBeInTheDocument();
    expect(mocks.getProjectGitConfig).toHaveBeenCalledWith(42);
    expect(mocks.getProjectGitConfig).toHaveBeenCalledWith(43);
    expect(mocks.getProjectGitConfig).toHaveBeenCalledTimes(2);
  });

  it("keeps the last project list visible and offers retry after refresh failure", async () => {
    const user = userEvent.setup();
    mocks.refresh.mockRejectedValueOnce(new Error("offline"));
    render(<ProjectsPage />);

    await user.click(await screen.findByRole("button", { name: "刷新" }));

    expect(screen.getByText("自动化测试平台")).toBeInTheDocument();
    expect(await screen.findByText("项目刷新失败，请稍后重试")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重试" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "重试" }));
    await waitFor(() => expect(mocks.refresh).toHaveBeenCalledTimes(2));
    expect(screen.queryByText("项目刷新失败，请稍后重试")).not.toBeInTheDocument();
  });

  it("renders an initial synchronization error with retry instead of an empty state", async () => {
    const user = userEvent.setup();
    mocks.projectContext.projects = [];
    mocks.projectContext.error = new Error("offline");
    render(<ProjectsPage />);

    expect(
      screen.getByText("项目加载失败，请稍后重试"),
    ).toBeInTheDocument();
    expect(
      screen.queryByText("暂无可见的 TeamCycle 项目。"),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "重试" }));
    expect(mocks.refresh).toHaveBeenCalledTimes(1);
  });

  it("lets any visible project member load and edit Git configuration without exposing a Token field", async () => {
    const user = userEvent.setup();
    mocks.projectContext.projects = [
      { ...mocks.teamCycleProject, owner_id: 999 },
    ];
    mocks.getProjectGitConfig.mockResolvedValue({
      repository_url: "https://git.example.com/team/existing.git",
      base_branch: "release/v1",
    });
    render(<ProjectsPage />);

    await user.click(screen.getByRole("button", { name: "配置 Git" }));

    expect(mocks.getProjectGitConfig).toHaveBeenCalledWith(42);
    const dialog = await screen.findByRole("dialog", {
      name: "配置项目 Git",
    });
    expect(dialog).toBeInTheDocument();
    expect(screen.getByLabelText("Git 仓库地址")).toHaveValue(
      "https://git.example.com/team/existing.git",
    );
    expect(screen.getByLabelText("基准分支")).toHaveValue("release/v1");
    expect(screen.queryByLabelText(/Token/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Token/i)).not.toBeInTheDocument();
    expect(screen.getByText("Git 已配置")).toBeInTheDocument();
  });

  it("disables duplicate actions while loading and can retry a failed configuration load", async () => {
    const user = userEvent.setup();
    let rejectLoad;
    render(<ProjectsPage />);
    await screen.findByText("Git 未配置");

    mocks.getProjectGitConfig.mockImplementationOnce(
      () =>
        new Promise((_, reject) => {
          rejectLoad = reject;
        }),
    );

    await user.click(screen.getByRole("button", { name: "配置 Git" }));

    expect(screen.getByRole("button", { name: "加载中…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "取消" })).toBeDisabled();

    rejectLoad(new Error("offline"));
    expect(
      await screen.findByText("Git 配置加载失败，请稍后重试"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重试" })).toBeEnabled();

    mocks.getProjectGitConfig.mockResolvedValueOnce({
      repository_url: null,
      base_branch: "main",
    });
    await user.click(screen.getByRole("button", { name: "重试" }));

    expect(await screen.findByLabelText("Git 仓库地址")).toHaveValue("");
    expect(screen.getByLabelText("基准分支")).toHaveValue("main");
  });

  it("ignores a stale status prefetch after the dialog loads a newer project snapshot", async () => {
    const user = userEvent.setup();
    let resolvePrefetch;
    let resolveDialog;
    mocks.getProjectGitConfig
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolvePrefetch = resolve;
          }),
      )
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolveDialog = resolve;
          }),
      );
    render(<ProjectsPage />);
    expect(await screen.findByText("Git 配置加载中…")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "配置 Git" }));
    await act(async () => {
      resolveDialog({
        repository_url: "https://git.example.com/team/release.git",
        base_branch: "release/v2",
      });
    });

    expect(screen.getByLabelText("Git 仓库地址")).toHaveValue(
      "https://git.example.com/team/release.git",
    );
    expect(screen.getByLabelText("基准分支")).toHaveValue("release/v2");
    expect(screen.getByText("Git 已配置")).toBeInTheDocument();

    await act(async () => {
      resolvePrefetch({
        repository_url: null,
        base_branch: "main",
      });
    });
    expect(screen.getByLabelText("Git 仓库地址")).toHaveValue(
      "https://git.example.com/team/release.git",
    );
    expect(screen.getByText("Git 已配置")).toBeInTheDocument();
    expect(mocks.getProjectGitConfig).toHaveBeenCalledTimes(2);
  });

  it("moves focus into the dialog, traps keyboard focus, and restores the trigger on Escape", async () => {
    const user = userEvent.setup();
    render(<ProjectsPage />);
    await screen.findByText("Git 未配置");

    let resolveLoad;
    mocks.getProjectGitConfig.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveLoad = resolve;
        }),
    );
    const trigger = screen.getByRole("button", { name: "配置 Git" });
    await user.click(trigger);

    const dialog = screen.getByRole("dialog", { name: "配置项目 Git" });
    expect(dialog).toHaveFocus();
    expect(trigger).toBeDisabled();

    resolveLoad({ repository_url: null, base_branch: "main" });
    const repositoryInput = await screen.findByLabelText("Git 仓库地址");
    await waitFor(() => expect(repositoryInput).toHaveFocus());

    await user.tab({ shift: true });
    expect(screen.getByRole("button", { name: "关闭" })).toHaveFocus();
    await user.tab({ shift: true });
    expect(screen.getByRole("button", { name: "保存配置" })).toHaveFocus();

    await user.keyboard("{Escape}");
    expect(
      screen.queryByRole("dialog", { name: "配置项目 Git" }),
    ).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it("saves only repository URL and base branch, closes the modal, and updates the safe status", async () => {
    const user = userEvent.setup();
    render(<ProjectsPage />);

    await user.click(screen.getByRole("button", { name: "配置 Git" }));
    const repositoryInput = await screen.findByLabelText("Git 仓库地址");
    await user.type(
      repositoryInput,
      "https://git.example.com/team/repository.git",
    );
    await user.click(screen.getByRole("button", { name: "保存配置" }));

    expect(mocks.updateProjectGitConfig).toHaveBeenCalledWith(42, {
      repository_url: "https://git.example.com/team/repository.git",
      base_branch: "main",
    });
    await waitFor(() =>
      expect(
        screen.queryByRole("dialog", { name: "配置项目 Git" }),
      ).not.toBeInTheDocument(),
    );
    expect(screen.getByText("Git 已配置")).toBeInTheDocument();
    expect(mocks.showToast).toHaveBeenCalledWith("项目 Git 配置已保存", {
      type: "success",
    });
  });

  it("disables the form and duplicate saves while a Git configuration save is pending", async () => {
    const user = userEvent.setup();
    let resolveSave;
    mocks.updateProjectGitConfig.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveSave = resolve;
        }),
    );
    render(<ProjectsPage />);

    await user.click(screen.getByRole("button", { name: "配置 Git" }));
    const repositoryInput = await screen.findByLabelText("Git 仓库地址");
    await user.type(repositoryInput, "https://git.example.com/team/pending.git");
    await user.click(screen.getByRole("button", { name: "保存配置" }));

    expect(screen.getByRole("button", { name: "保存中…" })).toBeDisabled();
    expect(repositoryInput).toBeDisabled();
    expect(screen.getByLabelText("基准分支")).toBeDisabled();
    expect(screen.getByRole("button", { name: "取消" })).toBeDisabled();
    expect(mocks.updateProjectGitConfig).toHaveBeenCalledTimes(1);

    resolveSave({
      repository_url: "https://git.example.com/team/pending.git",
      base_branch: "main",
    });
    await waitFor(() =>
      expect(
        screen.queryByRole("dialog", { name: "配置项目 Git" }),
      ).not.toBeInTheDocument(),
    );
  });

  it("keeps the draft and modal open when saving fails", async () => {
    const user = userEvent.setup();
    mocks.updateProjectGitConfig.mockRejectedValueOnce(
      new Error("save failed"),
    );
    render(<ProjectsPage />);

    await user.click(screen.getByRole("button", { name: "配置 Git" }));
    const repositoryInput = await screen.findByLabelText("Git 仓库地址");
    const branchInput = screen.getByLabelText("基准分支");
    await user.type(repositoryInput, "https://git.example.com/team/draft.git");
    await user.clear(branchInput);
    await user.type(branchInput, "feature/draft");
    await user.click(screen.getByRole("button", { name: "保存配置" }));

    expect(
      await screen.findByText("Git 配置保存失败，请稍后重试"),
    ).toBeInTheDocument();
    expect(repositoryInput).toHaveValue(
      "https://git.example.com/team/draft.git",
    );
    expect(branchInput).toHaveValue("feature/draft");
    expect(
      screen.getByRole("dialog", { name: "配置项目 Git" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Git 未配置")).toBeInTheDocument();
    expect(mocks.showToast).toHaveBeenCalledWith(
      "Git 配置保存失败，请稍后重试",
    );
  });
});
