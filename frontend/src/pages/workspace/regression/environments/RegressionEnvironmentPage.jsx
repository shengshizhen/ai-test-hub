import { useState } from "react";
import { ApiError } from "../../../../api.js";
import { regressionApi } from "../../../../api/regression.js";
import PaginationControls from "../../../../components/Pagination.jsx";
import { useToast } from "../../../../components/Toast.jsx";
import { useProject } from "../../../../context/ProjectContext.jsx";
import useRegressionList from "../hooks/useRegressionList.js";
import RegressionFilters from "../shared/RegressionFilters.jsx";
import RegressionPageShell from "../shared/RegressionPageShell.jsx";
import { RegressionFormRow as FormRow, RegressionModal as Modal } from "../shared/RegressionPrimitives.jsx";
import RegressionStatus from "../shared/RegressionStatus.jsx";
import RegressionTable from "../shared/RegressionTable.jsx";
import { formatRegressionTime as formatTime } from "../shared/regressionFormat.js";
import { useRegressionConfirm } from "../shared/useRegressionConfirm.jsx";

const EMPTY_ENVIRONMENT = {
  name: "",
  http_address: "",
  ws_address: "",
  description: "",
};

export default function RegressionEnvironmentPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ ...EMPTY_ENVIRONMENT });
  const [saving, setSaving] = useState(false);
  const [checking, setChecking] = useState({});
  const { node: confirmNode, request: requestConfirm, close: closeConfirm } = useRegressionConfirm();

  const { items, count, loading, refresh } = useRegressionList(
    ({ signal }) => regressionApi.environments.list(
      projectId,
      { search, page, page_size: pageSize },
      { signal },
    ),
    [projectId, search, page, pageSize],
    {
      onError: (error) => toast.show(error instanceof ApiError ? error.message : "加载失败"),
    },
  );

  function openCreate() {
    setEditing("new");
    setForm({ ...EMPTY_ENVIRONMENT });
  }

  function openEdit(row) {
    setEditing(row);
    setForm({
      name: row.name,
      http_address: row.http_address || "",
      ws_address: row.ws_address || "",
      description: row.description || "",
    });
  }

  async function save() {
    if (!form.name.trim()) {
      toast.show("环境名称必填");
      return;
    }
    setSaving(true);
    try {
      if (editing === "new") {
        await regressionApi.environments.create(projectId, form);
        toast.show("创建成功", { type: "success" });
      } else {
        await regressionApi.environments.update(projectId, editing.id, form);
        toast.show("保存成功", { type: "success" });
      }
      setEditing(null);
      await refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  function remove(row) {
    requestConfirm({
      title: "删除环境",
      message: `确认删除环境「${row.name}」？环境下的回归数据将无法使用。`,
      danger: true,
      confirmText: "删除",
      onConfirm: async () => {
        try {
          await regressionApi.environments.remove(projectId, row.id);
          toast.show("已删除", { type: "success" });
          closeConfirm();
          await refresh();
        } catch (error) {
          toast.show(error instanceof ApiError ? error.message : "删除失败");
        }
      },
    });
  }

  async function check(row) {
    setChecking((current) => ({ ...current, [row.id]: true }));
    try {
      const result = await regressionApi.environments.check(projectId, row.id);
      toast.show(`连接检查：${result.message}`, {
        type: result.status === "ok" ? "success" : "error",
      });
      await refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "连接检查失败");
    } finally {
      setChecking((current) => ({ ...current, [row.id]: false }));
    }
  }

  const columns = [
    { key: "name", title: "环境名称", render: (row) => <b>{row.name}</b> },
    { key: "http_address", title: "HTTP 地址", render: (row) => <span className="automation-ellipsis" title={row.http_address}>{row.http_address || "-"}</span> },
    { key: "ws_address", title: "WS 地址", render: (row) => <span className="automation-ellipsis" title={row.ws_address}>{row.ws_address || "-"}</span> },
    { key: "last_check_status", title: "连接状态", render: (row) => <RegressionStatus status={row.last_check_status || ""} /> },
    { key: "updated_at", title: "更新时间", render: (row) => formatTime(row.updated_at) },
    {
      key: "actions",
      title: "操作",
      sticky: "right",
      render: (row) => (
        <div className="automation-table-actions">
          <button type="button" className="btn btn-sm" onClick={() => openEdit(row)}>编辑</button>
          <button type="button" className="btn btn-sm" disabled={Boolean(checking[row.id])} onClick={() => check(row)}>
            {checking[row.id] ? "检查中..." : "测试连接"}
          </button>
          <button type="button" className="btn btn-sm btn-danger" onClick={() => remove(row)}>删除</button>
        </div>
      ),
    },
  ];

  return (
    <RegressionPageShell
      title="回归环境"
      description="管理百工回归环境的 HTTP / WS 地址"
      stats={[]}
      actions={<button type="button" className="btn btn-primary" onClick={openCreate}>新建环境</button>}
    >
      <div className="automation-table-card regression-table-card">
        <RegressionFilters>
          <input
            className="form-input"
            placeholder="搜索名称 / 地址"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }}
          />
        </RegressionFilters>
        <RegressionTable columns={columns} rows={items} loading={loading} />
        <PaginationControls
          total={count}
          page={page}
          pageSize={pageSize}
          onPageChange={setPage}
          onPageSizeChange={(size) => {
            setPageSize(size);
            setPage(1);
          }}
        />
      </div>

      <Modal
        title={editing === "new" ? "新建环境" : "编辑环境"}
        open={editing !== null}
        onClose={() => setEditing(null)}
        size="compact"
        footer={(
          <>
            <button type="button" className="btn" onClick={() => setEditing(null)}>取消</button>
            <button type="button" className="btn btn-primary" disabled={saving} onClick={save}>
              {saving ? "保存中..." : "保存"}
            </button>
          </>
        )}
      >
        <div className="automation-form-grid automation-environment-form">
          <FormRow label="环境名称" required full>
            <input className="form-input" placeholder="请输入环境名称" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} />
          </FormRow>
          <FormRow label="HTTP 地址" full>
            <input className="form-input" placeholder="请输入 HTTP 地址，如 https://api.example.com" value={form.http_address} onChange={(event) => setForm({ ...form, http_address: event.target.value })} />
          </FormRow>
          <FormRow label="WS 地址" full>
            <input className="form-input" placeholder="请输入 WS 地址或域名，如 wss://example.com" value={form.ws_address} onChange={(event) => setForm({ ...form, ws_address: event.target.value })} />
          </FormRow>
          <FormRow label="描述" full>
            <textarea className="form-input automation-environment-description" rows={3} placeholder="请输入环境描述（可选）" value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} />
          </FormRow>
        </div>
      </Modal>
      {confirmNode}
    </RegressionPageShell>
  );
}
