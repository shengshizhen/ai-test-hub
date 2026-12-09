import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import SkillUsagePage, { formatTime } from "./SkillUsagePage.jsx";

const mocks = vi.hoisted(() => ({
  getSkillUsageSummary: vi.fn(),
  getSkillUsageTrend: vi.fn(),
  getSkillUsageSkillRanking: vi.fn(),
  getSkillUsageProjectRanking: vi.fn(),
  listSkillInvocations: vi.fn(),
  getSkillInvocation: vi.fn(),
  skillUsageExportUrl: vi.fn(),
  toast: { show: vi.fn() },
}));

vi.mock("../api.js", () => ({
  api: {
    getSkillUsageSummary: mocks.getSkillUsageSummary,
    getSkillUsageTrend: mocks.getSkillUsageTrend,
    getSkillUsageSkillRanking: mocks.getSkillUsageSkillRanking,
    getSkillUsageProjectRanking: mocks.getSkillUsageProjectRanking,
    listSkillInvocations: mocks.listSkillInvocations,
    getSkillInvocation: mocks.getSkillInvocation,
    skillUsageExportUrl: mocks.skillUsageExportUrl,
  },
}));

vi.mock("../context/ProjectContext.jsx", () => ({
  useProject: () => ({ projects: [{ id: 1, name: "测试项目" }] }),
}));

vi.mock("../components/Toast.jsx", () => ({
  useToast: () => mocks.toast,
}));

const SUMMARY = {
  total_invocations: 3,
  success_rate: 50.0,
  failure_count: 1,
  average_duration_ms: 150,
  active_skill_count: 2,
  user_invocations: 2,
  system_invocations: 1,
  logical_task_count: 2,
  retry_count: 1,
};

beforeEach(() => {
  vi.clearAllMocks();
  mocks.getSkillUsageSummary.mockResolvedValue(SUMMARY);
  mocks.getSkillUsageTrend.mockResolvedValue([
    { bucket: "2026-08-01T10:00:00", total: 1, succeeded: 1, failed: 0, user_invocations: 1, system_invocations: 0, average_duration_ms: 150 },
  ]);
  mocks.getSkillUsageSkillRanking.mockResolvedValue([
    { skill_name: "alpha", total_invocations: 2, user_invocations: 2, system_invocations: 0, success_rate: 100, average_duration_ms: 100, last_invoked_at: "2026-08-01T10:00:00" },
  ]);
  mocks.getSkillUsageProjectRanking.mockResolvedValue([
    { project_id: 1, project_name: "测试项目", total_invocations: 3, active_skill_count: 2, success_rate: 50, average_duration_ms: 150 },
  ]);
  mocks.skillUsageExportUrl.mockReturnValue("/api/skill-usage/export");
});

describe("SkillUsagePage", () => {
  it("renders heading, metrics and loads summary and rankings", async () => {
    render(<SkillUsagePage />);

    expect(await screen.findByRole("heading", { name: "Skills 调用统计" })).toBeInTheDocument();
    expect(screen.getByText("总调用次数")).toBeInTheDocument();
    expect(screen.getByText("成功率")).toBeInTheDocument();
    expect(mocks.getSkillUsageSummary).toHaveBeenCalled();
    await waitFor(() => expect(mocks.getSkillUsageTrend).toHaveBeenCalled());
    await waitFor(() => expect(mocks.getSkillUsageProjectRanking).toHaveBeenCalled());
    expect(screen.getByText("活跃 Skills")).toBeInTheDocument();
  });

  it("uses the standard page gutter", () => {
    const { container } = render(<SkillUsagePage />);

    expect(container.querySelector(".skill-usage-page")).toHaveClass("page");
  });

  it("uses a compact filter layout instead of stretching controls", async () => {
    render(<SkillUsagePage />);

    const filterRegion = await screen.findByRole("region", { name: "筛选区" });
    expect(filterRegion.querySelector(".skill-usage-filter-grid")).toHaveClass("skill-usage-filter-grid-compact");
  });
  it("renders native tooltip text on ranking rows", async () => {
    render(<SkillUsagePage />);
    const rankRow = await screen.findByTitle("alpha：2 次，成功率 100%");
    expect(rankRow).toBeInTheDocument();
  });

  it("keeps the trend and skill ranking cards at equal height", async () => {
    const { container } = render(<SkillUsagePage />);

    await screen.findByRole("region", { name: "Skills 调用排行" });
    expect(container.querySelector(".skill-usage-chart-rankings")).toHaveClass(
      "skill-usage-chart-rankings-equal-height",
    );
  });

  it("shows every skill ranking without an internally scrolling list", async () => {
    mocks.getSkillUsageSkillRanking.mockResolvedValue(
      Array.from({ length: 8 }, (_, index) => ({
        skill_name: `skill-${index + 1}`,
        total_invocations: 8 - index,
        user_invocations: 8 - index,
        system_invocations: 0,
        success_rate: 100,
        average_duration_ms: 100,
        last_invoked_at: "2026-08-01T10:00:00",
      })),
    );

    render(<SkillUsagePage />);

    const ranking = await screen.findByRole("region", { name: "Skills 调用排行" });
    expect(ranking.querySelector(".skill-usage-ranking-list")).toHaveClass("skill-usage-ranking-list-full");
    expect(await screen.findByText("skill-8")).toBeInTheDocument();
  });

  it("shows dates without hours on the trend x axis", async () => {
    mocks.getSkillUsageTrend.mockResolvedValue([
      { bucket: "2026-08-05T00:00:00", total: 1 },
      { bucket: "2026-08-06T00:00:00", total: 2 },
    ]);

    render(<SkillUsagePage />);

    expect(await screen.findByText("08-05")).toBeInTheDocument();
    expect(screen.getByText("08-06")).toBeInTheDocument();
    expect(screen.queryByText("08-05 00:00")).not.toBeInTheDocument();
  });

  it("formats naive backend timestamps as Beijing time", () => {
    expect(formatTime("2026-08-01T10:00:00")).toBe("2026-08-01 10:00:00");
  });

  it("shows export URL and renders export link", async () => {
    render(<SkillUsagePage />);
    await screen.findByRole("heading", { name: "Skills 调用统计" });
    const exportLink = screen.getByRole("link", { name: "导出 CSV" });
    expect(exportLink.getAttribute("href")).toBe("/api/skill-usage/export");
  });

  it("filters by source module and reloads", async () => {
    const user = userEvent.setup();
    render(<SkillUsagePage />);
    await screen.findByRole("heading", { name: "Skills 调用统计" });

    await user.selectOptions(screen.getByLabelText("来源模块"), "pipeline");
    await waitFor(() => expect(mocks.getSkillUsageSummary).toHaveBeenCalledTimes(2));
    const summaryArgs = mocks.getSkillUsageSummary.mock.calls.at(-1);
    expect(summaryArgs[0].source_modules).toEqual(["pipeline"]);
  });

  it("filters by a clicked skill ranking and reloads", async () => {
    const user = userEvent.setup();
    render(<SkillUsagePage />);
    await screen.findByTitle("alpha：2 次，成功率 100%");

    await user.click(screen.getByTitle("alpha：2 次，成功率 100%"));
    await waitFor(() => expect(mocks.getSkillUsageSummary).toHaveBeenCalledTimes(2));
    const summaryArgs = mocks.getSkillUsageSummary.mock.calls.at(-1);
    expect(summaryArgs[0].skill_names).toEqual(["alpha"]);
  });

  it("filters by a clicked project ranking", async () => {
    const user = userEvent.setup();
    render(<SkillUsagePage />);
    const projectRow = await screen.findByRole("button", { name: /测试项目.*3 次/ });

    await user.click(projectRow);

    await waitFor(() => expect(mocks.getSkillUsageSummary.mock.calls.at(-1)[0].project_ids).toEqual([1]));
  });

  it("keeps the export URL filtered by the current source module", async () => {
    const user = userEvent.setup();
    render(<SkillUsagePage />);
    await screen.findByRole("heading", { name: "Skills 调用统计" });

    await user.selectOptions(screen.getByLabelText("来源模块"), "chat");
    await waitFor(() => expect(mocks.skillUsageExportUrl).toHaveBeenCalled());
    const exportArgs = mocks.skillUsageExportUrl.mock.calls.at(-1);
    expect(exportArgs[0].source_modules).toEqual(["chat"]);
  });

  it("shows an error toast when loading fails", async () => {
    mocks.getSkillUsageSummary.mockRejectedValue(new Error("网络错误"));
    render(<SkillUsagePage />);
    await waitFor(() => expect(mocks.toast.show).toHaveBeenCalledWith("网络错误"));
  });
});
