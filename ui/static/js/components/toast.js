import { icon } from "../icons.js";
import { esc } from "../store.js";

/** Show a temporary non-blocking toast notification. */
export function showToast(message, variant = "default", durationMs = 3600) {
  const container = document.getElementById("toast-container");
  if (!container) return;

  const toast = document.createElement("div");
  toast.className = `toast ${variant !== "default" ? `toast-${variant}` : ""}`.trim();
  const iconName = variant === "error" ? "alert" : variant === "success" ? "check" : "info";
  toast.innerHTML = `${icon(iconName, 16)}<span>${esc(message)}</span>`;
  container.appendChild(toast);

  window.setTimeout(() => {
    toast.remove();
  }, durationMs);
}
