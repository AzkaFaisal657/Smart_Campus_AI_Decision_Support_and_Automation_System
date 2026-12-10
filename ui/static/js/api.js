/** Structured API error thrown when /api/* returns ok:false or is unreachable. */
export class ApiClientError extends Error {
  /** Create an ApiClientError with type, message, field, and HTTP status. */
  constructor(message, { type = "ApiError", field = null, status = 0, offline = false } = {}) {
    super(message);
    this.type = type;
    this.field = field;
    this.status = status;
    this.offline = offline;
  }
}

let serverOfflineCallback = null;

/** Register a callback invoked when the server stops responding or recovers. */
export function onServerConnectivityChange(cb) {
  serverOfflineCallback = cb;
}

/** Perform a JSON fetch against the local Smart Campus API and unwrap {ok, data}. */
async function requestJson(url, options = {}) {
  let response;
  try {
    response = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
  } catch (_err) {
    if (serverOfflineCallback) serverOfflineCallback(true);
    throw new ApiClientError(
      "Cannot reach the server. Check that run_ui.py is still running.",
      { type: "NetworkError", offline: true }
    );
  }

  if (serverOfflineCallback) serverOfflineCallback(false);

  let payload = null;
  try {
    payload = await response.json();
  } catch (_err) {
    throw new ApiClientError("Server returned an unreadable response.", {
      type: "ParseError",
      status: response.status,
    });
  }

  if (!response.ok || !payload || payload.ok === false) {
    const err = (payload && payload.error) || {};
    throw new ApiClientError(
      err.message || `Request failed with status ${response.status}.`,
      {
        type: err.type || "ApiError",
        field: err.field || null,
        status: response.status,
      }
    );
  }

  return payload.data;
}

/** Fetch domain metadata (roles, request types, categories, locations). */
export function fetchMeta() {
  return requestJson("/api/meta");
}

/** Fetch campus graph nodes, edges, and diameters. */
export function fetchGraph() {
  return requestJson("/api/graph");
}

/** Submit a campus request to the AI pipeline. */
export function submitRequest(rawRequest) {
  return requestJson("/api/request", {
    method: "POST",
    body: JSON.stringify(rawRequest),
  });
}

/** Find a single campus route. */
export function findRoute(params) {
  return requestJson("/api/route", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

/** Compare all 9 search algorithms for a single origin-destination pair. */
export function compareRoutes(params) {
  return requestJson("/api/route/compare", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

/** Fetch current Knowledge Base facts and rules. */
export function fetchKbState() {
  return requestJson("/api/kb");
}

/** Query the Knowledge Base with a First-Order Logic atom. */
export function queryKb(query) {
  return requestJson("/api/kb/query", {
    method: "POST",
    body: JSON.stringify({ query }),
  });
}

/** Add a ground fact to the Knowledge Base. */
export function addKbFact(fact) {
  return requestJson("/api/kb/fact", {
    method: "POST",
    body: JSON.stringify({ fact }),
  });
}

/** Reset the Knowledge Base back to disk defaults. */
export function resetKb() {
  return requestJson("/api/kb/reset", { method: "POST", body: "{}" });
}

/** Compute a propositional truth table and Horn demo. */
export function fetchTruthTable(expression) {
  return requestJson("/api/kb/truth-table", {
    method: "POST",
    body: JSON.stringify({ expression }),
  });
}

/** Fetch rooms, slots, existing bookings, and viva constraints. */
export function fetchSchedulerState() {
  return requestJson("/api/scheduler/state");
}

/** Solve G1-G6 viva scheduling CSP. */
export function solveViva(params) {
  return requestJson("/api/scheduler/viva", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

/** Compare viva CSP with and without MRV + LCV + AC-3 heuristics. */
export function compareVivaHeuristics(params) {
  return requestJson("/api/scheduler/compare", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

/** Predict priority for a hypothetical feature set using Perceptron and MLP. */
export function predictAnn(params) {
  return requestJson("/api/ann/predict", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

/** Fetch cached ANN held-out test evaluation report. */
export function fetchAnnReport() {
  return requestJson("/api/ann/report");
}

/** Fetch all demo requests from data/sample_requests.json. */
export function fetchScenarios() {
  return requestJson("/api/scenarios");
}

/** Run one or all demo scenarios through the pipeline. */
export function runScenarios(requestIds = null) {
  return requestJson("/api/scenarios/run", {
    method: "POST",
    body: JSON.stringify(requestIds ? { request_ids: requestIds } : {}),
  });
}
