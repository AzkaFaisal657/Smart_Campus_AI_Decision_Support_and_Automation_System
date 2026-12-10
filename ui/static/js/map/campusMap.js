import { icon } from "../icons.js";
import { esc, humanize } from "../store.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const OVERLAY_DASHES = [
  "10 4",
  "4 4",
  "14 4 3 4",
  "2 5",
  "8 3 2 3 2 3",
  "16 6",
  "6 6",
  "3 3",
  "12 3",
];
const OVERLAY_COLORS = [
  "#0B5CA8",
  "#187735",
  "#995800",
  "#6B4C9A",
  "#0F766E",
  "#475569",
  "#B45309",
  "#1D4ED8",
  "#374151",
];

/** Create a reusable pure-SVG interactive campus map inside a container element. */
export function createCampusMap(container, graphData, options = {}) {
  const state = {
    graphType: options.graphType || "weighted",
    pickerMode: Boolean(options.pickerMode),
    from: options.from || null,
    to: options.to || null,
    route: null,
    overlays: [],
    highlightedEdge: null,
    zoom: 1,
    panX: 0,
    panY: 0,
    listeners: { select: [], hoverStep: [] },
  };

  const nodes = graphData.nodes || [];
  const edges = graphData.edges || [];
  const nodeMap = new Map(nodes.map((n) => [n.id, n]));

  // Build neighbor lookup for tooltips & keyboard arrow navigation
  const neighbors = new Map(nodes.map((n) => [n.id, []]));
  const edgeWeightMap = new Map();
  for (const e of edges) {
    neighbors.get(e.from)?.push({ id: e.to, weight: e.weight });
    neighbors.get(e.to)?.push({ id: e.from, weight: e.weight });
    edgeWeightMap.set(`${e.from}|${e.to}`, e.weight);
    edgeWeightMap.set(`${e.to}|${e.from}`, e.weight);
  }

  // Coordinate transform: scale 10x5 campus units into a spacious 1000x560 SVG canvas
  const SCALE_X = 82;
  const SCALE_Y = 82;
  const PAD_X = 135;
  const PAD_Y = 75;
  const maxY = Math.max(...nodes.map((n) => n.y), 5);
  const maxX = Math.max(...nodes.map((n) => n.x), 10);
  const vbWidth = maxX * SCALE_X + PAD_X * 2;
  const vbHeight = maxY * SCALE_Y + PAD_Y * 2;

  const toSvg = (node) => ({
    x: PAD_X + node.x * SCALE_X,
    y: PAD_Y + (maxY - node.y) * SCALE_Y,
  });

  const posMap = new Map(nodes.map((n) => [n.id, toSvg(n)]));

  // Greedy non-overlapping label placement
  const placedBoxes = nodes.map((n) => {
    const p = posMap.get(n.id);
    return { x1: p.x - 16, y1: p.y - 16, x2: p.x + 16, y2: p.y + 16 };
  });

  const labelPosMap = new Map();
  for (const n of nodes) {
    const p = posMap.get(n.id);
    const labelText = humanize(n.id);
    const w = Math.max(58, labelText.length * 6.8 + 14);
    const h = 22;
    const candidates = [
      { dx: -w / 2, dy: -36, anchor: "middle", tx: p.x, ty: p.y - 25 },
      { dx: -w / 2, dy: 16, anchor: "middle", tx: p.x, ty: p.y + 27 },
      { dx: 18, dy: -11, anchor: "start", tx: p.x + 22, ty: p.y + 4 },
      { dx: -w - 18, dy: -11, anchor: "end", tx: p.x - 22, ty: p.y + 4 },
    ];
    let chosen = candidates[0];
    for (const c of candidates) {
      const box = { x1: p.x + c.dx, y1: p.y + c.dy, x2: p.x + c.dx + w, y2: p.y + c.dy + h };
      const collides = placedBoxes.some(
        (b) => !(box.x2 < b.x1 || box.x1 > b.x2 || box.y2 < b.y1 || box.y1 > b.y2)
      );
      if (!collides) {
        chosen = c;
        placedBoxes.push(box);
        break;
      }
    }
    labelPosMap.set(n.id, { ...chosen, w, h, text: labelText });
  }

  // Build wrapper DOM
  container.innerHTML = `
    <div class="map-stage-wrap">
      <svg class="campus-map-svg" viewBox="0 0 ${vbWidth} ${vbHeight}" role="img" aria-label="Interactive schematic campus map"></svg>
      <div class="campus-map-controls" aria-label="Map zoom controls">
        <button type="button" class="btn-icon" data-map-zoom="in" aria-label="Zoom in">${icon("zoom-in", 16)}</button>
        <button type="button" class="btn-icon" data-map-zoom="out" aria-label="Zoom out">${icon("zoom-out", 16)}</button>
        <button type="button" class="btn-icon" data-map-zoom="reset" aria-label="Reset map view">${icon("reset", 16)}</button>
      </div>
      <div class="campus-map-legend" style="display: none;"></div>
      <div class="campus-map-tooltip" style="display: none;" role="status"></div>
      <div class="campus-map-footnote">
        Map is schematic. Route cost is in campus cost units and is not proportional to drawn length.
      </div>
    </div>
  `;

  const wrap = container.querySelector(".map-stage-wrap");
  const svg = container.querySelector(".campus-map-svg");
  const legendEl = container.querySelector(".campus-map-legend");
  const tooltipEl = container.querySelector(".campus-map-tooltip");

  function emit(eventName, payload) {
    for (const cb of state.listeners[eventName] || []) {
      cb(payload);
    }
  }

  function applyTransform() {
    const viewport = svg.querySelector("#map-viewport");
    if (!viewport) return;
    const cx = vbWidth / 2;
    const cy = vbHeight / 2;
    viewport.setAttribute(
      "transform",
      `translate(${cx + state.panX}, ${cy + state.panY}) scale(${state.zoom}) translate(${-cx}, ${-cy})`
    );
  }

  function showTooltip(nodeId) {
    const n = nodeMap.get(nodeId);
    const p = posMap.get(nodeId);
    if (!n || !p) return;
    const nbrs = (neighbors.get(nodeId) || [])
      .map((item) => {
        const w = state.graphType === "unweighted" ? 1 : item.weight;
        return `${esc(humanize(item.id))} (${w})`;
      })
      .join(", ");
    tooltipEl.innerHTML = `
      <div><strong>${esc(humanize(n.id))}</strong></div>
      <div class="field-helper tabular">Coordinates: (${n.x}, ${n.y})</div>
      <div class="field-helper">Neighbors: ${nbrs}</div>
    `;
    const rect = wrap.getBoundingClientRect();
    const px = (p.x / vbWidth) * rect.width;
    const py = (p.y / vbHeight) * rect.height;
    tooltipEl.style.left = `${Math.min(Math.max(12, px + 14), rect.width - 230)}px`;
    tooltipEl.style.top = `${Math.max(12, py - 18)}px`;
    tooltipEl.style.display = "block";
  }

  function hideTooltip() {
    tooltipEl.style.display = "none";
  }

  function handleNodeSelect(nodeId) {
    if (state.pickerMode) {
      state.from = nodeId;
      state.to = null;
      render();
      emit("select", { from: nodeId, to: null, picked: nodeId });
      return;
    }

    if (state.from === nodeId) {
      state.from = state.to;
      state.to = null;
    } else if (state.to === nodeId) {
      state.to = null;
    } else if (!state.from) {
      state.from = nodeId;
    } else if (!state.to) {
      state.to = nodeId;
    } else {
      state.from = nodeId;
      state.to = null;
    }
    render();
    emit("select", { from: state.from, to: state.to });
  }

  function createSvgEl(tag, attrs = {}) {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      el.setAttribute(k, String(v));
    }
    return el;
  }

  function render() {
    svg.innerHTML = "";
    const viewport = createSvgEl("g", { id: "map-viewport" });

    // Decorative soft campus blocks (Group A low-contrast background)
    const blocks = [
      { x: 60, y: 55, w: 220, h: 140, r: 16 },
      { x: 320, y: 45, w: 300, h: 150, r: 16 },
      { x: 665, y: 60, w: 270, h: 155, r: 16 },
      { x: 140, y: 245, w: 270, h: 195, r: 16 },
      { x: 470, y: 245, w: 390, h: 205, r: 16 },
    ];
    for (const b of blocks) {
      viewport.appendChild(
        createSvgEl("rect", {
          x: b.x,
          y: b.y,
          width: b.w,
          height: b.h,
          rx: b.r,
          fill: "var(--map-block)",
        })
      );
    }

    // Roads (outer edge + white road fill)
    const roadsG = createSvgEl("g", { "aria-hidden": "true" });
    const costPillsG = createSvgEl("g", { "aria-hidden": "true" });
    for (const e of edges) {
      const p1 = posMap.get(e.from);
      const p2 = posMap.get(e.to);
      if (!p1 || !p2) continue;

      const isHl =
        state.highlightedEdge &&
        ((state.highlightedEdge[0] === e.from && state.highlightedEdge[1] === e.to) ||
          (state.highlightedEdge[1] === e.from && state.highlightedEdge[0] === e.to));

      roadsG.appendChild(
        createSvgEl("line", {
          x1: p1.x,
          y1: p1.y,
          x2: p2.x,
          y2: p2.y,
          stroke: isHl ? "var(--primary)" : "var(--map-road-edge)",
          "stroke-width": isHl ? 13 : 11,
          "stroke-linecap": "round",
        })
      );
      roadsG.appendChild(
        createSvgEl("line", {
          x1: p1.x,
          y1: p1.y,
          x2: p2.x,
          y2: p2.y,
          stroke: "var(--map-road)",
          "stroke-width": 7.5,
          "stroke-linecap": "round",
        })
      );

      if (state.graphType === "weighted") {
        const mx = (p1.x + p2.x) / 2;
        const my = (p1.y + p2.y) / 2;
        costPillsG.appendChild(
          createSvgEl("rect", {
            x: mx - 11,
            y: my - 9,
            width: 22,
            height: 18,
            rx: 9,
            fill: "var(--bg-surface)",
            stroke: "var(--border)",
            "stroke-width": 1,
          })
        );
        const txt = createSvgEl("text", {
          x: mx,
          y: my + 4,
          "text-anchor": "middle",
          "font-size": 11,
          "font-weight": 600,
          fill: "var(--text-muted)",
        });
        txt.textContent = String(e.weight);
        costPillsG.appendChild(txt);
      }
    }
    viewport.appendChild(roadsG);
    viewport.appendChild(costPillsG);

    // Overlay routes (Compare algorithms)
    if (state.overlays.length > 0) {
      const ovG = createSvgEl("g", { "aria-hidden": "true" });
      legendEl.style.display = "flex";
      legendEl.innerHTML = state.overlays
        .map((ov, idx) => {
          const color = OVERLAY_COLORS[idx % OVERLAY_COLORS.length];
          const dash = OVERLAY_DASHES[idx % OVERLAY_DASHES.length];
          return `
            <div style="display:flex;align-items:center;gap:6px;">
              <svg width="24" height="8" viewBox="0 0 24 8">
                <line x1="0" y1="4" x2="24" y2="4" stroke="${color}" stroke-width="3" stroke-dasharray="${dash}" />
              </svg>
              <span>${esc(ov.algorithm_used.toUpperCase())} (cost ${ov.cost})</span>
            </div>
          `;
        })
        .join("");

      state.overlays.forEach((ov, idx) => {
        const path = ov.path || [];
        if (path.length < 2) return;
        const pts = path
          .map((id) => posMap.get(id))
          .filter(Boolean)
          .map((p) => `${p.x},${p.y}`)
          .join(" ");
        ovG.appendChild(
          createSvgEl("polyline", {
            points: pts,
            fill: "none",
            stroke: OVERLAY_COLORS[idx % OVERLAY_COLORS.length],
            "stroke-width": 3.5,
            "stroke-dasharray": OVERLAY_DASHES[idx % OVERLAY_DASHES.length],
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
            opacity: 0.85,
          })
        );
      });
      viewport.appendChild(ovG);
    } else {
      legendEl.style.display = "none";
      legendEl.innerHTML = "";
    }

    // Active route (coral dashed line + cumulative cost pills + start dot + destination pin)
    const activePath = state.route?.path || [];
    if (activePath.length >= 1) {
      const routeG = createSvgEl("g", { "aria-hidden": "true" });
      if (activePath.length >= 2) {
        const pts = activePath
          .map((id) => posMap.get(id))
          .filter(Boolean)
          .map((p) => `${p.x},${p.y}`)
          .join(" ");
        routeG.appendChild(
          createSvgEl("polyline", {
            points: pts,
            fill: "none",
            stroke: "var(--route)",
            "stroke-width": 5.5,
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
            class: "route-line-animated",
          })
        );
      }

      // Cumulative cost pills along the route
      let cumCost = 0;
      activePath.forEach((nodeId, idx) => {
        if (idx > 0) {
          const prev = activePath[idx - 1];
          const w =
            state.graphType === "unweighted"
              ? 1
              : Number(edgeWeightMap.get(`${prev}|${nodeId}`) ?? 0);
          cumCost += w;
        }
        const p = posMap.get(nodeId);
        if (!p) return;
        routeG.appendChild(
          createSvgEl("rect", {
            x: p.x + 10,
            y: p.y + 8,
            width: 24,
            height: 17,
            rx: 8.5,
            fill: "var(--route)",
          })
        );
        const cTxt = createSvgEl("text", {
          x: p.x + 22,
          y: p.y + 20,
          "text-anchor": "middle",
          "font-size": 10.5,
          "font-weight": 700,
          fill: "var(--bg-surface)",
        });
        cTxt.textContent = String(cumCost);
        routeG.appendChild(cTxt);
      });

      viewport.appendChild(routeG);
    }

    // Nodes & Labels
    const nodesG = createSvgEl("g");
    for (const n of nodes) {
      const p = posMap.get(n.id);
      const lp = labelPosMap.get(n.id);
      const isFrom = state.from === n.id || activePath[0] === n.id;
      const isTo =
        state.to === n.id ||
        (activePath.length > 1 && activePath[activePath.length - 1] === n.id);
      const isSelected = state.from === n.id || state.to === n.id;

      const nbrNames = (neighbors.get(n.id) || [])
        .map((x) => humanize(x.id))
        .join(", ");

      const nodeGroup = createSvgEl("g", {
        tabindex: 0,
        role: "button",
        "aria-label": `${humanize(n.id)}, connected to ${nbrNames}`,
        style: "cursor:pointer;",
        "data-node-id": n.id,
      });

      if (isSelected) {
        nodeGroup.appendChild(
          createSvgEl("circle", {
            cx: p.x,
            cy: p.y,
            r: 17,
            fill: "none",
            stroke: isTo ? "var(--route)" : "var(--primary)",
            "stroke-width": 2.5,
          })
        );
      }

      nodeGroup.appendChild(
        createSvgEl("circle", {
          cx: p.x,
          cy: p.y,
          r: 11,
          fill: isFrom ? "var(--primary)" : isTo ? "var(--route)" : "var(--bg-surface)",
          stroke: isFrom ? "var(--bg-surface)" : isTo ? "var(--bg-surface)" : "var(--text-muted)",
          "stroke-width": 2.5,
        })
      );

      if (isTo && activePath.length > 1) {
        // Destination pin inner dot
        nodeGroup.appendChild(
          createSvgEl("circle", {
            cx: p.x,
            cy: p.y,
            r: 4,
            fill: "var(--bg-surface)",
          })
        );
      }

      // Label chip
      nodeGroup.appendChild(
        createSvgEl("rect", {
          x: p.x + lp.dx,
          y: p.y + lp.dy,
          width: lp.w,
          height: lp.h,
          rx: 6,
          fill: "var(--bg-surface)",
          stroke: isSelected ? "var(--primary)" : "var(--border)",
          "stroke-width": 1,
        })
      );
      const label = createSvgEl("text", {
        x: p.x + lp.dx + lp.w / 2,
        y: p.y + lp.dy + 15,
        "text-anchor": "middle",
        "font-size": 11.5,
        "font-weight": 600,
        fill: "var(--text)",
      });
      label.textContent = lp.text;
      nodeGroup.appendChild(label);

      nodeGroup.addEventListener("click", (e) => {
        e.stopPropagation();
        handleNodeSelect(n.id);
      });
      nodeGroup.addEventListener("mouseenter", () => showTooltip(n.id));
      nodeGroup.addEventListener("mouseleave", hideTooltip);
      nodeGroup.addEventListener("focus", () => showTooltip(n.id));
      nodeGroup.addEventListener("blur", hideTooltip);
      nodeGroup.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          handleNodeSelect(n.id);
        } else if (e.key === "Escape") {
          state.from = null;
          state.to = null;
          render();
          emit("select", { from: null, to: null });
        } else if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)) {
          e.preventDefault();
          const nbrs = neighbors.get(n.id) || [];
          if (!nbrs.length) return;
          const dir = {
            ArrowUp: [0, -1],
            ArrowDown: [0, 1],
            ArrowLeft: [-1, 0],
            ArrowRight: [1, 0],
          }[e.key];
          let best = nbrs[0].id;
          let bestScore = -Infinity;
          for (const nb of nbrs) {
            const np = posMap.get(nb.id);
            const dx = np.x - p.x;
            const dy = np.y - p.y;
            const score = dx * dir[0] + dy * dir[1];
            if (score > bestScore) {
              bestScore = score;
              best = nb.id;
            }
          }
          svg.querySelector(`[data-node-id="${best}"]`)?.focus();
        }
      });

      nodesG.appendChild(nodeGroup);
    }
    viewport.appendChild(nodesG);

    svg.appendChild(viewport);
    applyTransform();
  }

  // Pan and zoom interactions
  let dragging = false;
  let dragStart = { x: 0, y: 0, panX: 0, panY: 0 };

  const onPointerDown = (e) => {
    if (e.target.closest("[data-node-id]")) return;
    dragging = true;
    dragStart = { x: e.clientX, y: e.clientY, panX: state.panX, panY: state.panY };
  };
  const onPointerMove = (e) => {
    if (!dragging) return;
    const rect = svg.getBoundingClientRect();
    const scale = vbWidth / Math.max(rect.width, 1);
    state.panX = dragStart.panX + (e.clientX - dragStart.x) * scale;
    state.panY = dragStart.panY + (e.clientY - dragStart.y) * scale;
    applyTransform();
  };
  const onPointerUp = () => {
    dragging = false;
  };
  const onWheel = (e) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.12 : 0.9;
    state.zoom = Math.max(0.6, Math.min(3.0, state.zoom * factor));
    applyTransform();
  };

  svg.addEventListener("pointerdown", onPointerDown);
  window.addEventListener("pointermove", onPointerMove);
  window.addEventListener("pointerup", onPointerUp);
  svg.addEventListener("wheel", onWheel, { passive: false });

  container.querySelectorAll("[data-map-zoom]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const action = btn.dataset.mapZoom;
      if (action === "in") state.zoom = Math.min(3.0, state.zoom * 1.2);
      else if (action === "out") state.zoom = Math.max(0.6, state.zoom / 1.2);
      else {
        state.zoom = 1;
        state.panX = 0;
        state.panY = 0;
      }
      applyTransform();
    });
  });

  render();

  return {
    /** Set and draw the active route result from /api/route or execute_pipeline. */
    setRoute(pathResult) {
      state.route = pathResult || null;
      if (pathResult?.path?.length >= 2) {
        state.from = pathResult.path[0];
        state.to = pathResult.path[pathResult.path.length - 1];
      }
      render();
    },
    /** Set overlay routes from /api/route/compare. */
    setOverlays(listOfRoutes) {
      state.overlays = Array.isArray(listOfRoutes) ? listOfRoutes : [];
      render();
    },
    /** Programmatically set From and To selected nodes. */
    setSelection(from, to) {
      state.from = from || null;
      state.to = to || null;
      render();
    },
    /** Set weighted or unweighted view mode (hides cost pills in unweighted mode). */
    setGraphType(graphType) {
      state.graphType = graphType || "weighted";
      render();
    },
    /** Highlight a specific road segment on hover/focus in the step list. */
    highlightEdge(a, b) {
      state.highlightedEdge = a && b ? [a, b] : null;
      render();
    },
    /** Subscribe to map events ('select'). */
    on(eventName, callback) {
      if (!state.listeners[eventName]) state.listeners[eventName] = [];
      state.listeners[eventName].push(callback);
    },
    /** Clean up global listeners and clear the container. */
    destroy() {
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerup", onPointerUp);
      container.innerHTML = "";
    },
  };
}
