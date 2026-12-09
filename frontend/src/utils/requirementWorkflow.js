export function hasCurrentWorkflowRun(req) {
  if (!req?.latest_workflow_run_id) return false;
  if (!req.pipeline_id) return false;
  return Number(req.latest_workflow_pipeline_id) === Number(req.pipeline_id);
}

export function isTestcaseGenerationNode(node) {
  const name = node?.node_name || "";
  return name.includes("用例生成") || name.includes("生成用例");
}
