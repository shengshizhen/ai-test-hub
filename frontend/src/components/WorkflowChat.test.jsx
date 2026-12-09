import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import WorkflowChat from "./WorkflowChat.jsx";

vi.mock("../api.js", () => ({
  api: {
    uploadStageFile: vi.fn(),
    workflowExecute: vi.fn(),
  },
}));

describe("WorkflowChat markdown rendering", () => {
  it("renders assistant messages as Markdown tables", () => {
    render(
      <WorkflowChat
        projectId={1}
        runId={2}
        nodes={[]}
        edges={[]}
        runPipelineName="调试流程"
        stageName="debug"
        initialMessages={[
          {
            role: "assistant",
            content: "| 名称 | 状态 |\n| --- | --- |\n| 方案设计 | 完成 |",
          },
        ]}
        setNodeStatus={vi.fn()}
      />,
    );

    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "名称" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "完成" })).toBeInTheDocument();
  });

  it("keeps user messages as plain text", () => {
    render(
      <WorkflowChat
        projectId={1}
        runId={2}
        nodes={[]}
        edges={[]}
        runPipelineName="调试流程"
        stageName="debug"
        initialMessages={[
          {
            role: "user",
            content: "| 名称 | 状态 |\n| --- | --- |\n| 用户输入 | 原文 |",
          },
        ]}
        setNodeStatus={vi.fn()}
      />,
    );

    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.getByText(/用户输入/)).toBeInTheDocument();
  });
});
