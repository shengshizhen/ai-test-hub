const STATUS_LABELS = {
  locked: "等待前序节点",
  ready: "可执行",
  running: "执行中",
  review: "待审核",
  pass: "PASS",
  failed: "执行失败",
};

export default function WorkflowNodeRail({ nodes, selectedNodeId, onSelect, onStart, onArchive }) {
  return (
    <div className="workflow-node-scroll" aria-label="工作流节点">
      <div className="workflow-node-rail">
        {nodes.map((node, index) => {
          const statusLabel = STATUS_LABELS[node.status] || node.status;
          const isSelected = selectedNodeId === node.node_id;
          const isStart = node.node_id === "__start__";
          const isEnd = node.node_id === "__end__";
          const isBusinessNode = !isStart && !isEnd;

          return (
            <div className="workflow-node-segment" key={node.node_id}>
              <div className={`workflow-node-card workflow-node-${node.status} ${isSelected ? "is-selected" : ""}`}>
                <button
                  type="button"
                  className={`workflow-node workflow-node-${node.status} ${isSelected ? "is-selected" : ""}`}
                  aria-label={`${node.node_name}：${statusLabel}`}
                  aria-pressed={isSelected}
                  onClick={() => onSelect(node.node_id)}
                >
                  <strong>{node.node_name}</strong>
                  <span className="workflow-node-status">
                    <span className="workflow-node-status-marker" aria-hidden="true" />
                    {statusLabel}
                  </span>
                </button>
                {isStart && node.status === "ready" && (
                  <button type="button" className="btn btn-primary btn-sm workflow-node-action" onClick={() => onStart(node)}>
                    开始执行
                  </button>
                )}
                {isEnd && node.status === "ready" && (
                  <button type="button" className="btn btn-primary btn-sm workflow-node-action" onClick={() => onArchive(node)}>
                    归档
                  </button>
                )}
                {isBusinessNode && node.status === "ready" && (
                  <button type="button" className="btn btn-primary btn-sm workflow-node-action" onClick={() => onStart(node)}>
                    开始执行
                  </button>
                )}
                {isBusinessNode && node.status === "failed" && (
                  <button type="button" className="btn btn-sm workflow-node-action" onClick={() => onStart(node)}>
                    重试
                  </button>
                )}
              </div>
              {index < nodes.length - 1 && (
                <div className={`workflow-node-line is-${node.status}`} aria-hidden="true" />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
