import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import NodeMessageActions from "./NodeMessageActions.jsx";

describe("NodeMessageActions", () => {
  it("shows copy, regenerate, and accept actions for an assistant candidate", async () => {
    const user = userEvent.setup();
    const callbacks = { onCopy: vi.fn(), onRegenerate: vi.fn(), onAccept: vi.fn() };
    render(<NodeMessageActions message={{ id: 7, content: "# report" }} {...callbacks} />);

    await user.click(screen.getByRole("button", { name: "消息操作" }));
    expect(screen.getByRole("menuitem", { name: "复制" })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "重新生成" })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "采纳" })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "复制" })).toHaveFocus();

    await user.click(screen.getByRole("menuitem", { name: "重新生成" }));
    expect(callbacks.onRegenerate).toHaveBeenCalledWith(expect.objectContaining({ id: 7 }));
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("supports complete keyboard menu navigation and restores trigger focus", async () => {
    const user = userEvent.setup();
    render(<NodeMessageActions message={{ id: 10, content: "draft" }} />);
    const trigger = screen.getByRole("button", { name: "消息操作" });

    trigger.focus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "复制" })).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "重新生成" })).toHaveFocus();
    await user.keyboard("{End}");
    expect(screen.getByRole("menuitem", { name: "采纳" })).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "复制" })).toHaveFocus();
    await user.keyboard("{ArrowUp}");
    expect(screen.getByRole("menuitem", { name: "采纳" })).toHaveFocus();
    await user.keyboard("{Home}");
    expect(screen.getByRole("menuitem", { name: "复制" })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it("closes on Tab and continues focus after the trigger", async () => {
    const user = userEvent.setup();
    render(<div><button>前一个</button><NodeMessageActions message={{ id: 12, content: "draft" }} /><button tabIndex={-1}>跳过</button><button>后一个</button></div>);
    const trigger = screen.getByRole("button", { name: "消息操作" });

    await user.click(trigger);
    await user.tab();
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "后一个" })).toHaveFocus();
  });

  it("closes on Shift+Tab and continues focus before the trigger", async () => {
    const user = userEvent.setup();
    render(<div><button>前一个</button><button tabIndex={-1}>跳过</button><NodeMessageActions message={{ id: 13, content: "draft" }} /><button>后一个</button></div>);
    const trigger = screen.getByRole("button", { name: "消息操作" });

    await user.click(trigger);
    await user.tab({ shift: true });
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "前一个" })).toHaveFocus();
  });

  it("passes exact Markdown to copy and invokes adopt before closing", async () => {
    const user = userEvent.setup();
    const markdown = "# 标题\n\n| A | B |\n|---|---|\n| `x` | **y** |";
    const onCopy = vi.fn();
    const onAccept = vi.fn();
    const message = { id: 11, content: markdown };
    render(<NodeMessageActions message={message} onCopy={onCopy} onAccept={onAccept} />);

    await user.click(screen.getByRole("button", { name: "消息操作" }));
    await user.click(screen.getByRole("menuitem", { name: "复制" }));
    expect(onCopy).toHaveBeenCalledWith(expect.objectContaining({ content: markdown }));
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "消息操作" }));
    await user.click(screen.getByRole("menuitem", { name: "采纳" }));
    expect(onAccept).toHaveBeenCalledWith(message);
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("limits legacy read-only messages to copy", async () => {
    const user = userEvent.setup();
    render(<NodeMessageActions message={{ id: "legacy", content: "old", read_only: true }} />);

    await user.click(screen.getByRole("button", { name: "消息操作" }));
    expect(screen.getByRole("menuitem", { name: "复制" })).toBeInTheDocument();
    expect(screen.queryByRole("menuitem", { name: "重新生成" })).not.toBeInTheDocument();
    expect(screen.queryByRole("menuitem", { name: "采纳" })).not.toBeInTheDocument();
  });

  it("shows accepted state instead of another accept action", async () => {
    const user = userEvent.setup();
    render(<NodeMessageActions message={{ id: 8, content: "chosen" }} accepted disabled />);

    expect(screen.getByText("已采纳")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "消息操作" }));
    expect(screen.queryByRole("menuitem", { name: "采纳" })).not.toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "重新生成" })).toBeDisabled();
    expect(screen.getByRole("menuitem", { name: "复制" })).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "复制" })).toHaveFocus();
  });

  it("disables regenerate and accept for a busy ordinary candidate", async () => {
    const user = userEvent.setup();
    render(<NodeMessageActions message={{ id: 14, content: "candidate" }} disabled />);

    await user.click(screen.getByRole("button", { name: "消息操作" }));
    expect(screen.getByRole("menuitem", { name: "重新生成" })).toBeDisabled();
    expect(screen.getByRole("menuitem", { name: "采纳" })).toBeDisabled();
  });

  it("closes the menu when clicking outside", async () => {
    const user = userEvent.setup();
    render(<div><NodeMessageActions message={{ id: 9, content: "draft" }} /><button>外部</button></div>);

    await user.click(screen.getByRole("button", { name: "消息操作" }));
    await user.click(screen.getByRole("button", { name: "外部" }));
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });
});
