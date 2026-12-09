// 回归测试模块运维页面（Phase 4）：Worker 状态、定时调度、失败告警。
import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../../api.js";
import { regressionApi } from "../../../api/regression.js";
import { useToast } from "../../../components/Toast.jsx";
import { useProject } from "../../../context/ProjectContext.jsx";
import PageShell from "./shared/RegressionPageShell.jsx";
import { RegressionDrawer as Drawer, RegressionFormRow as FormRow } from "./shared/RegressionPrimitives.jsx";
import StatusPill from "./shared/RegressionStatus.jsx";
import DataTable from "./shared/RegressionTable.jsx";
import { formatRegressionTime as formatTime } from "./shared/regressionFormat.js";
import { useRegressionConfirm } from "./shared/useRegressionConfirm.jsx";

export function RegressionOperationsPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const [worker, setWorker] = useState(null);
  const [schedules, setSchedules] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [environments, setEnvironments] = useState([]);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ environment_id: "", name: "", cron: "0 2 * * *" });
  const [saving, setSaving] = useState(false);
  const { node: confirmNode, request: requestConfirm, close: closeConfirm } = useRegressionConfirm();

  const refresh = useCallback(async () => {
    if (!projectId) return;
    try {
      const [w, s, a, e] = await Promise.all([
        regressionApi.worker.status(projectId),
        regressionApi.schedules.list(projectId),
        regressionApi.alerts.list(projectId, { page_size: 50 }),
        regressionApi.environments.list(projectId, { page_size: 100 }),
      ]);
      setWorker(w);
      setSchedules(s || []);
      setAlerts(a.results || []);
      setEnvironments(e.results || []);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载运维信息失败");
    }
  }, [projectId, toast]);

  useEffect(() => { refresh(); }, [refresh]);

  async function create() {
    if (!Number(form.environment_id)) { toast.show("请选择环境"); return; }
    setSaving(true);
    try {
      await regressionApi.schedules.create(projectId, {
        environment_id: Number(form.environment_id),
        name: form.name || "",
        cron: form.cron,
        data_ids: [],
      });
      toast.show("调度已创建", { type: "success" });
      setCreating(false);
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  }

  async function toggleSchedule(row) {
    try {
      await regressionApi.schedules.update(projectId, row.id, { is_enabled: !row.is_enabled });
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "操作失败");
    }
  }

  function removeSchedule(row) {
    requestConfirm({
      title: "删除调度",
      message: `确认删除调度「${row.name}」？删除后不再自动执行。`,
      danger: true,
      confirmText: "删除",
      onConfirm: async () => {
        try {
          await regressionApi.schedules.remove(projectId, row.id);
          toast.show("已删除", { type: "success" });
          closeConfirm();
          refresh();
        } catch (error) {
          toast.show(error instanceof ApiError ? error.message : "删除失败");
        }
      },
    });
  }

  async function markRead(alert) {
    try {
      await regressionApi.alerts.read(projectId, alert.id);
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "操作失败");
    }
  }

  const scheduleColumns = [
    { key: "name", title: "名称", render: (row) => <b>{row.name}</b> },
    { key: "environment_name", title: "环境", render: (row) => row.environment_name || "-" },
    { key: "cron", title: "Cron", render: (row) => <code>{row.cron}</code> },
    { key: "is_enabled", title: "状态", render: (row) => <StatusPill status={row.is_enabled ? "enabled" : "disabled"} /> },
    { key: "next_run_at", title: "下次执行", render: (row) => formatTime(row.next_run_at) },
    { key: "last_run_at", title: "上次执行", render: (row) => formatTime(row.last_run_at) },
    {
      key: "actions", title: "操作",
      render: (row) => (
        <div className="automation-table-actions">
          <button type="button" className="btn btn-sm" onClick={() => toggleSchedule(row)}>{row.is_enabled ? "停用" : "启用"}</button>
          <button type="button" className="btn btn-sm btn-danger" onClick={() => removeSchedule(row)}>删除</button>
        </div>
      ),
    },
  ];

  const alertColumns = [
    { key: "id", title: "#", render: (row) => row.id },
    { key: "title", title: "标题", render: (row) => <b>{row.title}</b> },
    { key: "severity", title: "级别", render: (row) => <StatusPill status={row.severity === "error" ? "failed" : row.severity} /> },
    { key: "task_id", title: "任务", render: (row) => row.task_id ? `#${row.task_id}` : "-" },
    { key: "message", title: "内容", render: (row) => <span className="automation-ellipsis" title={row.message}>{row.message || "-"}</span> },
    { key: "created_at", title: "时间", render: (row) => formatTime(row.created_at) },
    { key: "actions", title: "操作", render: (row) => (row.read ? <span className="text-muted">已读</span> : <button type="button" className="btn btn-sm" onClick={() => markRead(row)}>标记已读</button>) },
  ];

  return (
    <PageShell
      title="回归运维"
      description="Worker 运行状态、定时调度与失败告警（Phase 4 生产强化）"
      actions={<button type="button" className="btn btn-primary" onClick={() => setCreating(true)}>新建调度</button>}
    >
      <div className="automation-card">
        <div className="automation-page-header"><div><h3>Worker 状态</h3></div></div>
        <div className="automation-form-row"><span>在线状态</span><StatusPill status={worker?.online ? "ok" : "offline"} /></div>
        <div className="automation-form-row"><span>Worker</span><span>{worker?.worker_id ? `${worker.worker_id}（${worker.status}）` : "未运行"}</span></div>
        <div className="automation-form-row"><span>当前任务</span><span>{worker?.current_task_id ? `#${worker.current_task_id}` : "-"}</span></div>
        <div className="automation-form-row"><span>队列</span><span className="text-muted">待执行 {worker?.pending_tasks ?? 0} · 执行中 {worker?.running_tasks ?? 0}</span></div>
        <div className="automation-form-row"><span>最近心跳</span><span className="text-muted">{formatTime(worker?.heartbeat_at)}</span></div>
      </div>

      <div className="automation-card">
        <div className="automation-page-header"><div><h3>定时调度</h3></div></div>
        <DataTable columns={scheduleColumns} rows={schedules} loading={false} empty="暂无调度" />
      </div>

      <div className="automation-card">
        <div className="automation-page-header"><div><h3>失败告警</h3></div></div>
        <DataTable columns={alertColumns} rows={alerts} loading={false} empty="暂无告警" />
      </div>

      <Drawer title="新建定时调度" open={creating} onClose={() => setCreating(false)}>
        <FormRow label="环境" required full>
          <select className="form-select" value={form.environment_id} onChange={(e) => setForm({ ...form, environment_id: e.target.value })}>
            <option value="">请选择环境</option>
            {environments.map((env) => <option key={env.id} value={env.id}>{env.name}</option>)}
          </select>
        </FormRow>
        <FormRow label="名称" full><input className="form-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></FormRow>
        <FormRow label="Cron 表达式" required full>
          <input className="form-input" placeholder="如 0 2 * * *（每天 02:00）" value={form.cron} onChange={(e) => setForm({ ...form, cron: e.target.value })} />
        </FormRow>
        <div className="automation-drawer-footer">
          <button type="button" className="btn" onClick={() => setCreating(false)}>取消</button>
          <button type="button" className="btn btn-primary" disabled={saving} onClick={create}>{saving ? "创建中..." : "创建"}</button>
        </div>
      </Drawer>
      {confirmNode}
    </PageShell>
  );
}
