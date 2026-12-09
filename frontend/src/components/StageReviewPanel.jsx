import { useState } from "react";

export default function StageReviewPanel({ stage, onComplete, onReject }) {
  const [acting, setActing] = useState(false);
  const [previewFile, setPreviewFile] = useState(null);
  const artifacts = stage.artifacts || {};
  const fileNames = Object.keys(artifacts);

  async function handleComplete() {
    setActing(true);
    try { await onComplete(stage.stage_name); } finally { setActing(false); }
  }

  async function handleReject() {
    setActing(true);
    try { await onReject(stage.stage_name); } finally { setActing(false); }
  }

  return (
    <div className="stage-review-panel">
      <h3 style={{ margin: "0 0 16px" }}>阶段产物审核</h3>

      {fileNames.length === 0 ? (
        <div className="hint" style={{ textAlign: "center", padding: 32 }}>
          暂无可审核的产物
        </div>
      ) : (
        <div className="review-artifact-list">
          {fileNames.map((key) => (
            <div
              key={key}
              className={`review-artifact-item ${previewFile === key ? "expanded" : ""}`}
              onClick={() => setPreviewFile(previewFile === key ? null : key)}
            >
              <div className="review-artifact-name">
                <span>{/\.md$/i.test(key) ? "📄" : /\.csv$/i.test(key) ? "📊" : /\.json$/i.test(key) ? "📋" : "📎"}</span>
                <span>{key}</span>
              </div>
              {previewFile === key && (
                <pre className="review-artifact-preview">
                  {typeof artifacts[key] === "string"
                    ? artifacts[key].substring(0, 2000)
                    : JSON.stringify(artifacts[key], null, 2).substring(0, 2000)}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="review-actions">
        <button
          className="btn btn-outline"
          onClick={handleReject}
          disabled={acting}
        >
          ↩ 继续修改
        </button>
        <button
          className="btn btn-primary"
          onClick={handleComplete}
          disabled={acting}
        >
          ✅ 阶段完成
        </button>
      </div>
    </div>
  );
}
