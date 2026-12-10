import { icon } from "../icons.js";
import { createCampusMap } from "../map/campusMap.js";
import { esc, humanize, store } from "../store.js";
import { renderPipelineTimeline } from "./pipelineTimeline.js";
import { showToast } from "./toast.js";

/** Compute cumulative step entries from a path and graph edges. */
export function buildRouteSteps(path, edges, graphType = "weighted") {
  const edgeMap = new Map();
  for (const e of edges || []) {
    edgeMap.set(`${e.from}|${e.to}`, e.weight);
    edgeMap.set(`${e.to}|${e.from}`, e.weight);
  }
  const steps = [];
  let cumulative = 0;
  for (let i = 0; i < (path || []).length - 1; i++) {
    const from = path[i];
    const to = path[i + 1];
    const cost = graphType === "unweighted" ? 1 : Number(edgeMap.get(`${from}|${to}`) ?? 0);
    cumulative += cost;
    steps.push({ from, to, cost, cumulative });
  }
  return steps;
}

/** Render the full pipeline result view into a container element. */
export function renderResultView(container, result, options = {}) {
  const req = result.request || {};
  const finalResp = result.final_response || {};
  const rejected = Boolean(result.rejected);
  const reqType = req.request_type || "";
  const isEligibility = reqType === "Eligibility_Check";
  const entailed = Boolean(result.eligibility?.entailed);

  let bannerClass = rejected ? "banner-danger" : "banner-success";
  let bannerIcon = rejected ? "x" : "check";
  let decisionLabel = rejected ? "REJECTED" : "APPROVED";
  if (isEligibility && !rejected) {
    bannerClass = entailed ? "banner-success" : "banner-info";
    bannerIcon = entailed ? "check" : "info";
    decisionLabel = entailed ? "ANSWERED — ENTAILED" : "ANSWERED — NOT ENTAILED";
  }

  const priority = result.priority || {};
  const hasPriority = Boolean(priority.final_priority);
  const elig = result.eligibility || {};
  const hasLogic =
    (result.modules_ran || []).includes("Logic_KB") ||
    result.rejection_stage === "Logic_KB";
  const assign = result.assignment || {};
  const hasCsp = Boolean(assign.assigned_room || assign.decision);
  const route = result.route || {};
  const hasRoute = Array.isArray(route.path) && route.path.length > 0;

  const probRows = ["urgent", "high", "normal", "low"]
    .map((cls) => {
      const p = Number(priority.mlp_probabilities?.[cls] ?? 0);
      const pct = (p * 100).toFixed(1);
      return `
        <div class="prob-row">
          <span>${esc(cls)}</span>
          <div class="prob-bar-bg"><div class="prob-bar-fill" style="width:${pct}%"></div></div>
          <span class="tabular" style="text-align:right;">${pct}%</span>
        </div>
      `;
    })
    .join("");

  const rulesChips = (elig.rules_fired || [])
    .map((rid) => `<span class="chip chip-primary">${esc(rid)}</span>`)
    .join(" ");

  const proofItems = Array.isArray(elig.proof_trace) && elig.proof_trace.length
    ? elig.proof_trace
    : elig.explanation
    ? [elig.explanation]
    : [];

  const isLongDenial = !elig.allowed && proofItems.join(" ").length > 160;
  const proofListHtml = `<ol style="margin:0;padding-left:20px;font-size:var(--text-sm);">${proofItems
    .map((step) => `<li>${esc(step)}</li>`)
    .join("")}</ol>`;

  const slotCells = [1, 2, 3, 4]
    .map((s) => {
      const isAssigned = Number(assign.assigned_slot) === s;
      const isPref = Number(req.preferred_slot) === s;
      const cls = [
        "slot-cell",
        isAssigned ? "is-assigned" : "",
        isPref ? "is-preferred" : "",
      ]
        .filter(Boolean)
        .join(" ");
      const tags = [];
      if (isAssigned) tags.push("Assigned");
      if (isPref) tags.push("Preferred");
      return `
        <div class="${cls}">
          <div class="tabular">Slot ${s}</div>
          <div class="field-helper">${tags.join(" · ") || "—"}</div>
        </div>
      `;
    })
    .join("");

  const routeSteps = hasRoute
    ? buildRouteSteps(route.path, store.graph?.edges || [], req.graph_type || "weighted")
    : [];

  container.innerHTML = `
    <div class="stack-lg">
      <div class="banner ${bannerClass}" role="status" aria-live="polite">
        <div style="display:flex;gap:12px;align-items:flex-start;">
          <span class="card-icon" style="background:var(--bg-surface);color:inherit;">${icon(bannerIcon, 18)}</span>
          <div>
            <h2 class="card-title" id="result-heading" tabindex="-1">${esc(decisionLabel)}</h2>
            <p class="field-helper" style="color:var(--text);margin-top:2px;">
              <strong class="tabular">${esc(req.request_id || finalResp.request_id || "REQ")}</strong>
              · ${esc(req.name || "User")} (${esc(req.role || "")})
              · ${esc(humanize(reqType))}
            </p>
            ${
              rejected
                ? `<p class="field-helper" style="color:var(--danger);margin-top:4px;font-weight:500;">Stopped at ${esc(result.rejection_stage)}: ${esc(result.rejection_reason)}</p>`
                : ""
            }
          </div>
        </div>
        <div class="card-actions">
          ${options.onEdit ? `<button type="button" class="btn btn-secondary btn-sm" id="res-edit-btn">Edit request</button>` : ""}
          ${options.onNew ? `<button type="button" class="btn btn-primary btn-sm" id="res-new-btn">New request</button>` : ""}
        </div>
      </div>

      <section class="card card-compact" aria-label="Pipeline execution">
        <div class="card-header" style="margin-bottom:12px;">
          <div class="card-title-wrap">
            <span class="card-icon">${icon("layers", 18)}</span>
            <h3 class="card-title" style="font-size:var(--text-base);">Pipeline Execution</h3>
          </div>
          <span class="field-helper">${esc(result.pipeline_trace || "")}</span>
        </div>
        ${renderPipelineTimeline(result.stages || [])}
      </section>

      <div class="grid-2">
        ${
          hasPriority
            ? `
          <section class="card">
            <div class="card-header">
              <div class="card-title-wrap">
                <span class="card-icon">${icon("network", 18)}</span>
                <h3 class="card-title">Priority (ANN)</h3>
              </div>
              <span class="chip chip-primary">${esc(priority.final_priority)}</span>
            </div>
            <div class="kv-grid" style="margin-bottom:16px;">
              <div class="kv-item">
                <span class="kv-label">MLP Class</span>
                <span class="kv-value">${esc(priority.final_priority)}</span>
              </div>
              <div class="kv-item">
                <span class="kv-label">Perceptron</span>
                <span class="kv-value">${esc(priority.binary_priority)}</span>
              </div>
              <div class="kv-item">
                <span class="kv-label">Confidence</span>
                <span class="kv-value tabular">${(Number(priority.confidence || 0) * 100).toFixed(1)}%</span>
              </div>
            </div>
            <div class="prob-list" style="margin-bottom:12px;">${probRows}</div>
            <p class="field-helper">
              ${icon("info", 14)} Priority only. It never grants permission. Logic / KB decides.
            </p>
          </section>
        `
            : ""
        }

        ${
          hasLogic
            ? `
          <section class="card">
            <div class="card-header">
              <div class="card-title-wrap">
                <span class="card-icon">${icon("shield-check", 18)}</span>
                <h3 class="card-title">Eligibility (Logic / KB)</h3>
              </div>
              <span class="chip ${elig.allowed ? "chip-success" : "chip-danger"}">
                ${icon(elig.allowed ? "check" : "x", 12)}
                ${elig.allowed ? "Allowed" : "Denied"}
              </span>
            </div>
            <p style="font-size:var(--text-sm);margin-bottom:12px;">
              ${esc(elig.english || (Array.isArray(elig.explanation) ? elig.explanation.join(" ") : elig.explanation) || "")}
            </p>
            ${rulesChips ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px;">${rulesChips}</div>` : ""}
            ${
              isLongDenial
                ? `<details><summary style="cursor:pointer;font-size:var(--text-sm);font-weight:500;color:var(--primary);">Show details</summary><div style="margin-top:8px;">${proofListHtml}</div></details>`
                : proofListHtml
            }
          </section>
        `
            : ""
        }

        ${
          hasCsp
            ? `
          <section class="card">
            <div class="card-header">
              <div class="card-title-wrap">
                <span class="card-icon">${icon("calendar-grid", 18)}</span>
                <h3 class="card-title">Assignment (CSP)</h3>
              </div>
              <span class="chip ${assign.decision === "rejected" ? "chip-danger" : "chip-success"}">
                ${esc(assign.decision || "approved")}
              </span>
            </div>
            <div class="kv-grid" style="margin-bottom:12px;">
              <div class="kv-item">
                <span class="kv-label">Assigned Room</span>
                <span class="kv-value">${esc(humanize(assign.assigned_room || "None"))}</span>
              </div>
              <div class="kv-item">
                <span class="kv-label">Assigned Slot</span>
                <span class="kv-value tabular">${assign.assigned_slot ? `Slot ${assign.assigned_slot}` : "None"}</span>
              </div>
            </div>
            <div class="slot-strip" style="margin-bottom:12px;">${slotCells}</div>
            <p class="field-helper">${esc(assign.notes || "")}</p>
          </section>
        `
            : ""
        }
      </div>

      ${
        hasRoute
          ? `
        <section class="card">
          <div class="card-header">
            <div class="card-title-wrap">
              <span class="card-icon">${icon("route", 18)}</span>
              <h3 class="card-title">Route Guidance (Search)</h3>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <span class="chip chip-primary">${esc(String(route.algorithm_used || "").toUpperCase())}</span>
              <span class="chip tabular">Cost ${esc(route.cost)}</span>
              <span class="chip tabular">${esc(route.steps)} steps</span>
            </div>
          </div>
          <div class="grid-2" style="align-items:start;">
            <div id="result-map-container"></div>
            <div>
              <h4 class="kv-label" style="margin-bottom:8px;">Step-by-step path</h4>
              <ol class="route-steps-list">
                ${routeSteps
                  .map(
                    (s) => `
                  <li class="route-step-item">
                    <span>${esc(humanize(s.from))} to ${esc(humanize(s.to))}</span>
                    <span class="tabular field-helper">cost ${s.cost} (total ${s.cumulative})</span>
                  </li>
                `
                  )
                  .join("")}
              </ol>
            </div>
          </div>
        </section>
      `
          : ""
      }

      <section class="card card-compact">
        <div class="card-header" style="margin-bottom:8px;">
          <div class="card-title-wrap">
            <span class="card-icon">${icon("info", 18)}</span>
            <h3 class="card-title" style="font-size:var(--text-base);">Final Response</h3>
          </div>
          <div class="card-actions">
            <button type="button" class="btn btn-secondary btn-sm" id="res-copy-btn">
              ${icon("copy", 14)} Copy as text
            </button>
            <button type="button" class="btn btn-secondary btn-sm" id="res-dl-btn">
              ${icon("download", 14)} Download JSON
            </button>
          </div>
        </div>
        <p style="font-size:var(--text-sm);">${esc(finalResp.message || "")}</p>
      </section>
    </div>
  `;

  if (hasRoute && store.graph) {
    const mapSlot = container.querySelector("#result-map-container");
    const mapCtrl = createCampusMap(mapSlot, store.graph, {
      graphType: req.graph_type || "weighted",
    });
    mapCtrl.setRoute(route);
  }

  container.querySelector("#res-edit-btn")?.addEventListener("click", () => options.onEdit());
  container.querySelector("#res-new-btn")?.addEventListener("click", () => options.onNew());
  container.querySelector("#res-copy-btn")?.addEventListener("click", async () => {
    const text = `${decisionLabel} (${req.request_id || ""})\nPipeline: ${result.pipeline_trace}\n${finalResp.message || ""}`;
    try {
      await navigator.clipboard.writeText(text);
      showToast("Copied response summary to clipboard.", "success");
    } catch (_e) {
      showToast("Could not access clipboard.", "error");
    }
  });
  container.querySelector("#res-dl-btn")?.addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(result, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${req.request_id || "smart-campus-result"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  });
}
