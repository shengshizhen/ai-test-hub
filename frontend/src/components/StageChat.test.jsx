import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import StageChat from "./StageChat.jsx";
import { stageChat } from "../api.js";

vi.mock("../api.js", () => ({
  api: {
    listSkills: vi.fn().mockResolvedValue([]),
    listMessages: vi.fn().mockResolvedValue([]),
    uploadStageFile: vi.fn(),
  },
  stageChat: vi.fn(),
}));

describe("StageChat markdown rendering", () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn();
    vi.clearAllMocks();
  });

  it("renders streamed assistant output as Markdown tables", async () => {
    stageChat.mockImplementation(async (_projectId, _runId, _stageName, _payload, handlers) => {
      handlers.onToken("| 名称 | 状态 |\n| --- | --- |\n");
      handlers.onToken("| 方案设计 | 完成 |");
      handlers.onDone();
    });
    const user = userEvent.setup();

    render(
      <StageChat
        projectId={null}
        runId={2}
        stage={{ stage_name: "design" }}
        graph={{ nodes: [], edges: [] }}
      />,
    );

    await user.type(screen.getByRole("textbox"), "生成报告");
    await user.click(screen.getByRole("button", { name: /发送|鍙戦€/ }));

    expect(await screen.findByRole("table")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "名称" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "完成" })).toBeInTheDocument();
  });
});
