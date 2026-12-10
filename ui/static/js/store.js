/** Small client-side state store for shared metadata, graph, and draft request. */
export const store = {
  meta: null,
  graph: null,
  lastResult: null,
  draftRequest: {
    name: "",
    role: "student",
    request_type: "Full_Service_Request",
    category: "AI_Lab_Support",
    current_location: "Hostel",
    destination: "AI_Lab",
    graph_type: "weighted",
    preferred_slot: 2,
    severity: 8,
    time_sensitivity: 9,
    crowd_level: 5,
    eligibility_claim: true,
    route_guidance: true,
    group_id: "G4",
    query: "UsesLab(DrKhan, Lab1)",
    description_note: "",
  },
};

/** Escape HTML special characters for safe template interpolation. */
export function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Format an identifier like Main_Gate or AI_Lab_Support for readable display. */
export function humanize(text) {
  return String(text ?? "").replace(/_/g, " ");
}
