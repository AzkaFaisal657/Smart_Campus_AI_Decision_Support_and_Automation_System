# Purpose: JSON-safe adapter functions bridging the web UI to Smart Campus AI modules.

from __future__ import annotations

import json
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from config import (
    AUTHORS,
    CAMPUS_LOCATIONS,
    CATEGORY_DEFAULT_ROOM,
    CATEGORY_TO_ROOMS,
    COURSE,
    CROWD_LEVEL_RANGE,
    FEATURE_ORDER,
    KB_PERSON_NAMES,
    MLP_OUTPUT_ORDER,
    PIPELINE_MODULES,
    PROJECT_NAME,
    SEVERITY_RANGE,
    TIME_SENSITIVITY_RANGE,
    VALID_CATEGORIES,
    VALID_REQUEST_TYPES,
    VALID_ROLES,
    VALID_SLOTS,
)
from data.campus_graph import (
    NODE_COORDINATES,
    WEIGHTED_EDGES,
    build_adjacency,
    heuristic_scale_factor,
    maximum_shortest_path_cost,
)
from exceptions import SmartCampusError, ValidationError
from modules.ann_data_generator import load_or_generate_dataset, rows_to_arrays
from modules.ann_priority import load_models, predict_priority_from_raw
from modules.ann_trainer import (
    accuracy_score,
    compare_models,
    confusion_matrix,
    per_class_precision_recall,
    train_val_test_split,
)
from modules.csp_scheduler import load_scenarios, solve_viva_scheduling
from modules.logic_kb import (
    add_fact,
    answer_query,
    extract_variables,
    horn_forward_chain,
    reset_kb,
    truth_table,
    view_kb,
)
from modules.request_router import execute_pipeline
from modules.search_navigation import ALGORITHM_NAMES, compare_algorithms, find_route

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_REQUESTS_PATH = ROOT / "data" / "sample_requests.json"

PIPELINE_STAGES_ORDER = [
    "Preprocessing",
    "Router",
    "ANN",
    "Logic_KB",
    "CSP",
    "Search",
    "Final",
]

REQUEST_TYPE_INFO = {
    "Navigation_Only": {
        "label": "Navigation Only",
        "description": "Find the best campus route from your location to a destination.",
        "modules": ["Search"],
    },
    "Eligibility_Check": {
        "label": "Eligibility Check",
        "description": "Ask the Knowledge Base a first-order logic query with proof steps.",
        "modules": ["Logic_KB"],
    },
    "Booking_or_Scheduling": {
        "label": "Booking or Scheduling",
        "description": "Check eligibility, assign a room and time slot, and optionally show a route.",
        "modules": ["Logic_KB", "CSP"],
    },
    "Urgent_Service_Request": {
        "label": "Urgent Service Request",
        "description": "Predict urgency, verify eligibility, schedule a slot, and optionally route.",
        "modules": ["ANN", "Logic_KB", "CSP"],
    },
    "Full_Service_Request": {
        "label": "Full Service Request",
        "description": "Run the complete pipeline: ANN priority, Logic gate, CSP slot, and Search route.",
        "modules": ["ANN", "Logic_KB", "CSP", "Search"],
    },
}

_ANN_REPORT_CACHE: Optional[Dict[str, Any]] = None


class ApiError(Exception):
    """Structured API error mapped to an HTTP status and JSON error envelope."""

    def __init__(
        self,
        status_code: int,
        error_type: str,
        message: str,
        field: Optional[str] = None,
    ) -> None:
        """Store HTTP status, error type, message, and optional form field name."""
        super().__init__(message)
        self.status_code = status_code
        self.error_type = error_type
        self.message = message
        self.field = field


def _infer_field_from_message(message: str) -> Optional[str]:
    """Infer the form field name from a backend ValidationError message."""
    low = message.lower()
    if "role" in low:
        return "role"
    if "request_type" in low or "request type" in low:
        return "request_type"
    if "category" in low:
        return "category"
    if "slot" in low:
        return "preferred_slot"
    if "severity" in low:
        return "severity"
    if "time_sensitivity" in low or "time sensitivity" in low:
        return "time_sensitivity"
    if "crowd_level" in low or "crowd level" in low:
        return "crowd_level"
    if "current_location" in low:
        return "current_location"
    if "destination" in low:
        return "destination"
    if "location" in low:
        return "current_location"
    if "query" in low:
        return "query"
    if "group_id" in low or "viva group" in low:
        return "group_id"
    if "name" in low:
        return "name"
    return None


def _to_json_safe(value: Any) -> Any:
    """Recursively convert numpy scalars/arrays and sets into JSON-safe Python types."""
    if isinstance(value, np.ndarray):
        return [_to_json_safe(item) for item in value.tolist()]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, dict):
        return {str(k): _to_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_json_safe(item) for item in value]
    return value


def _compute_unweighted_diameter() -> int:
    """Compute the maximum shortest-path hop count on the unweighted campus graph."""
    adj = build_adjacency(weighted=False)
    max_hops = 0
    for start in NODE_COORDINATES:
        dist = {start: 0}
        queue: deque[str] = deque([start])
        while queue:
            cur = queue.popleft()
            for nbr, _cost in adj[cur]:
                if nbr not in dist:
                    dist[nbr] = dist[cur] + 1
                    if dist[nbr] > max_hops:
                        max_hops = dist[nbr]
                    queue.append(nbr)
    return max_hops


def _build_stage_statuses(context: Dict[str, Any]) -> List[Dict[str, str]]:
    """Build the ordered 7-stage status list for the pipeline timeline."""
    rejected = bool(context.get("rejected", False))
    rej_stage = str(context.get("rejection_stage", "") or "")
    rej_reason = str(context.get("rejection_reason", "") or "")
    modules_ran = set(context.get("modules_ran", []) or [])
    router = context.get("router") or {}
    selected = set(router.get("selected_pipeline", []) or [])
    req = context.get("request") or {}
    req_type = str(req.get("request_type", "") or "")

    stages: List[Dict[str, str]] = []
    halted = False
    for name in PIPELINE_STAGES_ORDER:
        if halted:
            stages.append(
                {
                    "name": name,
                    "status": "not_reached",
                    "reason": f"Pipeline stopped at {rej_stage}.",
                }
            )
            continue

        if rejected and name == rej_stage:
            stages.append({"name": name, "status": "failed", "reason": rej_reason})
            halted = True
            continue

        if name in ("Preprocessing", "Router", "Final"):
            stages.append({"name": name, "status": "done", "reason": ""})
            continue

        if name in modules_ran:
            stages.append({"name": name, "status": "done", "reason": ""})
        elif name not in selected:
            if name == "Search" and req_type in (
                "Booking_or_Scheduling",
                "Urgent_Service_Request",
            ):
                reason = "Route guidance was not requested."
            else:
                reason = "Not needed for this request type."
            stages.append({"name": name, "status": "skipped", "reason": reason})
        else:
            stages.append(
                {
                    "name": name,
                    "status": "not_reached",
                    "reason": "Did not execute.",
                }
            )
    return stages


def _auto_policy_reason(graph_type: str, algorithm: str, algorithm_used: str) -> str:
    """Return a plain-language sentence explaining why an algorithm was chosen."""
    algo_norm = algorithm.strip().lower()
    if algo_norm != "auto":
        return f"Selected {algorithm_used.upper()} manually by user."
    if graph_type.strip().lower() == "unweighted":
        return "Automatic mode chose BFS because the unweighted graph minimizes hop count."
    return (
        f"Automatic mode chose {algorithm_used.upper()} using the scaled Euclidean "
        "admissible heuristic on the weighted campus graph."
    )


def get_meta() -> Dict[str, Any]:
    """Return domain vocabularies, request types, categories, locations, and ranges."""
    req_types = []
    for rt in VALID_REQUEST_TYPES:
        info = REQUEST_TYPE_INFO.get(rt, {})
        req_types.append(
            {
                "id": rt,
                "label": info.get("label", rt.replace("_", " ")),
                "description": info.get("description", ""),
                "modules": info.get("modules", PIPELINE_MODULES.get(rt, [])),
            }
        )

    categories = [
        {
            "id": cat,
            "label": cat.replace("_", " "),
            "rooms": list(CATEGORY_TO_ROOMS.get(cat, [])),
            "default_room": CATEGORY_DEFAULT_ROOM.get(cat, ""),
        }
        for cat in VALID_CATEGORIES
    ]

    return {
        "project_name": PROJECT_NAME,
        "authors": AUTHORS,
        "course": COURSE,
        "roles": list(VALID_ROLES),
        "request_types": req_types,
        "categories": categories,
        "locations": list(CAMPUS_LOCATIONS),
        "slots": list(VALID_SLOTS),
        "ranges": {
            "severity": list(SEVERITY_RANGE),
            "time_sensitivity": list(TIME_SENSITIVITY_RANGE),
            "crowd_level": list(CROWD_LEVEL_RANGE),
        },
        "kb_person_names": list(KB_PERSON_NAMES),
        "algorithms": ["auto", *ALGORITHM_NAMES],
        "feature_order": list(FEATURE_ORDER),
    }


def get_graph() -> Dict[str, Any]:
    """Return campus nodes with coordinates, edges with weights, and graph diameters."""
    nodes = [
        {"id": name, "x": float(coords[0]), "y": float(coords[1])}
        for name, coords in NODE_COORDINATES.items()
    ]
    edges = [
        {"from": a, "to": b, "weight": float(w)}
        for a, b, w in WEIGHTED_EDGES
    ]
    return {
        "nodes": nodes,
        "edges": edges,
        "diameter_weighted": float(maximum_shortest_path_cost()),
        "diameter_unweighted": int(_compute_unweighted_diameter()),
        "heuristic_scale": float(heuristic_scale_factor()),
    }


def handle_request(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Execute the full AI pipeline on a raw request and return the enriched context."""
    if not isinstance(raw, dict):
        raise ApiError(400, "ValidationError", "Request body must be a JSON object.")

    try:
        context = execute_pipeline(raw)
    except ValidationError as exc:
        msg = getattr(exc, "message", str(exc))
        raise ApiError(
            400, "ValidationError", msg, field=_infer_field_from_message(msg)
        ) from exc
    except SmartCampusError as exc:
        msg = getattr(exc, "message", str(exc))
        raise ApiError(400, type(exc).__name__, msg) from exc

    if context.get("rejected") and context.get("rejection_stage") == "Preprocessing":
        reason = str(context.get("rejection_reason") or "Invalid request input.")
        raise ApiError(
            400,
            "ValidationError",
            reason,
            field=_infer_field_from_message(reason),
        )

    enriched = dict(context)
    enriched["stages"] = _build_stage_statuses(context)
    return _to_json_safe(enriched)


def handle_route(body: Dict[str, Any]) -> Dict[str, Any]:
    """Compute a single route using modules.search_navigation.find_route."""
    start = str(body.get("start", "") or "").strip()
    goal = str(body.get("goal", "") or "").strip()
    graph_type = str(body.get("graph_type", "weighted") or "weighted").strip()
    algorithm = str(body.get("algorithm", "auto") or "auto").strip()

    try:
        result = find_route(
            start=start,
            goal=goal,
            graph_type=graph_type,
            algorithm=algorithm,
        )
    except (ValidationError, SmartCampusError) as exc:
        msg = getattr(exc, "message", str(exc))
        raise ApiError(400, type(exc).__name__, msg) from exc

    # Mark optimality compared to UCS for the UI summary
    try:
        ucs_res = find_route(start=start, goal=goal, graph_type=graph_type, algorithm="ucs")
        is_optimal = abs(float(result["cost"]) - float(ucs_res["cost"])) < 1e-9
    except SmartCampusError:
        is_optimal = False

    payload = dict(result)
    payload["graph_type"] = graph_type
    payload["is_optimal"] = is_optimal
    payload["policy_reason"] = _auto_policy_reason(
        graph_type, algorithm, str(result.get("algorithm_used", ""))
    )
    return _to_json_safe(payload)


def handle_route_compare(body: Dict[str, Any]) -> Dict[str, Any]:
    """Run all nine search algorithms on one query and return their comparison rows."""
    start = str(body.get("start", "") or "").strip()
    goal = str(body.get("goal", "") or "").strip()
    graph_type = str(body.get("graph_type", "weighted") or "weighted").strip()

    try:
        rows = compare_algorithms(start=start, goal=goal, graph_type=graph_type)
    except (ValidationError, SmartCampusError) as exc:
        msg = getattr(exc, "message", str(exc))
        raise ApiError(400, type(exc).__name__, msg) from exc

    return _to_json_safe(
        {
            "start": start,
            "goal": goal,
            "graph_type": graph_type,
            "rows": rows,
        }
    )


def handle_kb_state() -> Dict[str, Any]:
    """Return the current in-memory Knowledge Base snapshot."""
    return _to_json_safe(view_kb())


def handle_kb_query(body: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate a First-Order Logic query against the Knowledge Base."""
    query = str(body.get("query", "") or "").strip()
    if not query:
        raise ApiError(
            400, "ValidationError", "Query string is required.", field="query"
        )
    try:
        res = answer_query(query)
    except (ValidationError, SmartCampusError) as exc:
        msg = getattr(exc, "message", str(exc))
        raise ApiError(400, type(exc).__name__, msg, field="query") from exc
    return _to_json_safe(res)


def handle_kb_fact(body: Dict[str, Any]) -> Dict[str, Any]:
    """Add a ground fact to the Knowledge Base and return newly derived facts."""
    fact = str(body.get("fact", "") or "").strip()
    if not fact:
        raise ApiError(
            400, "ValidationError", "Fact string is required.", field="fact"
        )
    try:
        res = add_fact(fact)
    except (ValidationError, SmartCampusError) as exc:
        msg = getattr(exc, "message", str(exc))
        raise ApiError(400, type(exc).__name__, msg, field="fact") from exc
    return _to_json_safe(res)


def handle_kb_reset() -> Dict[str, Any]:
    """Reset the Knowledge Base back to data/knowledge_base.json."""
    reset_kb()
    return _to_json_safe(view_kb())


def handle_kb_truth_table(body: Dict[str, Any]) -> Dict[str, Any]:
    """Compute a propositional truth table and include the Horn forward-chaining demo."""
    expression = str(body.get("expression", "~X & (Y | Z)") or "").strip()
    if not expression:
        raise ApiError(
            400,
            "ValidationError",
            "Propositional expression is required.",
            field="expression",
        )
    try:
        variables = extract_variables(expression)
        if len(variables) > 8:
            raise ApiError(
                400,
                "ValidationError",
                "Please use at most 8 variables in a truth table.",
                field="expression",
            )
        rows = truth_table(expression)
    except ApiError:
        raise
    except (ValidationError, SmartCampusError) as exc:
        msg = getattr(exc, "message", str(exc))
        raise ApiError(400, type(exc).__name__, msg, field="expression") from exc

    horn_clauses = [
        (["P"], "Q"),
        (["Q", "R"], "S"),
        ([], "P"),
        ([], "R"),
    ]
    horn_demo = horn_forward_chain(horn_clauses, query="S")
    horn_demo["clauses"] = [
        "P -> Q",
        "(Q & R) -> S",
        "P (fact)",
        "R (fact)",
    ]

    return _to_json_safe(
        {
            "expression": expression,
            "variables": variables,
            "rows": rows,
            "horn_demo": horn_demo,
        }
    )


def handle_scheduler_state() -> Dict[str, Any]:
    """Return rooms, slots, existing bookings, and viva scenario definition."""
    scenarios = load_scenarios()
    all_rooms = sorted(
        {room for rooms in CATEGORY_TO_ROOMS.values() for room in rooms}
    )
    return _to_json_safe(
        {
            "rooms": all_rooms,
            "slots": list(VALID_SLOTS),
            "existing_bookings": scenarios.get("existing_bookings", []),
            "viva_groups": scenarios.get("viva_groups", []),
            "viva_domain": scenarios.get("viva_domain", []),
            "viva_constraints": scenarios.get("viva_constraints", []),
        }
    )


def handle_scheduler_viva(body: Dict[str, Any]) -> Dict[str, Any]:
    """Solve the G1-G6 viva scheduling CSP with optional group pin and heuristics."""
    group_id = body.get("group_id") or None
    preferred_slot = body.get("preferred_slot")
    if preferred_slot is not None and preferred_slot != "":
        try:
            preferred_slot = int(preferred_slot)
        except (TypeError, ValueError) as exc:
            raise ApiError(
                400,
                "ValidationError",
                "preferred_slot must be an integer from 1 to 4.",
                field="preferred_slot",
            ) from exc
    else:
        preferred_slot = None

    use_heuristics = bool(body.get("use_heuristics", True))
    scenarios = load_scenarios()
    try:
        output, stats, full_assignment = solve_viva_scheduling(
            scenarios,
            group_id=group_id,
            preferred_slot=preferred_slot,
            use_heuristics=use_heuristics,
        )
    except (ValidationError, SmartCampusError) as exc:
        msg = getattr(exc, "message", str(exc))
        raise ApiError(400, type(exc).__name__, msg) from exc

    return _to_json_safe(
        {
            "output": output,
            "stats": stats,
            "assignment": full_assignment,
            "use_heuristics": use_heuristics,
        }
    )


def handle_scheduler_compare(body: Dict[str, Any]) -> Dict[str, Any]:
    """Run the viva CSP both with and without heuristics and return both statistics."""
    group_id = body.get("group_id") or None
    preferred_slot = body.get("preferred_slot")
    if preferred_slot is not None and preferred_slot != "":
        preferred_slot = int(preferred_slot)
    else:
        preferred_slot = None

    scenarios = load_scenarios()
    try:
        out_on, stats_on, assign_on = solve_viva_scheduling(
            scenarios,
            group_id=group_id,
            preferred_slot=preferred_slot,
            use_heuristics=True,
        )
        out_off, stats_off, assign_off = solve_viva_scheduling(
            scenarios,
            group_id=group_id,
            preferred_slot=preferred_slot,
            use_heuristics=False,
        )
    except (ValidationError, SmartCampusError) as exc:
        msg = getattr(exc, "message", str(exc))
        raise ApiError(400, type(exc).__name__, msg) from exc

    return _to_json_safe(
        {
            "with_heuristics": {
                "output": out_on,
                "stats": stats_on,
                "assignment": assign_on,
            },
            "without_heuristics": {
                "output": out_off,
                "stats": stats_off,
                "assignment": assign_off,
            },
        }
    )


def handle_ann_predict(body: Dict[str, Any]) -> Dict[str, Any]:
    """Predict priority using Perceptron and MLP for a hypothetical raw feature set."""
    role = str(body.get("role", "student") or "student").strip().lower()
    category = str(body.get("category", "AI_Lab_Support") or "AI_Lab_Support").strip()
    if role not in VALID_ROLES:
        raise ApiError(
            400,
            "ValidationError",
            f"Invalid role {role!r}. Valid roles: {', '.join(VALID_ROLES)}",
            field="role",
        )
    if category not in VALID_CATEGORIES:
        raise ApiError(
            400,
            "ValidationError",
            f"Invalid category {category!r}. Valid: {', '.join(VALID_CATEGORIES)}",
            field="category",
        )

    from modules.ann_data_generator import encode_request_type, encode_role
    from data.campus_graph import shortest_path_cost

    try:
        severity = float(body.get("severity", 5))
        time_sens = float(body.get("time_sensitivity", 5))
        crowd = float(body.get("crowd_level", 5))
    except (TypeError, ValueError) as exc:
        raise ApiError(
            400, "ValidationError", "Numeric scales must be integers 1 to 10."
        ) from exc

    location = str(body.get("current_location", "Main_Gate") or "Main_Gate").strip()
    if location not in NODE_COORDINATES:
        raise ApiError(
            400,
            "ValidationError",
            f"Unknown location {location!r}.",
            field="current_location",
        )
    dest_room = CATEGORY_DEFAULT_ROOM.get(category, "Admin_Block")
    distance = shortest_path_cost(location, dest_room)
    elig_claim = 1.0 if bool(body.get("eligibility_claim", True)) else 0.0

    raw_vec = [
        float(encode_role(role)),
        float(encode_request_type(category)),
        severity,
        time_sens,
        crowd,
        float(distance),
        elig_claim,
    ]
    res = predict_priority_from_raw(raw_vec)
    res["distance_used"] = float(distance)
    res["destination_room"] = dest_room
    return _to_json_safe(res)


def handle_ann_report() -> Dict[str, Any]:
    """Compute and cache ANN evaluation metrics on the held-out test split."""
    global _ANN_REPORT_CACHE
    if _ANN_REPORT_CACHE is not None:
        return _ANN_REPORT_CACHE

    perceptron, mlp = load_models()
    rows = load_or_generate_dataset()
    X, y_mlp, y_bin = rows_to_arrays(rows, scale=True)
    splits = train_val_test_split(X, y_mlp, y_bin, seed=42)

    X_test = splits["X_test"]
    y_bin_test = splits["y_bin_test"]
    y_mlp_test = splits["y_mlp_test"]

    perc_pred = perceptron.predict(X_test)
    mlp_pred = mlp.predict(X_test)

    perc_cm = confusion_matrix(y_bin_test, perc_pred, n_classes=2)
    mlp_cm = confusion_matrix(y_mlp_test, mlp_pred, n_classes=4)

    comparison = compare_models(
        perceptron, mlp, X_test, y_bin_test, y_mlp_test, verbose=False
    )

    report = _to_json_safe(
        {
            "dataset_size": int(len(rows)),
            "test_size": int(len(X_test)),
            "binary_labels": ["not_urgent", "urgent"],
            "mlp_labels": list(MLP_OUTPUT_ORDER),
            "perceptron": {
                "accuracy": accuracy_score(y_bin_test, perc_pred),
                "confusion_matrix": perc_cm.tolist(),
                "per_class": per_class_precision_recall(
                    perc_cm, ["not_urgent", "urgent"]
                ),
            },
            "mlp": {
                "accuracy": accuracy_score(y_mlp_test, mlp_pred),
                "confusion_matrix": mlp_cm.tolist(),
                "per_class": per_class_precision_recall(mlp_cm, MLP_OUTPUT_ORDER),
            },
            "comparison": comparison,
            "architecture": {
                "input_size": 7,
                "hidden_layers": [4, 3],
                "output_size": 4,
                "feature_order": list(FEATURE_ORDER),
                "output_order": list(MLP_OUTPUT_ORDER),
            },
        }
    )
    _ANN_REPORT_CACHE = report
    return report


def get_scenarios() -> List[Dict[str, Any]]:
    """Load the demo requests from data/sample_requests.json."""
    if not SAMPLE_REQUESTS_PATH.exists():
        return []
    data = json.loads(SAMPLE_REQUESTS_PATH.read_text(encoding="utf-8"))
    return _to_json_safe(data)


def handle_scenarios_run(body: Dict[str, Any]) -> Dict[str, Any]:
    """Run one, several, or all demo requests from data/sample_requests.json."""
    scenarios = get_scenarios()
    req_ids = body.get("request_ids")
    if req_ids is not None:
        wanted = {str(rid) for rid in req_ids}
        selected = [item for item in scenarios if str(item.get("request_id")) in wanted]
    else:
        selected = scenarios

    results: List[Dict[str, Any]] = []
    for item in selected:
        ctx = handle_request(item)
        results.append(ctx)
    return _to_json_safe({"count": len(results), "results": results})
