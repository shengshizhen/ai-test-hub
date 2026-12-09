import { describe, expect, it } from "vitest";
import { PIPELINE_TYPES, PIPELINE_TYPE_OPTIONS } from "./pipelineTypes";

describe("pipelineTypes", () => {
  it("exposes the five supported pipeline types in display order", () => {
    expect(PIPELINE_TYPES).toEqual([
      "分析流程",
      "设计流程",
      "执行流程",
      "评估流程",
      "归档流程",
    ]);
    expect(PIPELINE_TYPE_OPTIONS).toEqual(
      PIPELINE_TYPES.map((value) => ({ value, label: value })),
    );
  });
});