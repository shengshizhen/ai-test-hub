import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  environmentList: vi.fn(),
  taskList: vi.fn(),
  taskCreate: vi.fn(),
  taskGet: vi.fn(),
  taskItems: vi.fn(),
  taskItem: vi.fn(),
  taskDebug: vi.fn(),
  dataList: vi.fn(),
  show: vi.fn(),
}));

vi.mock("../../../api/regression.js", () => ({
  regressionApi: {
    environments: { list: mocks.environmentList },
    tasks: {
      list: mocks.taskList,
      create: mocks.taskCreate,
      get: mocks.taskGet,
      items: mocks.taskItems,
      item: mocks.taskItem,
      debugItem: mocks.taskDebug,
      cancel: vi.fn(),
      retry: vi.fn(),
      remove: vi.fn(),
    },
    data: { list: mocks.dataList },
  },
}));

vi.mock("../../../context/ProjectContext.jsx", () => ({
  useProject: () => ({ projectId: 18 }),
}));

vi.mock("../../../components/Toast.jsx", () => ({
  useToast: () => ({ show: mocks.show }),
}));

import { RegressionTaskDetailPage, RegressionTaskPage } from "./RegressionTaskPages.jsx";

describe("RegressionTaskPage create drawer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.environmentList.mockResolvedValue({ results: [{ id: 2, name: "兆维" }] });
    mocks.taskList.mockResolvedValue({ results: [], count: 0 });
    mocks.dataList.mockResolvedValue({
      results: [
        { id: 11, agent: "账号业务线查询智能体", is_enabled: true, data_type: "agent" },
        { id: 12, agent: "百律质检", is_enabled: true, data_type: "agent" },
        { id: 13, agent: "停用数据", is_enabled: false, data_type: "workflow" },
      ],
      count: 3,
    });
    mocks.taskCreate.mockResolvedValue({ id: 66 });
  });

  it("selects multiple regression data with search and explains concurrent execution", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><RegressionTaskPage /></MemoryRouter>);

    await user.click(await screen.findByRole("button", { name: "新建任务" }));
    const drawer = within(screen.getByRole("complementary"));

    expect(drawer.getByText("单任务最多并发执行 3 条数据")).toBeInTheDocument();
    expect(drawer.getByRole("checkbox", { name: "选择 账号业务线查询智能体" })).not.toBeChecked();
    expect(drawer.getByRole("checkbox", { name: "选择 停用数据" })).toBeDisabled();

    await user.type(drawer.getByPlaceholderText("搜索回归数据"), "百律");
    expect(drawer.queryByText("账号业务线查询智能体")).not.toBeInTheDocument();
    await user.click(drawer.getByRole("button", { name: "全选当前结果" }));
    expect(drawer.getByText("已选择 1 条数据")).toBeInTheDocument();

    await user.clear(drawer.getByPlaceholderText("搜索回归数据"));
    await user.click(drawer.getByRole("checkbox", { name: "选择 账号业务线查询智能体" }));
    expect(drawer.getByText("已选择 2 条数据")).toBeInTheDocument();

    await user.click(drawer.getByRole("button", { name: "创建任务" }));
    await waitFor(() => expect(mocks.taskCreate).toHaveBeenCalledWith(18, expect.objectContaining({
      environment_id: 2,
      data_ids: [12, 11],
    })));
  });
});


describe("RegressionTaskDetailPage", () => {
  it("renders task data when APIs return a data wrapper", async () => {
    mocks.taskGet.mockResolvedValue({ data: { id: 66, name: "包装任务", status: "passed", environment_name: "测试环境", passed_count: 1, failed_count: 0, skipped_count: 0 } });
    mocks.taskItems.mockResolvedValue({ data: { results: [{ id: 91, agent: "包装数据", status: "passed", api_type_display: "Agent", verification_method_display: "文本", duration_ms: 10 }] } });

    render(
      <MemoryRouter initialEntries={["/workspace/regression/tasks/66"]}>
        <Routes>
          <Route path="/workspace/regression/tasks/:taskId" element={<RegressionTaskDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText("包装任务")).toBeInTheDocument();
    expect(await screen.findByText("包装数据")).toBeInTheDocument();
  });

  beforeEach(() => {
    vi.clearAllMocks();
    mocks.taskGet.mockResolvedValue({
      id: 66,
      name: "登录链路回归",
      environment_name: "测试环境",
      version: "v1.0",
      status: "passed",
      progress: 100,
      total_count: 2,
      pending_count: 0,
      running_count: 0,
      passed_count: 2,
      failed_count: 0,
      skipped_count: 0,
      created_at: "2026-08-17T08:00:00Z",
      started_at: "2026-08-17T08:01:00Z",
      finished_at: "2026-08-17T08:02:00Z",
    });
    mocks.taskItem.mockImplementation(async (_projectId, _taskId, itemId) => ({ id: itemId, result_data: { api_type: "openapi", questions: [{ index: 1, question: "3710099是谁的项目?", passed: true, reason: "", result: { request: { question: "3710099是谁的项目?", username: "senyang.zheng" }, final_response: { code: "000000", data: { answer: "已找到对应项目" } } } }] } }));
    mocks.taskItems.mockResolvedValue({
      results: [
        {
          id: 91,
          agent: "登录助手",
          api_type_display: "Agent",
          verification_method_display: "文本",
          status: "passed",
          duration_ms: 1200,
          debug_status: "",
          debug_status_display: "--",
          debug_result_data: {},
          has_debug_result: false,
          result_data: {
            api_type: "openapi",
            questions: [{
              index: 1,
              question: "3710099是谁的项目",
              passed: true,
              reason: "",
              result: {
                request: { question: "3710099是谁的项目", username: "senyang.zheng" },
                final_response: { code: "000000", data: { answer: "已找到对应项目" } },
              },
            }],
          },
        },
        { id: 98, agent: "报告助手", api_type_display: "Workflow", verification_method_display: "结构化", status: "passed", duration_ms: 1800, result_data: { source: "task-2" }, debug_status: "", debug_status_display: "--", debug_result_data: {}, has_debug_result: false },
      ],
    });
  });

  it("shows one-based sequence numbers and a visual execution progress summary", async () => {
    render(
      <MemoryRouter initialEntries={["/workspace/regression/tasks/66"]}>
        <Routes>
          <Route path="/workspace/regression/tasks/:taskId" element={<RegressionTaskDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    const table = within(await screen.findByRole("table"));
    expect(table.getByRole("columnheader", { name: "序号" })).toBeInTheDocument();
    const headers = table.getAllByRole("columnheader");
    expect(headers[1]).toHaveStyle({ width: "150px" });
    expect(headers[2]).toHaveStyle({ width: "150px" });
    expect(headers[4]).toHaveStyle({ width: "104px" });
    expect(headers[6]).toHaveStyle({ width: "100px" });
    expect(headers[9]).toHaveStyle({ width: "150px" });
    const rows = table.getAllByRole("row").slice(1);
    expect(within(rows[0]).getAllByRole("cell")[9].firstElementChild).toHaveClass("regression-task-item-actions");
    const agentName = within(rows[0]).getAllByRole("cell")[1].firstElementChild;
    expect(agentName).toHaveClass("regression-task-item-name");
    expect(within(rows[0]).getAllByRole("cell")[2].firstElementChild).toHaveClass("regression-task-item-name");
    expect(within(rows[0]).getAllByRole("cell")[0]).toHaveTextContent("1");
    expect(within(rows[1]).getAllByRole("cell")[0]).toHaveTextContent("2");

    const progress = screen.getByRole("progressbar", { name: "任务执行进度" });
    expect(progress).toHaveAttribute("aria-valuenow", "100");
    expect(screen.getByText("已完成 2 / 2")).toBeInTheDocument();
  });
  it("shows readable result, request, response, and raw JSON tabs", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/workspace/regression/tasks/66"]}>
        <Routes>
          <Route path="/workspace/regression/tasks/:taskId" element={<RegressionTaskDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    const table = within(await screen.findByRole("table"));
    const firstRow = table.getAllByRole("row")[1];
    await user.click(within(firstRow).getByRole("button", { name: "查看" }));
    const drawer = within(screen.getByRole("complementary"));
    expect(drawer.getByRole("tab", { name: "执行结果" })).toHaveAttribute("aria-selected", "true");
    expect(drawer.getByText("3710099是谁的项目")).toBeInTheDocument();
    expect(drawer.getByText("问题总数")).toBeInTheDocument();

    await user.click(drawer.getByRole("tab", { name: "请求信息" }));
    expect(drawer.getByText(/senyang.zheng/)).toBeInTheDocument();

    await user.click(drawer.getByRole("tab", { name: "响应信息" }));
    expect(drawer.getByText(/已找到对应项目/)).toBeInTheDocument();

    await user.click(drawer.getByRole("tab", { name: "原始 JSON" }));
    expect(drawer.getByRole("button", { name: "复制 JSON" })).toBeInTheDocument();
    expect(drawer.getByText(/"api_type": "openapi"/)).toBeInTheDocument();
  });

  it("separates websocket envelope code from business code for completed follow-up turns", async () => {
    const user = userEvent.setup();
    mocks.taskItems.mockResolvedValueOnce({
      results: [{
        id: 91,
        agent: "新员工入职助手",
        api_type_display: "分享页",
        verification_method_display: "文本",
        status: "passed",
        duration_ms: 1500,
        debug_status: "passed",
        debug_status_display: "调试通过",
        debug_result_data: {},
        has_debug_result: false,
        result_data: {
          api_type: "share_page",
          questions: [{
            index: 2,
            question: "正确",
            passed: true,
            reason: "会话已完成，无后续业务内容",
            result: {
              final_response: {
                code: "400000",
                message: "success",
                finish: "y",
                data: {
                  code: "002005",
                  answer: "current_communication_complete",
                  node_answer_finish: "y",
                },
              },
            },
          }],
        },
      }],
    });

    render(
      <MemoryRouter initialEntries={["/workspace/regression/tasks/66"]}>
        <Routes>
          <Route path="/workspace/regression/tasks/:taskId" element={<RegressionTaskDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    const table = within(await screen.findByRole("table"));
    await user.click(within(table.getAllByRole("row")[1]).getByRole("button", { name: "查看" }));

    const drawer = within(screen.getByRole("complementary"));
    expect(drawer.getByText("WS状态码")).toBeInTheDocument();
    expect(drawer.getByText("400000")).toBeInTheDocument();
    expect(drawer.getByText("业务状态码")).toBeInTheDocument();
    expect(drawer.getByText("002005")).toBeInTheDocument();
    expect(drawer.getByText("业务含义")).toBeInTheDocument();
    expect(drawer.getByText("会话已完成，无后续业务内容")).toBeInTheDocument();
    expect(drawer.getByText("执行结论")).toBeInTheDocument();
    expect(drawer.getByText("通过 / 已完成")).toBeInTheDocument();
  });

  it("debugs a single task item and shows its transient result", async () => {
    const user = userEvent.setup();
    mocks.taskDebug.mockResolvedValue({
      task_item_id: 91,
      status: "passed",
      error_message: "",
      error_type: "",
      result_data: { debug: "single-item" },
      debug_status: "passed",
      debug_status_display: "调试通过",
      debug_error_message: "",
      debug_result_data: { debug: "single-item" },
      debugged_at: "2026-08-17T19:30:15Z",
      debug_duration_ms: 1500,
      has_debug_result: true,
    });

    render(
      <MemoryRouter initialEntries={["/workspace/regression/tasks/66"]}>
        <Routes>
          <Route path="/workspace/regression/tasks/:taskId" element={<RegressionTaskDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    const table = within(await screen.findByRole("table"));
    const firstRow = table.getAllByRole("row")[1];
    await user.click(within(firstRow).getByRole("button", { name: "调试" }));

    await waitFor(() => expect(mocks.taskDebug).toHaveBeenCalledWith(18, 66, 91));
    expect(within(firstRow).getByText("调试通过")).toBeInTheDocument();

    await user.click(within(firstRow).getByRole("button", { name: "查看" }));
    const drawer = await screen.findByRole("complementary");
    expect(drawer).toHaveTextContent('"debug": "single-item"');
    expect(drawer).not.toHaveTextContent('3710099是谁的项目');
  });
});
