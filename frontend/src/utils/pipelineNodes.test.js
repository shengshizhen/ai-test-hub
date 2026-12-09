import { describe, expect, it } from "vitest";
import {
  createCustomNodeTypeId,
  createNodeData,
  createPipelineGraph,
  getCustomNodeTypes,
} from "./pipelineNodes";

describe("createNodeData", () => {
  it("copies the custom type pipeline_type into node data", () => {
    expect(
      createNodeData({
        id: "custom-security-check",
        name: "安全检查",
        pipeline_type: "评估流程",
      }),
    ).toEqual(
      expect.objectContaining({
        label: "安全检查",
        pipeline_type: "评估流程",
      }),
    );
  });

  it("keeps legacy type definitions without pipeline_type compatible", () => {
    expect(createNodeData({ id: "legacy", name: "旧节点" })).toEqual(
      expect.objectContaining({ label: "旧节点" }),
    );
  });
});

describe("createCustomNodeTypeId", () => {
  it("creates distinct valid ids for Chinese node names", () => {
    const first = createCustomNodeTypeId("安全检查", "first");
    const second = createCustomNodeTypeId("安全检查", "second");

    expect(first).toMatch(/^custom-node-[a-z0-9-]+$/);
    expect(second).toMatch(/^custom-node-[a-z0-9-]+$/);
    expect(first).not.toBe(second);
  });
});

describe("pipeline graph custom types", () => {
  it("serializes custom types independently of canvas nodes", () => {
    const customTypes = [{
      id: "custom-review-123",
      name: "评审阶段",
      icon: "📋",
      color: "#8b5cf6",
      pipeline_type: "评估流程",
    }];

    expect(createPipelineGraph([], [], customTypes)).toEqual({
      nodes: [],
      edges: [],
      custom_types: customTypes,
    });
  });

  it("restores custom types and supports legacy graphs", () => {
    expect(getCustomNodeTypes({ custom_types: [{ id: "custom-a" }] }))
      .toEqual([{ id: "custom-a" }]);
    expect(getCustomNodeTypes({ nodes: [], edges: [] })).toEqual([]);
    expect(getCustomNodeTypes(null)).toEqual([]);
  });
});
