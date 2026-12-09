import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Markdown from "./Markdown.jsx";

describe("Markdown", () => {
  it("renders GitHub-style Markdown tables", () => {
    render(
      <Markdown>
        {"| 名称 | 状态 |\n| --- | --- |\n| 系统对话 | 完成 |"}
      </Markdown>,
    );

    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "名称" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "完成" })).toBeInTheDocument();
  });
});
