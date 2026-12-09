/**
 * 正交避障路由引擎
 * 
 * 特性：
 * - 单入单出端口：出口右侧中心，入口左侧中心
 * - 正交折线：仅水平/垂直线段，90度直角
 * - 全局避障：穿透防护 > 安全间距（20px 节点 + 10px 平行）
 * - 实时更新：支持拖动时重新路由
 */

const NODE_PAD = 20;      // 节点边缘安全缓冲（防穿透）
const PARALLEL_GAP = 10;  // 平行线间间距
const SIDE_PAD = 30;      // 水平离开/进入时的初始间距

/**
 * 获取节点矩形范围
 */
function getNodeRect(node) {
  const width = node.width || 150;
  const height = node.height || 70;
  return {
    x: node.x || 0,
    y: node.y || 0,
    width,
    height,
  };
}

/**
 * 获取出口点坐标（节点右侧中心）
 */
export function getOutPortPos(node) {
  const rect = getNodeRect(node);
  return {
    x: rect.x + rect.width,
    y: rect.y + rect.height / 2,
  };
}

/**
 * 获取入口点坐标（节点左侧中心）
 */
export function getInPortPos(node) {
  const rect = getNodeRect(node);
  return {
    x: rect.x,
    y: rect.y + rect.height / 2,
  };
}

/**
 * 检测垂直线段是否与矩形相交
 */
function vertLineIntersectsRect(x, y1, y2, rect) {
  const minY = Math.min(y1, y2);
  const maxY = Math.max(y1, y2);
  return x >= rect.x && x <= rect.x + rect.width && minY < rect.y + rect.height && maxY > rect.y;
}

/**
 * 检测水平线段是否与矩形相交
 */
function horizLineIntersectsRect(y, x1, x2, rect) {
  const minX = Math.min(x1, x2);
  const maxX = Math.max(x1, x2);
  return y >= rect.y && y <= rect.y + rect.height && minX < rect.x + rect.width && maxX > rect.x;
}

/**
 * 扩大矩形范围（用于安全缓冲）
 */
function expandRect(rect, pad) {
  return {
    x: rect.x - pad,
    y: rect.y - pad,
    width: rect.width + 2 * pad,
    height: rect.height + 2 * pad,
  };
}

/**
 * 检查绕行线是否安全
 */
function isSafeDetourLine(midX, detourY, x2, y2, nodes, exclusions) {
  for (const node of nodes) {
    if (exclusions.has(node.id)) continue;
    const rect = getNodeRect(node);
    const expandedRect = expandRect(rect, NODE_PAD);
    // 水平段检查
    if (detourY >= expandedRect.y && detourY <= expandedRect.y + expandedRect.height &&
        midX < expandedRect.x + expandedRect.width && x2 > expandedRect.x) {
      return false;
    }
  }
  return true;
}

/**
 * 找到绕行时的安全 Y 坐标
 */
function findSafeDetourY(y1, y2, midX, x2, nodes, exclusions, step = 10) {
  const yMin = Math.min(y1, y2);
  const yMax = Math.max(y1, y2);
  
  // 先尝试在范围内找
  for (let y = yMin; y <= yMax; y += step) {
    if (isSafeDetourLine(midX, y, x2, y2, nodes, exclusions)) {
      return y;
    }
  }
  
  // 向外扩展
  for (let dist = step; dist <= 300; dist += step) {
    if (isSafeDetourLine(midX, yMin - dist, x2, y2, nodes, exclusions)) return yMin - dist;
    if (isSafeDetourLine(midX, yMax + dist, x2, y2, nodes, exclusions)) return yMax + dist;
  }
  
  return (y1 + y2) / 2 - 300;
}

/**
 * 构建直接路由路径
 */
function buildDirectPath(x1, y1, x2, y2) {
  const midX = x1 + SIDE_PAD;
  return [[x1, y1], [midX, y1], [midX, y2], [x2, y2]];
}

/**
 * 构建绕行路径
 */
function buildDetourPath(x1, y1, midX1, detourY, x2, y2) {
  return [[x1, y1], [midX1, y1], [midX1, detourY], [x2, detourY], [x2, y2]];
}

/**
 * 将点序列转换为 SVG path
 */
export function pointsToSVGPath(points) {
  if (points.length === 0) return "";
  let path = \M\,\\;
  for (let i = 1; i < points.length; i++) {
    path += \ L\,\\;
  }
  return path;
}

/**
 * 主路由函数
 */
export function routeEdge(source, target, allNodes) {
  const outPort = getOutPortPos(source);
  const inPort = getInPortPos(target);
  const x1 = outPort.x, y1 = outPort.y;
  const x2 = inPort.x, y2 = inPort.y;
  
  const exclusions = new Set([source.id, target.id]);
  const midX1 = x1 + SIDE_PAD;
  
  // 检查直接路由
  let canDirect = true;
  for (const node of allNodes) {
    if (exclusions.has(node.id)) continue;
    const rect = getNodeRect(node);
    const expanded = expandRect(rect, NODE_PAD);
    if (vertLineIntersectsRect(midX1, y1, y2, expanded) || 
        horizLineIntersectsRect(y2, midX1, x2, expanded)) {
      canDirect = false;
      break;
    }
  }
  
  if (canDirect) {
    return buildDirectPath(x1, y1, x2, y2);
  }
  
  // 需要绕行
  const detourY = findSafeDetourY(y1, y2, midX1, x2, allNodes, exclusions);
  return buildDetourPath(x1, y1, midX1, detourY, x2, y2);
}
