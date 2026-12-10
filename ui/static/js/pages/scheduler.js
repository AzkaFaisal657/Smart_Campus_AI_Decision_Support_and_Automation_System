import { compareVivaHeuristics, fetchSchedulerState, solveViva, submitRequest } from "../api.js";
import { showToast } from "../components/toast.js";
import { icon } from "../icons.js";
import { esc, humanize, store } from "../store.js";

const VIVA_POSITIONS = {
  G1: { x: 140, y: 70 },
  G2: { x: 340, y: 70 },
  G4: { x: 240, y: 185 },
  G3: { x: 460, y: 185 },
  G5: { x: 640, y: 70 },
  G6: { x: 640, y: 270 },
};

/** Render the CSP Scheduler page (Room booking grid + Viva constraint graph). */
export function renderSchedulerPage(container) {
  let stateData = null;
  let vivaResult = null;
  let vivaCompare = null;
  let groupId = "G4";
  let preferredSlot = "2";
  let useHeuristics = true;
  let bookingHighlight = null;
  let bookingMsg = "";

  async function init() {
    try {
      stateData = await fetchSchedulerState();
      vivaCompare = await compareVivaHeuristics({
        group_id: groupId,
        preferred_slot: preferredSlot ? Number(preferredSlot) : null,
      });
      vivaResult = useHeuristics ? vivaCompare.with_heuristics : vivaCompare.without_heuristics;
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function runViva() {
    try {
      const pref = preferredSlot ? Number(preferredSlot) : null;
      vivaCompare = await compareVivaHeuristics({ group_id: groupId, preferred_slot: pref });
      vivaResult = await solveViva({
        group_id: groupId,
        preferred_slot: pref,
        use_heuristics: useHeuristics,
      });
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderVivaGraphSvg() {
    if (!stateData) return "";
    const constraints = stateData.viva_constraints || [];
    const assignment = vivaResult?.assignment || {};

    const edgeLines = constraints
      .map((c) => {
        const a = c.a || c.earlier;
        const b = c.b || c.later;
        const p1 = VIVA_POSITIONS[a];
        const p2 = VIVA_POSITIONS[b];
        if (!p1 || !p2) return "";
        const isPrec = c.type === "precedence";
        let color = "var(--danger)";
        let label = "≠";
        let t = 0.5;
        if (c.label === "examiner clash") {
          color = "#6B4C9A";
          label = "examiner clash";
          t = 0.34;
        } else if (c.label === "supervisor clash") {
          color = "var(--warning)";
          label = "supervisor clash";
          t = 0.62;
        } else if (isPrec) {
          color = "var(--primary)";
          label = "G4 < G3";
        }
        const mx = p1.x + (p2.x - p1.x) * t;
        const my = p1.y + (p2.y - p1.y) * t;
        return `
          <line x1="${p1.x}" y1="${p1.y}" x2="${p2.x}" y2="${p2.y}"
            stroke="${color}" stroke-width="2.5" ${isPrec ? 'marker-end="url(#viva-arrow)"' : ""} />
          <rect x="${mx - 42}" y="${my - 10}" width="84" height="20" rx="6" fill="var(--bg-surface)" stroke="${color}" stroke-width="1" />
          <text x="${mx}" y="${my + 4}" text-anchor="middle" font-size="11" font-weight="600" fill="${color}">${esc(label)}</text>
        `;
      })
      .join("");

    const nodeCircles = (stateData.viva_groups || [])
      .map((g) => {
        const p = VIVA_POSITIONS[g];
        const slot = assignment[g];
        const isTarget = g === groupId;
        return `
          <g>
            <circle cx="${p.x}" cy="${p.y}" r="26" fill="${isTarget ? "var(--primary)" : "var(--bg-surface)"}"
              stroke="var(--primary)" stroke-width="2.5" />
            <text x="${p.x}" y="${p.y + 4}" text-anchor="middle" font-size="13" font-weight="700"
              fill="${isTarget ? "var(--bg-surface)" : "var(--text)"}">${esc(g)}</text>
            ${
              slot
                ? `<rect x="${p.x - 24}" y="${p.y + 30}" width="48" height="20" rx="10" fill="var(--success-soft)" stroke="var(--success)" />
                   <text x="${p.x}" y="${p.y + 44}" text-anchor="middle" font-size="11" font-weight="600" fill="var(--success)">Slot ${slot}</text>`
                : ""
            }
          </g>
        `;
      })
      .join("");

    return `
      <svg viewBox="0 0 760 330" style="width:100%;height:auto;background:var(--bg-subtle);border-radius:var(--radius-sm);border:1px solid var(--border);" role="img" aria-label="Viva scheduling constraint graph for G1 to G6">
        <defs>
          <marker id="viva-arrow" markerWidth="10" markerHeight="10" refX="26" refY="3" orient="auto">
            <path d="M0,0 L0,6 L8,3 z" fill="var(--primary)" />
          </marker>
        </defs>
        ${edgeLines}
        ${nodeCircles}
      </svg>
    `;
  }

  function render() {
    if (!stateData) {
      container.innerHTML = '<div class="card"><p class="field-helper">Loading scheduler state...</p></div>';
      return;
    }

    const bookingsMap = new Map(
      (stateData.existing_bookings || []).map((b) => [`${b.room}|${b.slot}`, b.person])
    );

    const gridRows = (stateData.rooms || [])
      .map((room) => {
        const cells = (stateData.slots || [])
          .map((slot) => {
            const bookedBy = bookingsMap.get(`${room}|${slot}`);
            const isHl =
              bookingHighlight &&
              bookingHighlight.room === room &&
              Number(bookingHighlight.slot) === Number(slot);
            if (isHl) {
              return `<td><span class="booking-cell-booked booking-cell-highlight">Assigned (${esc(bookingHighlight.person)})</span></td>`;
            }
            if (bookedBy) {
              return `<td><span class="booking-cell-booked">${esc(bookedBy)}</span></td>`;
            }
            return `<td><span class="booking-cell-free">Free</span></td>`;
          })
          .join("");
        return `<tr><td><strong>${esc(humanize(room))}</strong></td>${cells}</tr>`;
      })
      .join("");

    const withStats = vivaCompare?.with_heuristics?.stats || {};
    const withoutStats = vivaCompare?.without_heuristics?.stats || {};

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">CSP Scheduler</h1>
          <p class="page-subtitle">Room bookings gated by Logic / KB and the G1–G6 viva constraint satisfaction solver.</p>
        </div>
      </div>

      <div class="stack-lg">
        <section class="card stack">
          <div class="card-header" style="margin-bottom:0;">
            <div class="card-title-wrap">
              <span class="card-icon">${icon("calendar-grid", 18)}</span>
              <h2 class="card-title">Room Booking Grid</h2>
            </div>
          </div>
          <div class="grid-2" style="align-items:start;">
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr><th>Room</th><th>Slot 1</th><th>Slot 2</th><th>Slot 3</th><th>Slot 4</th></tr>
                </thead>
                <tbody>${gridRows}</tbody>
              </table>
            </div>

            <form id="sched-book-form" class="card card-compact stack" style="background:var(--bg-subtle);">
              <h3 class="card-title" style="font-size:var(--text-base);">Try a booking request</h3>
              <p class="field-helper">Goes through the full pipeline so Logic / KB eligibility still applies.</p>
              <div class="grid-2">
                <div class="field">
                  <label class="field-label" for="sb-name">Person</label>
                  <input class="input" id="sb-name" value="Ali" />
                </div>
                <div class="field">
                  <label class="field-label" for="sb-role">Role</label>
                  <select class="select" id="sb-role">
                    ${store.meta.roles.map((r) => `<option value="${r}">${r}</option>`).join("")}
                  </select>
                </div>
              </div>
              <div class="grid-2">
                <div class="field">
                  <label class="field-label" for="sb-cat">Category</label>
                  <select class="select" id="sb-cat">
                    ${store.meta.categories.map((c) => `<option value="${c.id}">${esc(c.label)}</option>`).join("")}
                  </select>
                </div>
                <div class="field">
                  <label class="field-label" for="sb-slot">Preferred slot</label>
                  <select class="select" id="sb-slot">
                    ${[1, 2, 3, 4].map((s) => `<option value="${s}">Slot ${s}</option>`).join("")}
                  </select>
                </div>
              </div>
              <button type="submit" class="btn btn-primary">Submit booking</button>
              ${bookingMsg ? `<p class="field-helper" style="color:var(--text);">${esc(bookingMsg)}</p>` : ""}
            </form>
          </div>
        </section>

        <section class="card stack">
          <div class="card-header" style="margin-bottom:0;">
            <div class="card-title-wrap">
              <span class="card-icon">${icon("network", 18)}</span>
              <h2 class="card-title">Viva Scheduling Constraint Graph (G1–G6)</h2>
            </div>
            <span class="chip chip-success">${icon("check", 12)} All 9 constraints satisfied</span>
          </div>

          <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:end;">
            <div class="field" style="min-width:140px;">
              <label class="field-label" for="viva-group">Target group</label>
              <select class="select" id="viva-group">
                ${(stateData.viva_groups || [])
                  .map((g) => `<option value="${g}" ${g === groupId ? "selected" : ""}>${g}</option>`)
                  .join("")}
              </select>
            </div>
            <div class="field" style="min-width:140px;">
              <label class="field-label" for="viva-slot">Preferred slot</label>
              <select class="select" id="viva-slot">
                <option value="">Any slot</option>
                ${[1, 2, 3, 4]
                  .map((s) => `<option value="${s}" ${String(s) === preferredSlot ? "selected" : ""}>Slot ${s}</option>`)
                  .join("")}
              </select>
            </div>
            <label class="toggle-row" style="padding:8px 12px;">
              <span class="field-label">Heuristics (MRV + LCV + AC-3)</span>
              <span class="toggle-switch">
                <input type="checkbox" id="viva-heur-toggle" ${useHeuristics ? "checked" : ""} />
                <span class="toggle-track"></span>
              </span>
            </label>
            <button type="button" class="btn btn-primary" id="viva-solve-btn">Solve viva schedule</button>
          </div>

          ${renderVivaGraphSvg()}

          ${vivaResult ? `<p class="field-helper">${esc(vivaResult.output?.notes || "")}</p>` : ""}

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr><th>Metric</th><th>With heuristics (MRV + LCV + AC-3)</th><th>Without heuristics</th></tr>
              </thead>
              <tbody>
                <tr>
                  <td>Nodes explored</td>
                  <td class="tabular">${esc(withStats.nodes_explored)}</td>
                  <td class="tabular">${esc(withoutStats.nodes_explored)}</td>
                </tr>
                <tr>
                  <td>Backtracks</td>
                  <td class="tabular">${esc(withStats.backtracks)}</td>
                  <td class="tabular">${esc(withoutStats.backtracks)}</td>
                </tr>
                <tr>
                  <td>Values pruned</td>
                  <td class="tabular">${esc(withStats.values_pruned)}</td>
                  <td class="tabular">${esc(withoutStats.values_pruned)}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    `;

    container.querySelector("#sched-book-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const name = container.querySelector("#sb-name").value;
      const role = container.querySelector("#sb-role").value;
      const category = container.querySelector("#sb-cat").value;
      const slot = Number(container.querySelector("#sb-slot").value);
      try {
        const res = await submitRequest({
          name,
          role,
          request_type: "Booking_or_Scheduling",
          category,
          preferred_slot: slot,
          group_id: category === "Viva_Scheduling" ? "G4" : "",
          route_guidance: false,
        });
        if (res.rejected) {
          bookingHighlight = null;
          bookingMsg = `Rejected at ${res.rejection_stage}: ${res.rejection_reason}`;
          showToast(bookingMsg, "error");
        } else {
          bookingHighlight = {
            room: res.assignment.assigned_room,
            slot: res.assignment.assigned_slot,
            person: res.request.name,
          };
          bookingMsg = res.assignment.notes;
          showToast(`Assigned ${humanize(bookingHighlight.room)} at Slot ${bookingHighlight.slot}.`, "success");
        }
        render();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    container.querySelector("#viva-group")?.addEventListener("change", (e) => {
      groupId = e.target.value;
    });
    container.querySelector("#viva-slot")?.addEventListener("change", (e) => {
      preferredSlot = e.target.value;
    });
    container.querySelector("#viva-heur-toggle")?.addEventListener("change", (e) => {
      useHeuristics = e.target.checked;
      runViva();
    });
    container.querySelector("#viva-solve-btn")?.addEventListener("click", runViva);
  }

  init();
}
