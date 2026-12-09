const ACTIVE_STATUSES = new Set(["running", "review", "ready", "failed"]);

export function chooseWorkflowNodeId(nodes = [], selectedNodeId = null) {
  if (selectedNodeId && nodes.some((node) => node.node_id === selectedNodeId)) {
    return selectedNodeId;
  }
  const active = nodes.find((node) => ACTIVE_STATUSES.has(node.status));
  if (active) return active.node_id;
  const passed = nodes.filter((node) => node.status === "pass");
  return passed.at(-1)?.node_id || nodes[0]?.node_id || null;
}
