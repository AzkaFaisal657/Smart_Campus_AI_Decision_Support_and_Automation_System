"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Assert-based module tests (no pytest/unittest). Run via __main__.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _run(name: str, fn: Callable[[], None]) -> bool:
    """Execute one test function; print PASS/FAIL and return success flag."""
    try:
        fn()
        print(f"[PASS] {name}")
        return True
    except AssertionError as exc:
        print(f"[FAIL] {name}: {exc}")
        return False
    except Exception as exc:
        print(f"[FAIL] {name}: unexpected {type(exc).__name__}: {exc}")
        return False


def test_graph_13_nodes_19_edges() -> None:
    """Campus graph must have exactly 13 nodes and 19 undirected edges."""
    from data.campus_graph import edge_count, node_count

    assert node_count() == 13, f"expected 13 nodes, got {node_count()}"
    assert edge_count() == 19, f"expected 19 edges, got {edge_count()}"


def test_heuristic_scale_approx_one_third() -> None:
    """Admissible heuristic scale factor should be about 0.333 (1/3)."""
    from data.campus_graph import heuristic_scale_factor

    scale = heuristic_scale_factor()
    assert abs(scale - (1.0 / 3.0)) < 1e-6, f"scale={scale}, expected ~0.333"


def test_hostel_ai_lab_astar_path_cost_steps() -> None:
    """Weighted Hostel→AI_Lab via A* must match the required path/cost/steps."""
    from modules.search_navigation import find_route

    result = find_route("Hostel", "AI_Lab", graph_type="weighted", algorithm="astar")
    expected_path = ["Hostel", "Cafeteria", "Science_Block", "AI_Lab"]
    assert result["path"] == expected_path, f"path={result['path']}"
    assert float(result["cost"]) == 6.0, f"cost={result['cost']}"
    assert int(result["steps"]) == 3, f"steps={result['steps']}"
    assert str(result["algorithm_used"]).lower() in ("astar", "a*")


def test_verify_astar_matches_ucs() -> None:
    """A* path cost must equal UCS cost for all campus node pairs."""
    from modules.search_navigation import verify_astar_matches_ucs

    assert verify_astar_matches_ucs() is True, "A* cost != UCS cost on some pair"


def test_all_nine_search_algorithms_exist() -> None:
    """All nine comparison algorithms from section 5.6 must be registered."""
    from modules import search_navigation as sn

    required = {
        "bfs",
        "dfs",
        "dls",
        "ids",
        "ucs",
        "bidirectional_bfs",
        "greedy",
        "astar",
        "rbfs",
    }
    names = set(sn.ALGORITHM_NAMES)
    assert names == required, f"missing/extra algorithms: {names ^ required}"
    for name in required:
        assert hasattr(sn, name) or name in (
            "greedy",
            "bidirectional_bfs",
            "dls",
            "ids",
            "rbfs",
        )
    # Callable implementations used by compare_algorithms
    assert callable(sn.bfs)
    assert callable(sn.dfs)
    assert callable(sn.dls)
    assert callable(sn.ids)
    assert callable(sn.ucs)
    assert callable(sn.bidirectional_bfs)
    assert callable(sn.greedy_best_first)
    assert callable(sn.astar)
    assert callable(sn.rbfs)
    rows = sn.compare_algorithms("Hostel", "AI_Lab", graph_type="weighted")
    assert len(rows) == 9, f"comparison table rows={len(rows)}"


def test_kb_r1_r4_ali_sara_drkhan() -> None:
    """KB has R1–R4; Ali eligible; Sara rejected; DrKhan UsesLab three steps."""
    from modules.logic_kb import (
        DRKHAN_USESLAB_STEPS,
        answer_query,
        ask,
        check_request,
        get_kb,
        reset_kb,
    )

    reset_kb()
    kb = get_kb()
    rule_ids = {rule["id"] for rule in kb.rules}
    for rid in ("R1", "R2", "R3", "R4"):
        assert rid in rule_ids, f"missing rule {rid}"

    assert ask("Eligible(Ali, AI)") is True
    assert ask("Eligible(Sara, AI)") is False

    ali = check_request(
        {
            "name": "Ali",
            "role": "student",
            "request_type": "Booking_or_Scheduling",
            "category": "AI_Lab_Support",
        }
    )
    assert ali["allowed"] is True, ali

    sara = check_request(
        {
            "name": "Sara",
            "role": "student",
            "request_type": "Booking_or_Scheduling",
            "category": "AI_Lab_Support",
        }
    )
    assert sara["allowed"] is False, sara
    assert "Completed(Sara, ProgrammingFundamentals)" in str(sara["explanation"])

    drkhan = answer_query("UsesLab(DrKhan, Lab1)")
    assert drkhan["entailed"] is True
    assert drkhan["explanation"] == DRKHAN_USESLAB_STEPS
    assert len(drkhan["explanation"]) == 3


def test_csp_nine_constraints_g4_before_g3_req203() -> None:
    """CSP has 9 viva constraints, G4<G3, REQ203-style booking → slot 3."""
    from modules.csp_scheduler import (
        build_viva_constraints,
        load_scenarios,
        solve_schedule,
        solve_viva_scheduling,
    )
    from modules.request_router import execute_pipeline

    scenarios = load_scenarios()
    constraints = build_viva_constraints(scenarios["viva_constraints"])
    assert len(constraints) == 9, f"expected 9 constraints, got {len(constraints)}"

    _output, _stats, assignment = solve_viva_scheduling(scenarios)
    assert int(assignment["G4"]) < int(assignment["G3"]), assignment

    # REQ203 style booking
    booking = solve_schedule(
        {
            "name": "Ali",
            "role": "student",
            "category": "AI_Lab_Support",
            "preferred_slot": 2,
        },
        priority="normal",
        logic_approved=True,
    )
    assert booking["decision"] != "rejected", booking
    assert booking["assigned_room"] == "AI_Lab"
    assert int(booking["assigned_slot"]) == 3

    ctx = execute_pipeline(
        {
            "request_id": "REQ203",
            "name": "Ali",
            "role": "student",
            "request_type": "Booking_or_Scheduling",
            "category": "AI_Lab_Support",
            "preferred_slot": 2,
            "route_guidance": False,
        }
    )
    asn = ctx.get("assignment") or {}
    assert int(asn.get("assigned_slot", -1)) == 3, asn


def test_perceptron_mlp_architecture_and_sample_high() -> None:
    """Perceptron 7+bias; MLP 7-4-3-4; critical sample predicts high via MLP."""
    from modules.ann_priority import load_models, predict_priority
    from modules.ann_data_generator import get_max_distance_scale, scale_features
    import numpy as np

    perceptron, mlp = load_models()
    assert len(perceptron.weights) == 7, len(perceptron.weights)
    assert isinstance(perceptron.bias, float) or np.ndim(perceptron.bias) == 0

    assert mlp.W1.shape == (4, 7), mlp.W1.shape
    assert mlp.W2.shape == (3, 4), mlp.W2.shape
    assert mlp.W3.shape == (4, 3), mlp.W3.shape
    assert mlp.bias_h1.shape == (4,)
    assert mlp.bias_h2.shape == (3,)
    assert mlp.bias_out.shape == (4,)

    # Sample: student, AI_Lab_Support, sev 8, ts 9, crowd 5, distance 6, elig 1
    raw = np.array([[0, 0, 8, 9, 5, 6.0, 1]], dtype=float)
    scaled = scale_features(raw, max_distance=get_max_distance_scale())[0]
    pred = predict_priority(scaled)
    assert pred["final_priority"] == "high", pred
    assert float(pred["confidence"]) > 0.5, pred


def test_pipeline_keys_match_templates() -> None:
    """Router / priority / logic / CSP / search / final keys match config templates."""
    from config import (
        CSP_OUTPUT_TEMPLATE,
        FINAL_RESPONSE_TEMPLATE,
        LOGIC_OUTPUT_TEMPLATE,
        PRIORITY_OUTPUT_TEMPLATE,
        ROUTER_OUTPUT_TEMPLATE,
        SEARCH_OUTPUT_TEMPLATE,
    )
    from modules.request_router import execute_pipeline, route_request
    from modules.input_preprocessing import preprocess_request

    raw = {
        "request_id": "REQ205",
        "name": "Ali",
        "role": "student",
        "request_type": "Full_Service_Request",
        "category": "AI_Lab_Support",
        "current_location": "Hostel",
        "preferred_slot": 2,
        "severity": 8,
        "time_sensitivity": 9,
        "crowd_level": 5,
        "eligibility_claim": True,
    }
    request = preprocess_request(raw)
    router = route_request(request)
    for key in ROUTER_OUTPUT_TEMPLATE:
        assert key in router, f"router missing {key}"

    ctx = execute_pipeline(raw)
    priority = ctx.get("priority") or {}
    for key in PRIORITY_OUTPUT_TEMPLATE:
        assert key in priority, f"priority missing {key}"

    eligibility = ctx.get("eligibility") or {}
    for key in LOGIC_OUTPUT_TEMPLATE:
        assert key in eligibility, f"logic missing {key}"

    assignment = ctx.get("assignment") or {}
    for key in CSP_OUTPUT_TEMPLATE:
        assert key in assignment, f"csp missing {key}"

    route = ctx.get("route") or {}
    for key in SEARCH_OUTPUT_TEMPLATE:
        assert key in route, f"search missing {key}"

    final = ctx.get("final_response") or {}
    for key in FINAL_RESPONSE_TEMPLATE:
        assert key in final, f"final missing {key}"


def test_bad_input_raises_validation_error_not_crash() -> None:
    """Bad input must raise ValidationError (or SmartCampusError subclass), not crash."""
    from exceptions import ValidationError
    from modules.input_preprocessing import preprocess_request

    cases = [
        {"name": "Ali", "role": "alien", "request_type": "Navigation_Only",
         "current_location": "Hostel", "destination": "AI_Lab"},
        {"name": "Ali", "role": "student", "request_type": "Navigation_Only",
         "current_location": "Moon_Base", "destination": "AI_Lab"},
        {"name": "Ali", "role": "student", "request_type": "Booking_or_Scheduling",
         "category": "AI_Lab_Support"},  # missing preferred_slot
        {"name": "Ali", "role": "student", "request_type": "Booking_or_Scheduling",
         "category": "AI_Lab_Support", "preferred_slot": 7},
        {"name": "Ali", "role": "student", "request_type": "Urgent_Service_Request",
         "category": "AI_Lab_Support", "current_location": "Hostel",
         "severity": 15, "time_sensitivity": 5, "crowd_level": 5},
    ]
    for raw in cases:
        raised = False
        try:
            preprocess_request(raw)
        except ValidationError:
            raised = True
        except Exception as exc:
            raise AssertionError(
                f"expected ValidationError for {raw}, got {type(exc).__name__}: {exc}"
            )
        assert raised, f"expected ValidationError for {raw}"


def main() -> int:
    """Run all module tests and print a PASS/FAIL summary."""
    tests: List[Tuple[str, Callable[[], None]]] = [
        ("graph 13 nodes 19 edges", test_graph_13_nodes_19_edges),
        ("heuristic scale ~0.333", test_heuristic_scale_approx_one_third),
        ("Hostel-AI_Lab A* path/cost/steps", test_hostel_ai_lab_astar_path_cost_steps),
        ("verify_astar_matches_ucs", test_verify_astar_matches_ucs),
        ("all 9 search algorithms exist", test_all_nine_search_algorithms_exist),
        ("KB R1-R4 Ali/Sara/DrKhan", test_kb_r1_r4_ali_sara_drkhan),
        ("CSP 9 constraints G4<G3 REQ203", test_csp_nine_constraints_g4_before_g3_req203),
        ("Perceptron/MLP architecture + high", test_perceptron_mlp_architecture_and_sample_high),
        ("pipeline keys match templates", test_pipeline_keys_match_templates),
        ("bad input ValidationError not crash", test_bad_input_raises_validation_error_not_crash),
    ]
    print("=" * 60)
    print("Smart Campus — test_modules.py")
    print("=" * 60)
    passed = 0
    for name, fn in tests:
        if _run(name, fn):
            passed += 1
    total = len(tests)
    print("-" * 60)
    print(f"Result: {passed}/{total} PASS")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
