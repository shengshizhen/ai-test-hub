import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import EmptyProjectGuide from "./EmptyProjectGuide.jsx";

const mocks = vi.hoisted(() => ({
  createProject: vi.fn(),
  refresh: vi.fn(),
  navigate: vi.fn(),
  projectContext: {
    projects: [],
    error: null,
  },
}));

vi.mock("react-router-dom", () => ({
  useNavigate: () => mocks.navigate,
}));

vi.mock("../api.js", () => ({
  ApiError: class ApiError extends Error {},
  api: {
    createProject: mocks.createProject,
  },
}));

vi.mock("../context/ProjectContext.jsx", () => ({
  useProject: () => ({
    refresh: mocks.refresh,
    ...mocks.projectContext,
  }),
}));

vi.mock("./Toast.jsx", () => ({
  useToast: () => ({ show: vi.fn() }),
}));

beforeEach(() => {
  vi.clearAllMocks();
  mocks.refresh.mockResolvedValue();
  mocks.projectContext.projects = [];
  mocks.projectContext.error = null;
});

test("offers read-only TeamCycle guidance and retry without local project creation", async () => {
  const user = userEvent.setup();
  render(<EmptyProjectGuide />);

  expect(screen.getByText("暂无可见的 TeamCycle 项目")).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "创建项目" }),
  ).not.toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "重新同步" }));
  expect(mocks.refresh).toHaveBeenCalledTimes(1);
  expect(mocks.createProject).not.toHaveBeenCalled();
});

test("guides users with visible projects to select one from the project list", async () => {
  const user = userEvent.setup();
  mocks.projectContext.projects = [{ id: 42, name: "可见项目" }];
  render(<EmptyProjectGuide />);

  expect(screen.getByText("请选择 TeamCycle 项目")).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "重新同步" }),
  ).not.toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "前往项目列表" }));
  expect(mocks.navigate).toHaveBeenCalledWith("/projects");
});

test("shows the initial synchronization error and keeps retry available", async () => {
  const user = userEvent.setup();
  mocks.projectContext.error = new Error("offline");

  render(<EmptyProjectGuide error={mocks.projectContext.error} />);

  expect(screen.getByRole("alert")).toHaveTextContent(
    "TeamCycle 项目同步失败，请稍后重试",
  );
  await user.click(screen.getByRole("button", { name: "重新同步" }));
  expect(mocks.refresh).toHaveBeenCalledTimes(1);
});

test("keeps validation-error retry visible when TeamCycle projects exist", async () => {
  const user = userEvent.setup();
  mocks.projectContext.projects = [{ id: 42, name: "TeamCycle 项目" }];
  mocks.projectContext.error = new Error("local validation unavailable");

  render(<EmptyProjectGuide error={mocks.projectContext.error} />);

  expect(screen.getByRole("alert")).toHaveTextContent(
    "TeamCycle 项目同步失败，请稍后重试",
  );
  await user.click(screen.getByRole("button", { name: "重新同步" }));
  expect(mocks.refresh).toHaveBeenCalledTimes(1);
});
