const STATUS_COLORS = {
  success: { bg: "var(--success-bg)", text: "var(--success)" },
  warning: { bg: "var(--warning-bg)", text: "var(--warning)" },
  error: { bg: "var(--error-bg)", text: "var(--error)" },
  info: { bg: "var(--info-bg)", text: "var(--info)" },
  pending: { bg: "var(--pending-bg)", text: "var(--pending)" },
  archived: { bg: "var(--archived-bg)", text: "var(--archived)" },
};

const STATUS_ALIASES = {
  running: "info",
  ready_to_archive: "warning",
  done: "success",
  failed: "error",
  pass: "success",
  fail: "error",
  error: "error",
  // Project statuses
  active: "success",
  draft: "pending",
  // Chinese requirement priorities
  "高": "error",
  "中": "warning",
  "低": "info",
  // Chinese requirement statuses
  "待处理": "pending",
  "测试中": "info",
  "已完成": "success",
  "功能需求": "info",
  "接口需求": "warning",
  "未配置": "pending",
  "待执行": "pending",
  "执行中": "info",
  "失败": "error",
  // Skills valid/invalid
  "可用": "success",
  "不合规": "warning",
  // Config default badge
  "默认": "success",
};

const DISPLAY_LABELS = {
  running: "运行中",
  ready_to_archive: "待归档",
  done: "已完成",
  failed: "失败",
  pass: "通过",
  fail: "失败",
  error: "错误",
  pending: "等待中",
  active: "进行中",
  draft: "草稿",
  archived: "已归档",
};

export default function StatusBadge({ status }) {
  const resolved = STATUS_ALIASES[status] || status;
  const colors = STATUS_COLORS[resolved] || {
    bg: "var(--pending-bg)",
    text: "var(--pending)",
  };

  return (
    <span
      className="status-badge-revamp"
      style={{ background: colors.bg, color: colors.text }}
    >
      {DISPLAY_LABELS[status] || status}
    </span>
  );
}
