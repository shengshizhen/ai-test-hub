import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const { listWorkflowNodeDocuments } = vi.hoisted(() => ({
  listWorkflowNodeDocuments: vi.fn(),
}));
vi.mock("../api.js", () => ({
  requirementsApi: { listWorkflowNodeDocuments },
}));
import NodeDocuments from "./NodeDocuments.jsx";

describe("NodeDocuments", () => {
  it("shows only documents produced by the current node", async () => {
    listWorkflowNodeDocuments.mockResolvedValueOnce([
      { id: 1, filename: "需求.docx", category: "source" },
      { id: 2, filename: "报告.md", category: "report" },
      { id: 3, filename: "补充资料.pdf", category: "attachment" },
    ]);
    render(<NodeDocuments pid="1" rid="2" runId="3" node={{ node_id: "analysis", status: "review" }} />);

    await screen.findByText("报告.md");
    expect(screen.queryByText("需求.docx")).not.toBeInTheDocument();
    expect(screen.getByText("报告.md")).toBeInTheDocument();
    expect(screen.queryByText("补充资料.pdf")).not.toBeInTheDocument();
    expect(screen.getByText("节点产物")).toBeInTheDocument();
    expect(screen.queryByText("原始资料")).not.toBeInTheDocument();
    expect(screen.queryByText("附件")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "上传附件" })).not.toBeInTheDocument();
  });
});
