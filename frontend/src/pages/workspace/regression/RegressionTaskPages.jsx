// 回归测试模块任务页面（Phase 2）：回归任务列表 + 任务详情。
import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError } from "../../../api.js";
import { regressionApi } from "../../../api/regression.js";
import PaginationControls from "../../../components/Pagination.jsx";
import { useToast } from "../../../components/Toast.jsx";
import { useProject } from "../../../context/ProjectContext.jsx";
import useRegressionList, { sortRegressionItemsByCreatedAtDesc } from "./hooks/useRegressionList.js";
import useRegressionPolling from "./hooks/useRegressionPolling.js";
import FilterBar from "./shared/RegressionFilters.jsx";
import RegressionItemResultDetail from "./shared/RegressionItemResultDetail.jsx";
import PageShell from "./shared/RegressionPageShell.jsx";
import {
  RegressionDrawer as Drawer,
  RegressionFormRow as FormRow,
  RegressionModal as Modal,
} from "./shared/RegressionPrimitives.jsx";
import StatusPill from "./shared/RegressionStatus.jsx";
import DataTable from "./shared/RegressionTable.jsx";
import { formatRegressionTime as formatTime } from "./shared/regressionFormat.js";


function isRunning(status) {
  return ["pending", "running", "cancelling"].includes(status);
}

function unwrapPayload(payload) {
  if (payload && typeof payload === "object" && payload.data && !Array.isArray(payload.data)) {
    return payload.data;
  }
  return payload;
}

function getResultRows(payload) {
  const value = unwrapPayload(payload);
  if (Array.isArray(value)) return value;
  if (Array.isArray(value?.results)) return value.results;
  if (Array.isArray(value?.items)) return value.items;
  return null;
}

/* ── 回归任务列表 ───────────────────────────────────────────────────────────── */

export function RegressionTaskPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const navigate = useNavigate();
  const [environments, setEnvironments] = useState([]);
  const [filters, setFilters] = useState({ environment: "", status: "", search: "" });
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);

  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ environment_id: "", name: "", version: "", data_ids: [] });
  const [dataOptions, setDataOptions] = useState([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!projectId) return;
    regressionApi.environments.list(projectId, { page_size: 100 })
      .then((data) => setEnvironments(data.results || []))
      .catch(() => { /* 环境加载失败不阻塞任务页 */ });
  }, [projectId]);

  const { items, count, loading, refresh } = useRegressionList(
    ({ signal }) => regressionApi.tasks.list(projectId, { ...filters, page, page_size: pageSize }, { signal }),
    [projectId, filters, page, pageSize],
    { onError: (error) => toast.show(error instanceof ApiError ? error.message : "加载失败"), sortItems: sortRegressionItemsByCreatedAtDesc },
  );

  async function loadDataOptions(envId) {
    if (!envId) { setDataOptions([]); return; }
    try {
      const data = await regressionApi.data.list(projectId, { environment: envId, page_size: 100 });
      setDataOptions(data.results || []);
    } catch {
      setDataOptions([]);
    }
  }

  function openCreate() {
    setForm({ environment_id: filters.environment || (environments[0]?.id ?? ""), name: "", version: "", data_ids: [] });
    setCreating(true);
    loadDataOptions(filters.environment || (environments[0]?.id ?? ""));
  }

  async function create() {
    if (!Number(form.environment_id)) { toast.show("请选择环境"); return; }
    setSaving(true);
    try {
      const task = await regressionApi.tasks.create(projectId, {
        environment_id: Number(form.environment_id),
        name: form.name || "",
        version: form.version || "",
        data_ids: form.data_ids,
      });
      toast.show("任务已创建，等待执行", { type: "success" });
      setCreating(false);
      refresh();
      navigate(`/workspace/regression/tasks/${task.id}`);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  }

  async function cancelTask(row) {
    if (!window.confirm(`确认取消任务「${row.name}」？`)) return;
    try {
      await regressionApi.tasks.cancel(projectId, row.id);
      toast.show("已请求取消", { type: "success" });
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "取消失败");
    }
  }

  async function retryTask(row) {
    if (!window.confirm(`确认重试任务「${row.name}」？将创建新任务。`)) return;
    try {
      await regressionApi.tasks.retry(projectId, row.id);
      toast.show("已创建重试任务", { type: "success" });
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "重试失败");
    }
  }

  async function removeTask(row) {
    if (!window.confirm(`确认删除任务「${row.name}」？`)) return;
    try {
      await regressionApi.tasks.remove(projectId, row.id);
      toast.show("已删除", { type: "success" });
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "删除失败");
    }
  }

  const columns = [
    { key: "name", title: "任务名称", render: (row) => <Link className="automation-link" to={`/workspace/regression/tasks/${row.id}`}><b>{row.name}</b></Link> },
    { key: "environment_name", title: "环境", render: (row) => row.environment_name || "-" },
    { key: "status", title: "状态", width: "88px", render: (row) => <StatusPill status={row.status} /> },

    { key: "counts", title: "结果", render: (row) => <span className="text-muted">通过 {row.passed_count} / 失败 {row.failed_count} / 跳过 {row.skipped_count}</span> },

    { key: "created_at", title: "创建时间", render: (row) => formatTime(row.created_at) },
    { key: "finished_at", title: "完成时间", render: (row) => formatTime(row.finished_at) },
    {
      key: "actions", title: "操作",
      render: (row) => (
        <div className="automation-table-actions">
          <Link className="btn btn-sm" to={`/workspace/regression/tasks/${row.id}`}>详情</Link>
          {isRunning(row.status) ? (
            <button type="button" className="btn btn-sm" onClick={() => cancelTask(row)}>取消</button>
          ) : (
            <button type="button" className="btn btn-sm" onClick={() => retryTask(row)}>重试</button>
          )}
          <button type="button" className="btn btn-sm btn-danger" onClick={() => removeTask(row)}>删除</button>
        </div>
      ),
    },
  ];

  return (
    <PageShell
      title="回归任务"
      description="创建回归任务并查看执行结果（任务由后台 Worker 认领并并发执行）"
      actions={<button type="button" className="btn btn-primary" onClick={openCreate}>新建任务</button>}
    >
      <FilterBar>
        <select className="form-select" value={filters.environment} onChange={(e) => { setFilters({ ...filters, environment: e.target.value }); setPage(1); }}>
          <option value="">全部环境</option>
          {environments.map((env) => <option key={env.id} value={env.id}>{env.name}</option>)}
        </select>
        <select className="form-select" value={filters.status} onChange={(e) => { setFilters({ ...filters, status: e.target.value }); setPage(1); }}>
          <option value="">全部状态</option>
          <option value="pending">待执行</option>
          <option value="running">执行中</option>
          <option value="passed">通过</option>
          <option value="failed">失败</option>
          <option value="cancelled">已取消</option>
          <option value="interrupted">已中断</option>
        </select>
        <input className="form-input" placeholder="搜索任务名称" value={filters.search}
          onChange={(e) => { setFilters({ ...filters, search: e.target.value }); setPage(1); }} />
      </FilterBar>
      <DataTable columns={columns} rows={items} loading={loading} empty="暂无任务" />
      <PaginationControls total={count} page={page} pageSize={pageSize}
        onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />

      <Drawer
        title="新建回归任务"
        open={creating}
        onClose={() => setCreating(false)}
        size="compact"
        footer={(
          <>
            <button type="button" className="btn" onClick={() => setCreating(false)}>取消</button>
            <button type="button" className="btn btn-primary" disabled={saving} onClick={create}>{saving ? "创建中..." : "创建任务"}</button>
          </>
        )}
      >
        <FormRow label="环境" required full>
          <select className="form-select" value={form.environment_id}
            onChange={(e) => { setForm({ ...form, environment_id: e.target.value }); loadDataOptions(e.target.value); }}>
            <option value="">请选择环境</option>
            {environments.map((env) => <option key={env.id} value={env.id}>{env.name}</option>)}
          </select>
        </FormRow>
        <FormRow label="任务名称" full><input className="form-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="默认：环境名 + 任务" /></FormRow>
        <FormRow label="版本" full><input className="form-input" value={form.version} onChange={(e) => setForm({ ...form, version: e.target.value })} placeholder="如 v1.0（可选）" /></FormRow>
        <FormRow label="执行数据（留空=环境全部启用数据）" full>
          <select className="form-select" multiple value={form.data_ids} size={6}
            onChange={(e) => setForm({ ...form, data_ids: Array.from(e.target.selectedOptions, (o) => Number(o.value)) })}>
            {dataOptions.map((row) => <option key={row.id} value={row.id}>{row.agent}{row.is_enabled ? "" : "（已停用）"}</option>)}
          </select>
        </FormRow>

      </Drawer>
    </PageShell>
  );
}

/* ── 回归任务详情 ───────────────────────────────────────────────────────────── */

export function RegressionTaskDetailPage() {
  const { taskId } = useParams();
  const { projectId } = useProject();
  const toast = useToast();
  const [task, setTask] = useState(null);
  const [items, setItems] = useState([]);
  const [itemLoading, setItemLoading] = useState(false);
  const [selectedItem, setSelectedItem] = useState(null);
  const [itemDetailLoading, setItemDetailLoading] = useState(false);

  const loadDetail = useCallback(async () => {
    if (!projectId || !taskId) return true;
    try {
      const detail = await regressionApi.tasks.get(projectId, Number(taskId));
      const taskData = unwrapPayload(detail);
      setTask(taskData);
      return ["passed", "failed", "cancelled"].includes(taskData?.status);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载任务失败");
      return true;
    }
  }, [projectId, taskId, toast]);

  const loadItems = useCallback(async () => {
    if (!projectId || !taskId) return;
    setItemLoading(true);
    try {
      const data = await regressionApi.tasks.items(projectId, Number(taskId), { page_size: 500, include_result_data: false });
      const resultRows = getResultRows(data);
      if (resultRows) {
        const orderedRows = [...resultRows].sort((left, right) => Number(left.id || 0) - Number(right.id || 0));
        setItems(orderedRows);
      }
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载明细失败");
    } finally {
      setItemLoading(false);
    }
  }, [projectId, taskId, toast]);

  async function openItemDetail(row) {
    setSelectedItem(row);
    setItemDetailLoading(true);
    try {
      const detail = await regressionApi.tasks.item(projectId, Number(taskId), row.id);
      const itemDetail = unwrapPayload(detail);
      setSelectedItem((current) => current?.id === row.id ? { ...row, ...itemDetail } : current);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载明细日志失败");
    } finally {
      setItemDetailLoading(false);
    }
  }
  useRegressionPolling(async () => {
    const stop = await loadDetail();
    await loadItems();
    return stop;
  }, { enabled: Boolean(projectId && taskId), interval: 2000, hiddenInterval: 6000 });

  async function cancel() {
    if (!window.confirm("确认取消该任务？")) return;
    try {
      await regressionApi.tasks.cancel(projectId, Number(taskId));
      toast.show("已请求取消", { type: "success" });
      loadDetail();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "取消失败");
    }
  }

  async function retry() {
    try {
      await regressionApi.tasks.retry(projectId, Number(taskId));
      toast.show("已创建重试任务", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "重试失败");
    }
  }

  if (!task) {
    return <PageShell title="任务详情" description="" stats={[]}><div className="automation-empty">加载中...</div></PageShell>;
  }

  const itemColumns = [
    { key: "sequence", title: "序号", width: "72px", render: (_row, index) => index + 1 },
    { key: "agent", title: "智能体 / 数据", width: "180px", render: (row) => <b>{row.agent || "-"}</b> },
    { key: "api_type_display", title: "接口类型", width: "120px", render: (row) => row.api_type_display },
    { key: "verification_method_display", title: "验证方式", width: "120px", render: (row) => row.verification_method_display },
    { key: "status", title: "状态", width: "88px", render: (row) => <StatusPill status={row.status} /> },
    { key: "error_type", title: "错误类型", width: "110px", render: (row) => (row.error_type ? <span className="text-error">{row.error_type}</span> : "-") },
    { key: "error_message", title: "失败原因", width: "240px", render: (row) => <span className="automation-ellipsis" title={row.error_message}>{row.error_message || "-"}</span> },
    { key: "duration_ms", title: "耗时(ms)", width: "100px", render: (row) => row.duration_ms ?? "-" },
    {
      key: "actions", title: "结果", width: "80px",
      render: (row) => (
        <button type="button" className="btn btn-sm" onClick={() => openItemDetail(row)}>查看</button>
      ),
    },
  ];

  return (
    <PageShell
      title={task.name || "任务详情"}
      description={`执行编号 ${task.execution_no || "-"} · 环境 ${task.environment_name || "-"} · 版本 ${task.version || "-"}`}
      stats={[
        { label: "任务状态", value: <StatusPill status={task.status} /> },

        { label: "通过", value: task.passed_count },
        { label: "失败", value: task.failed_count },
        { label: "跳过", value: task.skipped_count },
      ]}
      actions={
        <>
          {isRunning(task.status) && (
            <button type="button" className="btn" onClick={cancel}>取消任务</button>
          )}
          {!isRunning(task.status) && (
            <button type="button" className="btn" onClick={retry}>重试任务</button>
          )}
          <Link className="btn" to="/workspace/regression/tasks">返回列表</Link>
        </>
      }
    >

      <DataTable columns={itemColumns} rows={items} loading={itemLoading} empty="暂无明细" tableClassName="regression-task-item-table" virtualized virtualRowHeight={48} virtualHeight={560} />
      <Drawer title={`明细日志 #${selectedItem?.id || ""}`} open={selectedItem !== null} onClose={() => { setSelectedItem(null); setItemDetailLoading(false); }} size="compact">
        <div className="regression-item-detail-drawer">
          {itemDetailLoading && <div className="text-muted" aria-live="polite">正在加载日志...</div>}
          <RegressionItemResultDetail item={selectedItem} />
        </div>
      </Drawer>
    </PageShell>
  );
}

