import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError, requirementsApi, streamWorkflowNodeMessage } from "../api.js";
import Breadcrumb from "../components/Breadcrumb.jsx";
import DataSourceDialog from "../components/DataSourceDialog.jsx";
import NodeReportPanel from "../components/NodeReportPanel.jsx";
import NodeChatDrawer from "../components/NodeChatDrawer.jsx";
import WorkflowNodeRail from "../components/WorkflowNodeRail.jsx";
import { useToast } from "../components/Toast.jsx";
import { chooseWorkflowNodeId } from "../utils/workflowNodeSelection.js";

export default function RequirementWorkflowRunPage() {
  const { pid, rid, runId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [requirement, setRequirement] = useState(null);
  const [run, setRun] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sourceNode, setSourceNode] = useState(null);
  const [busyNodeId, setBusyNodeId] = useState(null);
  const [archiveOpen, setArchiveOpen] = useState(false);
  const [completeRequirement, setCompleteRequirement] = useState(true);
  const [archiving, setArchiving] = useState(false);
  const [downloadingNodeId, setDownloadingNodeId] = useState(null);
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [documentRefreshKey, setDocumentRefreshKey] = useState(0);

  const loadRun = useCallback(async (showLoading = false) => {
    if (showLoading) setLoading(true);
    try {
      setRun(await requirementsApi.getWorkflowRun(pid, rid, runId));
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载工作流运行失败");
    } finally {
      if (showLoading) setLoading(false);
    }
  }, [pid, rid, runId, toast]);

  useEffect(() => {
    requirementsApi.get(pid, rid).then(setRequirement).catch(() => {});
    loadRun(true);
  }, [pid, rid, loadRun]);

  useEffect(() => {
    if (!run?.nodes?.some((node) => node.status === "running")) return undefined;
    const timer = window.setInterval(() => loadRun(false), 1500);
    return () => window.clearInterval(timer);
  }, [run, loadRun]);

  useEffect(() => {
    if (!run?.nodes?.length) return;
    setSelectedNodeId((current) => chooseWorkflowNodeId(run.nodes, current));
  }, [run]);

  const executeNode = async (sourceRefs) => {
    if (!sourceNode) return;
    setBusyNodeId(sourceNode.node_id);
    try {
      const updated = await requirementsApi.executeWorkflowNode(
        pid, rid, runId, sourceNode.node_id, sourceRefs
      );
      setRun(updated);
      setSelectedNodeId(sourceNode.node_id);
      setSourceNode(null);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "启动节点失败");
    } finally {
      setBusyNodeId(null);
    }
  };

  const startWorkflow = async () => {
    setBusyNodeId("__start__");
    try {
      const updated = await requirementsApi.startWorkflowRun(pid, rid, runId);
      setRun(updated);
      setSelectedNodeId(chooseWorkflowNodeId(updated.nodes));
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "启动工作流失败");
    } finally {
      setBusyNodeId(null);
    }
  };

  const saveReport = async (node, content, quiet = false) => {
    setBusyNodeId(node.node_id);
    try {
      const updated = await requirementsApi.updateWorkflowReport(pid, rid, runId, node.node_id, content);
      setRun(updated);
      setDocumentRefreshKey((key) => key + 1);
      if (!quiet) toast.show("报告已保存");
      return true;
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存报告失败");
      return false;
    } finally {
      setBusyNodeId(null);
    }
  };

  const approveReport = async (node, content) => {
    const saved = await saveReport(node, content, true);
    if (!saved) return;
    setBusyNodeId(node.node_id);
    try {
      const updated = await requirementsApi.approveWorkflowNode(pid, rid, runId, node.node_id);
      setRun(updated);
      setDocumentRefreshKey((key) => key + 1);
      const nextNode = updated.nodes.find((item) => item.position === node.position + 1);
      setSelectedNodeId(nextNode?.node_id || node.node_id);
      toast.show("报告已通过，下一节点已解锁");
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "审核报告失败");
    } finally {
      setBusyNodeId(null);
    }
  };

  const loadMessages = async (node) => requirementsApi.getWorkflowNodeMessages(pid, rid, runId, node.node_id);

  const sendMessage = async (node, content, callbacks) => {
    setBusyNodeId(node.node_id);
    try {
      await streamWorkflowNodeMessage(
        pid, rid, runId, node.node_id, content, callbacks,
      );
      await loadRun(false);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "发送消息失败");
      throw error;
    } finally {
      setBusyNodeId(null);
    }
  };

  const acceptMessage = async (node, message) => {
    setBusyNodeId(node.node_id);
    try {
      const updated = await requirementsApi.acceptWorkflowNodeMessage(pid, rid, runId, message.id);
      setRun(updated);
      setDocumentRefreshKey((key) => key + 1);
      toast.show("候选报告已采纳，可继续编辑并通过");
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "采纳报告失败");
    } finally {
      setBusyNodeId(null);
    }
  };

  const regenerateMessage = async (node, message) => {
    setBusyNodeId(node.node_id);
    try {
      const updated = await requirementsApi.regenerateWorkflowNodeMessage(pid, rid, runId, message.id);
      if (updated?.nodes) setRun(updated);
      else await loadRun(false);
      toast.show("正在重新生成候选报告");
      return true;
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "重新生成失败");
      return false;
    } finally {
      setBusyNodeId(null);
    }
  };

  const downloadReport = async (node, format) => {
    setDownloadingNodeId(node.node_id);
    try {
      const { blob, filename } = await requirementsApi.downloadWorkflowReport(
        pid, rid, runId, node.node_id, format
      );
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "下载报告失败");
    } finally {
      setDownloadingNodeId(null);
    }
  };

  const archive = async () => {
    setArchiving(true);
    try {
      const updated = await requirementsApi.archiveWorkflowRun(
        pid, rid, runId, completeRequirement
      );
      setRun(updated);
      setArchiveOpen(false);
      toast.show("本次工作流已归档", { type: "success" });
      if (completeRequirement) setRequirement((current) => current ? { ...current, status: "已完成" } : current);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "归档失败");
    } finally {
      setArchiving(false);
    }
  };

  const restart = async () => {
    setArchiving(true);
    try {
      const result = await requirementsApi.createWorkflowRun(pid, rid);
      navigate(`/projects/${pid}/requirements/${rid}/workflow-runs/${result.run_id}`);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "重新执行失败");
      setArchiving(false);
    }
  };

  if (loading) return <div className="page"><p className="hint">加载中…</p></div>;
  if (!run) return <div className="page"><p className="inline-error">工作流运行不存在或无法访问。</p></div>;
  const selectedNode = run.nodes.find((node) => node.node_id === selectedNodeId) || run.nodes[0];

  return (
    <div className="page requirement-workflow-run-page">
      <Breadcrumb items={[
        { label: "需求管理", path: `/projects/${pid}/requirements` },
        { label: requirement?.title || `需求 ${rid}` },
        { label: "工作流执行" },
      ]} />

      <div className="workflow-page-back">
        <button className="btn" onClick={() => navigate(`/projects/${pid}/requirements`)}>返回需求列表</button>
      </div>

      <div className="workflow-run-heading">
        <div>
          <h2>{requirement?.title || "需求工作流"}</h2>
          <p className="hint">{requirement?.pipeline_name || "已绑定工作流"} · 运行 #{run.id}</p>
          {run.status === "archived" && (run.git_branch || run.git_commit_sha) && (
            <p className="hint workflow-archive-result" aria-label="Git 归档结果">
              {run.git_branch && (
                <span>远程分支：<code>{run.git_branch}</code></span>
              )}
              {run.git_commit_sha && (
                <span>提交：<code>{run.git_commit_sha.slice(0, 7)}</code></span>
              )}
            </p>
          )}
        </div>
        <div className="workflow-run-heading-actions">
          <span className={`workflow-run-status status-${run.status}`}>
            {run.status === "archived" ? "已归档" : run.status === "ready_to_archive" ? "待归档" : "执行中"}
          </span>
          {run.status === "archived" && (
            <button className="btn btn-primary" disabled={archiving} onClick={restart}>
              {archiving ? "创建中…" : "重新执行"}
            </button>
          )}
        </div>
      </div>

      <section className="project-table-container workflow-progress">
        <div className="project-table-header">
          <h3>执行进度</h3>
          <span className="hint">节点较多时可左右滚动</span>
        </div>
        <WorkflowNodeRail
          nodes={run.nodes}
          selectedNodeId={selectedNode?.node_id}
          onSelect={setSelectedNodeId}
          onStart={(node) => {
            setSelectedNodeId(node.node_id);
            if (node.node_id === "__start__") startWorkflow();
            else setSourceNode(node);
          }}
          onArchive={() => setArchiveOpen(true)}
        />
      </section>

      <NodeReportPanel
        node={selectedNode}
        busy={busyNodeId === selectedNode?.node_id}
        downloading={downloadingNodeId === selectedNode?.node_id}
        onSave={saveReport}
        onApprove={approveReport}
        onDownload={downloadReport}
        pid={pid}
        rid={rid}
        runId={runId}
        documentRefreshKey={documentRefreshKey}
        onDocumentError={(message) => toast.show(message)}
      />

      {selectedNode && selectedNode.node_id !== "__start__" && selectedNode.node_id !== "__end__" && (
        <button type="button" className="workflow-chat-fab" onClick={() => setChatOpen(true)} aria-label={`打开 ${selectedNode.node_name} 的智能助手`}>
          AI
        </button>
      )}

      <NodeChatDrawer
        open={chatOpen}
        node={selectedNode?.node_id === "__start__" || selectedNode?.node_id === "__end__" ? null : selectedNode}
        busy={busyNodeId === selectedNode?.node_id}
        onClose={() => setChatOpen(false)}
        onLoad={loadMessages}
        onSend={sendMessage}
        onAccept={acceptMessage}
        onRegenerate={regenerateMessage}
        onNotify={(message) => toast.show(message)}
      />

      <DataSourceDialog
        node={sourceNode}
        open={Boolean(sourceNode)}
        busy={busyNodeId === sourceNode?.node_id}
        onClose={() => setSourceNode(null)}
        onConfirm={executeNode}
      />

      {archiveOpen && (
        <div className="modal-mask" onClick={() => setArchiveOpen(false)}>
          <div className="modal" onClick={(event) => event.stopPropagation()} style={{ width: 480 }}>
            <header>
              <h3>归档本次执行</h3>
              <button className="btn btn-sm" onClick={() => setArchiveOpen(false)} aria-label="关闭">&#10005;</button>
            </header>
            <div className="body">
              <p>归档后，本次执行的节点报告将全部锁定为只读。</p>
              <label className="workflow-source-option">
                <input
                  type="checkbox"
                  checked={completeRequirement}
                  onChange={(event) => setCompleteRequirement(event.target.checked)}
                />
                <span>同时将需求状态更新为“已完成”</span>
              </label>
              <div className="toolbar workflow-dialog-actions">
                <button className="btn" onClick={() => setArchiveOpen(false)}>取消</button>
                <button className="btn btn-primary" disabled={archiving} onClick={archive}>
                  {archiving ? "归档中…" : "确认归档"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
