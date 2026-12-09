export const CONVERSATION_NODE_TYPES = new Set([
  "requirement-analysis", "plan-design", "case-design",
  "architecture-diagram", "test-scope-analysis", "test-plan-generation",
  "case-deduplication", "case-generation", "adoption-statistics", "upload-rongzhi-chain",
  "code-analysis", "test-execution", "regression-test",
  "defect-submit", "report-gen",
]);

/**
 * 判断 graph 是否属于对话型流水线。
 * 只要任一节点 type 在 CONVERSATION_NODE_TYPES 中即视为对话型。
 * 空 graph / 无 nodes 返 false（退化到评测模式）。
 */
export function isConversationMode(graph) {
  if (!graph || !Array.isArray(graph.nodes)) return false;
  return graph.nodes.some((n) => CONVERSATION_NODE_TYPES.has(n?.type));
}
