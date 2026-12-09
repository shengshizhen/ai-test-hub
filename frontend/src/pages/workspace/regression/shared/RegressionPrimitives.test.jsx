import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { RegressionConfirmModal, RegressionDrawer, RegressionFormRow, RegressionModal } from "./RegressionPrimitives.jsx";
import { formatRegressionTime } from "./regressionFormat.js";

describe("regression shared primitives", () => {
  it("renders modal, drawer and required form labels", () => {
    const { rerender } = render(
      <RegressionModal title="新建" open onClose={() => {}} footer={<button>保存</button>}>
        <RegressionFormRow label="名称" required><input /></RegressionFormRow>
      </RegressionModal>,
    );
    expect(screen.getByRole("heading", { name: "新建" })).toBeInTheDocument();
    expect(screen.getByText("名称").querySelector("b")).toHaveTextContent("*");

    rerender(<RegressionDrawer title="详情" open onClose={() => {}} footer={<button>确认</button>}>内容</RegressionDrawer>);
    expect(screen.getByRole("heading", { name: "详情" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "确认" })).toBeInTheDocument();
  });

  it("formats backend timestamps in Asia/Shanghai", () => {
    expect(formatRegressionTime("2026-08-12T10:00:00+08:00")).toContain("2026");
    expect(formatRegressionTime(null)).toBe("-");
  });
});

describe("regression confirm modal", () => {
  it("renders message, triggers confirm and close", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    const onClose = vi.fn();
    render(
      <RegressionConfirmModal open title="删除任务" message="确认删除任务「回归任务A」？" danger confirmText="删除" onConfirm={onConfirm} onClose={onClose} />,
    );
    expect(screen.getByRole("heading", { name: "删除任务" })).toBeInTheDocument();
    expect(screen.getByText("确认删除任务「回归任务A」？")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "删除" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "取消" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("disables buttons and blocks close while loading", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    const onClose = vi.fn();
    render(
      <RegressionConfirmModal open title="删除任务" message="处理中" loading confirmText="删除" onConfirm={onConfirm} onClose={onClose} />,
    );
    expect(screen.getByRole("button", { name: "处理中..." })).toBeDisabled();
    expect(screen.getByRole("button", { name: "取消" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "取消" }));
    expect(onClose).not.toHaveBeenCalled();
  });
});
