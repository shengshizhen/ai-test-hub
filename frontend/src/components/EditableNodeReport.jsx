import { useEffect, useState } from "react";
import ArtifactMarkdownReport from "./ArtifactMarkdownReport.jsx";
import MarkdownReport from "./MarkdownReport.jsx";
import TestcaseDocumentReport from "./TestcaseDocumentReport.jsx";
import { isTestcaseGenerationNode } from "../utils/requirementWorkflow.js";

export default function EditableNodeReport({ node, busy, onSave, onApprove, pid, rid, runId, onError, api }) {
  const [content, setContent] = useState(node.report_content || "");
  const [editing, setEditing] = useState(false);
  const isTestcaseNode = isTestcaseGenerationNode(node);
  useEffect(() => {
    setContent(node.report_content || "");
    setEditing(false);
  }, [node.report_content, node.node_id]);

  if (!node.report_content?.trim()) {
    if (node.status === "failed" && node.raw_output?.trim()) {
      return <MarkdownReport content={node.raw_output} />;
    }
    const emptyStates = {
      running: "Skill 正在生成内容",
      review: "候选报告待采纳",
      ready: "等待执行",
      locked: "尚未执行",
    };
    const message = node.status === "failed"
      ? `执行失败：${node.raw_output || "请重试当前节点"}`
      : emptyStates[node.status] || "尚未生成报告";
    return <div className={`workflow-report-empty is-${node.status}`}><strong>{message}</strong>{node.status === "review" && <span>请在右侧智能助手中选择候选报告并采纳。</span>}</div>;
  }

  if (node.status !== "review") {
    return isTestcaseNode
      ? <TestcaseDocumentReport pid={pid} rid={rid} runId={runId} node={node} busy={busy} onSave={(nextContent) => onSave(node, nextContent, true)} onError={onError} api={api} />
      : <ArtifactMarkdownReport pid={pid} rid={rid} runId={runId} node={node} fallbackContent={node.report_content} onError={onError} api={api} />;
  }

  if (!editing) {
    if (isTestcaseNode) {
      return (
        <>
          <div className="toolbar workflow-report-actions">
            <button className="btn" disabled={busy} onClick={() => setEditing(true)}>编辑报告</button>
            <button className="btn btn-primary" disabled={busy || !content.trim()} onClick={() => onApprove(node, content)}>
              通过
            </button>
          </div>
          <TestcaseDocumentReport
            pid={pid}
            rid={rid}
            runId={runId}
            node={node}
            busy={busy}
            onSave={(nextContent) => {
              setContent(nextContent);
              return onSave(node, nextContent, true);
            }}
            onContentChange={setContent}
            onLoaded={setContent}
            onError={onError}
            api={api}
          />
        </>
      );
    }
    return (
      <>
        <div className="toolbar workflow-report-actions">
          <button className="btn" disabled={busy} onClick={() => setEditing(true)}>编辑报告</button>
          <button className="btn btn-primary" disabled={busy || !content.trim()} onClick={() => onApprove(node, content)}>
            通过
          </button>
        </div>
        <ArtifactMarkdownReport
          pid={pid}
          rid={rid}
          runId={runId}
          node={node}
          fallbackContent={node.report_content}
          onLoaded={setContent}
          onError={onError}
          api={api}
        />
      </>
    );
  }

  return (
    <>
      <div className="toolbar workflow-report-actions">
        <button className="btn" disabled={busy || !content.trim()} onClick={async () => {
          const saved = await onSave(node, content);
          if (saved) setEditing(false);
        }}>
          保存修改
        </button>
        <button className="btn btn-primary" disabled={busy || !content.trim()} onClick={() => onApprove(node, content)}>
          通过
        </button>
      </div>
      <textarea
        className="workflow-report-editor"
        value={content}
        onChange={(event) => setContent(event.target.value)}
        aria-label={`${node.node_name}报告内容`}
      />
    </>
  );
}
