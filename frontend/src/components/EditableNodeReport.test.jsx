import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import EditableNodeReport from "./EditableNodeReport.jsx";

test("renders a review report as Markdown until the user chooses to edit", async () => {
  const user = userEvent.setup();
  render(<EditableNodeReport
    node={{ node_name: "方案设计", status: "review", report_content: "| 名称 | 状态 |\n| --- | --- |\n| Redis | 推荐 |" }}
    busy={false}
    onSave={vi.fn()}
    onApprove={vi.fn()}
  />);

  expect(screen.getByRole("table")).toBeInTheDocument();
  expect(screen.queryByRole("textbox", { name: "方案设计报告内容" })).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "编辑报告" }));
  expect(screen.getByRole("textbox", { name: "方案设计报告内容" })).toBeInTheDocument();
});

test.each([
  ["running", "Skill 正在生成内容"],
  ["review", "候选报告待采纳"],
  ["ready", "等待执行"],
  ["locked", "尚未执行"],
])("renders %s state when no adopted report exists", (status, expected) => {
  render(<EditableNodeReport
    node={{ node_name: "方案设计", status, report_content: "", raw_output: status === "failed" ? "模型请求超时" : "" }}
    busy={false}
    onSave={vi.fn()}
    onApprove={vi.fn()}
  />);

  expect(screen.getByText(expected)).toBeInTheDocument();
});

test("renders failed raw output as Markdown analysis", () => {
  render(<EditableNodeReport
    node={{ node_name: "架构图生成", status: "failed", report_content: "", raw_output: "# Run#152 - 架构图生成异常分析\n\n## 失败原因\n\nread 工具不支持 .mmd" }}
    busy={false}
    onSave={vi.fn()}
    onApprove={vi.fn()}
  />);

  expect(screen.getByRole("heading", { name: "Run#152 - 架构图生成异常分析" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "失败原因" })).toBeInTheDocument();
});

test("renders failed empty state when no failure analysis exists", () => {
  render(<EditableNodeReport
    node={{ node_name: "方案设计", status: "failed", report_content: "", raw_output: "" }}
    busy={false}
    onSave={vi.fn()}
    onApprove={vi.fn()}
  />);

  expect(screen.getByText("执行失败：请重试当前节点")).toBeInTheDocument();
});

test("passes local testcase adoption changes through the existing approve action", async () => {
  const user = userEvent.setup();
  const onSave = vi.fn();
  const onApprove = vi.fn();
  const api = {
    listWorkflowNodeDocuments: vi.fn().mockResolvedValue([
      { id: 7, filename: "功能测试用例.md", category: "report" },
    ]),
    previewWorkflowNodeDocument: vi.fn().mockResolvedValue({
      id: 7,
      filename: "功能测试用例.md",
      content: [
        "| 用例编号 | 用例标题 | 操作步骤 | 预期结果 |",
        "| --- | --- | --- | --- |",
        "| TC-001 | 邮件触发任务 | 收到匹配邮件 | 创建运行 |",
      ].join("\n"),
    }),
  };

  render(<EditableNodeReport
    node={{ node_id: "cases", node_name: "用例生成", status: "review", report_content: "测试用例文件已生成" }}
    busy={false}
    onSave={onSave}
    onApprove={onApprove}
    pid="8"
    rid="22"
    runId="154"
    api={api}
  />);

  await screen.findByRole("table", { name: "用例生成结果" });
  await user.click(screen.getByRole("checkbox", { name: "标注采纳 TC-001" }));
  expect(onSave).not.toHaveBeenCalled();

  await user.click(screen.getByRole("button", { name: "通过" }));
  expect(onApprove).toHaveBeenCalledWith(
    expect.objectContaining({ node_id: "cases" }),
    expect.stringContaining("未采纳"),
  );
});

test("prefers generated adoption analysis artifact over assistant summary", async () => {
  const user = userEvent.setup();
  const onApprove = vi.fn();
  const api = {
    listWorkflowNodeDocuments: vi.fn().mockResolvedValue([
      { id: 11, filename: "测试用例采纳率分析报告.md", category: "report" },
      { id: 12, filename: "报告.md", category: "report" },
    ]),
    previewWorkflowNodeDocument: vi.fn().mockResolvedValue({
      id: 11,
      filename: "测试用例采纳率分析报告.md",
      content: "# 测试用例采纳率分析报告\n\n## 1. 总览\n\n| 指标 | 数据 |\n| --- | --- |\n| 采纳率 | 95.96% |",
    }),
  };

  render(<EditableNodeReport
    node={{
      node_id: "adoption",
      node_name: "用例去重",
      status: "review",
      report_content: "报告已生成并保存至 测试用例采纳率分析报告.md。\n\n分析结果摘要：95.96%",
    }}
    busy={false}
    onSave={vi.fn()}
    onApprove={onApprove}
    pid="8"
    rid="22"
    runId="158"
    api={api}
  />);

  expect(await screen.findByRole("heading", { name: "测试用例采纳率分析报告" })).toBeInTheDocument();
  expect(screen.queryByText(/报告已生成并保存至/)).not.toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "通过" }));

  expect(onApprove).toHaveBeenCalledWith(
    expect.objectContaining({ node_id: "adoption" }),
    expect.stringContaining("# 测试用例采纳率分析报告"),
  );
});
