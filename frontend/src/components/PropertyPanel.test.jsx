import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import PropertyPanel from "./PropertyPanel";

const node = {
  id: "node-1",
  type: "custom-security-check",
  data: {
    label: "安全检查",
    skill: "security-audit",
    pipeline_type: "评估流程",
  },
};

describe("PropertyPanel pipeline type", () => {
  it("shows and updates the node pipeline type", async () => {
    const onUpdate = vi.fn();
    const user = userEvent.setup();
    render(<PropertyPanel node={node} onUpdate={onUpdate} />);

    const select = screen.getByLabelText(/流程类型/);
    expect(select).toHaveValue("评估流程");

    await user.selectOptions(select, "执行流程");

    expect(onUpdate).toHaveBeenCalledWith("node-1", {
      data: {
        ...node.data,
        pipeline_type: "执行流程",
      },
    });
  });

  it("renders legacy nodes with an empty pipeline type", () => {
    render(
      <PropertyPanel
        node={{ id: "legacy", type: "rule", data: { label: "旧节点" } }}
        onUpdate={vi.fn()}
      />,
    );

    expect(screen.getByLabelText(/流程类型/)).toHaveValue("");
  });
});