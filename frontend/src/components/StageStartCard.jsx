import { useState } from "react";

const STAGE_LABELS = {
  analyze:  { label: "分析", icon: "\u{1F50D}", color: "#06b6d4" },
  design:   { label: "设计", icon: "\u{1F4D0}", color: "#3b82f6" },
  execute:  { label: "执行", icon: "▶", color: "#10b981" },
  evaluate: { label: "评估", icon: "\u{1F4CA}", color: "#6366f1" },
  archive:  { label: "归档", icon: "\u{1F4C4}", color: "#ef4444" },
};

const STAGE_NODE_MAP = {
  analyze:  ["requirement-analysis", "code-analysis"],
  design:   ["plan-design", "case-design"],
  execute:  ["test-execution", "regression-test"],
  evaluate: ["defect-submit"],
  archive:  ["report-gen"],
};

export default function StageStartCard({ stage, graph, onStart }) {
  const meta = STAGE_LABELS[stage.stage_name] || { label: stage.stage_name, icon: "❓", color: "#6b7280" };
  const subSteps = (graph?.nodes || []).filter((n) =>
    (STAGE_NODE_MAP[stage.stage_name] || []).includes(n.type)
  );

  const [starting, setStarting] = useState(false);

  async function handleStart() {
    setStarting(true);
    try {
      await onStart(stage.stage_name);
    } finally {
      setStarting(false);
    }
  }

  return (
    <div className="stage-start-card">
      <div className="stage-start-header">
        <span style={{ fontSize: 28 }}>{meta.icon}</span>
        <div>
          <h3 style={{ margin: 0 }}>{meta.label}阶段</h3>
          <p className="stage-start-desc">
            {subSteps.length > 0
              ? `包含 ${subSteps.length} 个子步骤`
              : "等待启动"}
          </p>
        </div>
      </div>

      {subSteps.length > 0 && (
        <div className="stage-start-substeps">
          {subSteps.map((node) => (
            <div key={node.id} className="stage-start-substep-item">
              <span className="stage-start-substep-dot" />
              <span>{node.data?.label || node.type}</span>
              {node.data?.skill && (
                <span className="skill-badge" style={{ marginLeft: "auto" }}>
                  {"\u{1F9E9}"} {node.data.skill}
                </span>
              )}
              {node.data?.description && (
                <p style={{ fontSize: 11, color: "var(--muted)", margin: "2px 0 0", gridColumn: "2" }}>
                  {node.data.description}
                </p>
              )}
            </div>
          ))}
        </div>
      )}

      <button
        className="btn btn-primary"
        onClick={handleStart}
        disabled={starting}
        style={{ width: "100%", marginTop: 16 }}
      >
        {starting ? "启动中..." : "▶ 开始此阶段"}
      </button>
    </div>
  );
}
