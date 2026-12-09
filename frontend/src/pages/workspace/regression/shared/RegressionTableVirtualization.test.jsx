import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import RegressionTable from "./RegressionTable.jsx";

describe("RegressionTable virtualization", () => {
  it("renders only the visible window for large datasets", () => {
    const rows = Array.from({ length: 100 }, (_, index) => ({ id: index + 1, name: `row-${index + 1}` }));
    render(
      <RegressionTable
        columns={[{ key: "name", title: "Name" }]}
        rows={rows}
        virtualized
        virtualRowHeight={32}
        virtualHeight={96}
      />,
    );

    expect(screen.getByTestId("regression-virtual-table")).toBeInTheDocument();
    expect(screen.getAllByTestId("regression-table-row")).toHaveLength(9);
    expect(screen.getByText("row-1")).toBeInTheDocument();
    expect(screen.queryByText("row-100")).not.toBeInTheDocument();

    fireEvent.scroll(screen.getByTestId("regression-virtual-table"), { target: { scrollTop: 32 * 80 } });
    expect(screen.getByText("row-81")).toBeInTheDocument();
    expect(screen.queryByText("row-1")).not.toBeInTheDocument();
  });
});
