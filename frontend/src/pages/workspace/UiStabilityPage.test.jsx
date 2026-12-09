import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const getStability = vi.hoisted(() => vi.fn());

vi.mock("../../api.js", () => ({
  automationApi: { ui: { getStability } },
}));

vi.mock("../../context/ProjectContext.jsx", () => ({
  useProject: () => ({ projectId: 18 }),
}));

import UiStabilityPage from "./UiStabilityPage.jsx";

describe("UiStabilityPage", () => {
  beforeEach(() => {
    getStability.mockReset();
    getStability.mockResolvedValue({
      summary: { run_total: 5, passed: 4, failed: 1, pass_rate: 80, pending_review: 2, alert_count: 1 },
      trends: [{ date: "2026-08-07", run_total: 5, passed: 4, failed: 1, pass_rate: 80 }],
      failure_categories: [{ category: "locator_failure", count: 1, rate: 100 }],
      case_health: [{ id: 1, name: "创建自主规划agent", run_total: 5, failed: 1, score: 76 }],
      page_health: [{ page_name: "Agent 创建页", page_url: "https://example.test/agent", element_total: 8, pending_review: 1, score: 72 }],
      element_health: [{ id: 2, name: "创建按钮", page_name: "Agent 创建页", selector: "button", selector_type: "role", confidence_score: 96, review_status: "accepted", score: 97 }],
      alerts: [{ dimension: "case", identifier: "1", name: "创建自主规划agent", level: "warning", score: 76, reason: "近期运行失败率较高" }],
    });
  });

  it("renders aggregated stability metrics and health tables", async () => {
    render(<UiStabilityPage />);
    expect(await screen.findByText("稳定性看板")).toBeInTheDocument();
    await waitFor(() => expect(getStability).toHaveBeenCalledWith(18, 30));
    expect(screen.getAllByText("80%").length).toBeGreaterThan(0);
    expect(screen.getByText("定位失败")).toBeInTheDocument();
    expect(screen.getAllByText("创建自主规划agent").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Agent 创建页").length).toBeGreaterThan(0);
    expect(screen.getByText("创建按钮")).toBeInTheDocument();
  });
});

