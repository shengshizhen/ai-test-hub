import { PIPELINE_TYPE_OPTIONS } from "../constants/pipelineTypes";

const DEFAULT_VARS = {
  "分析流程": [{ name: "input_requirement", value: "" }],
  "设计流程": [{ name: "analysis_result", value: "" }],
  "执行流程": [{ name: "design_plan", value: "" }],
  "评估流程": [{ name: "execution_report", value: "" }],
  "归档流程": [{ name: "evaluation_conclusion", value: "" }],
};

export default function PropertyPanel({ node, onUpdate, onDelete, skills = [], pipelineType = "" }) {
  if (!node) return null;

  // Start 节点 — 只读信息面板（含默认变量）
  if (node.type === "start") {
    const vars = (node.data?.variables || []).filter((v) => v.name);
    const defaultVars = vars.length > 0 ? vars : (DEFAULT_VARS[pipelineType] || []);
    return (
      <div className="property-panel">
        <div className="property-panel-header">
          <h3>🚀 起始节点</h3>
          <span className="property-panel-node-id">{node.id}</span>
        </div>
        <div className="property-field">
          <p style={{ color: "var(--muted)", fontSize: 13, lineHeight: 1.5 }}>
            流水线的起始节点。所有流程从此节点开始执行。
          </p>
        </div>
          <div className="property-field">
            <label>默认变量</label>
            {defaultVars.length === 0 ? (
              <p style={{ fontSize: 12, color: "var(--muted, #9ca3af)", margin: "4px 0" }}>
                当前流水线类型无默认变量
              </p>
            ) : (
              <div style={{ fontSize: 12, color: "var(--muted, #9ca3af)", lineHeight: 1.8 }}>
                {defaultVars.map((v) => v.name).join("、")}
                <span style={{ marginLeft: 4 }}>— 可接收上游传递的数据</span>
              </div>
            )}
          </div>
        <div className="property-field">
          <p style={{ fontSize: 12, color: "var(--muted)" }}>
            提示：拖拽右侧端口连接到下一个节点。
          </p>
        </div>
      </div>
    );
  }

  // End 节点 — 只读信息面板
  if (node.type === "end") {
    return (
      <div className="property-panel">
        <div className="property-panel-header">
          <h3>🏁 结束节点</h3>
          <span className="property-panel-node-id">{node.id}</span>
        </div>
        <div className="property-field">
          <p style={{ color: "var(--muted)", fontSize: 13, lineHeight: 1.5 }}>
            流水线的结束节点。执行完成后汇总输出结果。
          </p>
        </div>
        <div className="property-field">
          <p style={{ fontSize: 12, color: "var(--muted)" }}>
            提示：拖拽左侧端口连接上一个节点。
          </p>
        </div>
      </div>
    );
  }

  const data = node.data || {};

  function patch(field, value) {
    onUpdate?.(node.id, { data: { ...data, [field]: value } });
  }

  return (
    <div className="property-panel">
      <div className="property-panel-header">
        <h3>节点属性</h3>
        <span className="property-panel-node-id">{node.id}</span>
      </div>

      <div className="property-field">
        <label htmlFor={`node-pipeline-type-${node.id}`}>流程类型</label>
        <select
          id={`node-pipeline-type-${node.id}`}
          value={data.pipeline_type || ""}
          onChange={(event) => patch("pipeline_type", event.target.value)}
        >
          <option value="">请选择流程类型</option>
          {PIPELINE_TYPE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>
      {/* Skill 下拉 */}
      <div className="property-field">
        <label>绑定技能</label>
        <select
          value={data.skill || ""}
          onChange={(e) => patch("skill", e.target.value)}
        >
          <option value="">-- 无 --</option>
          {skills.map((s) => (
            <option key={s.name} value={s.name}>{s.name}</option>
          ))}
        </select>
      </div>

      {/* Label */}
      <div className="property-field">
        <label>标签</label>
        <input
          type="text"
          value={data.label || ""}
          onChange={(e) => patch("label", e.target.value)}
          placeholder="节点显示名称"
        />
      </div>

      {/* Description */}
      <div className="property-field">
        <label>描述</label>
        <textarea
          value={data.description || ""}
          onChange={(e) => patch("description", e.target.value)}
          placeholder="阶段目标描述"
          rows={3}
        />
      </div>

      {/* Timeout */}
      <div className="property-field">
        <label>超时（分钟）</label>
        <input
          type="number"
          value={data.timeout_minutes ?? ""}
          onChange={(e) => patch("timeout_minutes", e.target.value ? Number(e.target.value) : null)}
          min={1}
          placeholder="不限制"
        />
      </div>

      {/* Delete */}
      <div className="property-field">
        <button
          className="btn btn-danger"
          onClick={() => onDelete?.(node.id)}
          style={{ width: "100%" }}
        >
          删除节点
        </button>
      </div>
    </div>
  );
}
