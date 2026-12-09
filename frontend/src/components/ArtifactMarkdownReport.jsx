import { useCallback, useEffect, useState } from "react";
import { ApiError, requirementsApi } from "../api.js";
import MarkdownReport from "./MarkdownReport.jsx";

function isPreviewableMarkdown(document) {
  const filename = document?.filename || "";
  return /\.(md|markdown|txt)$/i.test(filename);
}

function pickPreferredReportDocument(documents) {
  const reportDocuments = documents.filter((item) => item.category === "report" && isPreviewableMarkdown(item));
  return (
    reportDocuments.find((item) => /采纳率分析报告|adoption/i.test(item.filename || "")) ||
    reportDocuments.find((item) => item.filename !== "报告.md") ||
    null
  );
}

export default function ArtifactMarkdownReport({
  pid,
  rid,
  runId,
  node,
  fallbackContent,
  onLoaded,
  onError,
  api = requirementsApi,
}) {
  const [content, setContent] = useState(fallbackContent || "");
  const [filename, setFilename] = useState("");
  const [loading, setLoading] = useState(false);

  const loadDocument = useCallback(async () => {
    if (!pid || !rid || !runId || !node?.node_id || node.node_id === "__start__" || node.node_id === "__end__") {
      setContent(fallbackContent || "");
      setFilename("");
      return;
    }
    setLoading(true);
    try {
      const documents = await api.listWorkflowNodeDocuments(pid, rid, runId, node.node_id);
      const candidate = pickPreferredReportDocument(documents);
      if (!candidate) {
        setContent(fallbackContent || "");
        setFilename("");
        return;
      }

      if (candidate.legacy_content != null) {
        const nextContent = candidate.legacy_content || "";
        setContent(nextContent);
        setFilename(candidate.filename || "");
        onLoaded?.(nextContent);
        return;
      }

      const preview = await api.previewWorkflowNodeDocument(pid, rid, runId, node.node_id, candidate.id);
      const nextContent = preview.content || "";
      setContent(nextContent);
      setFilename(preview.filename || candidate.filename || "");
      onLoaded?.(nextContent);
    } catch (error) {
      setContent(fallbackContent || "");
      setFilename("");
      onError?.(error instanceof ApiError ? error.message : "加载节点报告文档失败");
    } finally {
      setLoading(false);
    }
  }, [api, fallbackContent, node?.node_id, onError, onLoaded, pid, rid, runId]);

  useEffect(() => {
    setContent(fallbackContent || "");
    setFilename("");
    loadDocument();
  }, [fallbackContent, loadDocument]);

  if (loading && !content.trim()) {
    return <div className="workflow-report-empty is-running"><strong>正在加载报告文档…</strong></div>;
  }

  return (
    <div className="artifact-markdown-report">
      {filename && (
        <div className="testcase-table-source">
          当前展示：{filename}
        </div>
      )}
      <MarkdownReport content={content} />
    </div>
  );
}
