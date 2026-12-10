import { addKbFact, fetchKbState, fetchTruthTable, queryKb, resetKb } from "../api.js";
import { openModal } from "../components/modal.js";
import { attachSegmented, renderSegmented } from "../components/segmented.js";
import { showToast } from "../components/toast.js";
import { icon } from "../icons.js";
import { esc } from "../store.js";

/** Render the Knowledge Base & Logic Explorer page. */
export function renderKnowledgePage(container) {
  let activeTab = "query";
  let kbState = null;
  let queryText = "UsesLab(DrKhan, Lab1)";
  let queryResult = null;
  let queryError = "";
  let factText = "";
  let factError = "";
  let highlightedFacts = new Set();
  let propExpr = "~X & (Y | Z)";
  let propData = null;
  let propError = "";

  async function loadKb() {
    try {
      kbState = await fetchKbState();
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function runQuery(q) {
    queryText = q;
    queryError = "";
    try {
      queryResult = await queryKb(q);
    } catch (err) {
      queryError = err.message;
      queryResult = null;
    }
    render();
  }

  async function runTruthTable(expr) {
    propExpr = expr;
    propError = "";
    try {
      propData = await fetchTruthTable(expr);
    } catch (err) {
      propError = err.message;
      propData = null;
    }
    render();
  }

  function confirmReset() {
    const body = document.createElement("div");
    body.className = "stack";
    body.innerHTML = `
      <p style="font-size:var(--text-sm);">This will discard any facts added during this session and reload <code>data/knowledge_base.json</code>.</p>
      <div style="display:flex;justify-content:flex-end;gap:8px;">
        <button type="button" class="btn btn-secondary" id="kb-cancel-reset">Cancel</button>
        <button type="button" class="btn btn-danger" id="kb-confirm-reset">Reset knowledge base</button>
      </div>
    `;
    const close = openModal({ title: "Reset knowledge base?", iconName: "alert", contentEl: body });
    body.querySelector("#kb-cancel-reset").addEventListener("click", close);
    body.querySelector("#kb-confirm-reset").addEventListener("click", async () => {
      close();
      try {
        kbState = await resetKb();
        highlightedFacts.clear();
        showToast("Knowledge base reset to defaults.", "success");
        render();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  function renderQueryTab() {
    const examples = [
      "UsesLab(DrKhan, Lab1)",
      "Eligible(Sara, AI)",
      "CanRequest(Ali, AI_Lab_Support)",
      "CanScheduleViva(Ayesha, G1)",
    ];
    let resultHtml = "";
    if (queryResult) {
      const steps = Array.isArray(queryResult.explanation)
        ? queryResult.explanation
        : [queryResult.explanation];
      resultHtml = `
        <div class="banner ${queryResult.entailed ? "banner-success" : "banner-warning"}" style="margin-top:16px;">
          <div class="stack" style="gap:8px;width:100%;">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <span class="chip ${queryResult.entailed ? "chip-success" : "chip-warning"}">
                ${icon(queryResult.entailed ? "check" : "info", 12)}
                ${queryResult.entailed ? "ENTAILED" : "NOT ENTAILED"}
              </span>
              <code>${esc(queryResult.query)}</code>
            </div>
            <p style="font-size:var(--text-sm);">${esc(queryResult.english || "")}</p>
            <ol style="margin:0;padding-left:20px;font-size:var(--text-sm);">
              ${steps.map((s) => `<li>${esc(s)}</li>`).join("")}
            </ol>
          </div>
        </div>
      `;
    }
    return `
      <form id="kb-query-form" class="stack">
        <div class="field">
          <label class="field-label" for="kb-query-input">First-Order Logic query</label>
          <div class="input-row">
            <input class="input" id="kb-query-input" value="${esc(queryText)}"
              placeholder="UsesLab(DrKhan, Lab1)" ${queryError ? 'aria-invalid="true"' : ""} />
            <button type="submit" class="btn btn-primary">Evaluate query</button>
          </div>
          ${queryError ? `<div class="field-error">${esc(queryError)}</div>` : ""}
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
          <span class="field-helper">Examples:</span>
          ${examples.map((ex) => `<button type="button" class="chip chip-btn" data-ex-q="${esc(ex)}">${esc(ex)}</button>`).join("")}
        </div>
      </form>
      ${resultHtml}
    `;
  }

  function renderFactsTab() {
    if (!kbState) return '<p class="field-helper">Loading knowledge base...</p>';
    return `
      <div class="stack-lg">
        <form id="kb-fact-form" class="field">
          <label class="field-label" for="kb-fact-input">Add ground fact</label>
          <div class="input-row">
            <input class="input" id="kb-fact-input" value="${esc(factText)}"
              placeholder="e.g. Completed(Sara, ProgrammingFundamentals)"
              ${factError ? 'aria-invalid="true"' : ""} />
            <button type="submit" class="btn btn-primary">Add fact</button>
            <button type="button" class="btn btn-secondary" id="kb-reset-btn">Reset knowledge base</button>
          </div>
          ${factError ? `<div class="field-error">${esc(factError)}</div>` : ""}
        </form>

        <div class="grid-2">
          <div>
            <h3 class="kv-label" style="margin-bottom:8px;">Given facts (${kbState.given_facts.length})</h3>
            <div class="table-wrap" style="max-height:280px;overflow-y:auto;">
              <table class="data-table">
                <tbody>
                  ${kbState.given_facts
                    .map((f) => `<tr><td><code>${esc(f)}</code></td></tr>`)
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>

          <div>
            <h3 class="kv-label" style="margin-bottom:8px;">Derived facts (${kbState.derived_facts.length})</h3>
            <div class="table-wrap" style="max-height:280px;overflow-y:auto;">
              <table class="data-table">
                <tbody>
                  ${kbState.derived_facts
                    .map(
                      (f) =>
                        `<tr class="${highlightedFacts.has(f) ? "is-selected" : ""}"><td><code>${esc(f)}</code></td></tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div>
          <h3 class="kv-label" style="margin-bottom:8px;">Inference rules (${kbState.rules.length})</h3>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>ID</th><th>Rule</th></tr></thead>
              <tbody>
                ${kbState.rules
                  .map(
                    (r) => `
                  <tr>
                    <td><span class="chip chip-primary">${esc(r.id)}</span></td>
                    <td><code>${esc(r.rule_text)}</code></td>
                  </tr>
                `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  }

  function renderPropTab() {
    let tableHtml = "";
    if (propData) {
      const vars = propData.variables || [];
      tableHtml = `
        <div class="stack">
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  ${vars.map((v) => `<th>${esc(v)}</th>`).join("")}
                  <th>${esc(propData.expression)}</th>
                </tr>
              </thead>
              <tbody>
                ${(propData.rows || [])
                  .map(
                    (row) => `
                  <tr class="${row.result ? "is-selected" : ""}">
                    ${vars.map((v) => `<td class="tabular">${row[v] ? "T" : "F"}</td>`).join("")}
                    <td class="tabular"><strong>${row.result ? "True" : "False"}</strong></td>
                  </tr>
                `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>

          <div class="card card-compact" style="background:var(--bg-subtle);">
            <h3 class="kv-label" style="margin-bottom:6px;">Horn Forward Chaining Demo</h3>
            <p class="field-helper" style="margin-bottom:6px;">
              Clauses: ${(propData.horn_demo?.clauses || []).map((c) => `<code>${esc(c)}</code>`).join(" · ")}
            </p>
            <p style="font-size:var(--text-sm);">
              Inferred symbols: <strong>${esc((propData.horn_demo?.inferred || []).join(", "))}</strong>
              · Query <code>${esc(propData.horn_demo?.query)}</code>:
              <strong>${propData.horn_demo?.entailed ? "Entailed" : "Not entailed"}</strong>
            </p>
          </div>
        </div>
      `;
    }

    return `
      <div class="stack">
        <form id="kb-prop-form" class="field">
          <label class="field-label" for="kb-prop-input">Propositional expression</label>
          <div class="input-row">
            <input class="input" id="kb-prop-input" value="${esc(propExpr)}" ${propError ? 'aria-invalid="true"' : ""} />
            <button type="submit" class="btn btn-primary">Build truth table</button>
          </div>
          <div class="field-helper">Operators: <code>~</code> (NOT), <code>&amp;</code> (AND), <code>|</code> (OR), <code>-&gt;</code> (IMPLIES), <code>&lt;-&gt;</code> (IFF).</div>
          ${propError ? `<div class="field-error">${esc(propError)}</div>` : ""}
        </form>
        ${tableHtml}
      </div>
    `;
  }

  function render() {
    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Knowledge &amp; Logic</h1>
          <p class="page-subtitle">Inspect the First-Order Logic gatekeeper, forward-chaining derivations, and truth tables.</p>
        </div>
      </div>

      <div class="card stack">
        <div>
          ${renderSegmented({
            id: "kb-tabs-seg",
            label: "Knowledge sections",
            value: activeTab,
            options: [
              { value: "query", label: "Query" },
              { value: "facts", label: "Facts and rules" },
              { value: "prop", label: "Propositional" },
            ],
          })}
        </div>
        ${activeTab === "query" ? renderQueryTab() : activeTab === "facts" ? renderFactsTab() : renderPropTab()}
      </div>
    `;

    attachSegmented(container.querySelector("#kb-tabs-seg"), (val) => {
      activeTab = val;
      if (val === "prop" && !propData) runTruthTable(propExpr);
      else render();
    });

    container.querySelector("#kb-query-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      runQuery(container.querySelector("#kb-query-input").value);
    });
    container.querySelectorAll("[data-ex-q]").forEach((btn) => {
      btn.addEventListener("click", () => runQuery(btn.dataset.exQ));
    });

    container.querySelector("#kb-fact-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      factText = container.querySelector("#kb-fact-input").value;
      factError = "";
      try {
        const res = await addKbFact(factText);
        highlightedFacts = new Set(res.newly_derived || []);
        factText = "";
        kbState = await fetchKbState();
        showToast(
          res.added
            ? `Added fact. Newly derived: ${(res.newly_derived || []).length}`
            : "Fact was already in the knowledge base.",
          "success"
        );
        render();
      } catch (err) {
        factError = err.message;
        render();
      }
    });
    container.querySelector("#kb-reset-btn")?.addEventListener("click", confirmReset);

    container.querySelector("#kb-prop-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      runTruthTable(container.querySelector("#kb-prop-input").value);
    });
  }

  loadKb();
  runQuery(queryText);
}
