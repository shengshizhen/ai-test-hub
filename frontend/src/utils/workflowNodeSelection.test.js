import { expect, test } from "vitest";

import { chooseWorkflowNodeId } from "./workflowNodeSelection.js";

test("selects the ready Start node for a newly created workflow", () => {
  const nodes = [
    { node_id: "__start__", status: "ready" },
    { node_id: "analyze", status: "locked" },
    { node_id: "__end__", status: "locked" },
  ];
  expect(chooseWorkflowNodeId(nodes)).toBe("__start__");
});

test("keeps an explicitly selected node when it still exists", () => {
  const nodes = [
    { node_id: "analyze", status: "pass" },
    { node_id: "design", status: "review" },
  ];
  expect(chooseWorkflowNodeId(nodes, "analyze")).toBe("analyze");
});

test("selects the first active node by workflow order", () => {
  const nodes = [
    { node_id: "analyze", status: "pass" },
    { node_id: "design", status: "review" },
    { node_id: "cases", status: "ready" },
  ];
  expect(chooseWorkflowNodeId(nodes)).toBe("design");
});

test("selects the last passed node when the run has no active node", () => {
  const nodes = [
    { node_id: "analyze", status: "pass" },
    { node_id: "design", status: "pass" },
  ];
  expect(chooseWorkflowNodeId(nodes)).toBe("design");
});
