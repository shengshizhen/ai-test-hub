const STAGE_LABELS = {
  analyze:  { label: "分析", icon: "🔍" },
  design:   { label: "设计", icon: "📐" },
  execute:  { label: "执行", icon: "▶" },
  evaluate: { label: "评估", icon: "📊" },
  archive:  { label: "归档", icon: "📄" },
};

function formatDate(d) {
  if (!d) return "-";
  const dt = new Date(d);
  return dt.toLocaleDateString("zh-CN", {
    year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit",
  });
}

function formatDuration(start, end) {
  if (!start) return "-";
  const s = new Date(start);
  const e = end ? new Date(end) : new Date();
  const ms = e - s;
  if (ms < 0) return "0s";
  const sec = Math.floor(ms / 1000);
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m`;
  return `${sec}s`;
}

export default function StageSummary({ stage }) {
  const meta = STAGE_LABELS[stage.stage_name] || { label: stage.stage_name, icon: "✅" };
  const artifacts = stage.artifacts || {};

  return (
    <div className="stage-summary">
      <div className="stage-summary-header">
        <span style={{ fontSize: 28 }}>{meta.icon}</span>
        <div>
          <h3 style={{ margin: 0 }}>{meta.label}阶段 — 已完成</h3>
        </div>
      </div>

      <div className="stage-summary-meta">
        <div><span>开始：</span>{formatDate(stage.started_at)}</div>
        <div><span>结束：</span>{formatDate(stage.finished_at)}</div>
        <div><span>耗时：</span>{formatDuration(stage.started_at, stage.finished_at)}</div>
      </div>

      {Object.keys(artifacts).length > 0 && (
        <div className="stage-summary-artifacts">
          <h4>产物列表</h4>
          <ul>
            {Object.entries(artifacts).map(([key, value]) => (
              <li key={key}>
                <strong>{key}</strong>
                <span className="hint">
                  {typeof value === "string" ? value.substring(0, 80) + (value.length > 80 ? "..." : "") : JSON.stringify(value).substring(0, 80)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
