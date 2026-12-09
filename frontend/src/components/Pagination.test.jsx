import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import Pagination from "./Pagination.jsx";

describe("Pagination", () => {
  it("provides the shared Pagination component", async () => {
    await expect(import("./Pagination.jsx")).resolves.toHaveProperty("default");
  });

  it("shows totals, boundaries, and changes pages", async () => {
    const onPageChange = vi.fn();
    render(
      <Pagination
        page={1}
        total={708}
        pageSize={10}
        onPageChange={onPageChange}
      />,
    );

    expect(screen.getByText("共 708 条")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "上一页" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "第 1 页" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    await userEvent.click(screen.getByRole("button", { name: "第 2 页" }));
    expect(onPageChange).toHaveBeenCalledWith(2);
    expect(screen.getAllByText("…").length).toBeGreaterThan(0);
  });

  it("disables next on the last page and all controls while loading", () => {
    const { rerender } = render(
      <Pagination
        page={71}
        total={708}
        pageSize={10}
        onPageChange={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: "下一页" })).toBeDisabled();

    rerender(
      <Pagination
        page={2}
        total={708}
        pageSize={10}
        onPageChange={() => {}}
        disabled
      />,
    );
    for (const button of screen.getAllByRole("button")) {
      expect(button).toBeDisabled();
    }
  });

  it("hides navigation controls for empty and single-page results", () => {
    const { rerender } = render(
      <Pagination page={1} total={0} pageSize={10} onPageChange={() => {}} />,
    );
    expect(screen.getByText("共 0 条")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();

    rerender(
      <Pagination page={1} total={3} pageSize={10} onPageChange={() => {}} />,
    );
    expect(screen.getByText("共 3 条")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
