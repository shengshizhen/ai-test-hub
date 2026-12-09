import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import RegressionErrorBoundary from "./RegressionErrorBoundary.jsx";
import RegressionFilters from "./RegressionFilters.jsx";

describe("regression shared layout", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("provides a shared filter container", () => {
    render(<RegressionFilters><input aria-label="filter" /></RegressionFilters>);

    expect(screen.getByLabelText("filter").parentElement).toHaveClass(
      "automation-filter-bar",
    );
  });

  it("contains render failures without breaking the regression shell", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});

    function BrokenView() {
      throw new Error("render failed");
    }

    render(
      <RegressionErrorBoundary>
        <BrokenView />
      </RegressionErrorBoundary>,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("页面加载失败");
  });
});
