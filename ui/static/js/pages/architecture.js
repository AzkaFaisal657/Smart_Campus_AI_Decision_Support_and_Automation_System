import { icon } from "../icons.js";

/** Render the Architecture & Glossary help page. */
export function renderArchitecturePage(container) {
  const glossary = [
    ["A* Search", "Informed graph search using f(n) = g(n) + h(n) to find optimal weighted routes efficiently."],
    ["Admissible Heuristic", "A heuristic h(n) that never overestimates the true remaining cost, guaranteeing A* optimality."],
    ["Forward Chaining", "Data-driven inference that repeatedly fires rules whose premises hold until no new facts are derived."],
    ["AC-3", "Arc Consistency algorithm that prunes infeasible domain values before and during CSP search."],
    ["MRV", "Minimum Remaining Values heuristic: chooses the CSP variable with the fewest legal values left."],
    ["Softmax", "Normalizes neural network output logits into a probability distribution summing to 1 across priority classes."],
  ];

  const rules = [
    "ANN predicts priority only and never grants permission or access.",
    "Logic / KB is the strict gatekeeper; a rejected request stops the pipeline immediately.",
    "CSP schedules rooms and slots only after Logic / KB approves the request.",
    "All domain computations run in Python modules; the browser UI only presents API responses.",
  ];

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">System Architecture</h1>
        <p class="page-subtitle">How the Smart Campus AI Decision Support &amp; Automation System routes and evaluates requests.</p>
      </div>
    </div>

    <div class="stack-lg">
      <section class="card stack">
        <div class="card-header" style="margin-bottom:0;">
          <div class="card-title-wrap">
            <span class="card-icon">${icon("layers", 18)}</span>
            <h2 class="card-title">Pipeline Lifecycle</h2>
          </div>
        </div>
        <svg viewBox="0 0 840 160" style="width:100%;height:auto;background:var(--bg-subtle);border-radius:var(--radius-sm);border:1px solid var(--border);" role="img" aria-label="Seven-stage Smart Campus pipeline diagram">
          <defs>
            <marker id="arch-arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
              <path d="M0,0 L0,6 L7,3 z" fill="var(--text-muted)" />
            </marker>
          </defs>
          ${[
            { x: 20, label: "Preprocessing", sub: "Validate & normalize" },
            { x: 138, label: "Router", sub: "Select pipeline" },
            { x: 256, label: "ANN", sub: "Priority only" },
            { x: 374, label: "Logic / KB", sub: "Gatekeeper" },
            { x: 492, label: "CSP", sub: "Room & slot" },
            { x: 610, label: "Search", sub: "Campus route" },
            { x: 728, label: "Final", sub: "Response" },
          ]
            .map(
              (s, idx) => `
            <rect x="${s.x}" y="42" width="96" height="62" rx="8" fill="var(--bg-surface)" stroke="${
              s.label === "Logic / KB" ? "var(--primary)" : "var(--border-strong)"
            }" stroke-width="${s.label === "Logic / KB" ? "2" : "1"}" />
            <text x="${s.x + 48}" y="68" text-anchor="middle" font-size="12" font-weight="600" fill="var(--text)">${s.label}</text>
            <text x="${s.x + 48}" y="86" text-anchor="middle" font-size="10" fill="var(--text-muted)">${s.sub}</text>
            ${
              idx < 6
                ? `<line x1="${s.x + 96}" y1="73" x2="${s.x + 118}" y2="73" stroke="var(--text-muted)" stroke-width="1.5" marker-end="url(#arch-arrow)" />`
                : ""
            }
          `
            )
            .join("")}
        </svg>
      </section>

      <div class="grid-2">
        <section class="card stack">
          <div class="card-header" style="margin-bottom:0;">
            <div class="card-title-wrap">
              <span class="card-icon">${icon("shield-check", 18)}</span>
              <h2 class="card-title">Hard System Rules</h2>
            </div>
          </div>
          <ol style="margin:0;padding-left:20px;display:flex;flex-direction:column;gap:8px;font-size:var(--text-sm);">
            ${rules.map((r) => `<li>${r}</li>`).join("")}
          </ol>
        </section>

        <section class="card stack">
          <div class="card-header" style="margin-bottom:0;">
            <div class="card-title-wrap">
              <span class="card-icon">${icon("book", 18)}</span>
              <h2 class="card-title">Glossary</h2>
            </div>
          </div>
          <dl style="margin:0;display:flex;flex-direction:column;gap:10px;font-size:var(--text-sm);">
            ${glossary
              .map(
                ([term, def]) => `
              <div>
                <dt style="font-weight:600;color:var(--text);">${term}</dt>
                <dd style="margin:2px 0 0 0;color:var(--text-muted);">${def}</dd>
              </div>
            `
              )
              .join("")}
          </dl>
        </section>
      </div>
    </div>
  `;
}
