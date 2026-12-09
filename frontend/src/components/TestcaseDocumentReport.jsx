import { useCallback, useEffect, useState } from "react";
import { ApiError, requirementsApi } from "../api.js";
import TestcaseMarkdownTable from "./TestcaseMarkdownTable.jsx";
import MarkdownReport from "./MarkdownReport.jsx";
import {
  defaultTestcaseAdoptedContent,
  parseHeadingTestcaseRows,
  parseMarkdownTable,
  splitGeneratedTestcaseContent,
} from "../utils/testcaseMarkdown.js";

function isPreviewableMarkdown(document) {
  const filename = document?.filename || "";
  return /\.(md|markdown|txt)$/i.test(filename);
}

export default function TestcaseDocumentReport({
  pid,
  rid,
  runId,
  node,
  busy,
  onContentChange,
  onError,
  onLoaded,
  api = requirementsApi,
}) {
  const [content, setContent] = useState(node.report_content || "");
  const [filename, setFilename] = useState("");
  const [loading, setLoading] = useState(false);
  const [loadedDocumentId, setLoadedDocumentId] = useState(null);

  const loadDocument = useCallback(async () => {
    if (!node?.node_id || node.node_id === "__start__" || node.node_id === "__end__") return;
    setLoading(true);
    try {
      const documents = await api.listWorkflowNodeDocuments(pid, rid, runId, node.node_id);
      const candidate = documents.find((item) => item.category === "report" && isPreviewableMarkdown(item));
      if (!candidate) {
        const nextContent = defaultTestcaseAdoptedContent(node.report_content || "");
        setContent(nextContent);
        onLoaded?.(nextContent);
        setFilename("");
        setLoadedDocumentId(null);
        return;
      }
      if (candidate.legacy_content != null) {
        const nextContent = defaultTestcaseAdoptedContent(candidate.legacy_content);
        setContent(nextContent);
        onLoaded?.(nextContent);
        setFilename(candidate.filename);
        setLoadedDocumentId(candidate.id ?? null);
        return;
      }
      const preview = await api.previewWorkflowNodeDocument(pid, rid, runId, node.node_id, candidate.id);
      const nextContent = defaultTestcaseAdoptedContent(preview.content || "");
      setContent(nextContent);
      onLoaded?.(nextContent);
      setFilename(preview.filename || candidate.filename);
      setLoadedDocumentId(candidate.id);
    } catch (error) {
      setContent(node.report_content || "");
      setFilename("");
      setLoadedDocumentId(null);
      onError?.(error instanceof ApiError ? error.message : "加载用例文档失败");
    } finally {
      setLoading(false);
    }
  }, [api, node?.node_id, node?.report_content, onError, onLoaded, pid, rid, runId]);

  useEffect(() => {
    setContent(node.report_content || "");
    setFilename("");
    setLoadedDocumentId(null);
    loadDocument();
  }, [loadDocument, node.report_content]);

  const updateLocalContent = (nextContent) => {
    setContent(nextContent);
    onContentChange?.(nextContent);
  };

  if (loading && !content.trim()) {
    return <div className="workflow-report-empty is-running"><strong>正在加载用例文档…</strong></div>;
  }

  const generated = splitGeneratedTestcaseContent(content);
  const hasHeadingTestcases = parseHeadingTestcaseRows(generated.testcaseMarkdown).length > 0;
  if (!parseMarkdownTable(content) && !hasHeadingTestcases) {
    return <MarkdownReport content={content} />;
  }

  return (
    <div className="testcase-document-report">
      {filename && (
        <div className="testcase-table-source">
          当前展示：{filename}{loadedDocumentId ? "" : "（历史内容）"}
        </div>
      )}
      <TestcaseMarkdownTable
        content={content}
        readOnly={busy || node.status !== "review"}
        onChange={updateLocalContent}
      />
    </div>
  );
}
