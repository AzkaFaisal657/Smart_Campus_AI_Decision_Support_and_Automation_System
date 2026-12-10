import { icon } from "../icons.js";
import { esc } from "../store.js";

/** Open an accessible modal dialog with focus trapping and Escape-to-close. */
export function openModal({ title, iconName = "info", contentEl, onClose }) {
  const root = document.getElementById("modal-root");
  if (!root) return () => {};

  const prevFocus = document.activeElement;
  root.innerHTML = `
    <div class="modal-backdrop" role="presentation">
      <div class="modal-dialog" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <div class="card-header">
          <div class="card-title-wrap">
            <span class="card-icon">${icon(iconName, 18)}</span>
            <h2 class="card-title" id="modal-title">${esc(title)}</h2>
          </div>
          <button type="button" class="btn-icon" id="modal-close-btn" aria-label="Close dialog">
            ${icon("x", 18)}
          </button>
        </div>
        <div id="modal-body"></div>
      </div>
    </div>
  `;

  const bodySlot = root.querySelector("#modal-body");
  if (contentEl) {
    bodySlot.appendChild(contentEl);
  }

  const closeBtn = root.querySelector("#modal-close-btn");
  const backdrop = root.querySelector(".modal-backdrop");
  const dialog = root.querySelector(".modal-dialog");

  const close = () => {
    document.removeEventListener("keydown", handleKeyDown);
    root.innerHTML = "";
    if (prevFocus && typeof prevFocus.focus === "function") {
      prevFocus.focus();
    }
    if (onClose) onClose();
  };

  const handleKeyDown = (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      close();
      return;
    }
    if (event.key === "Tab") {
      const focusables = dialog.querySelectorAll(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
      );
      if (!focusables.length) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  };

  closeBtn.addEventListener("click", close);
  backdrop.addEventListener("click", (e) => {
    if (e.target === backdrop) close();
  });
  document.addEventListener("keydown", handleKeyDown);
  closeBtn.focus();

  return close;
}
