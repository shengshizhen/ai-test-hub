import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import MarkdownReport from "./MarkdownReport.jsx";

describe("MarkdownReport", () => {
  it("renders report markdown as structured content", () => {
    render(<MarkdownReport content={"# 方案\n\n- 邮件触发\n- 报告归档"} />);

    expect(screen.getByRole("heading", { name: "方案" })).toBeInTheDocument();
    expect(screen.getByRole("list")).toBeInTheDocument();
    expect(screen.getByText("邮件触发")).toBeInTheDocument();
  });

  it("renders GitHub-style Markdown tables as tables", () => {
    render(<MarkdownReport content={"| 名称 | 状态 |\n| --- | --- |\n| 方案设计 | 完成 |"} />);

    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "名称" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "完成" })).toBeInTheDocument();
  });
});
