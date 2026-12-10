/** Hand-drawn 20px SVG icon sprite (1.5px stroke, round caps and joins). */
const ICONS = {
  route: '<path d="M4 15a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Zm12-7a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z"/><path d="M6.5 12.5H11a2 2 0 0 0 2-2V9a2 2 0 0 1 2-2h1.5"/>',
  "map-pin": '<path d="M10 17.5s5.5-4.8 5.5-9a5.5 5.5 0 1 0-11 0c0 4.2 5.5 9 5.5 9Z"/><circle cx="10" cy="8.5" r="2"/>',
  user: '<circle cx="10" cy="6.5" r="3"/><path d="M4 16.5c0-2.8 2.7-4.5 6-4.5s6 1.7 6 4.5"/>',
  "shield-check": '<path d="M10 2.5 16 5v4.8c0 3.7-2.5 6.5-6 7.7-3.5-1.2-6-4-6-7.7V5l6-2.5Z"/><path d="m7.3 10.2 1.9 1.9 3.6-3.7"/>',
  "calendar-grid": '<rect x="3" y="4.5" width="14" height="12.5" rx="2"/><path d="M3 8.5h14M7 2.5v3M13 2.5v3M7 12h2M11 12h2"/>',
  network: '<circle cx="4" cy="6" r="1.8"/><circle cx="4" cy="14" r="1.8"/><circle cx="10" cy="10" r="1.8"/><circle cx="16" cy="6" r="1.8"/><circle cx="16" cy="14" r="1.8"/><path d="M5.6 7 8.4 9M5.6 13 8.4 11M11.6 9 14.4 7M11.6 11 14.4 13"/>',
  book: '<path d="M4 4.5A2 2 0 0 1 6 3h4v14H6a2 2 0 0 0-2 2V4.5ZM16 4.5A2 2 0 0 0 14 3h-4v14h4a2 2 0 0 1 2 2V4.5Z"/>',
  play: '<path d="m6.5 4.5 9.5 5.5-9.5 5.5V4.5Z"/>',
  check: '<path d="m4.5 10.5 3.7 3.7 7.3-7.4"/>',
  x: '<path d="m5.5 5.5 9 9M14.5 5.5l-9 9"/>',
  minus: '<path d="M5 10h10"/>',
  plus: '<path d="M10 5v10M5 10h10"/>',
  "chevron-right": '<path d="m7.5 5 5 5-5 5"/>',
  "chevron-down": '<path d="m5 7.5 5 5 5-5"/>',
  "chevron-up": '<path d="m5 12.5 5-5 5 5"/>',
  swap: '<path d="M5.5 7.5h9l-2.5-2.5M14.5 12.5h-9l2.5 2.5"/>',
  "zoom-in": '<circle cx="9" cy="9" r="5.5"/><path d="m13 13 3.5 3.5M9 6.8v4.4M6.8 9h4.4"/>',
  "zoom-out": '<circle cx="9" cy="9" r="5.5"/><path d="m13 13 3.5 3.5M6.8 9h4.4"/>',
  reset: '<path d="M4.5 9.5a5.5 5.5 0 1 1 1.5 4M4.5 5.5v4h4"/>',
  download: '<path d="M10 3.5v9M6.5 9.5 10 13l3.5-3.5M4 16.5h12"/>',
  copy: '<rect x="7" y="7" width="9" height="9" rx="1.5"/><path d="M13 7V4.5A1.5 1.5 0 0 0 11.5 3h-7A1.5 1.5 0 0 0 3 4.5v7A1.5 1.5 0 0 0 4.5 13H7"/>',
  info: '<circle cx="10" cy="10" r="7"/><path d="M10 9v4.5M10 6.5h.01"/>',
  alert: '<path d="M10 3.5 17.5 16.5h-15L10 3.5Z"/><path d="M10 8.5v3.5M10 14.2h.01"/>',
  search: '<circle cx="9" cy="9" r="5.5"/><path d="m13.2 13.2 3.3 3.3"/>',
  layers: '<path d="m10 3.5 7 3.5-7 3.5-7-3.5 7-3.5ZM3 10.5l7 3.5 7-3.5M3 14l7 3.5 7-3.5"/>',
  clock: '<circle cx="10" cy="10" r="7"/><path d="M10 6v4.2l2.8 1.6"/>',
  building: '<path d="M4 17V4.5A1.5 1.5 0 0 1 5.5 3h6A1.5 1.5 0 0 1 13 4.5V17M13 8h2.5A1.5 1.5 0 0 1 17 9.5V17M2.5 17h15M7 6.5h2M7 10h2M7 13.5h2"/>',
  more: '<circle cx="5" cy="10" r="1.3"/><circle cx="10" cy="10" r="1.3"/><circle cx="15" cy="10" r="1.3"/>',
};

/** Render an inline SVG icon by name. */
export function icon(name, size = 18, className = "") {
  const body = ICONS[name] || ICONS.info;
  const cls = className ? ` ${className}` : "";
  return `<svg class="icon${cls}" width="${size}" height="${size}" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
}
