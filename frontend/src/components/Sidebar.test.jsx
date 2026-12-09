import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import Sidebar from "./Sidebar.jsx";

vi.mock("../context/ProjectContext.jsx", () => ({
  useProject: () => ({
    projects: [{ id: 1, name: "测试项目" }],
    projectId: 1,
    setCurrent: vi.fn(),
  }),
}));

describe("Sidebar workbench navigation", () => {
  it("renders workbench second-level and interface testing third-level menus", () => {
    render(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>,
    );

    expect(screen.getByText("工作台")).toBeInTheDocument();
    expect(screen.getByText("智能UI")).toBeInTheDocument();
    expect(screen.getAllByText("接口测试").length).toBeGreaterThanOrEqual(1);

    expect(screen.getByRole("link", { name: /场景管理/ })).toHaveAttribute(
      "href",
      "/workspace/api/scenarios",
    );
    expect(screen.getByRole("link", { name: /^接口测试$/ })).toHaveAttribute(
      "href",
      "/workspace/api/testing",
    );
    expect(screen.getByRole("link", { name: /环境管理/ })).toHaveAttribute(
      "href",
      "/workspace/api/environments",
    );
    expect(screen.getAllByRole("link", { name: /测试报告/ })[0]).toHaveAttribute(
      "href",
      "/workspace/api/reports",
    );
  });

  it("collapses and expands interface testing children", async () => {
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>,
    );

    const apiToggle = screen.getByRole("button", { name: /接口测试/ });
    expect(screen.getByRole("link", { name: /场景管理/ })).toBeInTheDocument();

    await user.click(apiToggle);
    expect(screen.queryByRole("link", { name: /场景管理/ })).not.toBeInTheDocument();

    await user.click(apiToggle);
    expect(screen.getByRole("link", { name: /场景管理/ })).toBeInTheDocument();
  });

  it("renders Skill statistics after run history in settings", () => {
    render(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>,
    );

    const links = screen.getAllByRole("link");
    const runHistoryIndex = links.findIndex(
      (link) => link.getAttribute("href") === "/runs",
    );
    const skillUsageIndex = links.findIndex(
      (link) => link.getAttribute("href") === "/settings/skill-usage",
    );
    expect(runHistoryIndex).toBeGreaterThan(-1);
    expect(skillUsageIndex).toBeGreaterThan(runHistoryIndex);
    expect(screen.getByRole("link", { name: /Skills 统计/ })).toHaveAttribute(
      "href",
      "/settings/skill-usage",
    );
  });

  it("renders collapsible smart UI third-level menus", async () => {
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>,
    );

    const uiToggle = screen.getByRole("button", { name: /智能UI/ });
    expect(screen.getByRole("link", { name: /元素管理/ })).toHaveAttribute(
      "href",
      "/workspace/ui/elements",
    );
    expect(screen.getByRole("link", { name: /测试用例/ })).toHaveAttribute(
      "href",
      "/workspace/ui/cases",
    );
    expect(screen.getByRole("link", { name: /测试计划/ })).toHaveAttribute(
      "href",
      "/workspace/ui/plans",
    );
    expect(screen.getAllByRole("link", { name: /测试报告/ }).at(-1)).toHaveAttribute(
      "href",
      "/workspace/ui/reports",
    );

    await user.click(uiToggle);
    expect(screen.queryByRole("link", { name: /元素管理/ })).not.toBeInTheDocument();

    await user.click(uiToggle);
    expect(screen.getByRole("link", { name: /元素管理/ })).toBeInTheDocument();
  });
});
