import { expect, test } from "vitest";

import { hasCurrentWorkflowRun, isTestcaseGenerationNode } from "./requirementWorkflow.js";

test("hasCurrentWorkflowRun is false when latest run belongs to a previous pipeline", () => {
  expect(hasCurrentWorkflowRun({
    pipeline_id: 12,
    latest_workflow_run_id: 99,
    latest_workflow_pipeline_id: 8,
  })).toBe(false);
});

test("hasCurrentWorkflowRun is true when latest run belongs to the current pipeline", () => {
  expect(hasCurrentWorkflowRun({
    pipeline_id: 12,
    latest_workflow_run_id: 99,
    latest_workflow_pipeline_id: 12,
  })).toBe(true);
});

test("isTestcaseGenerationNode only matches the requested Chinese node-name keywords", () => {
  expect(isTestcaseGenerationNode({ node_name: "用例生成" })).toBe(true);
  expect(isTestcaseGenerationNode({ node_name: "生成用例报告" })).toBe(true);
  expect(isTestcaseGenerationNode({ node_name: "测试用例设计" })).toBe(false);
  expect(isTestcaseGenerationNode({ node_name: "test case generator" })).toBe(false);
});
