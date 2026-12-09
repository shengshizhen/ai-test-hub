# Implementation Plan: Obstacle-Avoiding Edge Routing

**Change:** obstacle-avoiding-edge-routing
**Base ref:** 9192621acb32cefebf0d02a32a148d9528821f64
**Design doc:** `docs/superpowers/specs/2026-07-14-obstacle-avoiding-edge-routing-design.md`
**File to modify:** `frontend/src/components/WorkflowDAG.jsx`

---

## Overview

Upgrade `buildOrthogonalPath` in `WorkflowDAG.jsx` from fixed 3-segment routing to 3-level collision-avoiding Manhattan routing (Level 1 fast path, Level 2 adaptive scan, Level 3 detour). Add 6 utility functions and one main routing function, then update call sites.

---

## Step 1 -- Add `getNodeHeight` utility function

Insert `getNodeHeight` right after the existing `getNodeCenterY` function (around line 45).

```js
function getNodeHeight(node) {
  return node.type === "start" || node.type === "end" ? NARROW_HEIGHT : NODE_HEIGHT;
}
```

**Verification:** function returns `40` for start/end nodes, `70` for all others.

---

## Step 2 -- Add `getNodeRect` utility function

Insert `getNodeRect` right after `getNodeHeight`.

```js
function getNodeRect(node) {
  return {
    x: node.x || node.position?.x || 0,
    y: node.y || node.position?.y || 0,
    width: getNodeWidth(node),
    height: getNodeHeight(node),
  };
}
```

**Verification:** returns `{x, y, width, height}` using existing `getNodeWidth` and new `getNodeHeight`.

---

## Step 3 -- Add `lineIntersectsRect` utility function

Insert `lineIntersectsRect` after `getNodeRect`. This checks whether a vertical line segment at x between y1 and y2 intersects a rectangle.

```js
function lineIntersectsRect(x, y1, y2, rect) {
  // Vertical line segment (x, y1)→(x, y2) vs rectangle
  return (
    x >= rect.x &&
    x <= rect.x + rect.width &&
    Math.min(y1, y2) < rect.y + rect.height &&
    Math.max(y1, y2) > rect.y
  );
}
```

**Verification:** returns `true` when the vertical line pierces the rect, `false` otherwise.

---

## Step 4 -- Add `findBlockers` utility function

Insert after `lineIntersectsRect`. Returns an array of nodes whose bounding boxes block a vertical line at `turnX` between `y1` and `y2`, excluding `sourceId` and `targetId`.

```js
/**
 * Find nodes blocking a vertical line segment at turnX between y1 and y2.
 * Excludes sourceId and targetId nodes.
 * @param {number} turnX - The x position of the vertical segment
 * @param {number} y1 - Start y (source center)
 * @param {number} y2 - End y (target center)
 * @param {Array} nodes - All canvas nodes
 * @param {string} sourceId - Source node ID to exclude
 * @param {string} targetId - Target node ID to exclude
 * @returns {Array} Array of blocking node objects
 */
function findBlockers(turnX, y1, y2, nodes, sourceId, targetId) {
  return nodes.filter((node) => {
    if (node.id === sourceId || node.id === targetId) return false;
    const rect = getNodeRect(node);
    return lineIntersectsRect(turnX, y1, y2, rect);
  });
}
```

**Verification:** excludes source/target, returns only nodes whose rects intersect the vertical line.

---

## Step 5 -- Add `findClearTurnX` utility function

Insert after `findBlockers`. Scans x positions within a range to find one where the vertical segment is collision-free.

```js
/**
 * Scan x positions in the given range to find a turnX where the vertical
 * segment (turnX, y1→y2) is collision-free.
 * @param {number} x1 - Source out-port x
 * @param {number} x2 - Target in-port x
 * @param {number} y1 - Source port center y
 * @param {number} y2 - Target port center y
 * @param {Array} nodes - All canvas nodes
 * @param {string} sourceId - Source node ID to exclude
 * @param {string} targetId - Target node ID to exclude
 * @param {number} [step=10] - Scan step in px
 * @returns {number|null} Clear turnX, or null if none found
 */
function findClearTurnX(x1, x2, y1, y2, nodes, sourceId, targetId, step = 10) {
  const PAD = 30;
  const forward = x2 > x1;
  let start, end;

  if (forward) {
    // Forward: scan in [x1+PAD, x2-PAD] from right to left
    start = x2 - PAD;
    end = x1 + PAD;
  } else {
    // Backward: scan in [x2+PAD, x1-PAD] from right to left
    start = x1 - PAD;
    end = x2 + PAD;
  }

  // Right-to-left scan
  if (start > end) {
    for (let tx = start; tx >= end; tx -= step) {
      const blockers = findBlockers(tx, y1, y2, nodes, sourceId, targetId);
      if (blockers.length === 0) return tx;
    }
  } else {
    // Fallback: forward scan if range is inverted
    for (let tx = start; tx <= end; tx += step) {
      const blockers = findBlockers(tx, y1, y2, nodes, sourceId, targetId);
      if (blockers.length === 0) return tx;
    }
  }

  return null;
}
```

**Verification:** returns a turnX integer when a clear line exists, `null` when the entire gap is blocked.

---

## Step 6 -- Add `manhattanRoute` function (replaces `buildOrthogonalPath`)

This is the main function. Insert it after `findClearTurnX`. It implements the 3-level routing:

1. **Level 1**: Compute default `turnX`, check for blockers. If clear, return 3-segment path (same as today).
2. **Level 2**: If blocked, scan for a clear `turnX`. If found, return 3-segment path with new turnX.
3. **Level 3**: If no clear turnX, compute a 5-segment detour above or below blockers.

```js
/**
 * Three-level obstacle-avoiding Manhattan (orthogonal) routing.
 * Level 1: fast 3-segment path (same as legacy buildOrthogonalPath)
 * Level 2: adaptive turnX scan to avoid blockers
 * Level 3: 5-segment detour above/below blocking nodes
 *
 * @param {number} x1 - Source out-port x (right edge)
 * @param {number} y1 - Source out-port y (vertical center)
 * @param {number} x2 - Target in-port x (left edge)
 * @param {number} y2 - Target in-port y (vertical center)
 * @param {Array} [nodes=[]] - All canvas nodes (for collision detection)
 * @param {string} [sourceId=""] - Source node ID to exclude from collision
 * @param {string} [targetId=""] - Target node ID to exclude from collision
 * @param {number} [r=8] - Corner radius
 * @returns {string} SVG path d
 */
function manhattanRoute(x1, y1, x2, y2, nodes = [], sourceId = "", targetId = "", r = 8) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const absDx = Math.abs(dx);
  const absDy = Math.abs(dy);
  const PAD = 30;

  // Extreme proximity → degenerate straight line
  if (absDx < r * 2 && absDy < r * 2) {
    return `M${x1},${y1} L${x2},${y2}`;
  }
  // Vertical alignment → straight horizontal line
  if (absDy < 2) {
    return `M${x1},${y1} L${x2},${y2}`;
  }

  // --- Level 1: Fast path (3 segments, default turnX) ---
  const defaultTurnX = dx >= 0
    ? Math.max(x1 + PAD, x2 - PAD)
    : Math.max(x1, x2) + PAD;

  let blockers = findBlockers(defaultTurnX, y1, y2, nodes, sourceId, targetId);

  if (blockers.length === 0) {
    // No blockers → use default turnX (same as legacy buildOrthogonalPath)
    return buildThreeSegmentPath(x1, y1, x2, y2, defaultTurnX, r);
  }

  // --- Level 2: Adaptive scan ---
  const clearX = findClearTurnX(x1, x2, y1, y2, nodes, sourceId, targetId, 10);

  if (clearX !== null) {
    return buildThreeSegmentPath(x1, y1, x2, y2, clearX, r);
  }

  // --- Level 3: 5-segment detour ---
  return buildDetourPath(x1, y1, x2, y2, nodes, sourceId, targetId, r);
}

/**
 * Build a 3-segment orthogonal path: horizontal → vertical → horizontal.
 */
function buildThreeSegmentPath(x1, y1, x2, y2, turnX, r) {
  const dy = y2 - y1;
  const dir = dy >= 0 ? 1 : -1;
  const horDir = x2 >= turnX ? 1 : -1;
  const seg1 = turnX - x1;
  const seg2 = Math.abs(dy);
  const seg3 = Math.abs(turnX - x2);
  const cr = Math.min(r, seg1 / 2, seg2 / 2, seg3 / 2);
  const effR = Math.max(1, Math.floor(cr));

  let d = `M${x1},${y1}`;
  d += ` L${turnX - effR},${y1}`;
  d += ` Q${turnX},${y1} ${turnX},${y1 + dir * effR}`;
  d += ` L${turnX},${y2 - dir * effR}`;
  d += ` Q${turnX},${y2} ${turnX + horDir * effR},${y2}`;
  d += ` L${x2},${y2}`;
  return d;
}

/**
 * Build a 5-segment detour path routing above or below blocking nodes:
 *   horizontal → vertical (detour) → horizontal → vertical (return) → horizontal
 *
 *  M x1,y1
 *  L bypassX,y1          // horizontal out to detour x
 *  Q ...                 // corner
 *  L bypassX,clearY      // vertical to clear Y (above or below blockers)
 *  Q ...                 // corner
 *  L turnX,clearY        // horizontal back to turnX
 *  Q ...                 // corner
 *  L turnX,y2            // vertical to target Y
 *  Q ...                 // corner
 *  L x2,y2               // horizontal into target
 */
function buildDetourPath(x1, y1, x2, y2, nodes, sourceId, targetId, r) {
  const PAD = 30;
  const dx = x2 - x1;
  const dy = y2 - y1;
  const yMin = Math.min(y1, y2);
  const yMax = Math.max(y1, y2);

  // Collect all nodes that sit vertically between y1 and y2 (blocking the gap)
  const blockingNodes = nodes.filter((node) => {
    if (node.id === sourceId || node.id === targetId) return false;
    const rect = getNodeRect(node);
    // Node overlaps the y-range of the path
    return rect.y < yMax && rect.y + rect.height > yMin;
  });

  if (blockingNodes.length === 0) {
    // Fallback: shouldn't happen since Level 1/2 already failed, but be safe
    const defaultTurnX = dx >= 0
      ? Math.max(x1 + PAD, x2 - PAD)
      : Math.max(x1, x2) + PAD;
    return buildThreeSegmentPath(x1, y1, x2, y2, defaultTurnX, r);
  }

  // Compute the vertical span of all blocking nodes
  let blockTop = Infinity;
  let blockBottom = -Infinity;
  for (const node of blockingNodes) {
    const rect = getNodeRect(node);
    if (rect.y < blockTop) blockTop = rect.y;
    if (rect.y + rect.height > blockBottom) blockBottom = rect.y + rect.height;
  }

  // Choose direction with least offset:
  //   distToTop    = y1 - blockTop       (positive if y1 is below blockTop)
  //   distToBottom = blockBottom - y1    (positive if y1 is above blockBottom)
  const distToTop = y1 - blockTop;
  const distToBottom = blockBottom - y1;
  const GAP = 15; // clearance gap past blocker boundary
  let clearY;

  if (distToTop <= distToBottom) {
    // Route above blockers
    clearY = blockTop - GAP;
  } else {
    // Route below blockers
    clearY = blockBottom + GAP;
  }

  // Determine turnX for the vertical segment returning to target
  const turnX = dx >= 0
    ? Math.max(x1 + PAD, x2 - PAD)
    : Math.max(x1, x2) + PAD;

  // Determine bypassX: how far right (or left for backward) to go before
  // turning vertical. For forward edges, bypassX is to the right of x1;
  // for backward edges, bypassX is to the left of x1.
  const bypassX = dx >= 0
    ? Math.max(x1 + PAD, turnX) + PAD
    : Math.min(x1 - PAD, turnX) - PAD;

  // Compute corner radii for each turn
  const seg1 = bypassX - x1;               // first horizontal
  const seg2 = Math.abs(clearY - y1);      // first vertical (detour up/down)
  const seg3 = Math.abs(turnX - bypassX);  // second horizontal
  const seg4 = Math.abs(y2 - clearY);      // second vertical (return)
  const seg5 = Math.abs(x2 - turnX);       // final horizontal

  const cr = Math.min(r, seg1 / 2, seg2 / 2, seg3 / 2, seg4 / 2, seg5 / 2);
  const effR = Math.max(1, Math.floor(cr));

  // Determine directions for each segment
  const dir1 = dy >= 0 ? 1 : -1;  // won't be used directly in 5-segment
  const horizDir1 = bypassX >= x1 ? 1 : -1;  // first horizontal direction
  const vertDir = clearY >= y1 ? 1 : -1;      // vertical detour direction
  const horizDir2 = turnX >= bypassX ? 1 : -1; // second horizontal direction
  const vertDir2 = y2 >= clearY ? 1 : -1;      // vertical return direction
  const horizDir3 = x2 >= turnX ? 1 : -1;     // final horizontal direction

  // Corner 1: horizontal (seg1) → vertical (seg2)
  const c1x = bypassX - horizDir1 * effR;
  const c1y1 = y1 + vertDir * effR;

  // Corner 2: vertical (seg2) → horizontal (seg3)
  const c2x = bypassX + horizDir2 * effR;
  const c2y = clearY - vertDir * effR;

  // Corner 3: horizontal (seg3) → vertical (seg4)
  const c3x = turnX - horizDir2 * effR;
  const c3y1 = clearY + vertDir2 * effR;

  // Corner 4: vertical (seg4) → horizontal (seg5)
  const c4x = turnX + horizDir3 * effR;
  const c4y = y2 - vertDir2 * effR;

  let d = `M${x1},${y1}`;
  d += ` L${c1x},${y1}`;
  d += ` Q${bypassX},${y1} ${bypassX},${c1y1}`;
  d += ` L${bypassX},${c2y}`;
  d += ` Q${bypassX},${clearY} ${c2x},${clearY}`;
  d += ` L${c3x},${clearY}`;
  d += ` Q${turnX},${clearY} ${turnX},${c3y1}`;
  d += ` L${turnX},${c4y}`;
  d += ` Q${turnX},${y2} ${c4x},${y2}`;
  d += ` L${x2},${y2}`;
  return d;
}
```

---

## Step 7 -- Replace `buildOrthogonalPath` in edge path generation (line ~296)

In the `edgePaths` map around line 294-297, change the call from `buildOrthogonalPath(x1, y1, x2, y2)` to `manhattanRoute(x1, y1, x2, y2, nodes, fn.id, tn.id)`.

```js
// Old (line 296):
//   d: buildOrthogonalPath(x1, y1, x2, y2),

// New:
      d: manhattanRoute(x1, y1, x2, y2, nodes, fn.id, tn.id),
```

---

## Step 8 -- Replace `buildOrthogonalPath` in drag preview (line ~477)

In the connect preview portal around line 477, change the call from `buildOrthogonalPath(connectPreview.x1, connectPreview.y1, connectPreview.x2, connectPreview.y2)` to `manhattanRoute(connectPreview.x1, connectPreview.y1, connectPreview.x2, connectPreview.y2, nodes)`.

> Note: preview line uses screen coordinates, not nodes array, so collision detection won't apply meaningfully, but a no-op nodes fallback is fine. We pass `nodes` just to satisfy the signature; the preview will show a clean 3-segment path, which is acceptable per design doc.

```js
// Old (line 477):
//   d={buildOrthogonalPath(connectPreview.x1, connectPreview.y1, connectPreview.x2, connectPreview.y2)}

// New:
      d={manhattanRoute(connectPreview.x1, connectPreview.y1, connectPreview.x2, connectPreview.y2, nodes)}
```

---

## Step 9 -- Verify all scenarios

1. **Edge with no intermediate nodes** → path should be identical to before (Level 1 fast path)
2. **Edge with a single node blocking default turnX** → adaptive scan finds a clear turnX (Level 2)
3. **Edge with multiple nodes blocking entire gap** → 5-segment detour above or below (Level 3)
4. **Start → End edge** (start/end nodes are tall? no, they're narrower + shorter) → still routes correctly
5. **Backward edge (target left of source)** → correct backward routing with turnX to the right
6. **Drag preview line** → renders without errors (preview uses screen coords, collision detection is effectively skipped)
7. **Edge between adjacent nodes** → degenerate straight line (extreme proximity check)

---

## Rollback plan

If something breaks, reverse is simple: rename `manhattanRoute` back to `buildOrthogonalPath`, remove the added functions, and revert the two call-site changes. The old function signature `(x1, y1, x2, y2, r)` remains in the commit history at `9192621a`.
