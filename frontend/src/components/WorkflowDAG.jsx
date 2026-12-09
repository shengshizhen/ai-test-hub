import { useRef, useCallback, useState, useEffect } from "react";
import { createPortal } from "react-dom";

export const NODE_TYPES = [
  { id: "requirement-analysis", name: "需求分析", icon: "📋", color: "#8b5cf6" },
  { id: "plan-design", name: "方案设计", icon: "📐", color: "#3b82f6" },
  { id: "case-design", name: "用例设计", icon: "📊", color: "#6366f1" },
  { id: "architecture-diagram", name: "架构图生成", icon: "🏗️", color: "#0ea5e9" },
  { id: "test-scope-analysis", name: "测试范围分析", icon: "🎯", color: "#14b8a6" },
  { id: "test-plan-generation", name: "测试方案生成", icon: "📝", color: "#2563eb" },
  { id: "case-deduplication", name: "用例去重", icon: "🔁", color: "#a855f7" },
  { id: "case-generation", name: "用例生成", icon: "🧪", color: "#7c3aed" },
  { id: "adoption-statistics", name: "采纳统计", icon: "📈", color: "#22c55e" },
  { id: "upload-rongzhi-chain", name: "上传融智链", icon: "🔗", color: "#f97316" },
  { id: "code-analysis", name: "代码分析", icon: "🔍", color: "#06b6d4" },
  { id: "test-execution", name: "测试执行", icon: "▶", color: "#10b981" },
  { id: "regression-test", name: "回归测试", icon: "🔄", color: "#f97316" },
  { id: "defect-submit", name: "缺陷提交", icon: "🐛", color: "#f59e0b" },
  { id: "report-gen", name: "报告生成", icon: "📄", color: "#ef4444" },
];

export const START_NODE_DEF = {
  id: "start",
  name: "Start",
  icon: "🚀",
  color: "#22c55e",
};

export const END_NODE_DEF = {
  id: "end",
  name: "End",
  icon: "🏁",
  color: "#f59e0b",
};

function getNodeType(typeId, customTypes = []) {
  if (typeId === "start") return START_NODE_DEF;
  if (typeId === "end") return END_NODE_DEF;
  return [...NODE_TYPES, ...customTypes].find((t) => t.id === typeId) || NODE_TYPES[0];
}

const NODE_WIDTH = 150;
const NARROW_WIDTH = 100;
const NODE_HEIGHT = 70;      // 普通节点高度 ≈70px（10px padding ×2 + 两行内容）
const NARROW_HEIGHT = 40;    // start/end 节点高度 ≈40px（5px padding ×2 + 单行简约内容）
function getNodeWidth(node) {
  return node.type === "start" || node.type === "end" ? NARROW_WIDTH : NODE_WIDTH;
}
function getNodeCenterY(node) {
  const h = node.type === "start" || node.type === "end" ? NARROW_HEIGHT : NODE_HEIGHT;
  return Math.floor(h / 2);
}

/**
 * 获取节点高度（px）。
 */
function getNodeHeight(node) {
  return node.type === "start" || node.type === "end" ? NARROW_HEIGHT : NODE_HEIGHT;
}

/**
 * 获取节点碰撞矩形 {x, y, width, height}。
 */
function getNodeRect(node) {
  return {
    x: node.x || node.position?.x || 0,
    y: node.y || node.position?.y || 0,
    width: getNodeWidth(node),
    height: getNodeHeight(node),
  };
}

/**
 * 检测垂直线段 (x, y1)→(x, y2) 是否与矩形相交。
 */
function lineIntersectsRect(x, y1, y2, rect) {
  const NODE_PAD = 20;
  const padRect = {
    x: rect.x - NODE_PAD,
    y: rect.y - NODE_PAD,
    width: rect.width + NODE_PAD * 2,
    height: rect.height + NODE_PAD * 2,
  };
  return (
    x >= padRect.x &&
    x <= padRect.x + padRect.width &&
    Math.min(y1, y2) < padRect.y + padRect.height &&
    Math.max(y1, y2) > padRect.y
  );
}

/**
 * 查找阻挡垂直线段 (turnX, y1→y2) 的节点（排除 source/target）。
 */
function findBlockers(turnX, y1, y2, nodes, sourceId, targetId) {
  return nodes.filter((node) => {
    if (node.id === sourceId || node.id === targetId) return false;
    const rect = getNodeRect(node);
    return lineIntersectsRect(turnX, y1, y2, rect);
  });
}

/**
 * 在区间内扫描无碰撞的 turnX（从右向左）。
 * @returns {number|null}
 */
function findClearTurnX(x1, x2, y1, y2, nodes, sourceId, targetId, step = 10) {
  const PAD = 30;
  const forward = x2 > x1;
  if (forward) {
    // 前向：在 source 右侧与 target 左侧之间扫描（从右向左）
    const start = Math.max(x1 + PAD, x2 - PAD);
    const end = x1 + PAD;
    for (let tx = start; tx >= end; tx -= step) {
      if (findBlockers(tx, y1, y2, nodes, sourceId, targetId).length === 0) return tx;
    }
  } else {
    // 回向：只往 source 右侧扫描（确保第一段水平右出 out 口）
    const start = x1 + PAD;
    const end = Math.max(x1, x2) + PAD + 200;
    for (let tx = start; tx <= end; tx += step) {
      if (findBlockers(tx, y1, y2, nodes, sourceId, targetId).length === 0) return tx;
    }
  }
  return null;
}

/**
 * 3 段线正交路径：水平 → 垂直 → 水平，最后一段始终水平进入目标。
 */
function buildThreeSegmentPath(x1, y1, x2, y2, turnX, r) {
  let d = `M${x1},${y1}`;
  d += ` L${turnX},${y1}`;
  d += ` L${turnX},${y2}`;
  d += ` L${x2},${y2}`;
  return d;
}

/**
 * 5 段线绕行路径：水平→垂直（绕行）→水平→垂直（回返）→水平
 * 从阻挡节点群的上方或下方整体绕过。
 */
function buildDetourPath(x1, y1, x2, y2, nodes, sourceId, targetId, r) {
  const NODE_PAD = 20;
  const STUB = 30;
  const STEP = 10;
  const sourceNode = nodes.find((node) => node.id === sourceId);
  const targetNode = nodes.find((node) => node.id === targetId);
  const sourceRect = sourceNode ? getNodeRect(sourceNode) : { x: x1 - NODE_PAD, y: y1 - NODE_PAD, width: 150, height: 70 };
  const targetRect = targetNode ? getNodeRect(targetNode) : { x: x2 - 150 + NODE_PAD, y: y2 - NODE_PAD, width: 150, height: 70 };
  const isForward = x2 >= x1;

  const rects = nodes
    .filter((node) => node.id !== sourceId && node.id !== targetId)
    .map((node) => {
      const rect = getNodeRect(node);
      return {
        x: rect.x - NODE_PAD,
        y: rect.y - NODE_PAD,
        width: rect.width + NODE_PAD * 2,
        height: rect.height + NODE_PAD * 2,
      };
    });

  const segmentHitsRect = (segment, rect) => {
    if (segment.kind === "h") {
      return (
        segment.y >= rect.y &&
        segment.y <= rect.y + rect.height &&
        Math.min(segment.x1, segment.x2) < rect.x + rect.width &&
        Math.max(segment.x1, segment.x2) > rect.x
      );
    }
    return (
      segment.x >= rect.x &&
      segment.x <= rect.x + rect.width &&
      Math.min(segment.y1, segment.y2) < rect.y + rect.height &&
      Math.max(segment.y1, segment.y2) > rect.y
    );
  };

  const segmentsClear = (segments) => (
    !rects.some((rect) => segments.some((segment) => segmentHitsRect(segment, rect)))
  );

  const sourceStubX = x1 + STUB;
  const targetStubX = x2 - STUB;
  const buildLanePath = (laneY) => `M${x1},${y1} L${sourceStubX},${y1} L${sourceStubX},${laneY} L${targetStubX},${laneY} L${targetStubX},${y2} L${x2},${y2}`;

  if (Math.abs(y1 - y2) < 2 && segmentsClear([{ kind: "h", x1, x2, y: y1 }])) {
    return `M${x1},${y1} L${x2},${y2}`;
  }

  const tryThreeSegment = () => {
    if (!isForward) return null;
    const startTurn = x1 + STUB;
    const endTurn = Math.max(startTurn, x2 - STUB);
    for (let turnX = startTurn; turnX <= endTurn; turnX += STEP) {
      const segments = [
        { kind: "h", x1, x2: turnX, y: y1 },
        { kind: "v", x: turnX, y1, y2 },
        { kind: "h", x1: turnX, x2, y: y2 },
      ];
      if (segmentsClear(segments)) {
        return `M${x1},${y1} L${turnX},${y1} L${turnX},${y2} L${x2},${y2}`;
      }
    }
    return null;
  };

  const compactPath = tryThreeSegment();
  if (compactPath) return compactPath;

  const sourceBottom = sourceRect.y + sourceRect.height;
  const targetTop = targetRect.y;

  const preferredLane = isForward
    ? Math.min(targetTop - NODE_PAD - STUB, sourceBottom + NODE_PAD + STUB)
    : Math.max(sourceBottom + NODE_PAD + STUB, targetTop - NODE_PAD - STUB);

  const tryLane = (laneY) => {
    const segments = [
      { kind: "h", x1, x2: sourceStubX, y: y1 },
      { kind: "v", x: sourceStubX, y1, y2: laneY },
      { kind: "h", x1: sourceStubX, x2: targetStubX, y: laneY },
      { kind: "v", x: targetStubX, y1: laneY, y2 },
      { kind: "h", x1: targetStubX, x2, y: y2 },
    ];
    return segmentsClear(segments) ? buildLanePath(laneY) : null;
  };

  for (let offset = 0; offset <= 240; offset += STEP) {
    const upperFirst = tryLane(preferredLane - offset);
    if (upperFirst) return upperFirst;
    const lowerNext = tryLane(preferredLane + offset);
    if (lowerNext) return lowerNext;
  }

  const fallbackLaneY = isForward
    ? Math.min(targetTop - NODE_PAD - STUB, sourceBottom + NODE_PAD + STUB)
    : Math.max(sourceBottom + NODE_PAD + STUB, targetTop - NODE_PAD - STUB);
  return buildLanePath(fallbackLaneY);
}

/**
 * 三级递进曼哈顿正交路由（带碰撞检测与自动绕行）。
 *
 * Level 1: 默认 turnX 无阻挡 → 快速 3 段线
 * Level 2: 阻挡 → 扫描无碰撞 turnX → 3 段线
 * Level 3: 整区间阻挡 → 5 段线从上方/下方绕行
 *
 * @param {number} x1 - 源 out 口 x（右侧边缘）
 * @param {number} y1 - 源 out 口 y（垂直中心）
 * @param {number} x2 - 目标 in 口 x（左侧边缘）
 * @param {number} y2 - 目标 in 口 y（垂直中心）
 * @param {Array}  [nodes=[]]    - 画布全量节点
 * @param {string} [sourceId=""] - 源节点 ID（排除）
 * @param {string} [targetId=""] - 目标节点 ID（排除）
 * @param {number} [r=8]         - 圆角半径
 * @returns {string} SVG path d
 */
function manhattanRoute(x1, y1, x2, y2, nodes = [], sourceId = "", targetId = "", r = 8) {
  return buildDetourPath(x1, y1, x2, y2, nodes, sourceId, targetId, r);
  /*
  const NODE_PAD = 20;
  const STUB = 30;
  const SCAN_STEP = 10;
  const MAX_SCAN = 900;
  const minY = Math.min(y1, y2);
  const maxY = Math.max(y1, y2);

  const rects = nodes
    .filter((node) => node.id !== sourceId && node.id !== targetId)
    .map((node) => {
      const rect = getNodeRect(node);
      return {
        x: rect.x - NODE_PAD,
        y: rect.y - NODE_PAD,
        width: rect.width + NODE_PAD * 2,
        height: rect.height + NODE_PAD * 2,
      };
    });

  const segmentHitsRect = (segment, rect) => {
    if (segment.kind === "h") {
      return (
        segment.y >= rect.y &&
        segment.y <= rect.y + rect.height &&
        Math.min(segment.x1, segment.x2) < rect.x + rect.width &&
        Math.max(segment.x1, segment.x2) > rect.x
      );
    }
    return (
      segment.x >= rect.x &&
      segment.x <= rect.x + rect.width &&
      Math.min(segment.y1, segment.y2) < rect.y + rect.height &&
      Math.max(segment.y1, segment.y2) > rect.y
    );
  };

  const pathClear = (laneY) => {
    const segments = [
      { kind: "h", x1, x2: sourceStubX, y: y1 },
      { kind: "v", x: sourceStubX, y1, y2: laneY },
      { kind: "h", x1: Math.min(sourceStubX, targetStubX), x2: Math.max(sourceStubX, targetStubX), y: laneY },
      { kind: "v", x: targetStubX, y1: laneY, y2 },
      { kind: "h", x1: targetStubX, x2, y: y2 },
    ];
    return !rects.some((rect) => segments.some((segment) => segmentHitsRect(segment, rect)));
  };

  const blockers = rects.filter((rect) => (
    rect.x < Math.max(sourceStubX, targetStubX) &&
    rect.x + rect.width > Math.min(sourceStubX, targetStubX) &&
    rect.y < maxY + NODE_PAD &&
    rect.y + rect.height > minY - NODE_PAD
  ));

  const topLaneBase = blockers.length
    ? Math.min(...blockers.map((rect) => rect.y)) - NODE_PAD
    : minY - NODE_PAD - STUB;
  const bottomLaneBase = blockers.length
    ? Math.max(...blockers.map((rect) => rect.y + rect.height)) + NODE_PAD
    : maxY + NODE_PAD + STUB;

  const candidates = [];
  for (let offset = 0; offset <= 240; offset += 20) {
    candidates.push(bottomLaneBase + offset, topLaneBase - offset);
  }

  for (const laneY of candidates) {
    if (pathClear(laneY)) {
      return `M${x1},${y1} L${sourceStubX},${y1} L${sourceStubX},${laneY} L${targetStubX},${laneY} L${targetStubX},${y2} L${x2},${y2}`;
    }
  }

  const fallbackY = bottomLaneBase + 240;
  return `M${x1},${y1} L${sourceStubX},${y1} L${sourceStubX},${fallbackY} L${targetStubX},${fallbackY} L${targetStubX},${y2} L${x2},${y2}`;

  const dx = x2 - x1;
  const dy = y2 - y1;
  const absDx = Math.abs(dx);
  const absDy = Math.abs(dy);
  const PAD = 30;

  // 极端靠近 → 退化直线
  if (absDx < r * 2 && absDy < r * 2) {
    return `M${x1},${y1} L${x2},${y2}`;
  }
  // 垂直对齐 → 水平直线
  if (absDy < 2) {
    return `M${x1},${y1} L${x2},${y2}`;
  }

  // Level 1: 快速路径
  const defaultTurnX = dx >= 0
    ? Math.max(x1 + PAD, x2 - PAD)
    : Math.max(x1, x2) + PAD;

  if (findBlockers(defaultTurnX, y1, y2, nodes, sourceId, targetId).length === 0) {
    return buildThreeSegmentPath(x1, y1, x2, y2, defaultTurnX, r);
  }

  // Level 2: 自适应扫描
  const clearX = findClearTurnX(x1, x2, y1, y2, nodes, sourceId, targetId, 10);
  if (clearX !== null) {
    return buildThreeSegmentPath(x1, y1, x2, y2, clearX, r);
  }

  // Level 3: 5 段线绕行
  return buildDetourPath(x1, y1, x2, y2, nodes, sourceId, targetId, r);
  */
}

/**
 * WorkflowDAG — shared custom DAG renderer.
 *
 * Props:
 *   nodes: [{id, type, x, y, data: {skill, label}}]
 *   edges: [{id, source, target}] or [source, target] tuples (demo format)
 *   readOnly:  disable drag, ports, delete
 *   selectedNodeId: currently selected node
 *   connectFrom: {nid, port} when port clicked
 *   onNodeClick(nid)
 *   onNodeDoubleClick(nid, node)
 *   onNodeDrag(nid, x, y)
 *   onPortClick(nid, port)  — 两次点击连线（备用交互）
 *   onConnect(fromNid, toNid) — 拖拽连线：从 out 口拖到另一节点的 in 口松开
 *   onNodeDelete(nid)
 *   onCanvasDrop(e)       — for drag-from-palette
 *   onCanvasClick(e)
 *   emptyText: string
 *   style: extra styles on wrapper
 */
export default function WorkflowDAG({
  nodes = [],
  edges = [],
  readOnly = false,
  selectedNodeId = null,
  connectFrom = null,
  customTypes = [],
  onNodeClick,
  onNodeDoubleClick,
  onNodeDrag,
  onPortClick,
  onConnect,
  onNodeDelete,
  onCanvasDrop,
  onCanvasClick,
  onEdgeDrag,
  emptyText = "暂无节点",
  style,
}) {
  const scrollRef = useRef(null);
  const dragRef = useRef(null);
  // 拖拽连线：记录起点 port 与实时鼠标位置（画布坐标），用于画预览线
  const connectRef = useRef(null);
  const [connectPreview, setConnectPreview] = useState(null);

  const handleDragOver = useCallback((e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  }, []);

  const handleDrop = useCallback(
    (e) => {
      e.preventDefault();
      if (onCanvasDrop) onCanvasDrop(e);
    },
    [onCanvasDrop],
  );

  const handleCanvasClick = useCallback(
    (e) => {
      if (e.target.closest(".dag-node")) return;
      if (onCanvasClick) onCanvasClick(e);
    },
    [onCanvasClick],
  );

  const handleNodeMouseDown = useCallback(
    (e, nid) => {
      if (readOnly) return;
      e.stopPropagation();
      if (onNodeClick) onNodeClick(nid);
      const nodeEl = e.currentTarget;
      const scrollEl = scrollRef.current;
      if (!scrollEl) return;
      const rect = nodeEl.getBoundingClientRect();
      dragRef.current = {
        nid,
        offX: e.clientX - rect.left,
        offY: e.clientY - rect.top,
        scrollLeft: scrollEl.scrollLeft,
        scrollTop: scrollEl.scrollTop,
      };

      const onMove = (ev) => {
        if (!dragRef.current) return;
        const d = dragRef.current;
        const x = ev.clientX - d.offX - scrollEl.getBoundingClientRect().left + d.scrollLeft;
        const y = ev.clientY - d.offY - scrollEl.getBoundingClientRect().top + d.scrollTop;
        if (onNodeDrag) onNodeDrag(d.nid, Math.max(20, x), Math.max(20, y));
      };

      const onUp = () => {
        dragRef.current = null;
        document.removeEventListener("mousemove", onMove);
        document.removeEventListener("mouseup", onUp);
      };

      document.addEventListener("mousemove", onMove);
      document.addEventListener("mouseup", onUp);
    },
    [readOnly, onNodeClick, onNodeDrag],
  );

  const handleNodeDblClick = useCallback(
    (e, nid, node) => {
      e.stopPropagation();
      if (onNodeDoubleClick) onNodeDoubleClick(nid, node);
    },
    [onNodeDoubleClick],
  );

  // 拖拽连线：在端口按下 → 拖动画预览线 → 在目标端口松开建边。
  // 预览线使用 position:fixed 覆盖整个视口，所有坐标转为屏幕坐标，
  // 彻底避开 .canvas-scroll / .canvas-wrap 的 overflow 裁剪链。
  const handlePortMouseDown = useCallback(
    (e, nid, port) => {
      console.log("【portMouseDown】nid=", nid, "port=", port, "readOnly=", readOnly);
      if (readOnly) return;
      e.stopPropagation();
      e.preventDefault();
      const scrollEl = scrollRef.current;
      if (!scrollEl) { console.log("【portMouseDown】no scrollEl"); return; }
      const node = nodes.find((n) => n.id === nid);
      if (!node) { console.log("【portMouseDown】node not found:", nid); return; }
      const nx = node.x ?? node.position?.x ?? 0;
      const ny = node.y ?? node.position?.y ?? 0;
      // 起点锚（画布坐标）：out 口在右侧(+150)，in 口在左侧(+0)，竖直居中(+35)
      const nw = getNodeWidth(node);
      const startCX = port === "out" ? nx + nw : nx;
      const startCY = ny + getNodeCenterY(node);
      connectRef.current = { nid, port, startCX, startCY, moved: false };

      // 画布坐标 → 屏幕坐标（用于 fixed 定位的 overlay）
      const toScreen = (cx, cy) => {
        const r = scrollEl.getBoundingClientRect();
        return { x: cx - scrollEl.scrollLeft + r.left, y: cy - scrollEl.scrollTop + r.top };
      };

      const onMove = (ev) => {
        if (!connectRef.current) return;
        connectRef.current.moved = true;
        const s = toScreen(startCX, startCY);
        setConnectPreview({ x1: s.x, y1: s.y, x2: ev.clientX, y2: ev.clientY });
      };

      const onUp = (ev) => {
        document.removeEventListener("mousemove", onMove);
        document.removeEventListener("mouseup", onUp);
        const c = connectRef.current;
        connectRef.current = null;
        setConnectPreview(null);
        console.log("【onUp】connectRef=", !!c, "clientX=", ev.clientX, "clientY=", ev.clientY);
        if (!c) return;
        const target = document.elementFromPoint(ev.clientX, ev.clientY);
        console.log("【onUp】elementFromPoint=", target?.tagName, target?.className);
        const portEl = target && target.closest(".port-in, .port-out");
        const nodeEl = target && target.closest(".dag-node");
        const toNid = nodeEl?.getAttribute("data-nid");
        console.log("【onUp】portEl=", !!portEl, "nodeEl=", !!nodeEl, "toNid=", toNid, "c.nid=", c.nid);
        if (!toNid || toNid === c.nid) { console.log("【onUp】early return: same node or no target"); return; }
        // 方向归一：从 out 口拖出 → 起点是 source；从 in 口拖出 → 起点是 target
        const targetPort = portEl?.classList.contains("port-in")
          ? "in"
          : portEl?.classList.contains("port-out")
            ? "out"
            : c.port === "out" ? "in" : "out"; // 落在节点体上则按互补方向推断
        const fromNid = c.port === "out" ? c.nid : toNid;
        const dstNid = c.port === "out" ? toNid : c.nid;
        // 只接受 out→in 语义（同向端口相连无意义）
        if (c.port === targetPort) { console.log("【onUp】same port direction, skipped"); return; }
        console.log("【onUp】creating edge:", fromNid, "→", dstNid);
        if (onConnect) onConnect(fromNid, dstNid);
        else console.log("【onUp】onConnect is undefined!");
      };

      document.addEventListener("mousemove", onMove);
      document.addEventListener("mouseup", onUp);
    },
    [readOnly, nodes, onConnect],
  );

  // Build SVG edge paths
  const edgePaths = edges
    .map((edge) => {
      // Support both {source, target} objects and [source, target] tuples
      const fromId = typeof edge.source === "string" ? edge.source : edge[0];
      const toId = typeof edge.target === "string" ? edge.target : edge[1];
      if (!fromId || !toId) return null;
      const fn = nodes.find((n) => n.id === fromId);
      const tn = nodes.find((n) => n.id === toId);
      if (!fn || !tn) return null;
      const x1 = (fn.x || fn.position?.x || 0) + getNodeWidth(fn);
      const y1 = (fn.y || fn.position?.y || 0) + getNodeCenterY(fn);
      const x2 = tn.x || tn.position?.x || 0;
      const y2 = (tn.y || tn.position?.y || 0) + getNodeCenterY(tn);
      return {
        key: edge.id || `${fromId}-${toId}`,
        d: manhattanRoute(x1, y1, x2, y2, nodes, fn.id, tn.id),
      };
    })
    .filter(Boolean);

  const hasNodes = nodes.length > 0;

  return (
    <>
      <div
        className="canvas-scroll"
        ref={scrollRef}
        onDragOver={handleDragOver}
        onDrop={handleDrop}
        onClick={handleCanvasClick}
        style={style}
      >
        <div className="canvas-area">
        {/* SVG edge layer */}
        <svg className="dag-svg">
          <defs>
            <marker
              id="arrow"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="5"
              markerHeight="5"
              orient="auto"
            >
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#d1d5db" />
            </marker>
          </defs>
          {edgePaths.map((p) => (
            <path
              key={p.key}
              d={p.d}
              stroke="#d1d5db"
              strokeWidth="1.5"
              fill="none"
              markerEnd="url(#arrow)"
            />
          ))}
        </svg>

        {/* Nodes */}
        {nodes.map((node) => {
          const typeDef = getNodeType(node.type, customTypes);
          const x = node.x ?? node.position?.x ?? 0;
          const y = node.y ?? node.position?.y ?? 0;
          const isSelected = node.id === selectedNodeId;
          const isSource = connectFrom && connectFrom.nid === node.id;
          const inHl =
            isSource && connectFrom.port === "in"
              ? { background: "var(--primary, #7c3aed)", boxShadow: "0 0 6px var(--primary, #7c3aed)" }
              : {};
          const outHl =
            isSource && connectFrom.port === "out"
              ? { background: "var(--primary, #7c3aed)", boxShadow: "0 0 6px var(--primary, #7c3aed)" }
              : {};

          return (
            <div
              key={node.id}
              className={"dag-node" + (isSelected ? " selected" : "") + (node.type === "start" ? " dag-node-start" : "") + (node.type === "end" ? " dag-node-end" : "")}
              style={{ left: x, top: y }}
              data-nid={node.id}
              onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
              onDoubleClick={(e) => handleNodeDblClick(e, node.id, node)}
            >
              {!readOnly && node.type !== "start" && node.type !== "end" && (
                <button
                  className="delete-btn"
                  onClick={(e) => {
                    e.stopPropagation();
                    if (onNodeDelete) onNodeDelete(node.id);
                  }}
                >
                  ×
                </button>
              )}
              {node.type === "start" || node.type === "end" ? (
                <div style={{ display: "flex", alignItems: "center", gap: 6, padding: "6px 0" }}>
                  <div className="palette-dot" style={{ background: typeDef.color }} />
                  <div className="node-type">{typeDef.icon} {typeDef.name}</div>
                </div>
              ) : (
                <>
                  <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 3 }}>
                    <div
                      className="palette-dot"
                      style={{ background: typeDef.color }}
                    />
                    <div className="node-type">
                      {typeDef.icon} {typeDef.name}
                    </div>
                  </div>
                  <div
                    className="node-skill"
                    style={{ color: "var(--primary, #7c3aed)", fontWeight: 500 }}
                  >
                    {node.data?.skill ? `🧩 ${node.data.skill}` : readOnly ? "—" : "双击编辑 Skill"}
                  </div>
                </>
              )}
              {!readOnly && (
                <>
                  {node.type !== "start" && (
                    <div
                      className="port-in"
                      style={inHl}
                      onMouseDown={(e) => handlePortMouseDown(e, node.id, "in")}
                      onClick={(e) => {
                        e.stopPropagation();
                        if (onPortClick) onPortClick(node.id, "in");
                      }}
                      title="连线入口（可拖拽连线）"
                    />
                  )}
                  <div
                    className="port-out"
                    style={node.type === "end" ? { display: "none" } : outHl}
                    onMouseDown={(e) => {
                      if (node.type === "end") return;
                      handlePortMouseDown(e, node.id, "out");
                    }}
                    onClick={(e) => {
                      e.stopPropagation();
                      if (node.type !== "end" && onPortClick) onPortClick(node.id, "out");
                    }}
                    title="连线出口（可拖拽连线）"
                  />
                </>
              )}
            </div>
          );
        })}

        {/* Empty state */}
        {!hasNodes && (
          <div
            style={{
              position: "absolute",
              left: "50%",
              top: "50%",
              transform: "translate(-50%, -50%)",
              textAlign: "center",
              color: "var(--muted, #9ca3af)",
              zIndex: 3,
            }}
          >
            <div style={{ fontSize: 48, marginBottom: 16 }}>🔀</div>
            <h3 style={{ fontSize: 16, marginBottom: 8, color: "var(--text-secondary, #6b7280)" }}>
              {emptyText}
            </h3>
            {!readOnly && (
              <p style={{ fontSize: 13 }}>从左侧面板拖拽节点到画布，再拖动端口连线</p>
            )}
          </div>
        )}

      </div>
    </div>

    {/* 拖拽连线预览：通过 Portal 渲染到 document.body，彻底避开所有
        CSS overflow 裁剪链。100vw/100vh 确保 SVG viewport 覆盖整个视口。 */}
    {connectPreview &&
      createPortal(
        <svg
          style={{
            position: "fixed",
            top: 0,
            left: 0,
            width: "100vw",
            height: "100vh",
            zIndex: 99999,
            pointerEvents: "none",
            overflow: "visible",
          }}
        >
          <path
            d={manhattanRoute(connectPreview.x1, connectPreview.y1, connectPreview.x2, connectPreview.y2, nodes)}
            stroke="#d1d5db"
            strokeWidth="1.5"
            strokeDasharray="5,4"
            fill="none"
            markerEnd="url(#arrow)"
          />
        </svg>,
        document.body,
      )}
  </>
  );
}
