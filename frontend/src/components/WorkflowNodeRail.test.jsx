import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

import WorkflowNodeRail from "./WorkflowNodeRail.jsx";

const STATUS_CASES = [
  ["locked", "等待前序节点"],
  ["ready", "可执行"],
  ["running", "执行中"],
  ["review", "待审核"],
  ["pass", "PASS"],
  ["failed", "执行失败"],
];

function makeNode(status, index) {
  return { node_id: `${status}-${index}`, node_name: `${status}节点`, status };
}

describe("WorkflowNodeRail", () => {
  test("exposes all workflow states with accessible labels and state classes", () => {
    const nodes = STATUS_CASES.map(([status], index) => makeNode(status, index));
    const { container } = render(
      <WorkflowNodeRail
        nodes={nodes}
        selectedNodeId="review-3"
        onSelect={vi.fn()}
        onStart={vi.fn()}
        onArchive={vi.fn()}
      />,
    );

    STATUS_CASES.forEach(([status, label], index) => {
      const node = screen.getByLabelText(`${status}节点：${label}`);
      expect(node).toHaveClass(`workflow-node-${status}`);
      expect(node.querySelector(".workflow-node-status-marker")).toBeInTheDocument();
      expect(node).toHaveAttribute("aria-pressed", index === 3 ? "true" : "false");
      expect(node).toHaveClass(index === 3 ? "is-selected" : "workflow-node");
      if (index !== 3) expect(node).not.toHaveClass("is-selected");
    });

    expect(container.querySelectorAll(".workflow-node-status-marker")).toHaveLength(6);
  });

  test("connectors expose the exact state they follow without redundant active state", () => {
    const statuses = ["locked", "ready", "running", "review", "pass", "failed", "locked"];
    const { container } = render(
      <WorkflowNodeRail
        nodes={statuses.map(makeNode)}
        selectedNodeId={null}
        onSelect={vi.fn()}
        onStart={vi.fn()}
        onArchive={vi.fn()}
      />,
    );

    const connectors = [...container.querySelectorAll(".workflow-node-line")];
    expect(connectors).toHaveLength(6);
    statuses.slice(0, -1).forEach((status, index) => {
      expect(connectors[index]).toHaveClass(`is-${status}`);
      expect(connectors[index]).not.toHaveClass("is-active");
      expect(connectors[index]).not.toHaveClass("is-complete");
    });
  });

  test("uses a native button for keyboard node selection without changing status semantics", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    render(
      <WorkflowNodeRail
        nodes={[makeNode("review", 0)]}
        selectedNodeId={null}
        onSelect={onSelect}
        onStart={vi.fn()}
        onArchive={vi.fn()}
      />,
    );
    const node = screen.getByLabelText("review节点：待审核");

    expect(node.tagName).toBe("BUTTON");
    expect(node).toHaveAttribute("type", "button");
    node.focus();
    await user.keyboard("{Enter}");
    await user.keyboard(" ");

    expect(onSelect).toHaveBeenNthCalledWith(1, "review-0");
    expect(onSelect).toHaveBeenNthCalledWith(2, "review-0");
    expect(node).toHaveClass("workflow-node-review");
    expect(node).not.toHaveClass("is-selected");
  });

  test("node action buttons are sibling controls and clicks invoke only action handlers", () => {
    const startNode = { node_id: "__start__", node_name: "开始", status: "ready" };
    const readyNode = { node_id: "design", node_name: "方案设计", status: "ready" };
    const failedNode = { node_id: "cases", node_name: "用例设计", status: "failed" };
    const endNode = { node_id: "__end__", node_name: "结束", status: "ready" };
    const onSelect = vi.fn();
    const onStart = vi.fn();
    const onArchive = vi.fn();
    render(
      <WorkflowNodeRail
        nodes={[startNode, readyNode, failedNode, endNode]}
        selectedNodeId={null}
        onSelect={onSelect}
        onStart={onStart}
        onArchive={onArchive}
      />,
    );

    const [startButton, readyButton] = screen.getAllByRole("button", { name: "开始执行" });
    expect(startButton.closest(".workflow-node")).toBeNull();
    expect(readyButton.closest(".workflow-node")).toBeNull();
    fireEvent.click(startButton);
    fireEvent.click(readyButton);
    fireEvent.click(screen.getByRole("button", { name: "重试" }));
    fireEvent.click(screen.getByRole("button", { name: "归档" }));

    expect(onStart).toHaveBeenNthCalledWith(1, startNode);
    expect(onStart).toHaveBeenNthCalledWith(2, readyNode);
    expect(onStart).toHaveBeenNthCalledWith(3, failedNode);
    expect(onArchive).toHaveBeenCalledWith(endNode);
    expect(onSelect).not.toHaveBeenCalled();
  });

  test("keyboard activation of action buttons invokes only the action handler", async () => {
    const user = userEvent.setup();
    const startNode = { node_id: "design", node_name: "方案设计", status: "ready" };
    const onSelect = vi.fn();
    const onStart = vi.fn();
    render(
      <WorkflowNodeRail
        nodes={[startNode]}
        selectedNodeId={null}
        onSelect={onSelect}
        onStart={onStart}
        onArchive={vi.fn()}
      />,
    );

    const action = screen.getByRole("button", { name: "开始执行" });
    action.focus();
    await user.keyboard("{Enter}");
    await user.keyboard(" ");

    expect(onStart).toHaveBeenNthCalledWith(1, startNode);
    expect(onStart).toHaveBeenNthCalledWith(2, startNode);
    expect(onSelect).not.toHaveBeenCalled();
  });
});
