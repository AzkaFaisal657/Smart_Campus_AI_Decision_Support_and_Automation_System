import { fetchScenarios, submitRequest } from "../api.js";
import { openModal } from "../components/modal.js";
import { renderResultView } from "../components/resultView.js";
import { attachSegmented, renderSegmented } from "../components/segmented.js";
import { attachSliderStepper, renderSliderStepper } from "../components/stepper.js";
import { showToast } from "../components/toast.js";
import { icon } from "../icons.js";
import { createCampusMap } from "../map/campusMap.js";
import { esc, humanize, store } from "../store.js";

const TYPE_ICONS = {
  Navigation_Only: "route",
  Eligibility_Check: "shield-check",
  Booking_or_Scheduling: "calendar-grid",
  Urgent_Service_Request: "alert",
  Full_Service_Request: "layers",
};

/** Render the Request page (3-step wizard + review + result view). */
export function renderRequestPage(container) {
  let step = 1;
  let showingResult = Boolean(store.lastResult);
  let scenarios = [];
  let fieldErrors = {};
  let bannerError = "";
  let submitting = false;

  const meta = store.meta;
  const draft = store.draftRequest;

  fetchScenarios()
    .then((list) => {
      scenarios = list || [];
      const select = container.querySelector("#sample-select");
      if (select) {
        select.innerHTML =
          '<option value="">Load sample request...</option>' +
          scenarios
            .map(
              (s) =>
                `<option value="${esc(s.request_id)}">${esc(s.request_id)} — ${esc(s.name)} (${esc(humanize(s.request_type))})</option>`
            )
            .join("");
      }
    })
    .catch(() => {});

  function openMapPicker(targetField) {
    const pickerWrap = document.createElement("div");
    pickerWrap.className = "stack";
    pickerWrap.innerHTML = `
      <p class="field-helper">Click any campus location on the map to select it.</p>
      <div id="picker-map-slot"></div>
    `;
    let mapCtrl = null;
    const close = openModal({
      title: `Pick ${targetField === "destination" ? "destination" : "current location"}`,
      iconName: "map-pin",
      contentEl: pickerWrap,
      onClose: () => mapCtrl?.destroy(),
    });
    const slot = pickerWrap.querySelector("#picker-map-slot");
    mapCtrl = createCampusMap(slot, store.graph, {
      pickerMode: true,
      from: draft[targetField] || null,
    });
    mapCtrl.on("select", ({ picked }) => {
      if (picked) {
        draft[targetField] = picked;
        delete fieldErrors[targetField];
        close();
        render();
      }
    });
  }

  function validateStep(s) {
    fieldErrors = {};
    bannerError = "";
    if (s === 1) {
      if (!String(draft.name || "").trim()) {
        fieldErrors.name = "Name is required.";
      }
      if (!meta.roles.includes(draft.role)) {
        fieldErrors.role = `Valid roles: ${meta.roles.join(", ")}`;
      }
    } else if (s === 2) {
      if (!draft.request_type) {
        fieldErrors.request_type = "Please choose a request type.";
      }
    } else if (s === 3) {
      const rt = draft.request_type;
      if (rt === "Navigation_Only") {
        if (!draft.current_location) fieldErrors.current_location = "Starting location is required.";
        if (!draft.destination) fieldErrors.destination = "Destination is required.";
      } else if (rt === "Eligibility_Check") {
        if (!String(draft.query || "").trim()) {
          fieldErrors.query = "Enter a logic query such as UsesLab(DrKhan, Lab1).";
        }
      } else {
        if (!draft.category) fieldErrors.category = "Category is required.";
        if (draft.category === "Viva_Scheduling" && draft.role === "student" && !String(draft.group_id || "").trim()) {
          fieldErrors.group_id = "Students must specify a group ID (e.g. G4).";
        }
        if ((rt === "Full_Service_Request" || draft.route_guidance) && !draft.current_location) {
          fieldErrors.current_location = "Current location is required when route guidance is enabled.";
        }
        if (![1, 2, 3, 4].includes(Number(draft.preferred_slot))) {
          fieldErrors.preferred_slot = "Choose a slot from 1 to 4.";
        }
      }
    }
    return Object.keys(fieldErrors).length === 0;
  }

  function buildPayload() {
    const rt = draft.request_type;
    const payload = {
      name: String(draft.name || "").trim(),
      role: draft.role,
      request_type: rt,
    };
    if (draft.description_note) payload.description_note = draft.description_note;

    if (rt === "Navigation_Only") {
      payload.current_location = draft.current_location;
      payload.destination = draft.destination;
      payload.graph_type = draft.graph_type || "weighted";
    } else if (rt === "Eligibility_Check") {
      payload.query = String(draft.query || "").trim();
    } else {
      payload.category = draft.category;
      payload.preferred_slot = Number(draft.preferred_slot);
      payload.eligibility_claim = Boolean(draft.eligibility_claim);
      if (draft.category === "Viva_Scheduling" && draft.group_id) {
        payload.group_id = draft.group_id;
      }
      if (rt === "Full_Service_Request") {
        payload.current_location = draft.current_location;
        payload.severity = Number(draft.severity);
        payload.time_sensitivity = Number(draft.time_sensitivity);
        payload.crowd_level = Number(draft.crowd_level);
        payload.route_guidance = true;
      } else if (rt === "Urgent_Service_Request") {
        payload.severity = Number(draft.severity);
        payload.time_sensitivity = Number(draft.time_sensitivity);
        payload.crowd_level = Number(draft.crowd_level);
        payload.route_guidance = Boolean(draft.route_guidance);
        if (draft.route_guidance || draft.current_location) {
          payload.current_location = draft.current_location || "Main_Gate";
        }
      } else if (rt === "Booking_or_Scheduling") {
        payload.route_guidance = Boolean(draft.route_guidance);
        if (draft.route_guidance && draft.current_location) {
          payload.current_location = draft.current_location;
        }
      }
    }
    return payload;
  }

  async function handleSubmit() {
    if (!validateStep(1) || !validateStep(2) || !validateStep(3)) {
      render();
      return;
    }
    submitting = true;
    bannerError = "";
    render();
    try {
      const result = await submitRequest(buildPayload());
      store.lastResult = result;
      showingResult = true;
      submitting = false;
      render();
      container.querySelector("#result-heading")?.focus();
    } catch (err) {
      submitting = false;
      if (err.field) {
        fieldErrors[err.field] = err.message;
        if (["name", "role"].includes(err.field)) step = 1;
        else if (err.field === "request_type") step = 2;
        else step = 3;
      } else {
        bannerError = err.message;
      }
      render();
      const firstInvalid = container.querySelector('[aria-invalid="true"]');
      firstInvalid?.focus();
    }
  }

  function renderLocationField(id, label, value, errorMsg) {
    const opts = meta.locations
      .map((loc) => `<option value="${esc(loc)}" ${loc === value ? "selected" : ""}>${esc(humanize(loc))}</option>`)
      .join("");
    return `
      <div class="field">
        <label class="field-label" for="req-${id}">${esc(label)}</label>
        <div class="input-row">
          <select class="select" id="req-${id}" ${errorMsg ? `aria-invalid="true" aria-describedby="err-${id}"` : ""}>
            <option value="">Select location...</option>
            ${opts}
          </select>
          <button type="button" class="btn btn-secondary" data-pick-map="${id}">
            ${icon("map-pin", 16)} Pick on map
          </button>
        </div>
        ${errorMsg ? `<div class="field-error" id="err-${id}">${esc(errorMsg)}</div>` : ""}
      </div>
    `;
  }

  function renderWizardStep() {
    if (step === 1) {
      const namesList = meta.kb_person_names
        .map((n) => `<option value="${esc(n)}">`)
        .join("");
      return `
        <div class="stack">
          <div class="field">
            <label class="field-label" for="req-name">Full name or campus ID</label>
            <input class="input" id="req-name" list="kb-names-list" value="${esc(draft.name)}"
              placeholder="e.g. Ali, Sara, DrKhan, or any name"
              ${fieldErrors.name ? 'aria-invalid="true" aria-describedby="err-name"' : ""} />
            <datalist id="kb-names-list">${namesList}</datalist>
            <div class="field-helper">Known names are suggested, but unknown names are valid input and checked by Logic / KB later.</div>
            ${fieldErrors.name ? `<div class="field-error" id="err-name">${esc(fieldErrors.name)}</div>` : ""}
          </div>
          <div class="field">
            <span class="field-label">Campus role</span>
            ${renderSegmented({
              id: "req-role-seg",
              label: "Campus role",
              value: draft.role,
              options: meta.roles.map((r) => ({ value: r, label: r.charAt(0).toUpperCase() + r.slice(1) })),
            })}
            ${fieldErrors.role ? `<div class="field-error">${esc(fieldErrors.role)}</div>` : ""}
          </div>
        </div>
      `;
    }

    if (step === 2) {
      const cards = meta.request_types
        .map((rt) => {
          const active = draft.request_type === rt.id;
          const modChips = rt.modules
            .map((m) => `<span class="chip chip-primary">${esc(humanize(m))}</span>`)
            .join("");
          return `
            <button type="button" class="radio-card" data-rt="${esc(rt.id)}" aria-checked="${active}">
              <div class="radio-card-head">
                ${icon(TYPE_ICONS[rt.id] || "layers", 18)}
                <span>${esc(rt.label)}</span>
              </div>
              <div class="radio-card-desc">${esc(rt.description)}</div>
              <div class="radio-card-modules">${modChips}</div>
            </button>
          `;
        })
        .join("");
      const selectedInfo = meta.request_types.find((r) => r.id === draft.request_type);
      const preview = ["Preprocessing", "Router", ...(selectedInfo?.modules || []), "Final"]
        .map((m) => `<span class="chip">${esc(humanize(m))}</span>`)
        .join(" <span>&rarr;</span> ");
      return `
        <div class="stack">
          <div class="radio-cards" role="radiogroup" aria-label="Request type">${cards}</div>
          <div class="banner banner-info" style="align-items:center;">
            <div>
              <div class="kv-label">Pipeline preview</div>
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:4px;">${preview}</div>
            </div>
          </div>
        </div>
      `;
    }

    if (step === 3) {
      const rt = draft.request_type;
      if (rt === "Navigation_Only") {
        return `
          <div class="stack">
            ${renderLocationField("current_location", "From (current location)", draft.current_location, fieldErrors.current_location)}
            ${renderLocationField("destination", "To (destination)", draft.destination, fieldErrors.destination)}
            <div class="field">
              <span class="field-label">Graph type</span>
              ${renderSegmented({
                id: "req-graph-seg",
                label: "Graph type",
                value: draft.graph_type || "weighted",
                options: [
                  { value: "weighted", label: "Weighted (A*)" },
                  { value: "unweighted", label: "Unweighted (BFS)" },
                ],
              })}
            </div>
          </div>
        `;
      }

      if (rt === "Eligibility_Check") {
        return `
          <div class="stack">
            <div class="field">
              <label class="field-label" for="req-query">First-order logic query</label>
              <input class="input" id="req-query" value="${esc(draft.query)}"
                placeholder="UsesLab(DrKhan, Lab1)"
                ${fieldErrors.query ? 'aria-invalid="true" aria-describedby="err-query"' : ""} />
              <div class="field-helper">
                Format: <code>Predicate(Entity1, Entity2)</code>. Try <code>UsesLab(DrKhan, Lab1)</code> or <code>Eligible(Sara, AI)</code>.
              </div>
              ${fieldErrors.query ? `<div class="field-error" id="err-query">${esc(fieldErrors.query)}</div>` : ""}
            </div>
          </div>
        `;
      }

      // Booking, Urgent, Full
      const catInfo = meta.categories.find((c) => c.id === draft.category);
      const catOpts = meta.categories
        .map((c) => `<option value="${esc(c.id)}" ${c.id === draft.category ? "selected" : ""}>${esc(c.label)}</option>`)
        .join("");
      const showScales = rt === "Urgent_Service_Request" || rt === "Full_Service_Request";
      const showRouteToggle = rt === "Booking_or_Scheduling" || rt === "Urgent_Service_Request";
      const showLocation = rt === "Full_Service_Request" || draft.route_guidance;

      return `
        <div class="stack">
          <div class="grid-2">
            <div class="field">
              <label class="field-label" for="req-category">Service category</label>
              <select class="select" id="req-category">
                ${catOpts}
              </select>
              <div class="field-helper">Maps to room(s): ${esc((catInfo?.rooms || []).map(humanize).join(", "))}</div>
            </div>
            ${
              draft.category === "Viva_Scheduling"
                ? `
              <div class="field">
                <label class="field-label" for="req-group">Viva group ID</label>
                <select class="select" id="req-group" ${fieldErrors.group_id ? 'aria-invalid="true"' : ""}>
                  ${["G1", "G2", "G3", "G4", "G5", "G6"]
                    .map((g) => `<option value="${g}" ${draft.group_id === g ? "selected" : ""}>${g}</option>`)
                    .join("")}
                </select>
                ${fieldErrors.group_id ? `<div class="field-error">${esc(fieldErrors.group_id)}</div>` : ""}
              </div>
            `
                : ""
            }
          </div>

          ${
            showRouteToggle
              ? `
            <label class="toggle-row">
              <div>
                <div class="field-label">Show me the route</div>
                <div class="field-helper">Run Search navigation from your location to the assigned room.</div>
              </div>
              <span class="toggle-switch">
                <input type="checkbox" id="req-route-toggle" ${draft.route_guidance ? "checked" : ""} />
                <span class="toggle-track"></span>
              </span>
            </label>
          `
              : ""
          }

          ${showLocation ? renderLocationField("current_location", "Current campus location", draft.current_location, fieldErrors.current_location) : ""}

          <div class="field">
            <span class="field-label">Preferred time slot</span>
            <div class="slot-grid" role="group" aria-label="Preferred time slot">
              ${meta.slots
                .map(
                  (s) => `
                <button type="button" class="slot-btn tabular" data-slot="${s}" aria-pressed="${Number(draft.preferred_slot) === s}">
                  <span>Slot ${s}</span>
                </button>
              `
                )
                .join("")}
            </div>
            ${fieldErrors.preferred_slot ? `<div class="field-error">${esc(fieldErrors.preferred_slot)}</div>` : ""}
          </div>

          ${
            showScales
              ? `
            <div class="grid-2">
              ${renderSliderStepper({ id: "severity", label: "Severity (1–10)", value: draft.severity })}
              ${renderSliderStepper({ id: "time_sensitivity", label: "Time sensitivity (1–10)", value: draft.time_sensitivity })}
            </div>
            ${renderSliderStepper({ id: "crowd_level", label: "Crowd level (1–10)", value: draft.crowd_level })}
          `
              : ""
          }

          <label class="toggle-row">
            <div>
              <div class="field-label">I believe I am eligible</div>
              <div class="field-helper">This is only your claim. The system checks eligibility separately.</div>
            </div>
            <span class="toggle-switch">
              <input type="checkbox" id="req-elig-toggle" ${draft.eligibility_claim ? "checked" : ""} />
              <span class="toggle-track"></span>
            </span>
          </label>

          <div class="field">
            <label class="field-label" for="req-note">Optional note</label>
            <input class="input" id="req-note" value="${esc(draft.description_note)}" placeholder="Brief context for this request" />
          </div>
        </div>
      `;
    }

    // Step 4: Review
    const p = buildPayload();
    return `
      <div class="stack">
        <div class="card card-compact" style="background:var(--bg-subtle);">
          <div class="card-header" style="margin-bottom:8px;">
            <span class="kv-label">1. Who</span>
            <button type="button" class="btn btn-ghost btn-sm" data-goto-step="1">Edit</button>
          </div>
          <div class="kv-grid">
            <div class="kv-item"><span class="kv-label">Name</span><span class="kv-value">${esc(p.name)}</span></div>
            <div class="kv-item"><span class="kv-label">Role</span><span class="kv-value">${esc(p.role)}</span></div>
          </div>
        </div>

        <div class="card card-compact" style="background:var(--bg-subtle);">
          <div class="card-header" style="margin-bottom:8px;">
            <span class="kv-label">2. What</span>
            <button type="button" class="btn btn-ghost btn-sm" data-goto-step="2">Edit</button>
          </div>
          <div class="kv-value">${esc(humanize(p.request_type))}</div>
        </div>

        <div class="card card-compact" style="background:var(--bg-subtle);">
          <div class="card-header" style="margin-bottom:8px;">
            <span class="kv-label">3. Details</span>
            <button type="button" class="btn btn-ghost btn-sm" data-goto-step="3">Edit</button>
          </div>
          <div class="kv-grid">
            ${Object.entries(p)
              .filter(([k]) => !["name", "role", "request_type"].includes(k))
              .map(
                ([k, v]) => `
              <div class="kv-item">
                <span class="kv-label">${esc(humanize(k))}</span>
                <span class="kv-value tabular">${esc(humanize(String(v)))}</span>
              </div>
            `
              )
              .join("")}
          </div>
        </div>
      </div>
    `;
  }

  function render() {
    if (showingResult && store.lastResult) {
      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1 class="page-title">Request Result</h1>
            <p class="page-subtitle">Full AI pipeline execution trace and module outputs.</p>
          </div>
        </div>
        <div id="request-result-slot"></div>
      `;
      renderResultView(container.querySelector("#request-result-slot"), store.lastResult, {
        onEdit: () => {
          showingResult = false;
          step = 3;
          render();
        },
        onNew: () => {
          store.lastResult = null;
          showingResult = false;
          step = 1;
          render();
        },
      });
      return;
    }

    const stepNames = ["1. Who", "2. What", "3. Details", "4. Review"];
    const pills = stepNames
      .map((label, idx) => {
        const num = idx + 1;
        const cls = num === step ? "is-active" : num < step ? "is-done" : "";
        return `<span class="wizard-step-pill ${cls}">${esc(label)}</span>`;
      })
      .join("");

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Submit Campus Request</h1>
          <p class="page-subtitle">Guided request form routed through the Smart Campus AI pipeline.</p>
        </div>
        <div style="min-width:240px;">
          <label class="sr-only" for="sample-select">Load sample request</label>
          <select class="select" id="sample-select">
            <option value="">Load sample request...</option>
            ${scenarios
              .map(
                (s) =>
                  `<option value="${esc(s.request_id)}">${esc(s.request_id)} — ${esc(s.name)} (${esc(humanize(s.request_type))})</option>`
              )
              .join("")}
          </select>
        </div>
      </div>

      ${bannerError ? `<div class="banner banner-danger" style="margin-bottom:16px;" role="alert">${esc(bannerError)}</div>` : ""}

      <div class="card">
        <div class="wizard-steps" aria-label="Form progress">${pills}</div>
        <form id="request-wizard-form" novalidate>
          ${renderWizardStep()}
          <div style="display:flex;justify-content:space-between;gap:12px;margin-top:24px;padding-top:16px;border-top:1px solid var(--border);">
            <div>
              ${step > 1 ? `<button type="button" class="btn btn-secondary" id="wiz-back-btn">Back</button>` : ""}
            </div>
            <div style="display:flex;gap:8px;">
              ${
                step < 4
                  ? `<button type="submit" class="btn btn-primary" id="wiz-next-btn">Continue ${icon("chevron-right", 16)}</button>`
                  : `<button type="submit" class="btn btn-primary" id="wiz-submit-btn" ${submitting ? "disabled" : ""}>
                      ${submitting ? '<span class="spinner"></span> Submitting...' : "Submit request"}
                    </button>`
              }
            </div>
          </div>
        </form>
      </div>
    `;

    // Sample loader
    container.querySelector("#sample-select")?.addEventListener("change", (e) => {
      const sample = scenarios.find((s) => s.request_id === e.target.value);
      if (!sample) return;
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
      fieldErrors = {};
      bannerError = "";
      step = 4;
      showToast(`Loaded ${sample.request_id} into the form.`, "success");
      render();
    });

    // Step 1 bindings
    container.querySelector("#req-name")?.addEventListener("input", (e) => {
      draft.name = e.target.value;
    });
    attachSegmented(container.querySelector("#req-role-seg"), (val) => {
      draft.role = val;
    });

    // Step 2 bindings
    container.querySelectorAll("[data-rt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        draft.request_type = btn.dataset.rt;
        render();
      });
    });

    // Step 3 bindings
    container.querySelector("#req-query")?.addEventListener("input", (e) => {
      draft.query = e.target.value;
    });
    container.querySelector("#req-category")?.addEventListener("change", (e) => {
      draft.category = e.target.value;
      render();
    });
    container.querySelector("#req-group")?.addEventListener("change", (e) => {
      draft.group_id = e.target.value;
    });
    container.querySelector("#req-current_location")?.addEventListener("change", (e) => {
      draft.current_location = e.target.value;
    });
    container.querySelector("#req-destination")?.addEventListener("change", (e) => {
      draft.destination = e.target.value;
    });
    container.querySelectorAll("[data-pick-map]").forEach((btn) => {
      btn.addEventListener("click", () => openMapPicker(btn.dataset.pickMap));
    });
    attachSegmented(container.querySelector("#req-graph-seg"), (val) => {
      draft.graph_type = val;
    });
    container.querySelectorAll("[data-slot]").forEach((btn) => {
      btn.addEventListener("click", () => {
        draft.preferred_slot = Number(btn.dataset.slot);
        render();
      });
    });
    container.querySelector("#req-route-toggle")?.addEventListener("change", (e) => {
      draft.route_guidance = e.target.checked;
      render();
    });
    container.querySelector("#req-elig-toggle")?.addEventListener("change", (e) => {
      draft.eligibility_claim = e.target.checked;
    });
    container.querySelector("#req-note")?.addEventListener("input", (e) => {
      draft.description_note = e.target.value;
    });

    ["severity", "time_sensitivity", "crowd_level"].forEach((key) => {
      const el = container.querySelector(`[data-slider-stepper="${key}"]`);
      if (el) {
        attachSliderStepper(el, {
          min: 1,
          max: 10,
          value: draft[key],
          onChange: (v) => {
            draft[key] = v;
          },
        });
      }
    });

    // Step 4 edit links
    container.querySelectorAll("[data-goto-step]").forEach((btn) => {
      btn.addEventListener("click", () => {
        step = Number(btn.dataset.gotoStep);
        render();
      });
    });

    // Navigation buttons
    container.querySelector("#wiz-back-btn")?.addEventListener("click", () => {
      step = Math.max(1, step - 1);
      render();
    });

    container.querySelector("#request-wizard-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      if (step < 4) {
        if (validateStep(step)) {
          step += 1;
          render();
        } else {
          render();
          container.querySelector('[aria-invalid="true"]')?.focus();
        }
      } else {
        handleSubmit();
      }
    });
  }

  render();
}
