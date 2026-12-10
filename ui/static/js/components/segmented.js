import { esc } from "../store.js";

/** Render a segmented control button group. */
export function renderSegmented({ id, label, options, value }) {
  const buttons = options
    .map((opt) => {
      const active = String(opt.value) === String(value);
      return `<button type="button" class="segmented-btn" data-seg-value="${esc(opt.value)}" aria-pressed="${active}">${esc(opt.label)}</button>`;
    })
    .join("");
  return `<div class="segmented" id="${esc(id)}" role="group" aria-label="${esc(label)}">${buttons}</div>`;
}

/** Bind click handlers to a segmented control element. */
export function attachSegmented(container, onSelect) {
  if (!container) return;
  container.addEventListener("click", (event) => {
    const btn = event.target.closest(".segmented-btn");
    if (!btn) return;
    const val = btn.dataset.segValue;
    container.querySelectorAll(".segmented-btn").forEach((el) => {
      el.setAttribute("aria-pressed", String(el === btn));
    });
    if (onSelect) onSelect(val);
  });
}
