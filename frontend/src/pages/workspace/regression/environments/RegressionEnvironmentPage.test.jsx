import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  list: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  remove: vi.fn(),
  check: vi.fn(),
  show: vi.fn(),
}));

vi.mock("../../../../api/regression.js", () => ({
  regressionApi: {
    environments: {
      list: mocks.list,
      create: mocks.create,
      update: mocks.update,
      remove: mocks.remove,
      check: mocks.check,
    },
  },
}));

vi.mock("../../../../context/ProjectContext.jsx", () => ({
  useProject: () => ({ projectId: 18 }),
}));

vi.mock("../../../../components/Toast.jsx", () => ({
  useToast: () => ({ show: mocks.show }),
}));

import RegressionEnvironmentPage from "./RegressionEnvironmentPage.jsx";

describe("RegressionEnvironmentPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.list.mockResolvedValue({
      results: [{
        id: 3,
        name: "预发环境",
        http_address: "https://pre.example.com",
        ws_address: "wss://pre.example.com/ws",
        has_secret: true,
        auth_token_masked: "****",
        last_check_status: "ok",
        updated_at: "2026-08-12T10:00:00+08:00",
      }],
      count: 1,
    });
    mocks.create.mockResolvedValue({ id: 4 });
    mocks.check.mockResolvedValue({ status: "ok", message: "连接成功" });
  });

  it("loads project environments and creates a new environment", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><RegressionEnvironmentPage /></MemoryRouter>);

    expect(await screen.findByText("预发环境")).toBeInTheDocument();
    expect(mocks.list).toHaveBeenCalledWith(
      18,
      { search: "", page: 1, page_size: 20 },
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );

    await user.click(screen.getByRole("button", { name: "新建环境" }));
    await user.type(screen.getByLabelText(/环境名称/), "测试环境");
    await user.type(screen.getByLabelText("HTTP 地址"), "https://test.example.com");
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() => expect(mocks.create).toHaveBeenCalledWith(
      18,
      expect.objectContaining({
        name: "测试环境",
        http_address: "https://test.example.com",
      }),
    ));
  });

  it("checks the selected environment connection", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><RegressionEnvironmentPage /></MemoryRouter>);

    await user.click(await screen.findByRole("button", { name: "测试连接" }));

    await waitFor(() => expect(mocks.check).toHaveBeenCalledWith(18, 3));
    expect(mocks.show).toHaveBeenCalledWith("连接检查：连接成功", { type: "success" });
  });
});
