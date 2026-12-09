import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import TestcaseDocumentReport from "./TestcaseDocumentReport.jsx";

const DOCUMENT_CONTENT = [
  "| 用例编号 | 用例标题 | 操作步骤 | 预期结果 |",
  "| --- | --- | --- | --- |",
  "| TC-001 | 邮件触发任务 | 收到匹配邮件 | 创建运行 |",
].join("\n");

test("loads generated testcase markdown document and keeps adoption marks local until approval", async () => {
  const user = userEvent.setup();
  const onSave = vi.fn().mockResolvedValue(true);
  const onContentChange = vi.fn();
  const onLoaded = vi.fn();
  const api = {
    listWorkflowNodeDocuments: vi.fn().mockResolvedValue([
      { id: 7, filename: "功能测试用例-邮件触发器.md", category: "report" },
    ]),
    previewWorkflowNodeDocument: vi.fn().mockResolvedValue({
      id: 7,
      filename: "功能测试用例-邮件触发器.md",
      content: DOCUMENT_CONTENT,
    }),
  };

  render(<TestcaseDocumentReport
    pid="8"
    rid="22"
    runId="154"
    node={{ node_id: "cases", node_name: "用例生成", status: "review", report_content: "测试用例文件已生成" }}
    busy={false}
    api={api}
    onContentChange={onContentChange}
    onLoaded={onLoaded}
  />);

  expect(await screen.findByRole("table", { name: "用例生成结果" })).toBeInTheDocument();
  expect(screen.getByText("TC-001")).toBeInTheDocument();
  expect(screen.getByRole("checkbox", { name: "标注采纳 TC-001" })).toBeChecked();
  expect(onLoaded).toHaveBeenCalledWith(expect.stringContaining("已采纳"));

  await user.click(screen.getByRole("checkbox", { name: "标注采纳 TC-001" }));

  expect(onSave).not.toHaveBeenCalled();
  expect(onContentChange).toHaveBeenCalledWith(expect.stringContaining("未采纳"));
});
