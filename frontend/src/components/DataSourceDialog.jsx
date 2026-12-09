import { useEffect, useState } from "react";

export default function DataSourceDialog({ node, open, busy, onClose, onConfirm }) {
  const [selected, setSelected] = useState([]);

  useEffect(() => {
    if (open && node) setSelected(node.source_refs?.length ? node.source_refs : ["original"]);
  }, [open, node]);

  if (!open || !node) return null;
  const toggle = (ref) => {
    setSelected((current) => current.includes(ref)
      ? current.filter((item) => item !== ref)
      : [...current, ref]);
  };

  return (
    <div className="modal-mask" onClick={onClose}>
      <div className="modal" onClick={(event) => event.stopPropagation()} style={{ width: 520 }}>
        <header>
          <h3>选择“{node.node_name}”的数据来源</h3>
          <button className="btn btn-sm" onClick={onClose} aria-label="关闭">&#10005;</button>
        </header>
        <div className="body">
          <p className="hint">可多选原始文件和所有已通过前序节点的产出文档。</p>
          <div className="workflow-source-list">
            {node.available_sources.map((source) => (
              <details key={source.ref} className="workflow-source-group" open>
                <summary>
                  <label className="workflow-source-option" onClick={(event) => event.stopPropagation()}>
                <input
                  type="checkbox"
                  checked={selected.includes(source.ref)}
                  onChange={() => toggle(source.ref)}
                />
                <span className="workflow-source-tree">
                  <strong>{source.label}{source.ref !== "original" ? " · 节点内容" : ""}</strong>
                </span>
              </label>
                </summary>
                {source.documents?.map((document) => document.ref && (
                  <label key={document.ref} className="workflow-source-option workflow-source-document">
                    <input
                      type="checkbox"
                      checked={selected.includes(document.ref)}
                      onChange={() => toggle(document.ref)}
                    />
                    <span className="workflow-source-tree"><small>{document.filename}</small></span>
                  </label>
                ))}
              </details>
            ))}
          </div>
          <div className="toolbar workflow-dialog-actions">
            <button className="btn" onClick={onClose}>取消</button>
            <button
              className="btn btn-primary"
              disabled={selected.length === 0 || busy}
              onClick={() => onConfirm(selected)}
            >
              {busy ? "启动中…" : "确认并执行"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
