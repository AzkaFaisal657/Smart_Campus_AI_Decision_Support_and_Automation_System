import { icon } from "../icons.js";

/** Wire up a paired range slider and numeric up/down stepper inside a container. */
export function attachSliderStepper(container, { min = 1, max = 10, value = 5, onChange }) {
  const range = container.querySelector('input[type="range"]');
  const numInput = container.querySelector(".stepper-input");
  const decBtn = container.querySelector('[data-step="down"]');
  const incBtn = container.querySelector('[data-step="up"]');

  const clamp = (val) => Math.max(min, Math.min(max, Math.round(Number(val) || min)));

  const sync = (nextVal, emit = true) => {
    const v = clamp(nextVal);
    if (range) range.value = String(v);
    if (numInput) numInput.value = String(v);
    if (decBtn) decBtn.disabled = v <= min;
    if (incBtn) incBtn.disabled = v >= max;
    if (emit && onChange) onChange(v);
  };

  if (range) {
    range.addEventListener("input", () => sync(range.value));
  }
  if (numInput) {
    numInput.addEventListener("change", () => sync(numInput.value));
  }
  if (decBtn) {
    decBtn.addEventListener("click", () => sync(Number(numInput.value) - 1));
  }
  if (incBtn) {
    incBtn.addEventListener("click", () => sync(Number(numInput.value) + 1));
  }

  sync(value, false);
}

/** Render HTML for a paired slider and numeric up/down stepper (1 to 10). */
export function renderSliderStepper({ id, label, value = 5, min = 1, max = 10, lowText = "1 low", highText = "10 high" }) {
  return `
    <div class="field" data-slider-stepper="${id}">
      <label class="field-label" for="${id}-num">${label}</label>
      <div class="slider-stepper">
        <div class="slider-wrap">
          <input type="range" id="${id}-range" min="${min}" max="${max}" value="${value}" aria-label="${label} slider" />
          <div class="slider-ends"><span>${lowText}</span><span>${highText}</span></div>
        </div>
        <div class="stepper">
          <input class="stepper-input tabular" type="number" id="${id}-num" min="${min}" max="${max}" value="${value}" />
          <button type="button" class="stepper-btn" data-step="up" aria-label="Increase ${label}">${icon("chevron-up", 14)}</button>
          <button type="button" class="stepper-btn" data-step="down" aria-label="Decrease ${label}">${icon("chevron-down", 14)}</button>
        </div>
      </div>
    </div>
  `;
}
