import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  environmentList: vi.fn(),
  dataList: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  disable: vi.fn(),
  imports: vi.fn(),
  importExcel: vi.fn(),
  importDetail: vi.fn(),
  show: vi.fn(),
}));

vi.mock("../../../../api/regression.js", () => ({
  downloadImportTemplate: vi.fn(),
  regressionApi: {
    environments: { list: mocks.environmentList },
    data: {
      list: mocks.dataList,
      create: mocks.create,
      update: mocks.update,
      disable: mocks.disable,
      imports: mocks.imports,
      importExcel: mocks.importExcel,
      importDetail: mocks.importDetail,
    },
  },
}));

vi.mock("../../../../context/ProjectContext.jsx", () => ({
  useProject: () => ({ projectId: 18 }),
}));

vi.mock("../../../../components/Toast.jsx", () => ({
  useToast: () => ({ show: mocks.show }),
}));

import RegressionDataPage from "./RegressionDataPage.jsx";

describe("RegressionDataPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.environmentList.mockResolvedValue({
      results: [{ id: 2, name: "预发环境" }],
    });
    mocks.dataList.mockResolvedValue({
      results: [{
        id: 7,
        environment_id: 2,
        name: "登录回归数据",
        data_type: "agent",
        verification_method: "query_input",
        agent: "登录助手",
        questions: ["请登录"],
        is_enabled: true,
        created_at: "2026-08-12T10:00:00+08:00",
      }],
      count: 1,
    });
    mocks.disable.mockResolvedValue({});
    mocks.create.mockResolvedValue({});
    mocks.update.mockResolvedValue({});
    mocks.imports.mockResolvedValue({ results: [], count: 0 });
  });

  it("opens a compact data drawer with Flow UUID and without optional name or tenant fields", async () => {
    const user = userEvent.setup();
    const { container } = render(<MemoryRouter><RegressionDataPage /></MemoryRouter>);

    await user.click(await screen.findByRole("button", { name: "新建数据" }));

    const drawer = container.querySelector(".automation-drawer-compact");
    expect(drawer).toBeInTheDocument();
    expect(screen.queryByText("Flow UUID")).not.toBeInTheDocument();
    const dataTypeSelect = drawer.querySelectorAll("select")[1];
    await user.selectOptions(dataTypeSelect, "workflow");
    expect(screen.getByText("Flow UUID")).toBeInTheDocument();
    expect(drawer.querySelectorAll('input[type="password"]')).toHaveLength(0);
    const labels = Array.from(container.querySelectorAll(".automation-drawer .automation-form-row > span"), (node) => node.textContent);
    expect(labels).not.toContain("鍚嶇О锛堝彲閫夛級");
    expect(labels).not.toContain("绉熸埛鍚嶇О");    expect(labels).not.toContain("租户名称");
  });

  it("loads project data and disables an enabled row", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><RegressionDataPage /></MemoryRouter>);

    expect(await screen.findByText("登录助手")).toBeInTheDocument();
    expect(mocks.dataList).toHaveBeenCalledWith(
      18,
      expect.objectContaining({ page: 1, page_size: 20 }),
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );

    await user.click(screen.getByRole("button", { name: "停用" }));
    await waitFor(() => expect(mocks.disable).toHaveBeenCalledWith(18, 7));
  });
  it("uses coordinated drawer widths for batch import and import history", async () => {
    const user = userEvent.setup();
    const { container } = render(<MemoryRouter><RegressionDataPage /></MemoryRouter>);

    await user.click(await screen.findByRole("button", { name: "批量导入" }));
    expect(container.querySelector(".automation-drawer-compact")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "×" }));
    await user.click(screen.getByRole("button", { name: "导入历史" }));
    expect(container.querySelector(".automation-drawer-compact")).toBeInTheDocument();
  });

  it("opens the latest import result and shows failed rows after a partial import", async () => {
    const user = userEvent.setup();
    mocks.importExcel.mockResolvedValue({
      id: 21,
      file_name: "regression-data.xlsx",
      total_count: 3,
      success_count: 1,
      failed_count: 2,
      skipped_count: 0,
      details: [
        { row: 2, status: "failed", agent: "登录助手", message: "环境不存在: 测试环境" },
        { row: 3, status: "success", agent: "知识库助手", message: "导入成功" },
        { row: 4, status: "failed", agent: "报告助手", message: "智能体不能为空" },
      ],
    });
    mocks.imports.mockResolvedValue({
      results: [{ id: 21, file_name: "regression-data.xlsx", total_count: 3, success_count: 1, failed_count: 2, skipped_count: 0 }],
      count: 1,
    });

    const { container } = render(<MemoryRouter><RegressionDataPage /></MemoryRouter>);
    await user.click(await screen.findByRole("button", { name: "批量导入" }));
    const file = new File(["excel"], "regression-data.xlsx", { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
    await user.upload(container.querySelector('input[type="file"]'), file);
    expect(mocks.importExcel).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "确认" }));

    expect(await screen.findByText("失败明细（2）")).toBeInTheDocument();
    expect(screen.getAllByText("登录助手")).toHaveLength(2);
    expect(screen.getByText("环境不存在: 测试环境")).toBeInTheDocument();
    expect(screen.getByText("报告助手")).toBeInTheDocument();
    expect(screen.queryByText("知识库助手")).not.toBeInTheDocument();
  });

  it("closes import details when clicking the selected row action again", async () => {
    const user = userEvent.setup();
    mocks.imports.mockResolvedValue({
      results: [{ id: 21, file_name: "regression-data.xlsx", total_count: 2, success_count: 1, failed_count: 1, skipped_count: 0 }],
      count: 1,
    });
    mocks.importDetail.mockResolvedValue({
      id: 21,
      file_name: "regression-data.xlsx",
      total_count: 2,
      success_count: 1,
      failed_count: 1,
      skipped_count: 0,
      details: [{ row: 2, status: "failed", agent: "登录助手", message: "环境不存在" }],
    });

    render(<MemoryRouter><RegressionDataPage /></MemoryRouter>);
    await user.click(await screen.findByRole("button", { name: "导入历史" }));
    await user.click(await screen.findByRole("button", { name: "查看明细" }));
    expect(await screen.findByText("失败明细（1）")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "关闭明细" }));
    expect(screen.queryByText("失败明细（1）")).not.toBeInTheDocument();
  });

  it("new-data drawer no longer offers the business interface (业务接口) option", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><RegressionDataPage /></MemoryRouter>);

    await user.click(await screen.findByRole("button", { name: "新建数据" }));

    expect(screen.queryByText("业务接口")).not.toBeInTheDocument();
    expect(screen.queryByText("接口端点")).not.toBeInTheDocument();
  });

  it("editing a stored row never sends the removed business_type field", async () => {
    mocks.dataList.mockResolvedValue({
      results: [{
        id: 7,
        environment_id: 2,
        name: "存量内网数据",
        data_type: "workflow",
        verification_method: "query_input",
        agent: "内网助手",
        workflow_name: "存量流程",
        flow_uuid: "flow-old-internal",
        questions: ["存量问题"],
        expected_answers: [],
        is_enabled: true,
        created_at: "2026-09-01T10:00:00+08:00",
      }],
      count: 1,
    });
    const user = userEvent.setup();
    const { container } = render(<MemoryRouter><RegressionDataPage /></MemoryRouter>);

    await user.click(await screen.findByRole("button", { name: "编辑" }));
    // business_type 已从模型/Schema 移除，保存时不再出现在 payload 里
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() => expect(mocks.update).toHaveBeenCalledWith(18, 7, expect.objectContaining({
      data_type: "workflow",
      verification_method: "query_input",
      flow_uuid: "flow-old-internal",
    })));
  });

});
