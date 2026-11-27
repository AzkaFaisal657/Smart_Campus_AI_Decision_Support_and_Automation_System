"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Combine module outputs into a final response dict and readable CLI text.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import FINAL_RESPONSE_TEMPLATE

# Display names for the algorithm ids returned by the Search module.
ALGORITHM_LABELS = {
    "astar": "A*",
    "bfs": "BFS",
    "ucs": "UCS",
    "dfs": "DFS",
    "dls": "DLS",
    "ids": "IDS",
    "greedy": "Greedy",
    "bidirectional": "Bidirectional BFS",
    "rbfs": "RBFS",
}


def _clean_number(value: Any) -> Any:
    """Show whole-number floats as integers, for example 6.0 becomes 6."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _algorithm_label(algorithm: Any) -> str:
    """Return a readable algorithm name such as A* for the id astar."""
    text = str(algorithm or "")
    return ALGORITHM_LABELS.get(text.lower(), text)


def _banner_text(response: Dict[str, Any], rejected: bool, request_type: str) -> str:
    """
    Choose the banner word for the top of the box.

    Eligibility_Check is a question, not an approval, so it shows ANSWERED with
    the entailment result. Every other successful request shows APPROVED.
    """
    if rejected:
        return "REJECTED"
    if request_type == "Eligibility_Check":
        eligibility = response.get("eligibility") or {}
        entailed = eligibility.get("entailed", eligibility.get("allowed", False))
        return "ANSWERED: ENTAILED" if entailed else "ANSWERED: NOT ENTAILED"
    return "APPROVED"


def _has_content(value: Any) -> bool:
    """Return True when a module output dict looks populated."""
    return isinstance(value, dict) and bool(value)


def _logic_rejection_message() -> str:
    """Canonical message for Logic / KB eligibility rejections."""
    return "Your request has been rejected because you are not eligible for this service."


def _stage_rejection_message(stage: str, reason: str) -> str:
    """Build a clear rejection message naming the failing stage and reason."""
    stage = stage or "Unknown"
    reason = reason or "unspecified reason"
    if stage == "Logic_KB":
        return _logic_rejection_message()
    return f"Your request has been rejected at the {stage} stage: {reason}"


def _success_message(
    request_type: str,
    assignment: Dict[str, Any],
    route: Dict[str, Any],
) -> str:
    """Choose the success message text for a completed pipeline."""
    if request_type == "Navigation_Only":
        return "Best route generated successfully."
    if request_type == "Eligibility_Check":
        return "Eligibility query answered successfully."

    room = str(assignment.get("assigned_room", "") or "")
    slot = assignment.get("assigned_slot")
    has_route = bool(route.get("path"))

    if has_route and room:
        slot_text = str(slot) if slot is not None else "?"
        return (
            f"Your request has been accepted. You are assigned {room} "
            f"in slot {slot_text}. Please follow the recommended route."
        )
    if request_type == "Booking_or_Scheduling" and not has_route:
        return "Booking assigned successfully."
    if room:
        slot_text = str(slot) if slot is not None else "?"
        return (
            f"Your request has been accepted. You are assigned {room} "
            f"in slot {slot_text}."
        )
    return "Your request has been accepted."


def _decision_value(
    request_type: str,
    rejected: bool,
) -> str:
    """Map request type and rejection flag to a FINAL_RESPONSE decision label."""
    if rejected:
        return "rejected"
    if request_type == "Navigation_Only":
        return "completed"
    if request_type == "Eligibility_Check":
        return "answered"
    return "accepted"


def build_final_response(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Combine executed-module outputs into a FINAL_RESPONSE_TEMPLATE dict.

    Fill only parts produced by modules that actually ran; leave the rest {}.
    decision: completed (nav), answered (eligibility), accepted (booking/urgent/full),
    or rejected.
    """
    response = dict(FINAL_RESPONSE_TEMPLATE)
    request = context.get("request") or {}
    request_type = str(request.get("request_type", "") or "")
    request_id = str(request.get("request_id", "") or "")
    rejected = bool(context.get("rejected", False))
    modules_ran: List[str] = list(context.get("modules_ran") or [])

    response["request_id"] = request_id
    response["decision"] = _decision_value(request_type, rejected)

    # Priority — include when ANN ran (also kept on Logic rejections after ANN)
    priority = context.get("priority") or {}
    if "ANN" in modules_ran and _has_content(priority):
        response["priority"] = dict(priority)
    else:
        response["priority"] = {}

    # Eligibility — include when Logic ran
    eligibility = context.get("eligibility") or {}
    if "Logic_KB" in modules_ran and _has_content(eligibility):
        response["eligibility"] = dict(eligibility)
    else:
        response["eligibility"] = {}

    # Assignment — include when CSP ran successfully (or recorded a rejection note)
    assignment = context.get("assignment") or {}
    if "CSP" in modules_ran and _has_content(assignment):
        response["assignment"] = {
            "decision": assignment.get("decision", ""),
            "assigned_room": assignment.get("assigned_room", ""),
            "assigned_slot": assignment.get("assigned_slot"),
            "destination": assignment.get("destination", ""),
            "notes": assignment.get("notes", ""),
        }
    elif (
        rejected
        and context.get("rejection_stage") == "CSP"
        and _has_content(assignment)
    ):
        response["assignment"] = dict(assignment)
    else:
        response["assignment"] = {}

    # Route — include when Search ran
    route = context.get("route") or {}
    if "Search" in modules_ran and _has_content(route):
        response["route"] = {
            "algorithm_used": route.get("algorithm_used", ""),
            "path": list(route.get("path") or []),
            "cost": _clean_number(route.get("cost", 0)),
            "steps": _clean_number(route.get("steps", 0)),
        }
    else:
        response["route"] = {}

    if rejected:
        stage = str(context.get("rejection_stage", "") or "")
        reason = str(context.get("rejection_reason", "") or "")
        if stage == "Logic_KB" and not _has_content(context.get("eligibility")):
            # Logic raised an error before it could judge eligibility, for
            # example a malformed query, so do not claim the user is ineligible.
            response["message"] = (
                f"Your request could not be processed at the Logic_KB stage: {reason}"
            )
        else:
            response["message"] = _stage_rejection_message(stage, reason)
    else:
        response["message"] = _success_message(
            request_type,
            response["assignment"] if response["assignment"] else assignment,
            response["route"] if response["route"] else route,
        )
    return response


def _box_line(width: int, char: str = "=") -> str:
    """Return a horizontal box border of the given width."""
    return char * width


def _wrap_text(text: str, width: int) -> List[str]:
    """Word-wrap a string into lines that fit inside the box content width."""
    if not text:
        return [""]
    words = str(text).split()
    lines: List[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def _format_proof(explanation: Any) -> List[str]:
    """Turn a Logic explanation (list or string) into display lines."""
    if explanation is None:
        return []
    if isinstance(explanation, list):
        return [str(item) for item in explanation]
    return [str(explanation)]


def format_final_response(
    response: Dict[str, Any],
    context: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Render a plain-text boxed CLI summary with APPROVED/REJECTED banner.

    Includes pipeline trace, priority, eligibility with rule trace, assignment,
    route, and an English explanation. No external libraries.
    """
    context = context or {}
    width = 72
    inner = width - 4
    decision = str(response.get("decision", "") or "")
    rejected = decision == "rejected" or bool(context.get("rejected", False))
    banner = _banner_text(
        response,
        rejected,
        str((context.get("request") or {}).get("request_type", "") or ""),
    )

    lines: List[str] = []
    lines.append("+" + _box_line(width - 2, "=") + "+")
    lines.append(f"| {banner:^{inner}} |")
    lines.append("+" + _box_line(width - 2, "-") + "+")

    request = context.get("request") or {}
    request_id = response.get("request_id") or request.get("request_id", "")
    request_type = request.get("request_type", "")
    name = request.get("name", "")
    role = request.get("role", "")

    header_bits = [
        f"Request ID : {request_id}",
        f"Type       : {request_type}",
        f"Person     : {name} ({role})" if name else f"Person     : {name}",
        f"Decision   : {decision}",
    ]
    for bit in header_bits:
        for wrapped in _wrap_text(bit, inner):
            lines.append(f"| {wrapped:<{inner}} |")

    trace = context.get("pipeline_trace") or ""
    if trace:
        lines.append("|" + " " * (width - 2) + "|")
        for wrapped in _wrap_text(f"Pipeline   : {trace}", inner):
            lines.append(f"| {wrapped:<{inner}} |")

    # Priority
    priority = response.get("priority") or {}
    if priority:
        lines.append("|" + " " * (width - 2) + "|")
        lines.append(f"| {'--- Priority (ANN) ---':<{inner}} |")
        binary = priority.get("binary_priority", "")
        final_p = priority.get("final_priority", "")
        conf = priority.get("confidence", 0.0)
        for wrapped in _wrap_text(
            f"Binary={binary}  Final={final_p}  Confidence={float(conf):.3f}",
            inner,
        ):
            lines.append(f"| {wrapped:<{inner}} |")
        explanation = priority.get("explanation", "")
        if explanation:
            for wrapped in _wrap_text(str(explanation), inner):
                lines.append(f"| {wrapped:<{inner}} |")

    # Eligibility
    eligibility = response.get("eligibility") or {}
    if eligibility:
        lines.append("|" + " " * (width - 2) + "|")
        lines.append(f"| {'--- Eligibility (Logic / KB) ---':<{inner}} |")
        allowed = eligibility.get("allowed", eligibility.get("entailed", False))
        for wrapped in _wrap_text(f"Allowed / Entailed : {allowed}", inner):
            lines.append(f"| {wrapped:<{inner}} |")
        proof_lines = _format_proof(eligibility.get("explanation"))
        rules = eligibility.get("rules_fired") or []
        proof_trace = eligibility.get("proof_trace") or proof_lines
        if rules:
            for wrapped in _wrap_text(
                "Rules fired: " + ", ".join(str(r) for r in rules),
                inner,
            ):
                lines.append(f"| {wrapped:<{inner}} |")
        if proof_trace:
            lines.append(f"| {'Rule / proof trace:':<{inner}} |")
            for step in _format_proof(proof_trace):
                for wrapped in _wrap_text(f"  - {step}", inner):
                    lines.append(f"| {wrapped:<{inner}} |")
        english = eligibility.get("english", "")
        if english:
            for wrapped in _wrap_text(f"English: {english}", inner):
                lines.append(f"| {wrapped:<{inner}} |")

    # Assignment
    assignment = response.get("assignment") or {}
    if assignment:
        lines.append("|" + " " * (width - 2) + "|")
        lines.append(f"| {'--- Assignment (CSP) ---':<{inner}} |")
        room = assignment.get("assigned_room", "")
        slot = assignment.get("assigned_slot")
        for wrapped in _wrap_text(
            f"Room={room}  Slot={slot}  Decision={assignment.get('decision', '')}",
            inner,
        ):
            lines.append(f"| {wrapped:<{inner}} |")
        notes = assignment.get("notes", "")
        if notes:
            for wrapped in _wrap_text(f"Notes: {notes}", inner):
                lines.append(f"| {wrapped:<{inner}} |")

    # Route
    route = response.get("route") or {}
    if route:
        lines.append("|" + " " * (width - 2) + "|")
        lines.append(f"| {'--- Route (Search) ---':<{inner}} |")
        path = route.get("path") or []
        path_text = " -> ".join(str(node) for node in path) if path else "(none)"
        for wrapped in _wrap_text(
            f"Algorithm={_algorithm_label(route.get('algorithm_used', ''))}  "
            f"Cost={_clean_number(route.get('cost', 0))}  "
            f"Steps={_clean_number(route.get('steps', 0))}",
            inner,
        ):
            lines.append(f"| {wrapped:<{inner}} |")
        for wrapped in _wrap_text(f"Path: {path_text}", inner):
            lines.append(f"| {wrapped:<{inner}} |")

    # Message / English explanation
    message = response.get("message", "")
    if message:
        lines.append("|" + " " * (width - 2) + "|")
        lines.append(f"| {'--- Explanation ---':<{inner}} |")
        for wrapped in _wrap_text(str(message), inner):
            lines.append(f"| {wrapped:<{inner}} |")

    if rejected and context.get("rejection_stage"):
        stage = context.get("rejection_stage")
        reason = context.get("rejection_reason", "")
        for wrapped in _wrap_text(f"Rejection stage: {stage}", inner):
            lines.append(f"| {wrapped:<{inner}} |")
        if reason and stage != "Logic_KB":
            for wrapped in _wrap_text(f"Reason: {reason}", inner):
                lines.append(f"| {wrapped:<{inner}} |")

    lines.append("+" + _box_line(width - 2, "=") + "+")
    return "\n".join(lines)


def format_response_json(response: Dict[str, Any]) -> str:
    """Pretty-print a final response dictionary as JSON."""
    return json.dumps(response, indent=2, default=str)


if __name__ == "__main__":
    demo_context = {
        "request": {
            "request_id": "REQ205",
            "name": "Ali",
            "role": "student",
            "request_type": "Full_Service_Request",
        },
        "modules_ran": ["ANN", "Logic_KB", "CSP", "Search"],
        "pipeline_trace": "Preprocessing -> Router -> ANN -> Logic_KB -> CSP -> Search -> Final",
        "priority": {
            "binary_priority": "urgent",
            "final_priority": "high",
            "confidence": 0.91,
            "explanation": "ANN assigns request priority only.",
        },
        "eligibility": {
            "allowed": True,
            "entailed": True,
            "explanation": "Ali is allowed to use AI lab support according to eligibility rules.",
            "rules_fired": ["R3", "R5"],
            "proof_trace": ["Enrolled(Ali, AI)", "Enrolled(x, AI) => UsesLab(x, Lab1)"],
        },
        "assignment": {
            "decision": "approved",
            "assigned_room": "AI_Lab",
            "assigned_slot": 3,
            "destination": "AI_Lab",
            "notes": "Preferred slot 2 unavailable.",
        },
        "route": {
            "algorithm_used": "astar",
            "path": ["Hostel", "Cafeteria", "Science_Block", "AI_Lab"],
            "cost": 6,
            "steps": 3,
        },
        "rejected": False,
    }
    resp = build_final_response(demo_context)
    print(format_final_response(resp, demo_context))
