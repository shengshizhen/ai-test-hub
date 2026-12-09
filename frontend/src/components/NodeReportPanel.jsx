import EditableNodeReport from "./EditableNodeReport.jsx";
import NodeDocuments from "./NodeDocuments.jsx";
import ReportDownloadMenu from "./ReportDownloadMenu.jsx";
import { isTestcaseGenerationNode } from "../utils/requirementWorkflow.js";

const STATUS_LABELS = {
  locked: "尚未执行", ready: "等待执行", running: "生成中",
  review: "待审核", pass: "PASS · 已锁定", failed: "执行失败",
};

export default function NodeReportPanel({ node, busy, downloading, onSave, onApprove, onDownload, pid, rid, runId, documentRefreshKey, onDocumentError }) {
  if (!node) return null;
  const isStart = node.node_id === "__start__";
  const isEnd = node.node_id === "__end__";
  const isTestcaseNode = isTestcaseGenerationNode(node);
  const virtualHint = isStart
    ? (node.status === "ready" ? "点击上方“开始执行”启动本次工作流。" : "工作流已启动，正在按节点顺序执行。")
    : (node.status === "ready" ? "全部业务节点已通过，请点击上方“归档”完成本次执行。" : "全部业务节点通过后可在此归档。");
  return (
    <section className="workflow-reports">
      <div className="workflow-report-toolbar">
        <div><span className="workflow-report-node-name">{node.node_name}</span></div>
        <div className="workflow-report-heading-actions">
          <span className={`workflow-report-status status-${node.status}`}>
            {STATUS_LABELS[node.status] || node.status}
          </span>
          {!isStart && !isEnd && <ReportDownloadMenu
            disabled={!node.report_content?.trim() && !isTestcaseNode}
            busy={downloading}
            onDownload={(format) => onDownload(node, format)}
            extraFormats={isTestcaseNode ? [{ value: "xmind", label: "XMind (.xmind)" }] : []}
          />}
        </div>
      </div>
      {!isStart && !isEnd && <NodeDocuments pid={pid} rid={rid} runId={runId} node={node} refreshKey={documentRefreshKey} onError={onDocumentError} compact />}
      <div className="workflow-report-list">
        <article className="workflow-report">
          {isStart || isEnd
            ? <div className="workflow-report-content">{virtualHint}</div>
            : <EditableNodeReport
                node={node}
                busy={busy}
                onSave={onSave}
                onApprove={onApprove}
                pid={pid}
                rid={rid}
                runId={runId}
                onError={onDocumentError}
              />}
        </article>
      </div>
    </section>
  );
}
