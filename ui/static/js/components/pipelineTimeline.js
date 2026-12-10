import { icon } from "../icons.js";
import { esc } from "../store.js";

const STAGE_LABELS = {
  Preprocessing: "Preprocessing",
  Router: "Router",
  ANN: "ANN",
  Logic_KB: "Logic / KB",
  CSP: "CSP",
  Search: "Search",
  Final: "Final",
};

const STATUS_META = {
  done: { label: "Done", icon: "check" },
  skipped: { label: "Skipped", icon: "minus" },
  failed: { label: "Failed", icon: "x" },
  not_reached: { label: "Not reached", icon: "clock" },
};

/** Render the 7-stage accessible ordered-list pipeline timeline. */
export function renderPipelineTimeline(stages = []) {
  const items = stages
    .map((st) => {
      const meta = STATUS_META[st.status] || STATUS_META.not_reached;
      const title = STAGE_LABELS[st.name] || st.name;
      const reasonHtml = st.reason
        ? `<div class="field-helper" title="${esc(st.reason)}">${esc(st.reason)}</div>`
        : "";
      return `
        <li class="pipeline-step" data-status="${esc(st.status)}">
          <div class="pipeline-step-head">
            ${icon(meta.icon, 16)}
            <span>${esc(title)}</span>
          </div>
          <div class="pipeline-step-status">${esc(meta.label)}</div>
          ${reasonHtml}
        </li>
      `;
    })
    .join("");

  return `<ol class="pipeline-timeline" aria-label="Pipeline execution stages">${items}</ol>`;
}
