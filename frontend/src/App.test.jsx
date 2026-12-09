import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Outlet } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import App from "./App.jsx";

const mocks = vi.hoisted(() => ({
  refresh: vi.fn(),
  setCurrent: vi.fn(),
  projectContext: {
    projects: [],
    projectId: null,
    selectedProject: null,
    loading: false,
    error: null,
  },
}));

vi.mock("./api.js", () => ({
  api: {
    me: vi.fn().mockResolvedValue({ id: 1 }),
  },
}));

vi.mock("./components/Toast.jsx", () => ({
  useToast: () => ({ show: vi.fn() }),
}));

vi.mock("./context/ProjectContext.jsx", () => ({
  ProjectProvider: ({ children }) => children,
  useProject: () => ({
    ...mocks.projectContext,
    refresh: mocks.refresh,
    setCurrent: mocks.setCurrent,
  }),
}));

vi.mock("./components/ProtectedRoute.jsx", () => ({
  default: ({ children }) => (
    <div data-testid="protected-route">{children}</div>
  ),
}));

vi.mock("./components/AppLayout", () => ({
  default: () => (
    <div data-testid="app-layout">
      <Outlet />
    </div>
  ),
}));

vi.mock("./components/EmptyProjectGuide.jsx", () => ({
  default: ({ error }) => (
    <div>{error ? "项目同步失败引导" : "项目级路由阻断引导"}</div>
  ),
}));

vi.mock("./pages/RequirementsPage.jsx", () => ({
  default: () => <div>直接需求页</div>,
}));

vi.mock("./pages/RequirementWorkflowBindingPage.jsx", () => ({
  default: () => <div>直接绑定页</div>,
}));

vi.mock("./pages/RequirementWorkflowRunPage.jsx", () => ({
  default: () => <div>直接运行页</div>,
}));

vi.mock("./pages/RequirementChatPage.jsx", () => ({
  default: () => <div>独立需求对话页</div>,
}));

vi.mock("./pages/ChatPage.jsx", () => ({
  default: () => <div>聊天页</div>,
}));

vi.mock("./pages/ConfigPage.jsx", () => ({
  default: () => <div>配置页</div>,
}));

vi.mock("./pages/RunsPage.jsx", () => ({
  default: () => <div>运行列表页</div>,
}));

vi.mock("./pages/PipelineListPage.jsx", () => ({
  default: () => <div>工作流列表页</div>,
}));

vi.mock("./pages/PipelineEditPage.jsx", () => ({
  default: () => <div>工作流编辑页</div>,
}));

vi.mock("./pages/PipelineDetailPage.jsx", () => ({
  default: () => <div>工作流详情页</div>,
}));

vi.mock("./pages/PipelineRunPage.jsx", () => ({
  default: () => <div>工作流运行页</div>,
}));

vi.mock("./pages/SkillUsagePage.jsx", () => ({
  default: () => <div>Skill 统计页</div>,
}));

beforeEach(() => {
  vi.clearAllMocks();
  mocks.refresh.mockResolvedValue();
  mocks.projectContext.projects = [];
  mocks.projectContext.projectId = null;
  mocks.projectContext.selectedProject = null;
  mocks.projectContext.loading = false;
  mocks.projectContext.error = null;
});

test.each(["/", "/projects"])(
  "%s renders the TeamCycle project empty state without RequireProject interception",
  (route) => {
    render(
      <MemoryRouter initialEntries={[route]}>
        <App />
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: "TeamCycle 项目" })).toBeInTheDocument();
    expect(screen.getByText("暂无可见的 TeamCycle 项目。")).toBeInTheDocument();
    expect(screen.queryByText("项目级路由阻断引导")).not.toBeInTheDocument();
  },
);

test.each([
  "/chat",
  "/config",
  "/runs",
  "/pipelines",
  "/pipelines/new",
  "/pipelines/9",
  "/projects/42/requirements/77/chat",
])(
  "%s requires a selected project even when the user has visible projects",
  (route) => {
    mocks.projectContext.projects = [{ id: 42, name: "可见项目" }];
    mocks.projectContext.projectId = null;

    render(
      <MemoryRouter initialEntries={[route]}>
        <App />
      </MemoryRouter>,
    );

    expect(screen.getByText("项目级路由阻断引导")).toBeInTheDocument();
  },
);

test("a stale selected project id is rejected", () => {
  mocks.projectContext.projects = [{ id: 42, name: "可见项目" }];
  mocks.projectContext.projectId = 999;
  mocks.projectContext.selectedProject = null;

  render(
    <MemoryRouter initialEntries={["/pipelines"]}>
      <App />
    </MemoryRouter>,
  );

  expect(screen.getByText("项目级路由阻断引导")).toBeInTheDocument();
});

test.each([
  ["/projects/42/requirements", "直接需求页"],
  ["/projects/42/requirements/77/pipeline", "直接绑定页"],
  ["/projects/42/requirements/77/workflow-runs/501", "直接运行页"],
])(
  "%s remains directly addressable without a global selected project",
  async (route, pageLabel) => {
    mocks.projectContext.projects = [];
    mocks.projectContext.projectId = null;

    render(
      <MemoryRouter initialEntries={[route]}>
        <App />
      </MemoryRouter>,
    );

    const page = await screen.findByText(pageLabel);
    expect(page).toBeInTheDocument();
    expect(screen.getByTestId("protected-route")).toContainElement(page);
    expect(screen.getByTestId("app-layout")).toContainElement(page);
    expect(screen.queryByText("项目级路由阻断引导")).not.toBeInTheDocument();
  },
);

test("a validated project selection allows the requirement chat route", async () => {
  mocks.projectContext.projects = [
    { id: 42, name: "可见项目", source: "teamcycle" },
  ];
  mocks.projectContext.projectId = 42;
  mocks.projectContext.selectedProject = mocks.projectContext.projects[0];

  render(
    <MemoryRouter initialEntries={["/projects/42/requirements/77/chat"]}>
      <App />
    </MemoryRouter>,
  );

  const page = await screen.findByText("独立需求对话页");
  expect(page).toBeInTheDocument();
  expect(screen.getByTestId("protected-route")).toContainElement(page);
  expect(screen.getByTestId("app-layout")).toContainElement(page);
  expect(screen.queryByText("项目级路由阻断引导")).not.toBeInTheDocument();
});

test("a validated TeamCycle selection allows global project-scoped routes", () => {
  mocks.projectContext.projects = [
    { id: 42, name: "可见项目", source: "teamcycle" },
  ];
  mocks.projectContext.projectId = 42;
  mocks.projectContext.selectedProject = mocks.projectContext.projects[0];

  render(
    <MemoryRouter initialEntries={["/pipelines"]}>
      <App />
    </MemoryRouter>,
  );

  expect(screen.getByText("工作流列表页")).toBeInTheDocument();
  expect(screen.queryByText("项目级路由阻断引导")).not.toBeInTheDocument();
});

test.each([
  ["/pipelines/9", "工作流详情页"],
  ["/pipelines/9/edit", "工作流编辑页"],
  ["/pipelines/9/runs/501", "工作流运行页"],
])(
  "%s allows a direct legacy route with a separately validated local selection",
  (route, pageLabel) => {
    mocks.projectContext.projects = [
      { id: 42, name: "TeamCycle 项目", source: "teamcycle" },
    ];
    mocks.projectContext.projectId = 7;
    mocks.projectContext.selectedProject = {
      id: 7,
      name: "旧本地项目",
      source: "local",
    };

    render(
      <MemoryRouter initialEntries={[route]}>
        <App />
      </MemoryRouter>,
    );

    expect(screen.getByText(pageLabel)).toBeInTheDocument();
    expect(screen.queryByText("项目级路由阻断引导")).not.toBeInTheDocument();
  },
);

test("/settings/skill-usage renders inside ProtectedRoute without RequireProject", async () => {
  mocks.projectContext.projects = [];
  mocks.projectContext.projectId = null;

  render(
    <MemoryRouter initialEntries={["/settings/skill-usage"]}>
      <App />
    </MemoryRouter>,
  );

  const page = await screen.findByText("Skill 统计页");
  expect(page).toBeInTheDocument();
  expect(screen.getByTestId("protected-route")).toContainElement(page);
  expect(screen.getByTestId("app-layout")).toContainElement(page);
  expect(screen.queryByText("项目级路由阻断引导")).not.toBeInTheDocument();
});

test("a guarded route passes an initial synchronization error to project guidance", () => {
  mocks.projectContext.error = new Error("offline");

  render(
    <MemoryRouter initialEntries={["/pipelines"]}>
      <App />
    </MemoryRouter>,
  );

  expect(screen.getByText("项目同步失败引导")).toBeInTheDocument();
});

test("a validated local route remains open while synchronization error exposes retry", async () => {
  const user = userEvent.setup();
  mocks.projectContext.projectId = 7;
  mocks.projectContext.selectedProject = {
    id: 7,
    name: "旧本地项目",
    source: "local",
  };
  mocks.projectContext.error = new Error("TeamCycle offline");

  render(
    <MemoryRouter initialEntries={["/pipelines/9"]}>
      <App />
    </MemoryRouter>,
  );

  expect(screen.getByText("工作流详情页")).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent(
    "TeamCycle 项目同步失败，请稍后重试",
  );
  await user.click(screen.getByRole("button", { name: "重新同步项目" }));
  expect(mocks.refresh).toHaveBeenCalledTimes(1);
});
