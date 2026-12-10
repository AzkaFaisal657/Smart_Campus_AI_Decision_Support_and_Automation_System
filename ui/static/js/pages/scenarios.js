import { fetchScenarios, runScenarios } from "../api.js";
import { renderResultView } from "../components/resultView.js";
import { showToast } from "../components/toast.js";
import { icon } from "../icons.js";
import { esc, humanize, store } from "../store.js";

/** Render the Demo Scenarios page. */
export function renderScenariosPage(container) {
  let scenarios = [];
  let resultsById = new Map();
  let expandedResult = null;
  let runningAll = false;

  async function init() {
    try {
      scenarios = await fetchScenarios();
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function runOne(id) {
    try {
      const res = await runScenarios([id]);
      const ctx = res.results?.[0];
      if (ctx) {
        resultsById.set(id, ctx);
        expandedResult = ctx;
        render();
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function runAll() {
    runningAll = true;
    render();
    try {
      const res = await runScenarios();
      for (const ctx of res.results || []) {
        const rid = ctx.request?.request_id;
        if (rid) resultsById.set(rid, ctx);
      }
      runningAll = false;
      render();
      showToast(`Ran all ${res.count} demo scenarios.`, "success");
    } catch (err) {
      runningAll = false;
      render();
      showToast(err.message, "error");
    }
  }

  function loadIntoForm(sample) {
    Object.assign(store.draftRequest, {
      name: sample.name || "",
      role: sample.role || "student",
      request_type: sample.request_type || "Full_Service_Request",
      category: sample.category || "AI_Lab_Support",
      current_location: sample.current_location || "Hostel",
      destination: sample.destination || "AI_Lab",
      graph_type: sample.graph_type || "weighted",
      preferred_slot: sample.preferred_slot || 1,
      severity: sample.severity || 5,
      time_sensitivity: sample.time_sensitivity || 5,
      crowd_level: sample.crowd_level || 5,
      eligibility_claim: Boolean(sample.eligibility_claim),
      route_guidance: Boolean(sample.route_guidance),
      group_id: sample.group_id || "G4",
      query: sample.query || "",
      description_note: sample.description_note || "",
    });
    store.lastResult = null;
    window.location.hash = "#/request";
  }

  function render() {
    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Demo Scenarios</h1>
          <p class="page-subtitle">Run the 15 benchmark requests from <code>data/sample_requests.json</code>.</p>
        </div>
        <button type="button" class="btn btn-primary" id="scen-run-all" ${runningAll ? "disabled" : ""}>
          ${runningAll ? '<span class="spinner"></span> Running all...' : `${icon("play", 16)} Run all`}
        </button>
      </div>

      <div class="stack-lg">
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Type</th>
                <th>Person</th>
                <th>Note</th>
                <th>Decision</th>
                <th>Trace</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${scenarios
                .map((s) => {
                  const res = resultsById.get(s.request_id);
                  let decBadge = '<span class="field-helper">Not run</span>';
                  if (res) {
                    const dec = res.final_response?.decision || (res.rejected ? "rejected" : "accepted");
                    const isRej = res.rejected;
                    decBadge = `<span class="chip ${isRej ? "chip-danger" : "chip-success"}">${esc(dec)}${
                      isRej ? ` (${esc(res.rejection_stage)})` : ""
                    }</span>`;
                  }
                  return `
                    <tr>
                      <td class="tabular"><strong>${esc(s.request_id)}</strong></td>
                      <td>${esc(humanize(s.request_type))}</td>
                      <td>${esc(s.name)} (${esc(s.role)})</td>
                      <td class="field-helper">${esc(s.description_note || "")}</td>
                      <td>${decBadge}</td>
                      <td class="field-helper">${esc(res?.pipeline_trace || "—")}</td>
                      <td>
                        <div style="display:flex;gap:6px;">
                          <button type="button" class="btn btn-primary btn-sm" data-run-id="${esc(s.request_id)}">Run</button>
                          <button type="button" class="btn btn-secondary btn-sm" data-load-id="${esc(s.request_id)}">Load</button>
                        </div>
                      </td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>

        ${
          expandedResult
            ? `<section class="stack" aria-label="Selected scenario result">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <h2 class="card-title">Scenario Result: ${esc(expandedResult.request?.request_id)}</h2>
                  <button type="button" class="btn btn-ghost btn-sm" id="scen-close-res">${icon("x", 16)} Close</button>
                </div>
                <div id="scen-result-slot"></div>
              </section>`
            : ""
        }
      </div>
    `;

    container.querySelector("#scen-run-all")?.addEventListener("click", runAll);
    container.querySelectorAll("[data-run-id]").forEach((btn) => {
      btn.addEventListener("click", () => runOne(btn.dataset.runId));
    });
    container.querySelectorAll("[data-load-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sample = scenarios.find((x) => x.request_id === btn.dataset.loadId);
        if (sample) loadIntoForm(sample);
      });
    });

    if (expandedResult) {
      renderResultView(container.querySelector("#scen-result-slot"), expandedResult);
      container.querySelector("#scen-close-res")?.addEventListener("click", () => {
        expandedResult = null;
        render();
      });
    }
  }

  init();
}
