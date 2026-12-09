import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import NodePalette from "./NodePalette";

describe("NodePalette custom node type", () => {
  it("requires a pipeline type before creation", async () => {
    const onAddCustomType = vi.fn();
    const user = userEvent.setup();
    render(<NodePalette nodeTypes={[]} onAddCustomType={onAddCustomType} allowCustomTypeCreation />);

    await user.click(screen.getByText(/新建节点类型/));
    await user.type(screen.getByPlaceholderText("输入节点名称"), "安全检查");
    await user.click(screen.getByRole("button", { name: "创建" }));

    expect(onAddCustomType).not.toHaveBeenCalled();
    expect(screen.getByText("请选择流程类型", { selector: ".inline-error" })).toBeInTheDocument();
  });

  it("includes pipeline_type in the created custom type", async () => {
    const onAddCustomType = vi.fn();
    const user = userEvent.setup();
    render(<NodePalette nodeTypes={[]} onAddCustomType={onAddCustomType} allowCustomTypeCreation />);

    await user.click(screen.getByText(/新建节点类型/));
    await user.type(screen.getByPlaceholderText("输入节点名称"), "安全检查");
    await user.selectOptions(screen.getByLabelText(/流程类型/), "评估流程");
    await user.click(screen.getByRole("button", { name: "创建" }));

    expect(onAddCustomType).toHaveBeenCalledWith(
      expect.objectContaining({
        name: "安全检查",
        pipeline_type: "评估流程",
      }),
    );
  });

  it("hides custom node type creation by default", () => {
    render(<NodePalette nodeTypes={[]} />);

    expect(screen.queryByText(/新建节点类型/)).not.toBeInTheDocument();
  });
});
