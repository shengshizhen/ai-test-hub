import { useState } from "react";
import { PIPELINE_TYPE_OPTIONS } from "../constants/pipelineTypes";
import { createCustomNodeTypeId } from "../utils/pipelineNodes";

const EMOJI_OPTIONS = ["🔍", "🧪", "🔌", "📜", "🌐", "📄", "📋", "📐", "📊", "▶", "🔄", "🐛", "🔒", "⚡", "🎯"];
const COLOR_OPTIONS = [
  "#8b5cf6", "#3b82f6", "#6366f1", "#06b6d4", "#10b981",
  "#f97316", "#f59e0b", "#ef4444", "#6b7280",
];

/**
 * NodePalette — draggable node type sidebar + "新建节点类型" button.
 *
 * Props:
 *   nodeTypes: [{id, name, icon, color}]
 *   onAddCustomType(typeDef) — called when user creates custom type
 */
export default function NodePalette({
  nodeTypes = [],
  onAddCustomType,
  onDeleteCustomType,
  allowCustomTypeCreation = false,
}) {
  const [showModal, setShowModal] = useState(false);
  const [ntName, setNtName] = useState("");
  const [ntIcon, setNtIcon] = useState("🔍");
  const [ntColor, setNtColor] = useState("#8b5cf6");
  const [ntPipelineType, setNtPipelineType] = useState("");
  const [validationError, setValidationError] = useState("");

  function openModal() {
    setNtName("");
    setNtIcon("🔍");
    setNtColor("#8b5cf6");
    setNtPipelineType("");
    setValidationError("");
    setShowModal(true);
  }

  function closeModal() {
    setShowModal(false);
  }

  function handleCreate() {
    const name = ntName.trim();
    if (!name) return;
    if (!ntPipelineType) {
      setValidationError("请选择流程类型");
      return;
    }
    const id = createCustomNodeTypeId(name);
    const typeDef = {
      id,
      name,
      icon: ntIcon,
      color: ntColor,
      pipeline_type: ntPipelineType,
    };
    if (onAddCustomType) {
      onAddCustomType(typeDef);
    }
    closeModal();
  }

  function handleDragStart(e, typeId) {
    e.dataTransfer.setData("text/plain", typeId);
    e.dataTransfer.effectAllowed = "copy";
  }

  return (
    <>
      <div className="workflow-palette">
        <h4>📋 节点类型</h4>
        {nodeTypes.map((t) => {
          const isCustom = t.id.startsWith("custom-");
          return (
            <div
              key={t.id}
              className="palette-item"
              draggable="true"
              onDragStart={(e) => handleDragStart(e, t.id)}
            >
              <div className="palette-dot" style={{ background: t.color }} />
              <span style={{ flex: 1 }}>{t.icon} {t.name}</span>
              {isCustom && (
                <button
                  className="palette-delete"
                  onClick={(e) => { e.stopPropagation(); onDeleteCustomType?.(t.id); }}
                  title="删除此节点类型"
                >
                  ×
                </button>
              )}
            </div>
          );
        })}
        {allowCustomTypeCreation && (
          <div
            className="palette-item"
            style={{
              borderStyle: "dashed",
              justifyContent: "center",
              color: "var(--muted, #9ca3af)",
            }}
            onClick={openModal}
          >
            + 新建节点类型
          </div>
        )}
      </div>

      {/* New node type modal */}
      {allowCustomTypeCreation && showModal && (
        <div className="modal-mask show" onClick={closeModal}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>新建节点类型</h3>
              <button className="modal-close" onClick={closeModal}>
                ×
              </button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>
                  节点名称 <span className="required">*</span>
                </label>
                <input
                  className="form-input"
                  placeholder="输入节点名称"
                  value={ntName}
                  onChange={(e) => setNtName(e.target.value)}
                  autoFocus
                  onKeyDown={(e) => {
                    if (e.key === "Enter") handleCreate();
                  }}
                />
              </div>
              <div className="form-group">
                <label htmlFor="node-pipeline-type">
                  流程类型 <span className="required">*</span>
                </label>
                <select
                  id="node-pipeline-type"
                  className="form-input"
                  value={ntPipelineType}
                  onChange={(event) => {
                    setNtPipelineType(event.target.value);
                    setValidationError("");
                  }}
                >
                  <option value="">请选择流程类型</option>
                  {PIPELINE_TYPE_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
                {validationError && <div className="inline-error">{validationError}</div>}
              </div>
              <div className="form-group">
                <label>图标</label>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {EMOJI_OPTIONS.map((emoji) => (
                    <button
                      key={emoji}
                      type="button"
                      onClick={() => setNtIcon(emoji)}
                      style={{
                        width: 32,
                        height: 32,
                        fontSize: 16,
                        border:
                          ntIcon === emoji
                            ? "2px solid var(--primary, #7c3aed)"
                            : "1px solid var(--border, #e5e7eb)",
                        borderRadius: 6,
                        background: ntIcon === emoji ? "#f5f3ff" : "#fff",
                        cursor: "pointer",
                      }}
                    >
                      {emoji}
                    </button>
                  ))}
                </div>
              </div>
              <div className="form-group">
                <label>颜色</label>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {COLOR_OPTIONS.map((c) => (
                    <button
                      key={c}
                      type="button"
                      onClick={() => setNtColor(c)}
                      style={{
                        width: 28,
                        height: 28,
                        background: c,
                        border:
                          ntColor === c
                            ? "3px solid var(--text, #1f2937)"
                            : "1px solid var(--border, #e5e7eb)",
                        borderRadius: 6,
                        cursor: "pointer",
                      }}
                    />
                  ))}
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-outline" onClick={closeModal}>
                取消
              </button>
              <button
                className="btn btn-primary"
                onClick={handleCreate}
                disabled={!ntName.trim()}
              >
                创建
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
