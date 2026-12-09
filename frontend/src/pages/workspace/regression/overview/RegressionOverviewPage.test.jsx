import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  overview: vi.fn(),
  show: vi.fn(),
}));

vi.mock("../../../../api/regression.js", () => ({
  regressionApi: { overview: mocks.overview },
}));

vi.mock("../../../../context/ProjectContext.jsx", () => ({
  useProject: () => ({ projectId: 18 }),
}));

vi.mock("../../../../components/Toast.jsx", () => ({
  useToast: () => ({ show: mocks.show }),
}));

import RegressionOverviewPage from "./RegressionOverviewPage.jsx";

describe("RegressionOverviewPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders project-scoped statistics and trend data", async () => {
    mocks.overview.mockResolvedValue({
      statistics: {
        total_environments: 2,
        enabled_data: 3,
        total_data: 4,
        total_tasks: 5,
        passed_tasks: 4,
      },
      trend: [{ date: "2026-08-12", count: 3, passed: 2, failed: 1 }],
      failure_distribution: { timeout: 1 },
    });

    render(<MemoryRouter><RegressionOverviewPage /></MemoryRouter>);

    await waitFor(() => expect(mocks.overview).toHaveBeenCalledWith(18, expect.any(Object)));
    expect(screen.getByText("回归概览")).toBeInTheDocument();
    expect(screen.getByText("近 7 天任务趋势")).toBeInTheDocument();
    expect(screen.getByText("timeout")).toBeInTheDocument();
  });
});
