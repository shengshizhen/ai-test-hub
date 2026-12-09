import { useCallback, useEffect, useState } from "react";
import { ApiError, requirementsApi } from "../api.js";
import MarkdownReport from "./MarkdownReport.jsx";

const GROUPS = [["report", "节点产物"]];

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export default function NodeDocuments({ pid, rid, runId, node, refreshKey = 0, onError, compact = false }) {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [preview, setPreview] = useState(null);
  const isBusinessNode = node && node.node_id !== "__start__" && node.node_id !== "__end__";
  const load = useCallback(async () => {
    if (!isBusinessNode) return setDocuments([]);
    setLoading(true);
    try { setDocuments(await requirementsApi.listWorkflowNodeDocuments(pid, rid, runId, node.node_id)); }
    catch (error) { onError?.(error instanceof ApiError ? error.message : "加载关联文档失败"); }
    finally { setLoading(false); }
  }, [isBusinessNode, node?.node_id, onError, pid, rid, runId]);
  useEffect(() => { load(); }, [load, refreshKey]);
  const openPreview = async (document) => {
    if (document.legacy_content != null) return setPreview({ filename: document.filename, content: document.legacy_content });
    try { setPreview(await requirementsApi.previewWorkflowNodeDocument(pid, rid, runId, node.node_id, document.id)); }
    catch (error) { onError?.(error instanceof ApiError ? error.message : "该文档暂不支持在线预览"); }
  };
  const download = async (document) => {
    if (document.legacy_content != null) return triggerDownload(new Blob([document.legacy_content], { type: "text/markdown;charset=utf-8" }), document.filename);
    try { const result = await requirementsApi.downloadWorkflowNodeDocument(pid, rid, runId, node.node_id, document.id); triggerDownload(result.blob, result.filename); }
    catch (error) { onError?.(error instanceof ApiError ? error.message : "下载关联文档失败"); }
  };
  if (!isBusinessNode) return null;
  return <details className={`workflow-node-documents ${compact ? "is-compact" : ""}`} aria-label="关联文档">
    <summary>关联文档{documents.length ? ` (${documents.length})` : ""}</summary>
    {loading && <p className="hint">加载关联文档中…</p>}
    {!loading && GROUPS.map(([category, title]) => {
      const items = documents.filter((item) => item.category === category);
      return <div className="workflow-document-group" key={category}><strong>{title}</strong>
        {items.length === 0 ? <span className="hint">暂无</span> : items.map((item) => <div className="workflow-document-item" key={item.id ?? `${item.category}-${item.filename}`}><span title={item.filename}>{item.filename}</span><div><button type="button" className="btn btn-sm" onClick={() => openPreview(item)}>查看</button><button type="button" className="btn btn-sm" onClick={() => download(item)}>下载</button></div></div>)}
      </div>;
    })}
    {preview && <div className="modal-mask" onClick={() => setPreview(null)}><div className="modal workflow-document-preview" onClick={(event) => event.stopPropagation()}><header><h3>{preview.filename}</h3><button type="button" className="btn btn-sm" onClick={() => setPreview(null)} aria-label="关闭">&#10005;</button></header><div className="body"><MarkdownReport content={preview.content} /></div></div></div>}
  </details>;
}
