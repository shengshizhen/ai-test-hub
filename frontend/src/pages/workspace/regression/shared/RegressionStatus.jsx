const STATUS_TEXT = {
  pending: "待执行",
  running: "执行中",
  execution_running: "执行中",
  parsing: "解析中",
  passed: "通过",
  failed: "失败",
  cancelling: "正在取消",
  cancelled: "已取消",
  interrupted: "已中断",
  ok: "正常",
  enabled: "已启用",
  disabled: "已停用",
  online: "在线",
  offline: "离线",
  done: "完成",
  draft: "草稿",
  error: "错误",
};

export function regressionStatusText(status) {
  return STATUS_TEXT[status] || status || "-";
}

export function regressionStatusClass(status) {
  if (["passed", "ok", "enabled", "online", "done"].includes(status)) return "enabled";
  if (["failed", "disabled", "error", "offline"].includes(status)) return "error";
  if (["running", "execution_running", "parsing", "pending"].includes(status)) return "testing";
  return "draft";
}

export default function RegressionStatus({ status, label }) {
  return (
    <span className={`status ${regressionStatusClass(status)} ${status || ""}`}>
      <span className="status-dot" />
      {label || regressionStatusText(status)}
    </span>
  );
}
