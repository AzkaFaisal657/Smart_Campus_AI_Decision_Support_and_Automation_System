import { compareRoutes, findRoute } from "../api.js";
import { buildRouteSteps } from "../components/resultView.js";
import { attachSegmented, renderSegmented } from "../components/segmented.js";
import { showToast } from "../components/toast.js";
import { icon } from "../icons.js";
import { createCampusMap } from "../map/campusMap.js";
import { esc, humanize, store } from "../store.js";

const ALGO_LABELS = {
  auto: "Automatic (Policy)",
  bfs: "BFS",
  dfs: "DFS",
  dls: "DLS",
  ids: "IDS",
  ucs: "UCS",
  bidirectional_bfs: "Bidirectional BFS",
  greedy: "Greedy Best-First",
  astar: "A* Search",
  rbfs: "RBFS",
};

/** Parse query params from the current URL hash (e.g. #/map?from=Hostel&to=AI_Lab). */
function readHashParams() {
  const hash = window.location.hash || "";
  const idx = hash.indexOf("?");
  if (idx === -1) return new URLSearchParams();
  return new URLSearchParams(hash.slice(idx + 1));
}

/** Update URL hash params without triggering a full page reload. */
function writeHashParams(params) {
  const qs = params.toString();
  const next = qs ? `#/map?${qs}` : "#/map";
  if (window.location.hash !== next) {
    history.replaceState(null, "", next);
  }
}

/** Render the Campus Map & Search Lab page. */
export function renderMapPage(container) {
  const meta = store.meta;
  const graph = store.graph;
  const qp = readHashParams();

  let from = qp.get("from") || "Hostel";
  let to = qp.get("to") || "AI_Lab";
  let graphType = qp.get("graph") === "unweighted" ? "unweighted" : "weighted";
  let algorithm = qp.get("algo") || "auto";
  let currentRoute = null;
  let compareRows = [];
  let selectedOverlayAlgos = new Set();
  let mapCtrl = null;

  const locOptions = (selected) =>
    `<option value="">Select...</option>` +
    meta.locations
      .map(
        (loc) =>
          `<option value="${esc(loc)}" ${loc === selected ? "selected" : ""}>${esc(humanize(loc))}</option>`
      )
      .join("");

  const algoOptions = meta.algorithms
    .map(
      (a) =>
        `<option value="${esc(a)}" ${a === algorithm ? "selected" : ""}>${esc(ALGO_LABELS[a] || a.toUpperCase())}</option>`
    )
    .join("");

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Campus Map &amp; Search Lab</h1>
        <p class="page-subtitle">Explore the 13-node campus graph, compute routes, and compare all nine search algorithms.</p>
      </div>
    </div>

    <div class="map-lab-layout">
      <div class="map-panel">
        <section class="card card-compact stack" aria-label="Route controls">
          <div style="display:grid;grid-template-columns:1fr auto 1fr;gap:8px;align-items:end;">
            <div class="field">
              <label class="field-label" for="map-from">From</label>
              <select class="select" id="map-from">${locOptions(from)}</select>
            </div>
            <button type="button" class="btn-icon" id="map-swap-btn" aria-label="Swap origin and destination" title="Swap">
              ${icon("swap", 16)}
            </button>
            <div class="field">
              <label class="field-label" for="map-to">To</label>
              <select class="select" id="map-to">${locOptions(to)}</select>
            </div>
          </div>

          <div class="field">
            <span class="field-label">Graph type</span>
            ${renderSegmented({
              id: "map-graph-seg",
              label: "Graph type",
              value: graphType,
              options: [
                { value: "weighted", label: "Weighted" },
                { value: "unweighted", label: "Unweighted" },
              ],
            })}
          </div>

          <div class="field">
            <label class="field-label" for="map-algo">Search algorithm</label>
            <select class="select" id="map-algo">${algoOptions}</select>
          </div>

          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button type="button" class="btn btn-primary" id="map-find-btn" style="flex:1;">
              ${icon("route", 16)} Find route
            </button>
            <button type="button" class="btn btn-secondary" id="map-clear-btn">
              ${icon("x", 16)} Clear route
            </button>
          </div>
        </section>

        <section class="card card-compact stack" id="map-summary-card" aria-live="polite"></section>
      </div>

      <div class="stack">
        <div id="map-canvas-slot"></div>

        <section class="card card-compact stack">
          <div class="card-header" style="margin-bottom:0;">
            <div class="card-title-wrap">
              <span class="card-icon">${icon("layers", 18)}</span>
              <h2 class="card-title" style="font-size:var(--text-base);">Compare All Nine Algorithms</h2>
            </div>
            <button type="button" class="btn btn-secondary btn-sm" id="map-compare-btn">
              ${icon("play", 14)} Run comparison
            </button>
          </div>
          <div id="map-compare-slot">
            <p class="field-helper">Run comparison to see cost, steps, nodes expanded, and overlay multiple routes on the map.</p>
          </div>
        </section>
      </div>
    </div>
  `;

  const fromSelect = container.querySelector("#map-from");
  const toSelect = container.querySelector("#map-to");
  const algoSelect = container.querySelector("#map-algo");
  const summaryCard = container.querySelector("#map-summary-card");
  const compareSlot = container.querySelector("#map-compare-slot");

  mapCtrl = createCampusMap(container.querySelector("#map-canvas-slot"), graph, {
    graphType,
    from,
    to,
  });

  function syncUrl() {
    const p = new URLSearchParams();
    if (from) p.set("from", from);
    if (to) p.set("to", to);
    p.set("graph", graphType);
    p.set("algo", algorithm);
    writeHashParams(p);
  }

  function renderSummary() {
    if (!currentRoute) {
      summaryCard.innerHTML = `
        <div class="empty-state" style="padding:16px 8px;">
          <p class="field-helper">Select From and To on the map or dropdowns, then click Find route.</p>
        </div>
      `;
      return;
    }

    const steps = buildRouteSteps(currentRoute.path, graph.edges, graphType);
    const timeMs = (Number(currentRoute.execution_time || 0) * 1000).toFixed(2);
    summaryCard.innerHTML = `
      <div class="card-header" style="margin-bottom:4px;">
        <div class="card-title-wrap">
          <span class="card-icon">${icon("route", 16)}</span>
          <h2 class="card-title" style="font-size:var(--text-base);">${esc(String(currentRoute.algorithm_used || "").toUpperCase())}</h2>
        </div>
        <span class="chip ${currentRoute.is_optimal ? "chip-success" : "chip-warning"}">
          ${icon(currentRoute.is_optimal ? "check" : "info", 12)}
          ${currentRoute.is_optimal ? "Optimal" : "Suboptimal"}
        </span>
      </div>
      <p class="field-helper">${esc(currentRoute.policy_reason || "")}</p>
      <div class="kv-grid">
        <div class="kv-item">
          <span class="kv-label">Total Cost</span>
          <span class="kv-value tabular">${esc(currentRoute.cost)}</span>
        </div>
        <div class="kv-item">
          <span class="kv-label">Steps</span>
          <span class="kv-value tabular">${esc(currentRoute.steps)}</span>
        </div>
        <div class="kv-item">
          <span class="kv-label">Expanded</span>
          <span class="kv-value tabular">${esc(currentRoute.nodes_expanded)}</span>
        </div>
        <div class="kv-item">
          <span class="kv-label">Time</span>
          <span class="kv-value tabular">${timeMs} ms</span>
        </div>
      </div>
      <div>
        <div class="kv-label" style="margin-bottom:6px;">Route steps</div>
        <ol class="route-steps-list">
          ${
            steps.length
              ? steps
                  .map(
                    (s, i) => `
              <li class="route-step-item" tabindex="0" data-step-idx="${i}">
                <span>${esc(humanize(s.from))} to ${esc(humanize(s.to))}</span>
                <span class="tabular field-helper">cost ${s.cost} (total ${s.cumulative})</span>
              </li>
            `
                  )
                  .join("")
              : `<li class="route-step-item"><span>Already at ${esc(humanize(from))}</span><span class="tabular field-helper">cost 0</span></li>`
          }
        </ol>
      </div>
    `;

    summaryCard.querySelectorAll("[data-step-idx]").forEach((el) => {
      const s = steps[Number(el.dataset.stepIdx)];
      if (!s) return;
      el.addEventListener("mouseenter", () => mapCtrl.highlightEdge(s.from, s.to));
      el.addEventListener("focus", () => mapCtrl.highlightEdge(s.from, s.to));
      el.addEventListener("mouseleave", () => mapCtrl.highlightEdge(null, null));
      el.addEventListener("blur", () => mapCtrl.highlightEdge(null, null));
    });
  }

  function renderCompareTable() {
    if (!compareRows.length) return;
    compareSlot.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Overlay</th>
              <th>Algorithm</th>
              <th>Cost</th>
              <th>Steps</th>
              <th>Expanded</th>
              <th>Optimal</th>
            </tr>
          </thead>
          <tbody>
            ${compareRows
              .map((row) => {
                const checked = selectedOverlayAlgos.has(row.algorithm_used);
                return `
                  <tr class="is-clickable ${checked ? "is-selected" : ""}" data-algo-row="${esc(row.algorithm_used)}">
                    <td>
                      <input type="checkbox" aria-label="Overlay ${esc(row.algorithm_used)}" ${checked ? "checked" : ""} />
                    </td>
                    <td><strong>${esc(row.algorithm_used.toUpperCase())}</strong></td>
                    <td class="tabular">${row.error ? "—" : esc(row.cost)}</td>
                    <td class="tabular">${row.error ? "—" : esc(row.steps)}</td>
                    <td class="tabular">${row.error ? "—" : esc(row.nodes_expanded)}</td>
                    <td>
                      ${
                        row.is_optimal
                          ? `<span class="chip chip-success">${icon("check", 12)} Optimal</span>`
                          : `<span class="chip">No</span>`
                      }
                    </td>
                  </tr>
                `;
              })
              .join("")}
          </tbody>
        </table>
      </div>
    `;

    compareSlot.querySelectorAll("[data-algo-row]").forEach((tr) => {
      tr.addEventListener("click", (e) => {
        const algo = tr.dataset.algoRow;
        if (selectedOverlayAlgos.has(algo)) selectedOverlayAlgos.delete(algo);
        else selectedOverlayAlgos.add(algo);
        const overlays = compareRows.filter((r) => selectedOverlayAlgos.has(r.algorithm_used));
        mapCtrl.setOverlays(overlays);
        renderCompareTable();
        if (e.target.tagName !== "INPUT") {
          tr.querySelector("input")?.focus();
        }
      });
    });
  }

  async function runRoute() {
    if (!from || !to) {
      showToast("Choose both From and To locations.", "error");
      return;
    }
    syncUrl();
    try {
      const res = await findRoute({ start: from, goal: to, graph_type: graphType, algorithm });
      currentRoute = res;
      mapCtrl.setSelection(from, to);
      mapCtrl.setRoute(res);
      renderSummary();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function runCompare() {
    if (!from || !to) {
      showToast("Choose both From and To locations.", "error");
      return;
    }
    try {
      const res = await compareRoutes({ start: from, goal: to, graph_type: graphType });
      compareRows = res.rows || [];
      selectedOverlayAlgos.clear();
      mapCtrl.setOverlays([]);
      renderCompareTable();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  mapCtrl.on("select", ({ from: f, to: t }) => {
    from = f || "";
    to = t || "";
    fromSelect.value = from;
    toSelect.value = to;
    if (from && to) runRoute();
    else {
      currentRoute = null;
      mapCtrl.setRoute(null);
      renderSummary();
    }
  });

  fromSelect.addEventListener("change", () => {
    from = fromSelect.value;
    mapCtrl.setSelection(from, to);
    if (from && to) runRoute();
  });
  toSelect.addEventListener("change", () => {
    to = toSelect.value;
    mapCtrl.setSelection(from, to);
    if (from && to) runRoute();
  });
  container.querySelector("#map-swap-btn").addEventListener("click", () => {
    [from, to] = [to, from];
    fromSelect.value = from;
    toSelect.value = to;
    mapCtrl.setSelection(from, to);
    if (from && to) runRoute();
  });

  attachSegmented(container.querySelector("#map-graph-seg"), (val) => {
    graphType = val;
    mapCtrl.setGraphType(graphType);
    if (from && to) runRoute();
    if (compareRows.length) runCompare();
  });

  algoSelect.addEventListener("change", () => {
    algorithm = algoSelect.value;
    if (from && to) runRoute();
  });

  container.querySelector("#map-find-btn").addEventListener("click", runRoute);
  container.querySelector("#map-clear-btn").addEventListener("click", () => {
    from = "";
    to = "";
    fromSelect.value = "";
    toSelect.value = "";
    currentRoute = null;
    compareRows = [];
    selectedOverlayAlgos.clear();
    mapCtrl.setSelection(null, null);
    mapCtrl.setRoute(null);
    mapCtrl.setOverlays([]);
    renderSummary();
    compareSlot.innerHTML =
      '<p class="field-helper">Run comparison to see cost, steps, nodes expanded, and overlay multiple routes on the map.</p>';
    writeHashParams(new URLSearchParams());
  });
  container.querySelector("#map-compare-btn").addEventListener("click", runCompare);

  if (from && to) runRoute();
  else renderSummary();

  return () => mapCtrl?.destroy();
}
