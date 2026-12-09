import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import RegressionEmptyState from "./RegressionEmptyState.jsx";
import RegressionDebugResultDrawer from "./RegressionDebugResultDrawer.jsx";
import RegressionStatus from "./RegressionStatus.jsx";
import RegressionTable from "./RegressionTable.jsx";

describe("regression shared presentation", () => {
  it("renders known statuses in Chinese", () => {
    render(<RegressionStatus status="running" />);

    expect(screen.getByText("执行中")).toBeInTheDocument();
  });

  it("renders loading, empty, and error states", () => {
    const { rerender } = render(<RegressionEmptyState state="loading" />);
    expect(screen.getByTestId("regression-skeleton")).toBeInTheDocument();

    rerender(<RegressionEmptyState state="empty" message="暂无回归任务" />);
    expect(screen.getByText("暂无回归任务")).toBeInTheDocument();

    rerender(<RegressionEmptyState state="error" message="加载失败" />);
    expect(screen.getByRole("alert")).toHaveTextContent("加载失败");
  });

  it("adds a tooltip for truncated values and keeps operation columns sticky", () => {
    render(
      <RegressionTable
        columns={[
          { key: "name", title: "名称", truncate: true },
          { key: "actions", title: "操作", sticky: "right", render: () => "查看" },
        ]}
        rows={[{ id: 1, name: "涓€涓緢闀跨殑鍥炲綊浠诲姟名称" }]}
      />,
    );

    expect(screen.getByText("涓€涓緢闀跨殑鍥炲綊浠诲姟名称")).toHaveAttribute(
      "title",
      "涓€涓緢闀跨殑鍥炲綊浠诲姟名称",
    );
    expect(screen.getByRole("columnheader", { name: "操作" })).toHaveClass(
      "regression-sticky-column",
    );
  });

  it("virtualizes large regression tables while preserving the table contract", () => {
    const rows = Array.from({ length: 100 }, (_, index) => ({ id: index + 1, name: `row-${index + 1}` }));
    render(
      <RegressionTable
        columns={[{ key: "name", title: "Name" }]}
        rows={rows}
        virtualized
        virtualRowHeight={32}
        virtualHeight={96}
      />,
    );

    expect(screen.getByTestId("regression-virtual-table")).toBeInTheDocument();
    expect(screen.getAllByRole("row")).toHaveLength(5);
    expect(screen.getByText("row-1")).toBeInTheDocument();
    expect(screen.queryByText("row-100")).not.toBeInTheDocument();

    fireEvent.scroll(screen.getByTestId("regression-virtual-table"), { target: { scrollTop: 32 * 80 } });
    expect(screen.getByText("row-81")).toBeInTheDocument();
    expect(screen.queryByText("row-1")).not.toBeInTheDocument();
  });

  it("labels HTTP interface diagnostics without websocket wording", () => {
    render(
      <RegressionDebugResultDrawer
        open
        onClose={() => {}}
        result={{
          status: "passed",
          items: [{
            id: 1,
            status: "passed",
            api_type: "share_page",
            result_data: {
              business: {
                identity: [{
                  name: "get_robot_by_secret_id",
                  request: { secret_id: "robot-id" },
                  response: { code: "000000", message: "success", data: { id: 19294 } },
                }],
              },
            },
          }],
        }}
      />,
    );

    expect(screen.getByText("get_robot_by_secret_id")).toBeInTheDocument();
    expect(screen.getByText("接口状态码")).toBeInTheDocument();
    expect(screen.getByText("接口返回成功")).toBeInTheDocument();
    expect(screen.queryByText("WS状态码")).not.toBeInTheDocument();
  });

  it("shows a debug summary with step counts", () => {
    render(
      <RegressionDebugResultDrawer
        open
        onClose={() => {}}
        result={{
          status: "failed",
          environment_name: "测试环境",
          items: [
            { id: 1, status: "passed", api_type: "agent", result_data: { response: { ok: true } } },
            { id: 2, status: "failed", api_type: "agent", error_message: "响应不一致", result_data: { response: { ok: false } } },
          ],
        }}
      />,
    );

    expect(screen.getAllByText("步骤").length).toBeGreaterThan(0);
    expect(screen.getAllByText("通过").length).toBeGreaterThan(0);
    expect(screen.getAllByText("失败").length).toBeGreaterThan(0);
    expect(screen.getAllByText("2").length).toBeGreaterThan(0);
  });

  it("filters debug items to failed steps", () => {
    render(
      <RegressionDebugResultDrawer
        open
        onClose={() => {}}
        result={{
          status: "failed",
          items: [
            { id: 1, status: "passed", api_type: "agent", result_data: {} },
            { id: 2, status: "failed", api_type: "agent", error_message: "失败项", result_data: {} },
          ],
        }}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "仅失败" }));
    expect(screen.getByText("失败项")).toBeInTheDocument();
    expect(screen.getByText("已过滤 1 个成功项")).toBeInTheDocument();
  });

  it("shows the request URL for every interface step", () => {
    render(
      <RegressionDebugResultDrawer
        open
        onClose={() => {}}
        result={{
          status: "passed",
          items: [{
            id: 1,
            status: "passed",
            api_type: "offline_task",
            result_data: {
              // HTTP 类：地址在 request.url
              upload: {
                request: { url: "https://example.test/openapi/v1/file/upload", method: "POST" },
                response: { code: "000000" },
              },
              // HTTP 业务接口：地址在条目自身 url
              business: {
                identity: [{
                  name: "get_robot_by_secret_id",
                  url: "https://example.test/api/get_robot_by_secret_id/",
                  request: { secret_id: "robot-id" },
                  response: { code: "000000" },
                }],
              },
              // WS 类：地址在 result_data.ws_url / result.ws_url
              ws_url: "wss://example.test/openapi/v2/ws/dialog/",
              init_request: { flow_uuid: "flow-1" },
              init_final_response: { code: "000000" },
            },
          }],
        }}
      />,
    );

    // 每个接口卡片都有「请求地址」区块
    expect(screen.getAllByText("请求地址")).toHaveLength(3);
    expect(screen.getByText("https://example.test/openapi/v1/file/upload")).toBeInTheDocument();
    expect(screen.getByText("https://example.test/api/get_robot_by_secret_id/")).toBeInTheDocument();
    expect(screen.getByText("wss://example.test/openapi/v2/ws/dialog/")).toBeInTheDocument();
  });

  it("provides a copy action for JSON sections", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
    render(
      <RegressionDebugResultDrawer
        open
        onClose={() => {}}
        result={{
          status: "passed",
          items: [{ id: 1, status: "passed", api_type: "agent", result_data: { response: { ok: true } } }],
        }}
      />,
    );

    fireEvent.click(screen.getAllByRole("button", { name: "复制" })[0]);
    expect(writeText).toHaveBeenCalled();
  });
});

