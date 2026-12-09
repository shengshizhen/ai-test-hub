import { describe, expect, it } from "vitest";
import { NODE_TYPES } from "./WorkflowDAG";

describe("WorkflowDAG node types", () => {
  it("includes the built-in requirement workflow node types", () => {
    expect(NODE_TYPES).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ id: "architecture-diagram", name: "架构图生成" }),
        expect.objectContaining({ id: "test-scope-analysis", name: "测试范围分析" }),
        expect.objectContaining({ id: "test-plan-generation", name: "测试方案生成" }),
        expect.objectContaining({ id: "case-deduplication", name: "用例去重" }),
        expect.objectContaining({ id: "case-generation", name: "用例生成" }),
        expect.objectContaining({ id: "adoption-statistics", name: "采纳统计" }),
        expect.objectContaining({ id: "upload-rongzhi-chain", name: "上传融智链" }),
      ]),
    );
  });
});
