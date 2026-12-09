// 回归测试模块报告页面（Phase 3）：报告列表 + 详情（Markdown 展示/下载/删除）。
import { useEffect, useState } from "react";
import { ApiError } from "../../../api.js";
import { regressionApi } from "../../../api/regression.js";
import MarkdownReport from "../../../components/MarkdownReport.jsx";
import PaginationControls from "../../../components/Pagination.jsx";
import { useToast } from "../../../components/Toast.jsx";
import { useProject } from "../../../context/ProjectContext.jsx";
import useRegressionList, { sortRegressionItemsByCreatedAtDesc } from "./hooks/useRegressionList.js";
import FilterBar from "./shared/RegressionFilters.jsx";
import PageShell from "./shared/RegressionPageShell.jsx";
import { RegressionDrawer as Drawer } from "./shared/RegressionPrimitives.jsx";
import StatusPill from "./shared/RegressionStatus.jsx";
import DataTable from "./shared/RegressionTable.jsx";
import { formatRegressionTime as formatTime } from "./shared/regressionFormat.js";

export function RegressionReportPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const { items, count, loading, refresh } = useRegressionList(
    ({ signal }) => regressionApi.reports.list(projectId, { status: statusFilter, page, page_size: pageSize }, { signal }),
    [projectId, statusFilter, page, pageSize],
    { onError: (error) => toast.show(error instanceof ApiError ? error.message : "加载报告失败"), sortItems: sortRegressionItemsByCreatedAtDesc },
  );

  async function openDetail(row) {
    setDetail(null);
    setDetailLoading(true);
    try {
      setDetail(await regressionApi.reports.get(projectId, row.id));
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载报告失败");
    } finally {
      setDetailLoading(false);
    }
  }

  async function remove(row) {
    if (!window.confirm(`确认删除报告「${row.title}」？`)) return;
    try {
      await regressionApi.reports.remove(projectId, row.id);
      toast.show("已删除", { type: "success" });
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除失败");
    }
  }

  function download(row) {
    window.open(regressionApi.reports.downloadUrl(projectId, row.id), "_blank");
  }

  const columns = [
    { key: "title", title: "报告标题", render: (row) => <b>{row.title}</b> },
    { key: "task_id", title: "任务", render: (row) => `#${row.task_id ?? "-"}` },
    { key: "status", title: "状态", render: (row) => <StatusPill status={row.status === "done" ? "passed" : row.status} /> },
    { key: "result", title: "结果", render: (row) => <span className="text-muted">通过 {row.summary?.passed ?? 0} / 失败 {row.summary?.failed ?? 0} / 共 {row.summary?.total ?? 0}</span> },
    { key: "pass_rate", title: "通过率", render: (row) => row.summary?.pass_rate ?? "-" },
    { key: "created_at", title: "生成时间", render: (row) => formatTime(row.created_at) },
    {
      key: "actions", title: "操作",
      render: (row) => (
        <div className="automation-table-actions">
          <button type="button" className="btn btn-sm" onClick={() => openDetail(row)}>查看</button>
          <button type="button" className="btn btn-sm" onClick={() => download(row)}>下载</button>
          <button type="button" className="btn btn-sm btn-danger" onClick={() => remove(row)}>删除</button>
        </div>
      ),
    },
  ];

  return (
    <PageShell
      title="回归报告"
      description="任务执行结束后自动生成 Markdown 回归报告，支持在线查看与下载"
    >
      <FilterBar>
        <select className="form-select" value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
          <option value="">全部状态</option>
          <option value="done">已生成</option>
          <option value="failed">生成失败</option>
        </select>
      </FilterBar>
      <DataTable columns={columns} rows={items} loading={loading} empty="暂无报告" />
      <PaginationControls total={count} page={page} pageSize={pageSize} pageSizeOptions={[20, 50, 100]}
        onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />

      <Drawer title="回归报告详情" open={detail !== null} onClose={() => setDetail(null)} size="wide">
        {detailLoading ? (
          <div className="automation-empty">加载中...</div>
        ) : detail ? (
          <>
            <div className="automation-drawer-footer">
              <span className="text-muted">{formatTime(detail.created_at)} · 任务 #{detail.task_id}</span>
              <button type="button" className="btn btn-sm" onClick={() => window.open(regressionApi.reports.downloadUrl(projectId, detail.id), "_blank")}>下载 Markdown</button>
            </div>
            <MarkdownReport content={detail.content || "（无内容）"} />
          </>
        ) : (
          <div className="automation-empty">暂无报告内容</div>
        )}
      </Drawer>
    </PageShell>
  );
}
