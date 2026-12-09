import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RequirementChatPage from "./RequirementChatPage.jsx";

const mocks = vi.hoisted(() => ({
  getRequirement: vi.fn(),
  listChatMessages: vi.fn(),
  sendChatMessage: vi.fn(),
  streamRequirementChat: vi.fn(),
  listChatSources: vi.fn(),
  previewChatSource: vi.fn(),
  uploadChatFile: vi.fn(),
  navigate: vi.fn(),
  route: { pid: "42", rid: "77" },
  scrollIntoView: vi.fn(),
  stateUpdates: [],
  trackStateUpdates: false,
}));

vi.mock("react", async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    useState: (...args) => {
      const [value, setValue] = actual.useState(...args);
      return [
        value,
        (nextValue) => {
          if (mocks.trackStateUpdates) {
            mocks.stateUpdates.push(nextValue);
          }
          setValue(nextValue);
        },
      ];
    },
  };
});

vi.mock("react-router-dom", async (importOriginal) => ({
  ...(await importOriginal()),
  useNavigate: () => mocks.navigate,
  useParams: () => ({ ...mocks.route }),
}));

vi.mock("../api.js", () => ({
  requirementsApi: {
    get: mocks.getRequirement,
    listChatMessages: mocks.listChatMessages,
    sendChatMessage: mocks.sendChatMessage,
    listChatSources: mocks.listChatSources,
    previewChatSource: mocks.previewChatSource,
    uploadChatFile: mocks.uploadChatFile,
  },
  streamRequirementChat: mocks.streamRequirementChat,
}));

const teamCycleRequirement = {
  id: 77,
  display_id: "RZ-00077",
  source: "teamcycle",
  teamcycle_requirement_id: 26606,
  title: "支持 TeamCycle 需求同步",
  status: "待处理",
  status_name: "方案评审中",
  manager: "本地负责人",
  test_manager: "李测试",
};

const message = (overrides = {}) => ({
  id: 1,
  project_id: 42,
  requirement_id: 77,
  user_id: 9,
  role: "user",
  content: "请评审这个需求",
  skill_key: null,
  created_at: "2026-07-24T02:30:00Z",
  ...overrides,
});

describe("RequirementChatPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.route.pid = "42";
    mocks.route.rid = "77";
    mocks.stateUpdates.length = 0;
    mocks.trackStateUpdates = false;
    Element.prototype.scrollIntoView = mocks.scrollIntoView;
    mocks.getRequirement.mockResolvedValue(teamCycleRequirement);
    mocks.listChatMessages.mockResolvedValue([
      message(),
      message({
        id: 2,
        role: "assistant",
        user_id: null,
        content: "这是项目成员共享的回答",
        skill_key: "requirement-writer",
        created_at: "2026-07-24T02:31:00Z",
      }),
    ]);
    mocks.listChatSources.mockResolvedValue({
      knowledge: [],
      artifacts: [],
    });
    mocks.previewChatSource.mockResolvedValue({
      name: "规范.md",
      path: "kb/规范.md",
      content: "# 文件内容\n\n必须支持预览",
    });
    mocks.streamRequirementChat.mockImplementation(
      async (pid, rid, payload, callbacks) => {
        const created = await mocks.sendChatMessage(
          pid,
          rid,
          payload.content,
        );
        callbacks.onDone?.({
          user_message: created[0],
          assistant_message: created[1],
        });
      },
    );
  });

  it("renders SSE tokens before the request completes", async () => {
    const user = userEvent.setup();
    const finish = deferred();
    mocks.listChatMessages.mockResolvedValue([]);
    mocks.streamRequirementChat.mockImplementation(
      async (_pid, _rid, _payload, callbacks) => {
        callbacks.onToken("首");
        callbacks.onToken("字");
        await finish.promise;
      },
    );
    render(<RequirementChatPage />);

    const composer = await screen.findByRole("textbox", { name: "消息内容" });
    await user.type(composer, "流式回答");
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(await screen.findByText("首字")).toBeInTheDocument();
    finish.resolve();
  });

  it("keeps following every streamed token while the user stays at the bottom", async () => {
    const user = userEvent.setup();
    const finish = deferred();
    let streamCallbacks;
    mocks.listChatMessages.mockResolvedValue([]);
    mocks.streamRequirementChat.mockImplementation(
      async (_pid, _rid, _payload, callbacks) => {
        streamCallbacks = callbacks;
        await finish.promise;
      },
    );
    render(<RequirementChatPage />);

    const composer = await screen.findByRole("textbox", { name: "消息内容" });
    await user.type(composer, "持续输出");
    await user.click(screen.getByRole("button", { name: "发送" }));
    await waitFor(() => expect(streamCallbacks).toBeDefined());
    await waitFor(() => expect(mocks.scrollIntoView).toHaveBeenCalledTimes(1));

    act(() => streamCallbacks.onToken("首"));
    await waitFor(() => expect(mocks.scrollIntoView).toHaveBeenCalledTimes(2));
    act(() => streamCallbacks.onToken("字"));
    await waitFor(() => expect(mocks.scrollIntoView).toHaveBeenCalledTimes(3));

    finish.resolve();
  });

  it("uploads files and sends selected knowledge and artifact references", async () => {
    const user = userEvent.setup();
    mocks.listChatMessages.mockResolvedValue([]);
    mocks.listChatSources.mockResolvedValue({
      knowledge: [{ name: "规范.md", path: "kb/规范.md" }],
      artifacts: [
        {
          name: "报告.md",
          path: "tasks/77-需求/output/writer/报告.md",
        },
      ],
    });
    mocks.uploadChatFile.mockResolvedValue({
      name: "补充.md",
      path: "tasks/77-需求/input/补充.md",
    });
    mocks.sendChatMessage.mockResolvedValue([
      message({ id: 3, content: "结合引用回答" }),
      message({ id: 4, role: "assistant", content: "完成" }),
    ]);
    render(<RequirementChatPage />);

    await user.click(await screen.findByRole("button", { name: "引用资料" }));
    await user.click(screen.getByRole("checkbox", { name: "规范.md" }));
    await user.click(screen.getByRole("checkbox", { name: "报告.md" }));
    await user.click(screen.getByRole("button", { name: "完成引用" }));
    const upload = screen.getByLabelText("上传文件");
    await user.upload(
      upload,
      new File(["# 补充"], "补充.md", { type: "text/markdown" }),
    );
    const composer = screen.getByRole("textbox", { name: "消息内容" });
    await user.type(composer, "结合引用回答");
    await user.click(screen.getByRole("button", { name: "发送" }));

    await waitFor(() =>
      expect(mocks.streamRequirementChat).toHaveBeenCalledWith(
        "42",
        "77",
        {
          content: "结合引用回答",
          references: [
            "kb/规范.md",
            "tasks/77-需求/output/writer/报告.md",
            "tasks/77-需求/input/补充.md",
          ],
        },
        expect.any(Object),
      ),
    );
  });

  it("previews a reference file and uses a borderless picker close button", async () => {
    const user = userEvent.setup();
    mocks.listChatSources.mockResolvedValue({
      knowledge: [{ name: "规范.md", path: "kb/规范.md" }],
      artifacts: [],
    });
    render(<RequirementChatPage />);

    await user.click(await screen.findByRole("button", { name: "引用资料" }));
    expect(
      screen.getByRole("button", { name: "关闭引用选择" }),
    ).toHaveClass("requirement-chat-source-close");

    await user.click(screen.getByRole("button", { name: "查看 规范.md" }));

    expect(mocks.previewChatSource).toHaveBeenCalledWith(
      "42",
      "77",
      "kb/规范.md",
    );
    const preview = await screen.findByRole("dialog", { name: "文件预览" });
    expect(within(preview).getByText("文件内容")).toBeInTheDocument();
    expect(within(preview).getByText("必须支持预览")).toBeInTheDocument();
  });

  it("shows Skill artifacts as a directory tree and an empty-state hint", async () => {
    const user = userEvent.setup();
    mocks.listChatSources.mockResolvedValueOnce({
      knowledge: [],
      artifacts: [
        {
          name: "response-12.md",
          path: "tasks/77-需求/output/requirements-analysis/response-12.md",
        },
      ],
    });
    render(<RequirementChatPage />);

    await user.click(await screen.findByRole("button", { name: "引用资料" }));

    expect(screen.getByRole("dialog").parentElement).toHaveClass("modal-mask");
    expect(
      screen.getByRole("group", { name: "requirements-analysis" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("checkbox", { name: "response-12.md" }),
    ).toBeInTheDocument();
    expect(screen.getByText("知识库暂无可引用文件")).toBeInTheDocument();
  });

  it("loads detail and shared history in parallel and renders requirement metadata and Skill", async () => {
    const detail = deferred();
    const history = deferred();
    mocks.getRequirement.mockReturnValue(detail.promise);
    mocks.listChatMessages.mockReturnValue(history.promise);

    render(<RequirementChatPage />);

    expect(mocks.getRequirement).toHaveBeenCalledWith("42", "77");
    expect(mocks.listChatMessages).toHaveBeenCalledWith("42", "77");
    await act(async () => {
      detail.resolve(teamCycleRequirement);
      history.resolve([
        message(),
        message({
          id: 2,
          role: "assistant",
          user_id: null,
          content: "这是项目成员共享的回答",
          skill_key: "requirement-writer",
        }),
      ]);
      await Promise.all([detail.promise, history.promise]);
    });

    expect(
      screen.getByRole("heading", { name: "支持 TeamCycle 需求同步" }),
    ).toBeInTheDocument();
    expect(screen.getByText("26606")).toBeInTheDocument();
    expect(screen.getByText("方案评审中")).toBeInTheDocument();
    expect(screen.getByText("李测试")).toBeInTheDocument();
    expect(screen.getByText("请评审这个需求")).toBeInTheDocument();
    expect(screen.getByText("这是项目成员共享的回答")).toBeInTheDocument();
    expect(screen.getByText("成员 #9")).toBeInTheDocument();
    expect(screen.getByText("助手")).toBeInTheDocument();
    expect(screen.getByText("requirement-writer")).toBeInTheDocument();
  });

  it("renders assistant Markdown while keeping user messages as plain text", async () => {
    mocks.listChatMessages.mockResolvedValue([
      message({ content: "# 用户原文" }),
      message({
        id: 2,
        role: "assistant",
        user_id: null,
        content: "# 分析结论\n\n| 项目 | 状态 |\n| --- | --- |\n| 流式输出 | 完成 |",
      }),
    ]);

    render(<RequirementChatPage />);

    expect(
      await screen.findByRole("heading", { name: "分析结论" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "用户原文" })).not.toBeInTheDocument();
    expect(screen.getByText("# 用户原文")).toBeInTheDocument();
  });

  it("uses the local display ID and local metadata fallbacks", async () => {
    mocks.getRequirement.mockResolvedValue({
      ...teamCycleRequirement,
      source: "local",
      teamcycle_requirement_id: null,
      display_id: "RZ-00077",
      status_name: null,
      status: "测试中",
      test_manager: null,
      manager: "王测试",
    });

    render(<RequirementChatPage />);

    expect(await screen.findByText("RZ-00077")).toBeInTheDocument();
    expect(screen.getByText("测试中")).toBeInTheDocument();
    expect(screen.getByText("王测试")).toBeInTheDocument();
  });

  it("keeps successfully loaded history visible when requirement detail fails", async () => {
    mocks.getRequirement.mockRejectedValue(new Error("需求详情暂时不可用"));
    mocks.listChatMessages.mockResolvedValue([
      message({ content: "详情失败时仍应展示的历史消息" }),
    ]);

    render(<RequirementChatPage />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "需求详情暂时不可用",
    );
    expect(
      screen.getByText("详情失败时仍应展示的历史消息"),
    ).toBeInTheDocument();
  });

  it("shows a successfully sent message after history loading fails", async () => {
    const user = userEvent.setup();
    mocks.listChatMessages.mockRejectedValue(new Error("历史暂时不可用"));
    mocks.sendChatMessage.mockResolvedValue([
      message({ id: 3, content: "历史失败后新发送的消息" }),
      message({
        id: 4,
        role: "assistant",
        user_id: null,
        content: "历史失败后收到的新回复",
      }),
    ]);

    render(<RequirementChatPage />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "历史暂时不可用",
    );
    const composer = screen.getByRole("textbox", { name: "消息内容" });
    await user.type(composer, "历史失败后新发送的消息");
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(
      await screen.findByText("历史失败后收到的新回复"),
    ).toBeInTheDocument();
  });

  it("sends a trimmed message, appends the response, clears the draft, and scrolls", async () => {
    const user = userEvent.setup();
    mocks.listChatMessages.mockResolvedValue([]);
    mocks.sendChatMessage.mockResolvedValue([
      message({ id: 3, content: "请整理成需求文档" }),
      message({
        id: 4,
        role: "assistant",
        user_id: null,
        content: "已按 Skill 整理",
        skill_key: "requirement-writer",
      }),
    ]);
    render(<RequirementChatPage />);

    const composer = await screen.findByRole("textbox", { name: "消息内容" });
    await user.type(composer, "  请整理成需求文档  ");
    await user.click(screen.getByRole("button", { name: "发送" }));

    await waitFor(() =>
      expect(mocks.sendChatMessage).toHaveBeenCalledWith(
        "42",
        "77",
        "请整理成需求文档",
      ),
    );
    expect(await screen.findByText("已按 Skill 整理")).toBeInTheDocument();
    expect(composer).toHaveValue("");
    await waitFor(() => expect(mocks.scrollIntoView).toHaveBeenCalled());
  });

  it("submits with Enter but allows Shift+Enter to insert a newline", async () => {
    const user = userEvent.setup();
    mocks.listChatMessages.mockResolvedValue([]);
    mocks.sendChatMessage.mockResolvedValue([]);
    render(<RequirementChatPage />);

    const composer = await screen.findByRole("textbox", { name: "消息内容" });
    await user.type(composer, "第一行");
    const shiftEnter = new KeyboardEvent("keydown", {
      key: "Enter",
      shiftKey: true,
      bubbles: true,
      cancelable: true,
    });
    expect(composer.dispatchEvent(shiftEnter)).toBe(true);
    expect(mocks.sendChatMessage).not.toHaveBeenCalled();

    fireEvent.change(composer, { target: { value: "第一行\n第二行" } });
    const enter = new KeyboardEvent("keydown", {
      key: "Enter",
      bubbles: true,
      cancelable: true,
    });
    expect(composer.dispatchEvent(enter)).toBe(false);

    await waitFor(() =>
      expect(mocks.sendChatMessage).toHaveBeenCalledWith(
        "42",
        "77",
        "第一行\n第二行",
      ),
    );
  });

  it("does not submit Enter while an IME composition is in progress", async () => {
    const user = userEvent.setup();
    mocks.listChatMessages.mockResolvedValue([]);
    mocks.sendChatMessage.mockResolvedValue([]);
    render(<RequirementChatPage />);

    const composer = await screen.findByRole("textbox", { name: "消息内容" });
    await user.type(composer, "拼音输入");
    const composingEnter = new KeyboardEvent("keydown", {
      key: "Enter",
      isComposing: true,
      bubbles: true,
      cancelable: true,
    });

    expect(composer.dispatchEvent(composingEnter)).toBe(true);
    expect(mocks.sendChatMessage).not.toHaveBeenCalled();
    expect(composer).toHaveValue("拼音输入");
  });

  it("does not submit the WebKit IME confirmation Enter reported as keyCode 229", async () => {
    const user = userEvent.setup();
    mocks.listChatMessages.mockResolvedValue([]);
    mocks.sendChatMessage.mockResolvedValue([]);
    render(<RequirementChatPage />);

    const composer = await screen.findByRole("textbox", { name: "消息内容" });
    await user.type(composer, "候选词确认");
    fireEvent.keyDown(composer, {
      key: "Enter",
      keyCode: 229,
      which: 229,
    });

    expect(mocks.sendChatMessage).not.toHaveBeenCalled();
    expect(composer).toHaveValue("候选词确认");
  });

  it("shows the API error and preserves the draft after send failure", async () => {
    const user = userEvent.setup();
    mocks.listChatMessages.mockResolvedValue([]);
    mocks.sendChatMessage.mockRejectedValue(
      new Error("请先去模型管理配置模型"),
    );
    render(<RequirementChatPage />);

    const composer = await screen.findByRole("textbox", { name: "消息内容" });
    await user.type(composer, "开始讨论");
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "请先去模型管理配置模型",
    );
    expect(composer).toHaveValue("开始讨论");
  });

  it("scrolls after history loads and after a new reply arrives", async () => {
    const user = userEvent.setup();
    mocks.sendChatMessage.mockResolvedValue([
      message({ id: 3, content: "继续讨论" }),
      message({
        id: 4,
        role: "assistant",
        user_id: null,
        content: "新的回复",
      }),
    ]);
    render(<RequirementChatPage />);

    expect(await screen.findByText("这是项目成员共享的回答")).toBeInTheDocument();
    await waitFor(() => expect(mocks.scrollIntoView).toHaveBeenCalledTimes(1));
    const scrollsAfterHistory = mocks.scrollIntoView.mock.calls.length;

    await user.type(
      screen.getByRole("textbox", { name: "消息内容" }),
      "继续讨论",
    );
    await user.click(screen.getByRole("button", { name: "发送" }));
    expect(await screen.findByText("新的回复")).toBeInTheDocument();
    await waitFor(() =>
      expect(mocks.scrollIntoView.mock.calls.length).toBeGreaterThan(
        scrollsAfterHistory,
      ),
    );
  });

  it("ignores late detail and history responses after pid and rid change", async () => {
    const oldDetail = deferred();
    const oldHistory = deferred();
    mocks.getRequirement
      .mockReturnValueOnce(oldDetail.promise)
      .mockResolvedValueOnce({
        ...teamCycleRequirement,
        id: 88,
        teamcycle_requirement_id: 30088,
        title: "新项目的新需求",
      });
    mocks.listChatMessages
      .mockReturnValueOnce(oldHistory.promise)
      .mockResolvedValueOnce([
        message({
          id: 8,
          project_id: 84,
          requirement_id: 88,
          content: "新项目的新需求历史",
        }),
      ]);
    const { rerender } = render(<RequirementChatPage />);

    expect(mocks.getRequirement).toHaveBeenCalledWith("42", "77");
    expect(mocks.listChatMessages).toHaveBeenCalledWith("42", "77");
    mocks.route.pid = "84";
    mocks.route.rid = "88";
    rerender(<RequirementChatPage />);

    expect(mocks.getRequirement).toHaveBeenCalledWith("84", "88");
    expect(mocks.listChatMessages).toHaveBeenCalledWith("84", "88");
    expect(
      await screen.findByRole("heading", { name: "新项目的新需求" }),
    ).toBeInTheDocument();
    expect(screen.getByText("30088")).toBeInTheDocument();
    expect(screen.getByText("新项目的新需求历史")).toBeInTheDocument();

    await act(async () => {
      oldDetail.resolve(teamCycleRequirement);
      oldHistory.resolve([
        message({ id: 9, content: "旧项目的旧需求历史" }),
      ]);
      await Promise.all([oldDetail.promise, oldHistory.promise]);
    });

    expect(
      screen.getByRole("heading", { name: "新项目的新需求" }),
    ).toBeInTheDocument();
    expect(screen.getByText("30088")).toBeInTheDocument();
    expect(screen.getByText("新项目的新需求历史")).toBeInTheDocument();
    expect(screen.queryByText("支持 TeamCycle 需求同步")).not.toBeInTheDocument();
    expect(screen.queryByText("26606")).not.toBeInTheDocument();
    expect(screen.queryByText("旧项目的旧需求历史")).not.toBeInTheDocument();
  });

  it("ignores a late send response after pid and rid change without clearing the new draft", async () => {
    const user = userEvent.setup();
    const oldSend = deferred();
    mocks.getRequirement
      .mockResolvedValueOnce(teamCycleRequirement)
      .mockResolvedValueOnce({
        ...teamCycleRequirement,
        id: 88,
        teamcycle_requirement_id: 30088,
        title: "新项目的新需求",
      });
    mocks.listChatMessages
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([
        message({
          id: 8,
          project_id: 84,
          requirement_id: 88,
          content: "新需求原有消息",
        }),
      ]);
    mocks.sendChatMessage.mockReturnValue(oldSend.promise);
    const { rerender } = render(<RequirementChatPage />);

    const oldComposer = await screen.findByRole("textbox", {
      name: "消息内容",
    });
    await user.type(oldComposer, "发送给旧需求");
    await user.click(screen.getByRole("button", { name: "发送" }));
    expect(mocks.sendChatMessage).toHaveBeenCalledWith(
      "42",
      "77",
      "发送给旧需求",
    );

    mocks.route.pid = "84";
    mocks.route.rid = "88";
    rerender(<RequirementChatPage />);

    expect(
      await screen.findByRole("heading", { name: "新项目的新需求" }),
    ).toBeInTheDocument();
    expect(screen.getByText("30088")).toBeInTheDocument();
    expect(screen.getByText("新需求原有消息")).toBeInTheDocument();
    const newComposer = screen.getByRole("textbox", { name: "消息内容" });
    await user.type(newComposer, "新需求尚未发送的草稿");

    await act(async () => {
      oldSend.resolve([
        message({ id: 9, content: "发送给旧需求" }),
        message({
          id: 10,
          role: "assistant",
          user_id: null,
          content: "旧需求的迟到回复",
        }),
      ]);
      await oldSend.promise;
    });

    expect(
      screen.getByRole("heading", { name: "新项目的新需求" }),
    ).toBeInTheDocument();
    expect(screen.getByText("新需求原有消息")).toBeInTheDocument();
    expect
      .soft(screen.queryByText("旧需求的迟到回复"))
      .not.toBeInTheDocument();
    expect.soft(newComposer).toHaveValue("新需求尚未发送的草稿");
  });

  it("does not update state from pending load responses after unmount cleanup", async () => {
    const detail = deferred();
    const history = deferred();
    mocks.getRequirement.mockReturnValue(detail.promise);
    mocks.listChatMessages.mockReturnValue(history.promise);
    const { unmount } = render(<RequirementChatPage />);
    unmount();
    mocks.trackStateUpdates = true;

    await act(async () => {
      detail.resolve(teamCycleRequirement);
      history.resolve([message()]);
      await Promise.all([detail.promise, history.promise]);
    });

    expect(mocks.stateUpdates).toEqual([]);
  });

  it("returns to the requirement list", async () => {
    const user = userEvent.setup();
    render(<RequirementChatPage />);

    await user.click(
      await screen.findByRole("button", { name: "返回需求列表" }),
    );
    expect(mocks.navigate).toHaveBeenCalledWith("/projects/42/requirements");
  });
});

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}
