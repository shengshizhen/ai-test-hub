export function createCustomNodeTypeId(name, uniquePart = crypto.randomUUID()) {
  const asciiSlug = name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  const suffix = String(uniquePart)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  const labelPart = asciiSlug || "node";

  return `custom-${labelPart}-${suffix}`;
}

export function createNodeData(typeDef = {}) {
  return {
    skill: "",
    label: typeDef.name || typeDef.id || "",
    description: "",
    timeout_minutes: null,
    ...(typeDef.pipeline_type
      ? { pipeline_type: typeDef.pipeline_type }
      : {}),
  };
}
export function createPipelineGraph(nodes, edges, customTypes) {
  return { nodes, edges, custom_types: customTypes };
}

export function getCustomNodeTypes(graph) {
  return Array.isArray(graph?.custom_types) ? graph.custom_types : [];
}
