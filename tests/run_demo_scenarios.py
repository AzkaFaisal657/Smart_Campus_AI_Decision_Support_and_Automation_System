"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Run sample requests and extra demos with clear headers for screenshots.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SAMPLES_PATH = ROOT / "data" / "sample_requests.json"


def load_sample_requests(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Load demo requests from data/sample_requests.json."""
    target = path or SAMPLES_PATH
    with target.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("sample_requests.json must contain a JSON array.")
    return data


def _banner(title: str) -> None:
    """Print a clear section header for demo screenshots."""
    line = "=" * 72
    print()
    print(line)
    print(title)
    print(line)


def run_one_sample(raw: Dict[str, Any], show_json: bool = False) -> Dict[str, Any]:
    """Execute one sample request through the full pipeline and print results."""
    from modules.final_response import format_final_response, format_response_json
    from modules.request_router import execute_pipeline

    request_id = raw.get("request_id", "?")
    request_type = raw.get("request_type", "?")
    note = raw.get("description_note", "")
    _banner(f"DEMO {request_id} — {request_type}")
    if note:
        print(f"Note: {note}")
    print(
        f"Input: name={raw.get('name')} role={raw.get('role')} "
        f"category={raw.get('category', '')}"
    )

    context = execute_pipeline(raw)
    response = context.get("final_response") or {}
    print(format_final_response(response, context))
    if show_json:
        print(format_response_json(response))
    return context


def _run_invalid_input_demos() -> List[Dict[str, Any]]:
    """Demonstrate ValidationError handling for bad role/location/slot/severity/fields."""
    from exceptions import ValidationError
    from modules.input_preprocessing import preprocess_request

    cases = [
        (
            "INVALID bad role",
            {
                "name": "Ali",
                "role": "wizard",
                "request_type": "Navigation_Only",
                "current_location": "Hostel",
                "destination": "AI_Lab",
            },
        ),
        (
            "INVALID unknown location",
            {
                "name": "Ali",
                "role": "student",
                "request_type": "Navigation_Only",
                "current_location": "Moon_Base",
                "destination": "AI_Lab",
            },
        ),
        (
            "INVALID missing field (preferred_slot)",
            {
                "name": "Ali",
                "role": "student",
                "request_type": "Booking_or_Scheduling",
                "category": "AI_Lab_Support",
            },
        ),
        (
            "INVALID slot 7",
            {
                "name": "Ali",
                "role": "student",
                "request_type": "Booking_or_Scheduling",
                "category": "AI_Lab_Support",
                "preferred_slot": 7,
            },
        ),
        (
            "INVALID severity 15",
            {
                "name": "Ali",
                "role": "student",
                "request_type": "Urgent_Service_Request",
                "category": "AI_Lab_Support",
                "current_location": "Hostel",
                "severity": 15,
                "time_sensitivity": 5,
                "crowd_level": 5,
            },
        ),
    ]
    results: List[Dict[str, Any]] = []
    for title, raw in cases:
        _banner(f"DEMO {title}")
        try:
            preprocess_request(raw)
            print("ERROR: expected ValidationError but preprocessing succeeded.")
            results.append({"error": "no ValidationError", "request": raw})
        except ValidationError as exc:
            print(f"Caught ValidationError (friendly, no crash): {exc}")
            results.append({"validation_error": str(exc), "request": raw})
    return results


def _run_search_invalid_node_demo() -> Dict[str, Any]:
    """Demonstrate Search-stage rejection for an invalid campus node."""
    from exceptions import SearchError, ValidationError
    from modules.request_router import execute_pipeline
    from modules.search_navigation import find_route

    _banner("DEMO Search invalid node")
    try:
        find_route("NotAPlace", "AI_Lab", graph_type="weighted")
        print("ERROR: expected SearchError")
        return {"error": "no SearchError"}
    except SearchError as exc:
        print(f"Caught SearchError: {exc}")

    # Also show pipeline-level handling via a crafted Navigation request that
    # bypasses preprocessing location checks by calling Search directly above.
    # Pipeline path: preprocess would catch unknown location first.
    try:
        from modules.input_preprocessing import preprocess_request

        preprocess_request(
            {
                "name": "Ali",
                "role": "student",
                "request_type": "Navigation_Only",
                "current_location": "Fake_Building",
                "destination": "AI_Lab",
            }
        )
    except (ValidationError, SearchError) as exc:
        print(f"Pipeline preprocessing rejected unknown location: {exc}")
        return {"validation_error": str(exc)}
    return {"ok": True}


def _run_csp_no_solution_demo() -> Dict[str, Any]:
    """Demonstrate CSP rejection when every slot of a room is booked."""
    from exceptions import CSPNoSolutionError
    from modules.csp_scheduler import solve_full_room_no_solution

    _banner("DEMO CSP no solution (full room booked)")
    try:
        solve_full_room_no_solution()
        print("ERROR: expected CSPNoSolutionError")
        return {"error": "no CSPNoSolutionError"}
    except CSPNoSolutionError as exc:
        print(f"Caught CSPNoSolutionError: {exc}")
        return {"csp_no_solution": str(exc)}


def _run_propositional_demo() -> Dict[str, Any]:
    """Run the propositional truth-table demo for PL coverage."""
    from modules.logic_kb import run_propositional_demo, truth_table

    _banner("DEMO Propositional truth table (~X & (Y | Z))")
    run_propositional_demo("~X & (Y | Z)")
    rows = truth_table("~X & (Y | Z)")
    print(f"Truth-table rows: {len(rows)} (expect 8)")
    return {"propositional_rows": len(rows)}


def _run_weighted_vs_unweighted_header() -> None:
    """Print an explicit comparison header for weighted vs unweighted navigation."""
    _banner("DEMO Weighted vs Unweighted Navigation (see REQ201 and REQ309)")
    print(
        "REQ201 uses weighted graph + A*; REQ309 uses unweighted graph + BFS. "
        "Both appear in the sample list below / above depending on run order."
    )


def run_extra_scenarios() -> List[Dict[str, Any]]:
    """
    Run demos that are not fully represented as happy-path JSON samples.

    Covers: CSP no solution, invalid inputs, Search invalid node, propositional.
    """
    extras: List[Dict[str, Any]] = []
    extras.append(_run_csp_no_solution_demo())
    extras.extend(_run_invalid_input_demos())
    extras.append(_run_search_invalid_node_demo())
    extras.append(_run_propositional_demo())
    _run_weighted_vs_unweighted_header()
    return extras


def run_demo_scenarios(
    only_ids: Optional[List[str]] = None,
    show_json: bool = False,
    include_extras: bool = True,
) -> List[Dict[str, Any]]:
    """
    Run all (or selected) sample requests with clear printed headers.

    Also runs extra demos (invalid input, CSP no solution, propositional)
    unless only_ids is set or include_extras is False.

    Returns the list of pipeline / demo result dicts.
    """
    samples = load_sample_requests()
    if only_ids:
        wanted = {item.upper() for item in only_ids}
        samples = [
            item
            for item in samples
            if str(item.get("request_id", "")).upper() in wanted
        ]

    # Highlight coverage categories for the report checklist.
    _banner("DEMO COVERAGE MAP")
    print("Request types: Navigation_Only, Eligibility_Check, Booking_or_Scheduling,")
    print("               Urgent_Service_Request, Full_Service_Request")
    print("Roles: student, instructor, staff")
    print("Also: Ali/Sara eligibility, unauthorized role, eligibility_claim+Logic reject,")
    print("      Viva G1-G6, Emergency_Help→Medical_Center, Staff, weighted vs unweighted,")
    print("      CSP no solution, invalid inputs, Search invalid node, propositional demo")

    print(f"\nRunning {len(samples)} sample scenario(s)...")
    contexts: List[Dict[str, Any]] = []
    for raw in samples:
        try:
            contexts.append(run_one_sample(raw, show_json=show_json))
        except Exception as exc:
            _banner(f"DEMO {raw.get('request_id', '?')} — ERROR")
            print(f"Unexpected error (caught): {exc}")
            contexts.append({"error": str(exc), "request": raw})

    if include_extras and not only_ids:
        extras = run_extra_scenarios()
        contexts.extend(extras)

    scenario_count = len(samples) + (
        0 if only_ids or not include_extras else 5 + 1 + 1
    )
    # 5 invalid + 1 CSP no-sol + 1 search invalid + 1 propositional = 8 extras
    # (weighted header is informational only)
    if include_extras and not only_ids:
        scenario_count = len(samples) + 8

    _banner("DEMO SUMMARY")
    print(f"Total scenarios executed (samples + extras): >= {scenario_count}")
    for ctx in contexts:
        if "error" in ctx and "request" in ctx:
            print(
                f"  ERROR: {ctx.get('request', {}).get('request_id')}: {ctx['error']}"
            )
            continue
        if "validation_error" in ctx:
            print(f"  VALIDATION: {ctx['validation_error'][:80]}")
            continue
        if "csp_no_solution" in ctx:
            print(f"  CSP_NO_SOLUTION: {ctx['csp_no_solution'][:80]}")
            continue
        if "propositional_rows" in ctx:
            print(f"  PROPOSITIONAL rows={ctx['propositional_rows']}")
            continue
        req = ctx.get("request") or {}
        final = ctx.get("final_response") or {}
        print(
            f"  {req.get('request_id', '?'):6s}  "
            f"decision={final.get('decision', '?'):10s}  "
            f"trace={ctx.get('pipeline_trace', '')}"
        )
    return contexts


def run_core_checks() -> None:
    """
    Mentally-critical checks for REQ201, REQ203, REQ205, REQ301.

    Prints PASS/FAIL lines suitable for a quick verification screenshot.
    """
    from modules.request_router import execute_pipeline

    samples = {item["request_id"]: item for item in load_sample_requests()}
    results: List[tuple] = []

    # REQ201 — Navigation Hostel -> AI_Lab
    ctx201 = execute_pipeline(samples["REQ201"])
    route = ctx201.get("route") or {}
    path = route.get("path") or []
    ok201 = (
        path == ["Hostel", "Cafeteria", "Science_Block", "AI_Lab"]
        and float(route.get("cost", -1)) == 6.0
        and int(route.get("steps", -1)) == 3
        and str(route.get("algorithm_used", "")).lower() in ("astar", "a*")
        and (ctx201.get("final_response") or {}).get("decision") == "completed"
    )
    results.append(("REQ201 Navigation", ok201, route))

    # REQ203 — Booking preferred 2 -> slot 3
    ctx203 = execute_pipeline(samples["REQ203"])
    asn = ctx203.get("assignment") or {}
    ok203 = (
        asn.get("assigned_room") == "AI_Lab"
        and int(asn.get("assigned_slot", -1)) == 3
        and (ctx203.get("final_response") or {}).get("decision") == "accepted"
    )
    results.append(("REQ203 Booking slot 3", ok203, asn))

    # REQ205 — Full service high priority + route
    ctx205 = execute_pipeline(samples["REQ205"])
    pri = ctx205.get("priority") or {}
    asn205 = ctx205.get("assignment") or {}
    route205 = ctx205.get("route") or {}
    ok205 = (
        pri.get("final_priority") == "high"
        and asn205.get("assigned_room") == "AI_Lab"
        and int(asn205.get("assigned_slot", -1)) == 3
        and float(route205.get("cost", -1)) == 6.0
        and (ctx205.get("final_response") or {}).get("decision") == "accepted"
    )
    results.append(
        (
            "REQ205 Full high+route",
            ok205,
            {
                "priority": pri.get("final_priority"),
                "slot": asn205.get("assigned_slot"),
                "cost": route205.get("cost"),
            },
        )
    )

    # REQ301 — Sara Logic rejection
    ctx301 = execute_pipeline(samples["REQ301"])
    final301 = ctx301.get("final_response") or {}
    ok301 = (
        final301.get("decision") == "rejected"
        and ctx301.get("rejection_stage") == "Logic_KB"
        and not bool((ctx301.get("eligibility") or {}).get("allowed", True))
    )
    results.append(
        (
            "REQ301 Sara rejected",
            ok301,
            {
                "stage": ctx301.get("rejection_stage"),
                "message": final301.get("message"),
            },
        )
    )

    _banner("CORE CHECK RESULTS")
    all_ok = True
    for label, ok, detail in results:
        status = "PASS" if ok else "FAIL"
        all_ok = all_ok and ok
        print(f"  [{status}] {label}: {detail}")
    print(f"\nOverall: {'PASS' if all_ok else 'FAIL'}")


if __name__ == "__main__":
    ids = [arg for arg in sys.argv[1:] if arg.upper().startswith("REQ")]
    if "--check" in sys.argv:
        run_core_checks()
    elif ids:
        run_demo_scenarios(only_ids=ids)
    else:
        run_demo_scenarios()
