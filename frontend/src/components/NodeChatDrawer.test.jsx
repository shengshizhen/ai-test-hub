import "@testing-library/jest-dom/vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import NodeChatDrawer from "./NodeChatDrawer.jsx";

const node = { node_id: "design", node_name: "方案设计", status: "review", accepted_message_id: null };

describe("NodeChatDrawer regeneration", () => {
  it("renders node reply tokens before the stream completes", async () => {
    const user = userEvent.setup();
    let finishStream;
    const pending = new Promise((resolve) => { finishStream = resolve; });
    const onSend = vi.fn(async (_node, _content, callbacks) => {
      callbacks.onToken("# 流式");
      callbacks.onToken("报告");
      await pending;
      callbacks.onDone({
        messages: [
          { id: 11, role: "user", content: "请补充" },
          { id: 12, role: "assistant", content: "# 流式报告" },
        ],
      });
    });
    render(
      <NodeChatDrawer
        open
        node={node}
        busy={false}
        onClose={vi.fn()}
        onLoad={vi.fn().mockResolvedValue([])}
        onSend={onSend}
        onAccept={vi.fn()}
        onRegenerate={vi.fn()}
      />
    );

    await user.type(screen.getByLabelText("对话内容"), "请补充");
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(await screen.findByText("流式报告")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "发送" })).toBeDisabled();
    finishStream();
    await waitFor(() => expect(screen.getByLabelText("对话内容")).toBeEnabled());
  });

  it("renders persisted Skill lifecycle timestamps", async () => {
    const onLoad = vi.fn().mockResolvedValue([
      { id: 1, role: "system", content: "发起调用 Skill", created_at: "2026-07-15T08:00:00" },
      { id: 2, role: "system", content: "Skill 开始执行", created_at: "2026-07-15T08:00:01" },
      { id: 3, role: "system", content: "Skill 返回结果", created_at: "2026-07-15T08:00:09" },
    ]);
    render(<NodeChatDrawer open node={node} busy={false} onClose={vi.fn()} onLoad={onLoad} onSend={vi.fn()} onAccept={vi.fn()} onRegenerate={vi.fn()} />);

    expect(await screen.findByText("发起调用 Skill")).toBeInTheDocument();
    expect(screen.getByText("Skill 开始执行")).toBeInTheDocument();
    expect(screen.getByText("Skill 返回结果")).toBeInTheDocument();
    expect(screen.getAllByRole("time")).toHaveLength(3);
  });

  it("keeps each Skill lifecycle inline with its conversation turn", async () => {
    const onLoad = vi.fn().mockResolvedValue([
      { id: 1, role: "assistant", content: "首次报告" },
      { id: 2, role: "user", content: "补充边界场景" },
      { id: 3, role: "system", content: "发起调用 Skill", created_at: "2026-07-15T08:01:00" },
      { id: 4, role: "system", content: "Skill 开始执行", created_at: "2026-07-15T08:01:01" },
      { id: 5, role: "system", content: "Skill 返回结果", created_at: "2026-07-15T08:01:09" },
      { id: 6, role: "assistant", content: "补充后的报告" },
    ]);
    render(<NodeChatDrawer open node={{ ...node, accepted_message_id: 6 }} busy={false} onClose={vi.fn()} onLoad={onLoad} onSend={vi.fn()} onAccept={vi.fn()} onRegenerate={vi.fn()} />);

    await screen.findByText("补充后的报告");
    const content = screen.getByText("补充边界场景").closest(".workflow-chat-messages");
    const visibleItems = [...content.children].map((element) => element.textContent);
    expect(visibleItems).toEqual([
      expect.stringContaining("首次报告"),
      expect.stringContaining("补充边界场景"),
      expect.stringContaining("发起调用 Skill"),
      expect.stringContaining("Skill 开始执行"),
      expect.stringContaining("Skill 返回结果"),
      expect.stringContaining("补充后的报告"),
    ]);
    expect(screen.getByText("已采纳")).toBeInTheDocument();
  });

  it("hides tool logs and keeps assistant replies visible", async () => {
    const onLoad = vi.fn().mockResolvedValue([
      { id: 1, role: "system", content: "鍙戣捣璋冪敤 Skill", created_at: "2026-07-15T08:02:00" },
      { id: 2, role: "tool", content: "[ok] write: 已写入 output/test.md（10 字符）", created_at: "2026-07-15T08:02:01" },
      { id: 3, role: "assistant", content: "最终报告内容", created_at: "2026-07-15T08:02:02" },
    ]);
    render(<NodeChatDrawer open node={node} busy={false} onClose={vi.fn()} onLoad={onLoad} onSend={vi.fn()} onAccept={vi.fn()} onRegenerate={vi.fn()} />);

    expect(await screen.findByText("最终报告内容")).toBeInTheDocument();
    expect(screen.queryByText("[ok] write: 已写入 output/test.md（10 字符）")).not.toBeInTheDocument();
  });

  it("falls back to legacy copy when Clipboard API is unavailable", async () => {
    const user = userEvent.setup();
    const onNotify = vi.fn();
    const execCommand = vi.fn().mockReturnValue(true);
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: undefined });
    Object.defineProperty(document, "execCommand", { configurable: true, value: execCommand });
    const onLoad = vi.fn().mockResolvedValue([{ id: 8, role: "assistant", content: "# 当前报告" }]);
    render(<NodeChatDrawer open node={node} busy={false} onClose={vi.fn()} onLoad={onLoad} onSend={vi.fn()} onAccept={vi.fn()} onRegenerate={vi.fn()} onNotify={onNotify} />);
    await screen.findByText("当前报告");

    await user.click(screen.getByRole("button", { name: "消息操作" }));
    await user.click(screen.getByRole("menuitem", { name: "复制" }));

    expect(execCommand).toHaveBeenCalledWith("copy");
    expect(onNotify).toHaveBeenCalledWith("已复制当前报告");
  });

  it("keeps assistant message actions available while long content scrolls", async () => {
    const onLoad = vi.fn().mockResolvedValue([{ id: 2, role: "assistant", content: "# long report" }]);
    render(
      <NodeChatDrawer
        open
        node={node}
        busy={false}
        onClose={vi.fn()}
        onLoad={onLoad}
        onSend={vi.fn()}
        onAccept={vi.fn()}
        onRegenerate={vi.fn()}
      />
    );

    await screen.findByText("long report");
    expect(screen.getByRole("button", { name: "消息操作" }).closest(".workflow-chat-message-head"))
      .toHaveClass("is-sticky");
  });

  it("shows failed analysis without allowing accept or regenerate", async () => {
    const user = userEvent.setup();
    const onLoad = vi.fn().mockResolvedValue([
      { id: 9, role: "assistant", content: "# Run#152 - 架构图生成异常分析\n\n## 失败原因\n\nread 工具不支持 .mmd" },
    ]);
    render(
      <NodeChatDrawer
        open
        node={{ ...node, status: "failed" }}
        busy={false}
        onClose={vi.fn()}
        onLoad={onLoad}
        onSend={vi.fn()}
        onAccept={vi.fn()}
        onRegenerate={vi.fn()}
      />
    );

    expect(await screen.findByText("Run#152 - 架构图生成异常分析")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "消息操作" }));
    expect(screen.getByRole("menuitem", { name: "复制" })).toBeEnabled();
    expect(screen.getByRole("menuitem", { name: "重新生成" })).toBeDisabled();
    expect(screen.getByRole("menuitem", { name: "采纳" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "发送" })).toBeDisabled();
  });

  it("does not reload messages when regeneration fails", async () => {
    const user = userEvent.setup();
    const onLoad = vi.fn().mockResolvedValue([{ id: 3, role: "assistant", content: "draft" }]);
    const onRegenerate = vi.fn().mockResolvedValue(false);
    render(
      <NodeChatDrawer
        open
        node={node}
        busy={false}
        onClose={vi.fn()}
        onLoad={onLoad}
        onSend={vi.fn()}
        onAccept={vi.fn()}
        onRegenerate={onRegenerate}
      />
    );
    await screen.findByText("draft");

    await user.click(screen.getByRole("button", { name: "消息操作" }));
    await user.click(screen.getByRole("menuitem", { name: "重新生成" }));
    await waitFor(() => expect(onRegenerate).toHaveBeenCalledTimes(1));
    expect(onLoad).toHaveBeenCalledTimes(1);
  });

  it("keeps polling until the regenerated assistant candidate arrives", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup();
    const onLoad = vi.fn()
      .mockResolvedValueOnce([{ id: 4, role: "assistant", content: "draft" }])
      .mockResolvedValueOnce([{ id: 4, role: "assistant", content: "draft" }])
      .mockResolvedValue([{ id: 4, role: "assistant", content: "draft" }, { id: 5, role: "assistant", content: "new draft" }]);
    const onRegenerate = vi.fn().mockResolvedValue(true);
    render(
      <NodeChatDrawer
        open
        node={node}
        busy={false}
        onClose={vi.fn()}
        onLoad={onLoad}
        onSend={vi.fn()}
        onAccept={vi.fn()}
        onRegenerate={onRegenerate}
      />
    );
    await screen.findByText("draft");

    await user.click(screen.getByRole("button", { name: "消息操作" }));
    await user.click(screen.getByRole("menuitem", { name: "重新生成" }));
    await waitFor(() => expect(onLoad.mock.calls.length).toBeGreaterThanOrEqual(2));
    await vi.advanceTimersByTimeAsync(1500);
    expect(await screen.findByText("new draft")).toBeInTheDocument();
    vi.useRealTimers();
  });
});
