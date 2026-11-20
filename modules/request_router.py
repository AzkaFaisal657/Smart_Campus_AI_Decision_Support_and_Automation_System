"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Route requests to AI pipelines and execute modules with shared context.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import ROUTER_OUTPUT_TEMPLATE
from exceptions import (
    CSPNoSolutionError,
    PreprocessingError,
    RouterError,
    SearchError,
    SmartCampusError,
    ValidationError,
)

# ---------------------------------------------------------------------------
# Defensive optional imports — missing modules must not crash the router
# ---------------------------------------------------------------------------

try:
    from modules.input_preprocessing import (
        build_ann_feature_vector,
        is_standardized_request,
        preprocess_request,
    )
except ImportError:  # pragma: no cover
    preprocess_request = None  # type: ignore[assignment]
    build_ann_feature_vector = None  # type: ignore[assignment]
    is_standardized_request = None  # type: ignore[assignment]

try:
    from modules.ann_priority import predict_priority
except ImportError:  # pragma: no cover
    predict_priority = None  # type: ignore[assignment]

try:
    from modules.logic_kb import check_request
except ImportError:  # pragma: no cover
    check_request = None  # type: ignore[assignment]

try:
    from modules.csp_scheduler import solve_schedule
except ImportError:  # pragma: no cover
    solve_schedule = None  # type: ignore[assignment]

try:
    from modules.search_navigation import find_route
except ImportError:  # pragma: no cover
    find_route = None  # type: ignore[assignment]

try:
    from modules.final_response import build_final_response
except ImportError:  # pragma: no cover
    build_final_response = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------


def route_request(request: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build a ROUTER_OUTPUT_TEMPLATE dict from a standardized request.

    The router never solves anything itself — it only selects the pipeline.
    """
    if not isinstance(request, dict):
        raise RouterError("route_request expects a standardized request dictionary.")

    output = dict(ROUTER_OUTPUT_TEMPLATE)
    output["request_id"] = str(request.get("request_id", "") or "")
    output["needs_ann"] = bool(request.get("needs_ann", False))
    output["needs_logic"] = bool(request.get("needs_logic", False))
    output["needs_csp"] = bool(request.get("needs_csp", False))
    output["needs_search"] = bool(request.get("needs_search", False))

    pipeline: List[str] = list(request.get("selected_pipeline") or [])
    if not pipeline:
        # Rebuild from flags when selected_pipeline was omitted
        if output["needs_ann"]:
            pipeline.append("ANN")
        if output["needs_logic"]:
            pipeline.append("Logic_KB")
        if output["needs_csp"]:
            pipeline.append("CSP")
        if output["needs_search"]:
            pipeline.append("Search")
    output["selected_pipeline"] = pipeline
    return output


def _empty_context() -> Dict[str, Any]:
    """Create a fresh shared pipeline context dictionary."""
    return {
        "request": {},
        "router": {},
        "priority": {},
        "eligibility": {},
        "assignment": {},
        "route": {},
        "logic_approved": False,
        "rejected": False,
        "rejection_stage": "",
        "rejection_reason": "",
        "pipeline_trace": "",
        "modules_ran": [],
        "final_response": {},
    }


def _reject(
    context: Dict[str, Any],
    stage: str,
    reason: str,
    trace_parts: List[str],
) -> Dict[str, Any]:
    """Mark the context as rejected at a named stage and finalize the response."""
    context["rejected"] = True
    context["rejection_stage"] = stage
    context["rejection_reason"] = reason
    if stage == "Logic_KB":
        context["logic_approved"] = False
    context["pipeline_trace"] = " -> ".join(trace_parts + ["Final"])
    if build_final_response is not None:
        try:
            context["final_response"] = build_final_response(context)
        except Exception as exc:
            context["final_response"] = {
                "request_id": context.get("request", {}).get("request_id", ""),
                "decision": "rejected",
                "priority": context.get("priority") or {},
                "eligibility": context.get("eligibility") or {},
                "assignment": {},
                "route": {},
                "message": f"Rejected at {stage}: {reason} (finalizer error: {exc})",
            }
    else:
        context["final_response"] = {
            "request_id": context.get("request", {}).get("request_id", ""),
            "decision": "rejected",
            "priority": context.get("priority") or {},
            "eligibility": context.get("eligibility") or {},
            "assignment": {},
            "route": {},
            "message": f"Rejected at {stage}: {reason}",
        }
    return context


def _run_ann(request: Dict[str, Any], context: Dict[str, Any]) -> None:
    """Run ANN priority prediction and store the result on the context."""
    if predict_priority is None or build_ann_feature_vector is None:
        raise RouterError(
            "ANN module is unavailable. Install/train weights or check imports."
        )
    scaled = build_ann_feature_vector(request)
    context["priority"] = predict_priority(scaled)
    context["ann_feature_vector"] = scaled


def _run_logic(request: Dict[str, Any], context: Dict[str, Any]) -> bool:
    """
    Run Logic / KB gatekeeper check.

    Returns True when the request is allowed (or an eligibility query is answered).
    Priority is passed for context only and never overrides Logic.
    """
    if check_request is None:
        raise RouterError("Logic / KB module is unavailable.")
    priority = context.get("priority") or None
    result = check_request(request, priority=priority)
    context["eligibility"] = result
    request_type = str(request.get("request_type", "") or "")
    if request_type == "Eligibility_Check":
        # Eligibility queries are always "answered"; entailed may be false
        context["logic_approved"] = True
        return True
    allowed = bool(result.get("allowed", False))
    context["logic_approved"] = allowed
    return allowed


def _run_csp(request: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run CSP scheduling only after Logic has approved the request.

    Raises CSPNoSolutionError when no feasible assignment exists.
    """
    if solve_schedule is None:
        raise RouterError("CSP scheduler module is unavailable.")
    if not context.get("logic_approved", False):
        return {
            "decision": "rejected",
            "assigned_room": "",
            "assigned_slot": None,
            "destination": "",
            "notes": "Refused: Logic / KB did not approve this request.",
        }

    priority_info = context.get("priority") or {}
    priority_label = ""
    if isinstance(priority_info, dict):
        priority_label = str(
            priority_info.get("final_priority")
            or priority_info.get("binary_priority")
            or ""
        )

    result = solve_schedule(
        request,
        priority=priority_label or None,
        logic_approved=True,
        context={"logic_approved": True, "priority": priority_info},
    )
    if str(result.get("decision", "")).lower() == "rejected":
        raise CSPNoSolutionError(
            str(result.get("notes") or "CSP found no feasible assignment.")
        )
    return result


def _run_search(request: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run Search / Navigation.

    After CSP, destination is assigned_room and source is current_location.
    For Navigation_Only, destination comes from the request itself.
    graph_type defaults to 'weighted'.
    """
    if find_route is None:
        raise RouterError("Search / Navigation module is unavailable.")

    source = str(request.get("current_location", "") or "").strip()
    assignment = context.get("assignment") or {}
    destination = str(
        assignment.get("assigned_room")
        or assignment.get("destination")
        or request.get("destination")
        or ""
    ).strip()

    if not source:
        raise SearchError(
            "Search requires current_location as the route source."
        )
    if not destination:
        raise SearchError(
            "Search requires a destination (assigned room or navigation goal)."
        )

    graph_type = str(request.get("graph_type", "weighted") or "weighted")
    return find_route(
        start=source,
        goal=destination,
        graph_type=graph_type,
        algorithm="auto",
    )


def execute_pipeline(raw_or_standard: Dict[str, Any]) -> Dict[str, Any]:
    """
    Execute the full Smart Campus pipeline for one request.

    Steps: preprocess (if needed) → route → run modules in order → stop when
    Logic rejects → build final response. Returns the shared context dict.
    """
    context = _empty_context()
    trace_parts: List[str] = ["Preprocessing"]

    # ------------------------------------------------------------------
    # Preprocessing
    # ------------------------------------------------------------------
    try:
        if preprocess_request is None or is_standardized_request is None:
            raise RouterError("Input preprocessing module is unavailable.")

        if is_standardized_request(raw_or_standard):
            request = dict(raw_or_standard)
        else:
            request = preprocess_request(raw_or_standard)
        context["request"] = request
    except (ValidationError, PreprocessingError) as exc:
        message = getattr(exc, "message", str(exc))
        context["request"] = dict(raw_or_standard) if isinstance(raw_or_standard, dict) else {}
        return _reject(context, "Preprocessing", message, trace_parts)
    except Exception as exc:
        context["request"] = dict(raw_or_standard) if isinstance(raw_or_standard, dict) else {}
        return _reject(context, "Preprocessing", str(exc), trace_parts)

    # ------------------------------------------------------------------
    # Router
    # ------------------------------------------------------------------
    trace_parts.append("Router")
    try:
        router_output = route_request(request)
        context["router"] = router_output
    except Exception as exc:
        return _reject(context, "Router", str(exc), trace_parts)

    modules_ran: List[str] = list(context["modules_ran"])

    # ------------------------------------------------------------------
    # ANN
    # ------------------------------------------------------------------
    if router_output.get("needs_ann"):
        try:
            _run_ann(request, context)
            modules_ran.append("ANN")
            trace_parts.append("ANN")
        except Exception as exc:
            # ANN failure is reported but treated as a soft error: continue
            # without priority rather than inventing one. For Urgent/Full the
            # pipeline still needs priority for CSP; surface as rejection.
            return _reject(context, "ANN", str(exc), trace_parts)

    # ------------------------------------------------------------------
    # Logic / KB (gatekeeper)
    # ------------------------------------------------------------------
    if router_output.get("needs_logic"):
        try:
            allowed = _run_logic(request, context)
            modules_ran.append("Logic_KB")
            trace_parts.append("Logic_KB")
        except (ValidationError, SmartCampusError) as exc:
            message = getattr(exc, "message", str(exc))
            return _reject(context, "Logic_KB", message, trace_parts)
        except Exception as exc:
            return _reject(context, "Logic_KB", str(exc), trace_parts)

        request_type = str(request.get("request_type", "") or "")
        if request_type != "Eligibility_Check" and not allowed:
            reason = (
                context.get("eligibility", {}).get("explanation")
                or "You are not eligible for this service."
            )
            if isinstance(reason, list):
                reason = "; ".join(str(item) for item in reason)
            context["modules_ran"] = modules_ran
            return _reject(context, "Logic_KB", str(reason), trace_parts)
    else:
        # Navigation_Only has no Logic step
        context["logic_approved"] = True

    # ------------------------------------------------------------------
    # CSP (only after Logic allows)
    # ------------------------------------------------------------------
    if router_output.get("needs_csp"):
        try:
            assignment = _run_csp(request, context)
            context["assignment"] = assignment
            # Propagate destination onto the request for Search
            assigned_room = str(assignment.get("assigned_room", "") or "")
            if assigned_room:
                request["destination"] = assigned_room
            modules_ran.append("CSP")
            trace_parts.append("CSP")
        except CSPNoSolutionError as exc:
            message = getattr(exc, "message", str(exc))
            context["assignment"] = {
                "decision": "rejected",
                "assigned_room": "",
                "assigned_slot": None,
                "destination": "",
                "notes": message,
            }
            context["modules_ran"] = modules_ran
            return _reject(context, "CSP", message, trace_parts)
        except Exception as exc:
            context["modules_ran"] = modules_ran
            return _reject(context, "CSP", str(exc), trace_parts)

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------
    if router_output.get("needs_search"):
        try:
            route = _run_search(request, context)
            context["route"] = route
            modules_ran.append("Search")
            trace_parts.append("Search")
        except (SearchError, ValidationError) as exc:
            message = getattr(exc, "message", str(exc))
            context["modules_ran"] = modules_ran
            return _reject(context, "Search", message, trace_parts)
        except Exception as exc:
            context["modules_ran"] = modules_ran
            return _reject(context, "Search", str(exc), trace_parts)

    # ------------------------------------------------------------------
    # Final response
    # ------------------------------------------------------------------
    trace_parts.append("Final")
    context["modules_ran"] = modules_ran
    context["pipeline_trace"] = " -> ".join(trace_parts)
    context["rejected"] = False

    if build_final_response is not None:
        try:
            context["final_response"] = build_final_response(context)
        except Exception as exc:
            context["final_response"] = {
                "request_id": request.get("request_id", ""),
                "decision": "rejected",
                "priority": context.get("priority") or {},
                "eligibility": context.get("eligibility") or {},
                "assignment": context.get("assignment") or {},
                "route": context.get("route") or {},
                "message": f"Final response builder failed: {exc}",
            }
    else:
        context["final_response"] = {
            "request_id": request.get("request_id", ""),
            "decision": "accepted",
            "priority": context.get("priority") or {},
            "eligibility": context.get("eligibility") or {},
            "assignment": context.get("assignment") or {},
            "route": context.get("route") or {},
            "message": "Pipeline completed (final_response module missing).",
        }
    return context


if __name__ == "__main__":
    demo = {
        "request_id": "REQ201",
        "name": "Ali",
        "role": "student",
        "request_type": "Navigation_Only",
        "current_location": "Hostel",
        "destination": "AI_Lab",
        "graph_type": "weighted",
    }
    ctx = execute_pipeline(demo)
    print(ctx.get("pipeline_trace"))
    print(ctx.get("final_response"))
    if ctx.get("route"):
        print("path:", ctx["route"].get("path"), "cost:", ctx["route"].get("cost"))
