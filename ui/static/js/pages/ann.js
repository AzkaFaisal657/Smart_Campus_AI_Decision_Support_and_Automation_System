import { fetchAnnReport, predictAnn } from "../api.js";
import { attachSliderStepper, renderSliderStepper } from "../components/stepper.js";
import { showToast } from "../components/toast.js";
import { icon } from "../icons.js";
import { esc, humanize, store } from "../store.js";

/** Render the ANN Priority Predictor & Model Report page. */
export function renderAnnPage(container) {
  let report = null;
  let predResult = null;
  const form = {
    role: "student",
    category: "AI_Lab_Support",
    current_location: "Hostel",
    severity: 8,
    time_sensitivity: 9,
    crowd_level: 5,
    eligibility_claim: true,
  };

  async function init() {
    try {
      const [rep, pred] = await Promise.all([fetchAnnReport(), predictAnn(form)]);
      report = rep;
      predResult = pred;
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function runPredict() {
    try {
      predResult = await predictAnn(form);
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderConfusionMatrix(matrix, labels, title) {
    const maxVal = Math.max(1, ...matrix.flat());
    return `
      <div>
        <h3 class="kv-label" style="margin-bottom:8px;">${esc(title)}</h3>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>True \\ Pred</th>
                ${labels.map((l) => `<th style="text-align:center;">${esc(l)}</th>`).join("")}
              </tr>
            </thead>
            <tbody>
              ${matrix
                .map(
                  (row, rIdx) => `
                <tr>
                  <td><strong>${esc(labels[rIdx])}</strong></td>
                  ${row
                    .map((val, cIdx) => {
                      const alpha = (0.08 + (val / maxVal) * 0.35).toFixed(2);
                      const bg = rIdx === cIdx ? `rgba(11, 92, 168, ${alpha})` : "transparent";
                      return `<td class="heatmap-cell" style="background:${bg};">${val}</td>`;
                    })
                    .join("")}
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  function renderNetworkSvg() {
    const layers = [
      { count: 7, x: 90, label: "Input (7)" },
      { count: 4, x: 250, label: "Hidden 1 (4, ReLU)" },
      { count: 3, x: 410, label: "Hidden 2 (3, ReLU)" },
      { count: 4, x: 570, label: "Output (4, Softmax)" },
    ];
    const inputNames = report?.architecture?.feature_order || [];
    const outNames = report?.architecture?.output_order || [];
    const h = 260;

    const getY = (idx, count) => ((idx + 1) * h) / (count + 1);
    let lines = "";
    for (let l = 0; l < layers.length - 1; l++) {
      const a = layers[l];
      const b = layers[l + 1];
      for (let i = 0; i < a.count; i++) {
        for (let j = 0; j < b.count; j++) {
          lines += `<line x1="${a.x}" y1="${getY(i, a.count)}" x2="${b.x}" y2="${getY(j, b.count)}" stroke="var(--border-strong)" stroke-width="1" />`;
        }
      }
    }

    let nodes = "";
    layers.forEach((layer, lIdx) => {
      nodes += `<text x="${layer.x}" y="18" text-anchor="middle" font-size="11" font-weight="600" fill="var(--text-muted)">${esc(layer.label)}</text>`;
      for (let i = 0; i < layer.count; i++) {
        const cy = getY(i, layer.count);
        nodes += `<circle cx="${layer.x}" cy="${cy}" r="10" fill="var(--primary-soft)" stroke="var(--primary)" stroke-width="2" />`;
        if (lIdx === 0 && inputNames[i]) {
          nodes += `<text x="${layer.x - 16}" y="${cy + 4}" text-anchor="end" font-size="10.5" fill="var(--text)">${esc(inputNames[i])}</text>`;
        }
        if (lIdx === layers.length - 1 && outNames[i]) {
          nodes += `<text x="${layer.x + 16}" y="${cy + 4}" text-anchor="start" font-size="10.5" font-weight="600" fill="var(--text)">${esc(outNames[i])}</text>`;
        }
      }
    });

    return `
      <svg viewBox="0 0 680 270" style="width:100%;height:auto;background:var(--bg-subtle);border-radius:var(--radius-sm);border:1px solid var(--border);" role="img" aria-label="7-4-3-4 MLP architecture diagram">
        ${lines}
        ${nodes}
      </svg>
    `;
  }

  function render() {
    const meta = store.meta;
    const probRows = ["urgent", "high", "normal", "low"]
      .map((cls) => {
        const p = Number(predResult?.mlp_probabilities?.[cls] ?? 0);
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

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">ANN Priority Predictor &amp; Model Report</h1>
          <p class="page-subtitle">Perceptron (binary) and 7–4–3–4 MLP (4-class) trained from scratch with NumPy.</p>
        </div>
      </div>

      <div class="stack-lg">
        <section class="card stack">
          <div class="card-header" style="margin-bottom:0;">
            <div class="card-title-wrap">
              <span class="card-icon">${icon("network", 18)}</span>
              <h2 class="card-title">Hypothetical Request Predictor</h2>
            </div>
          </div>

          <div class="grid-2" style="align-items:start;">
            <div class="stack">
              <div class="grid-2">
                <div class="field">
                  <label class="field-label" for="ann-role">Role</label>
                  <select class="select" id="ann-role">
                    ${meta.roles.map((r) => `<option value="${r}" ${r === form.role ? "selected" : ""}>${r}</option>`).join("")}
                  </select>
                </div>
                <div class="field">
                  <label class="field-label" for="ann-cat">Category</label>
                  <select class="select" id="ann-cat">
                    ${meta.categories.map((c) => `<option value="${c.id}" ${c.id === form.category ? "selected" : ""}>${esc(c.label)}</option>`).join("")}
                  </select>
                </div>
              </div>

              <div class="field">
                <label class="field-label" for="ann-loc">Current location</label>
                <select class="select" id="ann-loc">
                  ${meta.locations.map((l) => `<option value="${l}" ${l === form.current_location ? "selected" : ""}>${esc(humanize(l))}</option>`).join("")}
                </select>
              </div>

              ${renderSliderStepper({ id: "ann-sev", label: "Severity", value: form.severity })}
              ${renderSliderStepper({ id: "ann-ts", label: "Time sensitivity", value: form.time_sensitivity })}
              ${renderSliderStepper({ id: "ann-crowd", label: "Crowd level", value: form.crowd_level })}

              <label class="toggle-row">
                <span class="field-label">Eligibility claim</span>
                <span class="toggle-switch">
                  <input type="checkbox" id="ann-elig" ${form.eligibility_claim ? "checked" : ""} />
                  <span class="toggle-track"></span>
                </span>
              </label>

              <button type="button" class="btn btn-primary" id="ann-predict-btn">Predict priority</button>
            </div>

            <div class="card card-compact stack" style="background:var(--bg-subtle);">
              ${
                predResult
                  ? `
                <div class="kv-grid">
                  <div class="kv-item">
                    <span class="kv-label">MLP Priority</span>
                    <span class="kv-value">${esc(predResult.final_priority)}</span>
                  </div>
                  <div class="kv-item">
                    <span class="kv-label">Perceptron</span>
                    <span class="kv-value">${esc(predResult.binary_priority)}</span>
                  </div>
                  <div class="kv-item">
                    <span class="kv-label">Confidence</span>
                    <span class="kv-value tabular">${(Number(predResult.confidence || 0) * 100).toFixed(1)}%</span>
                  </div>
                  <div class="kv-item">
                    <span class="kv-label">Graph Distance</span>
                    <span class="kv-value tabular">${esc(predResult.distance_used)} (to ${esc(humanize(predResult.destination_room))})</span>
                  </div>
                </div>
                <div class="prob-list">${probRows}</div>
                <p class="field-helper">${icon("info", 14)} Priority only. It never grants permission. Logic / KB decides.</p>
              `
                  : '<p class="field-helper">Click Predict priority to evaluate.</p>'
              }
            </div>
          </div>
        </section>

        ${
          report
            ? `
          <section class="card stack">
            <div class="card-header" style="margin-bottom:0;">
              <div class="card-title-wrap">
                <span class="card-icon">${icon("shield-check", 18)}</span>
                <h2 class="card-title">Held-Out Test Split Report</h2>
              </div>
              <span class="field-helper tabular">Test samples: ${esc(report.test_size)} / ${esc(report.dataset_size)}</span>
            </div>
            <p class="field-helper">Computed from the saved weights on the held-out test split.</p>

            <div class="kv-grid">
              <div class="kv-item">
                <span class="kv-label">Perceptron Binary Accuracy</span>
                <span class="kv-value tabular">${(report.perceptron.accuracy * 100).toFixed(2)}%</span>
              </div>
              <div class="kv-item">
                <span class="kv-label">MLP 4-Class Accuracy</span>
                <span class="kv-value tabular">${(report.mlp.accuracy * 100).toFixed(2)}%</span>
              </div>
              <div class="kv-item">
                <span class="kv-label">Perceptron ↔ MLP Agreement</span>
                <span class="kv-value tabular">${(report.comparison.perceptron_mlp_agreement * 100).toFixed(2)}%</span>
              </div>
            </div>

            <div class="grid-2">
              ${renderConfusionMatrix(report.mlp.confusion_matrix, report.mlp_labels, "MLP Confusion Matrix")}
              ${renderConfusionMatrix(report.perceptron.confusion_matrix, report.binary_labels, "Perceptron Confusion Matrix")}
            </div>

            <div>
              <h3 class="kv-label" style="margin-bottom:8px;">MLP Per-Class Precision &amp; Recall</h3>
              <div class="table-wrap">
                <table class="data-table">
                  <thead><tr><th>Class</th><th>Precision</th><th>Recall</th></tr></thead>
                  <tbody>
                    ${report.mlp_labels
                      .map((cls) => {
                        const m = report.mlp.per_class[cls] || {};
                        return `<tr><td><strong>${esc(cls)}</strong></td><td class="tabular">${(m.precision * 100).toFixed(1)}%</td><td class="tabular">${(m.recall * 100).toFixed(1)}%</td></tr>`;
                      })
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>

            <div>
              <h3 class="kv-label" style="margin-bottom:8px;">7–4–3–4 MLP Architecture</h3>
              ${renderNetworkSvg()}
            </div>
          </section>
        `
            : ""
        }
      </div>
    `;

    container.querySelector("#ann-role")?.addEventListener("change", (e) => {
      form.role = e.target.value;
    });
    container.querySelector("#ann-cat")?.addEventListener("change", (e) => {
      form.category = e.target.value;
    });
    container.querySelector("#ann-loc")?.addEventListener("change", (e) => {
      form.current_location = e.target.value;
    });
    container.querySelector("#ann-elig")?.addEventListener("change", (e) => {
      form.eligibility_claim = e.target.checked;
    });
    [
      ["ann-sev", "severity"],
      ["ann-ts", "time_sensitivity"],
      ["ann-crowd", "crowd_level"],
    ].forEach(([id, key]) => {
      const el = container.querySelector(`[data-slider-stepper="${id}"]`);
      if (el) attachSliderStepper(el, { min: 1, max: 10, value: form[key], onChange: (v) => (form[key] = v) });
    });
    container.querySelector("#ann-predict-btn")?.addEventListener("click", runPredict);
  }

  init();
}
