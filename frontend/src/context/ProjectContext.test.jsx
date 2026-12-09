import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { ProjectProvider, useProject } from "./ProjectContext.jsx";

const mocks = vi.hoisted(() => ({
  listProjects: vi.fn(),
  getProject: vi.fn(),
}));

vi.mock("../api.js", () => ({
  api: {
    listProjects: mocks.listProjects,
    getProject: mocks.getProject,
  },
}));

beforeEach(() => {
  localStorage.clear();
  vi.clearAllMocks();
  mocks.listProjects.mockReset();
  mocks.getProject.mockReset();
});

test("shared refresh retains the previous project list when TeamCycle refresh fails", async () => {
  const user = userEvent.setup();
  mocks.listProjects.mockResolvedValueOnce([{ id: 42, name: "稳定项目" }]);
  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );
  expect(await screen.findByText("稳定项目")).toBeInTheDocument();

  mocks.listProjects.mockRejectedValueOnce(new Error("offline"));
  await user.click(screen.getByRole("button", { name: "刷新上下文" }));

  await waitFor(() => expect(mocks.listProjects).toHaveBeenCalledTimes(2));
  expect(screen.getByText("稳定项目")).toBeInTheDocument();
});

test("initial synchronization failure is exposed and retry replaces the error with data", async () => {
  const user = userEvent.setup();
  mocks.listProjects
    .mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValueOnce([{ id: 42, name: "恢复项目" }]);

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  expect(await screen.findByText("同步失败")).toBeInTheDocument();
  expect(screen.queryByText("恢复项目")).not.toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "刷新上下文" }));

  expect(await screen.findByText("恢复项目")).toBeInTheDocument();
  expect(screen.queryByText("同步失败")).not.toBeInTheDocument();
  expect(screen.getByText("同步完成")).toBeInTheDocument();
});

test("cold-start synchronization failure still validates a persisted local project", async () => {
  localStorage.setItem("aitesthub.projectId", "7");
  mocks.listProjects.mockRejectedValue(new Error("TeamCycle offline"));
  mocks.getProject.mockResolvedValue({
    id: 7,
    name: "旧本地项目",
    source: "local",
  });

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  await waitFor(() =>
    expect(screen.getByTestId("selected-project")).toHaveTextContent("7:local"),
  );
  expect(screen.getByText("同步失败")).toBeInTheDocument();
  expect(screen.getByTestId("project-id")).toHaveTextContent("7");
  expect(screen.getByTestId("project-count")).toHaveTextContent("0");
  expect(mocks.getProject).toHaveBeenCalledWith(7);
  expect(localStorage.getItem("aitesthub.projectId")).toBe("7");
});

test.each([
  [
    "an inaccessible detail",
    Object.assign(new Error("not found"), { status: 404 }),
    true,
  ],
  [
    "a nonlocal detail",
    { id: 7, name: "不可见 TeamCycle 项目", source: "teamcycle" },
    false,
  ],
  [
    "a mismatched local detail",
    { id: 8, name: "其他本地项目", source: "local" },
    false,
  ],
])(
  "cold-start synchronization failure does not validate %s",
  async (_label, detailResult, rejects) => {
    localStorage.setItem("aitesthub.projectId", "7");
    mocks.listProjects.mockRejectedValue(new Error("TeamCycle offline"));
    if (rejects) mocks.getProject.mockRejectedValue(detailResult);
    else mocks.getProject.mockResolvedValue(detailResult);

    render(
      <ProjectProvider user={{ id: 1 }}>
        <ProjectProbe />
      </ProjectProvider>,
    );

    await waitFor(() => expect(mocks.getProject).toHaveBeenCalledWith(7));
    expect(screen.getByTestId("selected-project")).toHaveTextContent("none");
    expect(screen.getByTestId("project-id")).toHaveTextContent("none");
    expect(screen.getByTestId("project-count")).toHaveTextContent("0");
    expect(localStorage.getItem("aitesthub.projectId")).toBeNull();
  },
);

test("late cold-start local validation cannot overwrite a newer selection", async () => {
  const user = userEvent.setup();
  const localDetail = deferred();
  localStorage.setItem("aitesthub.projectId", "7");
  mocks.listProjects.mockRejectedValue(new Error("TeamCycle offline"));
  mocks.getProject.mockReturnValue(localDetail.promise);

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  await waitFor(() => expect(mocks.getProject).toHaveBeenCalledWith(7));
  await user.click(screen.getByRole("button", { name: "选择 TeamCycle 42" }));
  await act(async () => {
    localDetail.resolve({ id: 7, name: "旧本地项目", source: "local" });
    await localDetail.promise;
  });

  await waitFor(() =>
    expect(screen.getByTestId("project-id")).toHaveTextContent("42"),
  );
  expect(screen.getByTestId("selected-project")).toHaveTextContent("none");
  expect(localStorage.getItem("aitesthub.projectId")).toBe("42");
});

test("a superseded initial response cannot overwrite a newer successful snapshot", async () => {
  const user = userEvent.setup();
  const initial = deferred();
  mocks.listProjects
    .mockReturnValueOnce(initial.promise)
    .mockResolvedValueOnce([{ id: 84, name: "较新项目" }]);

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  await waitFor(() => expect(mocks.listProjects).toHaveBeenCalledTimes(1));
  await user.click(screen.getByRole("button", { name: "刷新上下文" }));
  expect(await screen.findByText("较新项目")).toBeInTheDocument();

  await act(async () => {
    initial.resolve([{ id: 42, name: "过期项目" }]);
    await initial.promise;
  });

  await waitFor(() =>
    expect(screen.queryByText("过期项目")).not.toBeInTheDocument(),
  );
  expect(screen.getByText("较新项目")).toBeInTheDocument();
});

test("a persisted accessible local project remains the validated selection without entering the TeamCycle list", async () => {
  localStorage.setItem("aitesthub.projectId", "7");
  mocks.listProjects.mockResolvedValue([
    { id: 42, name: "TeamCycle 项目", source: "teamcycle" },
  ]);
  mocks.getProject.mockResolvedValue({
    id: 7,
    name: "旧本地项目",
    source: "local",
  });

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  await waitFor(() =>
    expect(screen.getByTestId("selected-project")).toHaveTextContent("7:local"),
  );
  expect(screen.getByTestId("project-id")).toHaveTextContent("7");
  expect(screen.getByText("TeamCycle 项目")).toBeInTheDocument();
  expect(screen.queryByText("旧本地项目")).not.toBeInTheDocument();
  expect(mocks.getProject).toHaveBeenCalledWith(7);
  expect(localStorage.getItem("aitesthub.projectId")).toBe("7");
});

test("an inaccessible persisted project id is cleared after validation", async () => {
  localStorage.setItem("aitesthub.projectId", "999");
  mocks.listProjects.mockResolvedValue([
    { id: 42, name: "TeamCycle 项目", source: "teamcycle" },
  ]);
  mocks.getProject.mockRejectedValue(
    Object.assign(new Error("not found"), { status: 404 }),
  );

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  await waitFor(() =>
    expect(screen.getByTestId("project-id")).toHaveTextContent("none"),
  );
  expect(screen.getByTestId("selected-project")).toHaveTextContent("none");
  expect(mocks.getProject).toHaveBeenCalledWith(999);
  expect(localStorage.getItem("aitesthub.projectId")).toBeNull();
});

test("a TeamCycle detail absent from the synchronized list is not inferred as selected", async () => {
  localStorage.setItem("aitesthub.projectId", "77");
  mocks.listProjects.mockResolvedValue([
    { id: 42, name: "可见 TeamCycle 项目", source: "teamcycle" },
  ]);
  mocks.getProject.mockResolvedValue({
    id: 77,
    name: "不可见 TeamCycle 项目",
    source: "teamcycle",
  });

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  await waitFor(() =>
    expect(screen.getByTestId("project-id")).toHaveTextContent("none"),
  );
  expect(screen.getByTestId("selected-project")).toHaveTextContent("none");
  expect(mocks.getProject).toHaveBeenCalledWith(77);
  expect(localStorage.getItem("aitesthub.projectId")).toBeNull();
});

test("a transient local-project validation failure preserves the persisted id for retry", async () => {
  const user = userEvent.setup();
  localStorage.setItem("aitesthub.projectId", "7");
  mocks.listProjects.mockResolvedValue([
    { id: 42, name: "TeamCycle 项目", source: "teamcycle" },
  ]);
  mocks.getProject
    .mockRejectedValueOnce(
      Object.assign(new Error("temporarily unavailable"), { status: 503 }),
    )
    .mockResolvedValueOnce({
      id: 7,
      name: "旧本地项目",
      source: "local",
    });

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  expect(await screen.findByText("同步失败")).toBeInTheDocument();
  expect(screen.getByTestId("project-id")).toHaveTextContent("7");
  expect(screen.getByTestId("selected-project")).toHaveTextContent("none");
  expect(localStorage.getItem("aitesthub.projectId")).toBe("7");

  await user.click(screen.getByRole("button", { name: "刷新上下文" }));

  await waitFor(() =>
    expect(screen.getByTestId("selected-project")).toHaveTextContent("7:local"),
  );
  expect(screen.queryByText("同步失败")).not.toBeInTheDocument();
});

test("late local validation cannot overwrite a newer TeamCycle selection", async () => {
  const user = userEvent.setup();
  const localDetail = deferred();
  localStorage.setItem("aitesthub.projectId", "7");
  mocks.listProjects.mockResolvedValue([
    { id: 42, name: "TeamCycle 项目", source: "teamcycle" },
  ]);
  mocks.getProject.mockReturnValue(localDetail.promise);

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  await waitFor(() => expect(mocks.getProject).toHaveBeenCalledWith(7));
  expect(await screen.findByText("TeamCycle 项目")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "选择 TeamCycle 42" }));
  await act(async () => {
    localDetail.resolve({ id: 7, name: "旧本地项目", source: "local" });
    await localDetail.promise;
  });

  await waitFor(() =>
    expect(screen.getByTestId("project-id")).toHaveTextContent("42"),
  );
  expect(screen.getByTestId("selected-project")).toHaveTextContent(
    "42:teamcycle",
  );
  expect(localStorage.getItem("aitesthub.projectId")).toBe("42");
});

test("a TeamCycle selection is validated from the synchronized list without a detail lookup", async () => {
  localStorage.setItem("aitesthub.projectId", "42");
  mocks.listProjects.mockResolvedValue([
    { id: 42, name: "TeamCycle 项目", source: "teamcycle" },
  ]);

  render(
    <ProjectProvider user={{ id: 1 }}>
      <ProjectProbe />
    </ProjectProvider>,
  );

  await waitFor(() =>
    expect(screen.getByTestId("selected-project")).toHaveTextContent(
      "42:teamcycle",
    ),
  );
  expect(screen.getByTestId("project-id")).toHaveTextContent("42");
  expect(mocks.getProject).not.toHaveBeenCalled();
});

function ProjectProbe() {
  const {
    projects,
    projectId,
    selectedProject,
    setCurrent,
    refresh,
    error,
    loading,
  } = useProject();
  return (
    <div>
      <span>{loading ? "同步中" : "同步完成"}</span>
      {error && <span>同步失败</span>}
      <span data-testid="project-id">{projectId ?? "none"}</span>
      <span data-testid="project-count">{projects.length}</span>
      <span data-testid="selected-project">
        {selectedProject
          ? `${selectedProject.id}:${selectedProject.source}`
          : "none"}
      </span>
      {projects.map((project) => (
        <span key={project.id}>{project.name}</span>
      ))}
      <button onClick={() => refresh().catch(() => {})}>刷新上下文</button>
      <button onClick={() => setCurrent(42)}>选择 TeamCycle 42</button>
    </div>
  );
}

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}
