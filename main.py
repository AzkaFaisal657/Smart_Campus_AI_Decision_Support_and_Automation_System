"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: CLI entry point — guided request form, demos, and module tool menus.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import (
    CAMPUS_LOCATIONS,
    VALID_CATEGORIES,
    VALID_REQUEST_TYPES,
    VALID_ROLES,
    VALID_SLOTS,
)
from exceptions import SmartCampusError

SAMPLES_PATH = ROOT / "data" / "sample_requests.json"


# ---------------------------------------------------------------------------
# Safe input helpers — never crash on bad input
# ---------------------------------------------------------------------------


def _prompt(text: str) -> str:
    """Read a line of user input, returning '' on EOF."""
    try:
        return input(text)
    except EOFError:
        return ""


def ask_text(prompt: str, allow_empty: bool = False) -> str:
    """Ask for a free-text field; retry until non-empty unless allowed."""
    while True:
        value = _prompt(prompt).strip()
        if value or allow_empty:
            return value
        print("  Please enter a value.")


def ask_choice(prompt: str, options: List[str]) -> str:
    """Ask the user to pick from a numbered list; returns the chosen value."""
    while True:
        print(prompt)
        for index, option in enumerate(options, start=1):
            print(f"  {index}. {option}")
        raw = _prompt("Enter number: ").strip()
        try:
            number = int(raw)
        except ValueError:
            print(f"  Please enter a number from 1 to {len(options)}.")
            continue
        if 1 <= number <= len(options):
            return options[number - 1]
        print(f"  Please enter a number from 1 to {len(options)}.")


def ask_yes_no(prompt: str, default: Optional[bool] = None) -> bool:
    """Ask a yes/no question; optional default when the user presses Enter."""
    hint = "y/n"
    if default is True:
        hint = "Y/n"
    elif default is False:
        hint = "y/N"
    while True:
        raw = _prompt(f"{prompt} ({hint}): ").strip().lower()
        if not raw and default is not None:
            return default
        if raw in {"y", "yes"}:
            return True
        if raw in {"n", "no"}:
            return False
        print("  Please answer y or n.")


def ask_int_in_range(prompt: str, low: int, high: int) -> int:
    """Ask for an integer inside an inclusive range."""
    while True:
        raw = _prompt(f"{prompt} ({low}-{high}): ").strip()
        try:
            value = int(raw)
        except ValueError:
            print(f"  Enter an integer from {low} to {high}.")
            continue
        if low <= value <= high:
            return value
        print(f"  Enter an integer from {low} to {high}.")


def ask_slot(prompt: str = "Preferred slot") -> int:
    """Ask for a booking slot from VALID_SLOTS."""
    while True:
        print(f"{prompt}: " + ", ".join(str(s) for s in VALID_SLOTS))
        raw = _prompt("Enter slot: ").strip()
        try:
            value = int(raw)
        except ValueError:
            print("  Invalid slot.")
            continue
        if value in VALID_SLOTS:
            return value
        print(f"  Slot must be one of {VALID_SLOTS}.")


def pause() -> None:
    """Wait for Enter before returning to a menu."""
    _prompt("\nPress Enter to continue...")


# ---------------------------------------------------------------------------
# Guided request form
# ---------------------------------------------------------------------------


def guided_request_form() -> Optional[Dict[str, Any]]:
    """
    Collect a new request through a typed, numbered CLI form.

    Returns a raw request dict, or None if the user cancels.
    """
    print("\n=== Submit New Request ===")
    print("(Leave name empty and press Enter to cancel.)")
    name = ask_text("Name: ", allow_empty=True)
    if not name:
        print("Cancelled.")
        return None

    role = ask_choice("Select role:", VALID_ROLES)
    request_type = ask_choice("Select request type:", VALID_REQUEST_TYPES)

    raw: Dict[str, Any] = {
        "name": name,
        "role": role,
        "request_type": request_type,
    }

    if request_type == "Navigation_Only":
        raw["current_location"] = ask_choice(
            "Current location:", CAMPUS_LOCATIONS
        )
        raw["destination"] = ask_choice("Destination:", CAMPUS_LOCATIONS)
        graph = ask_choice("Graph type:", ["weighted", "unweighted"])
        raw["graph_type"] = graph

    elif request_type == "Eligibility_Check":
        raw["query"] = ask_text(
            "FOL query (e.g. UsesLab(DrKhan, Lab1)): "
        )

    elif request_type == "Booking_or_Scheduling":
        raw["category"] = ask_choice("Category:", VALID_CATEGORIES)
        raw["preferred_slot"] = ask_slot()
        if raw["category"] == "Viva_Scheduling":
            raw["group_id"] = ask_text("Group id (e.g. G4): ")
        if ask_yes_no("Provide current location for optional route guidance?", False):
            raw["current_location"] = ask_choice(
                "Current location:", CAMPUS_LOCATIONS
            )
            raw["route_guidance"] = ask_yes_no(
                "Do you need route guidance?", True
            )
        else:
            raw["route_guidance"] = False
        raw["description_note"] = ask_text(
            "Optional description note (Enter to skip): ", allow_empty=True
        )

    elif request_type == "Urgent_Service_Request":
        raw["category"] = ask_choice("Category:", VALID_CATEGORIES)
        raw["current_location"] = ask_choice(
            "Current location:", CAMPUS_LOCATIONS
        )
        raw["severity"] = ask_int_in_range("Severity", 1, 10)
        raw["time_sensitivity"] = ask_int_in_range("Time sensitivity", 1, 10)
        raw["crowd_level"] = ask_int_in_range("Crowd level", 1, 10)
        if ask_yes_no("Specify a preferred slot?", True):
            raw["preferred_slot"] = ask_slot()
        if raw["category"] == "Viva_Scheduling":
            raw["group_id"] = ask_text("Group id (e.g. G4): ")
        raw["eligibility_claim"] = ask_yes_no(
            "Do you believe you are eligible for this service?", True
        )
        raw["route_guidance"] = ask_yes_no(
            "Do you need route guidance?", True
        )
        raw["description_note"] = ask_text(
            "Optional description note (Enter to skip): ", allow_empty=True
        )

    elif request_type == "Full_Service_Request":
        raw["category"] = ask_choice("Category:", VALID_CATEGORIES)
        raw["current_location"] = ask_choice(
            "Current location:", CAMPUS_LOCATIONS
        )
        raw["preferred_slot"] = ask_slot()
        raw["severity"] = ask_int_in_range("Severity", 1, 10)
        raw["time_sensitivity"] = ask_int_in_range("Time sensitivity", 1, 10)
        raw["crowd_level"] = ask_int_in_range("Crowd level", 1, 10)
        if raw["category"] == "Viva_Scheduling":
            raw["group_id"] = ask_text("Group id (e.g. G4): ")
        raw["eligibility_claim"] = ask_yes_no(
            "Do you believe you are eligible for this service?", True
        )
        raw["description_note"] = ask_text(
            "Optional description note (Enter to skip): ", allow_empty=True
        )

    return raw


def run_and_display(raw: Dict[str, Any]) -> None:
    """Execute the pipeline for one request and print the boxed final response."""
    try:
        from modules.final_response import (
            format_final_response,
            format_response_json,
        )
        from modules.request_router import execute_pipeline
    except ImportError as exc:
        print(f"Pipeline modules unavailable: {exc}")
        return

    try:
        context = execute_pipeline(raw)
    except SmartCampusError as exc:
        print(f"Request failed: {exc}")
        return
    except Exception as exc:
        print(f"Unexpected error while running the pipeline: {exc}")
        return

    response = context.get("final_response") or {}
    print()
    print(format_final_response(response, context))
    if ask_yes_no("Also print JSON response?", False):
        print(format_response_json(response))


# ---------------------------------------------------------------------------
# Menu actions
# ---------------------------------------------------------------------------


def menu_submit_request() -> None:
    """Menu 1: guided form then pipeline execution."""
    raw = guided_request_form()
    if raw is None:
        return
    run_and_display(raw)


def load_samples() -> List[Dict[str, Any]]:
    """Load sample_requests.json; return [] on failure with a message."""
    try:
        with SAMPLES_PATH.open(encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, list):
            print("sample_requests.json must be a JSON array.")
            return []
        return data
    except FileNotFoundError:
        print(f"Sample file not found: {SAMPLES_PATH}")
        return []
    except json.JSONDecodeError as exc:
        print(f"Invalid JSON in sample file: {exc}")
        return []


def menu_run_sample() -> None:
    """Menu 2: pick and run one sample request from JSON."""
    samples = load_samples()
    if not samples:
        return
    labels = [
        f"{item.get('request_id', '?')} — {item.get('request_type', '?')} "
        f"({item.get('name', '?')})"
        for item in samples
    ]
    labels.append("Cancel")
    choice = ask_choice("Select a sample request:", labels)
    if choice == "Cancel":
        return
    index = labels.index(choice)
    run_and_display(samples[index])


def menu_run_all_demos() -> None:
    """Menu 3: run all demo scenarios (tests runner if available)."""
    try:
        from tests.run_demo_scenarios import run_demo_scenarios

        run_demo_scenarios()
        return
    except ImportError:
        print("tests.run_demo_scenarios unavailable; running samples directly...")

    samples = load_samples()
    if not samples:
        return
    for raw in samples:
        print(f"\n>>> Running {raw.get('request_id')}...")
        run_and_display(raw)


def menu_ann_tools() -> None:
    """Menu 4: train, evaluate, and compare Perceptron vs MLP."""
    while True:
        print("\n--- ANN Tools ---")
        print("  1. Train Perceptron + MLP (train_all)")
        print("  2. Evaluate / verify critical sample")
        print("  3. Compare Perceptron vs MLP on test set")
        print("  4. Back")
        choice = _prompt("Choice: ").strip()
        try:
            if choice == "1":
                from modules.ann_trainer import train_all

                metrics = train_all(force_regenerate=False, verbose=True)
                print(
                    f"\nMLP test accuracy: "
                    f"{metrics['mlp']['test_accuracy']:.4f}"
                )
                print(
                    f"Critical sample OK: "
                    f"{metrics['critical_sample']['ok']}"
                )
            elif choice == "2":
                from modules.ann_priority import load_models
                from modules.ann_trainer import verify_critical_sample

                perceptron, mlp = load_models()
                verify_critical_sample(perceptron, mlp, verbose=True)
            elif choice == "3":
                from modules.ann_data_generator import load_or_generate_dataset, rows_to_arrays
                from modules.ann_priority import load_models
                from modules.ann_trainer import compare_models, train_val_test_split

                rows = load_or_generate_dataset()
                X, y_mlp, y_bin = rows_to_arrays(rows, scale=True)
                splits = train_val_test_split(X, y_mlp, y_bin, seed=42)
                perceptron, mlp = load_models()
                compare_models(
                    perceptron,
                    mlp,
                    splits["X_test"],
                    splits["y_bin_test"],
                    splits["y_mlp_test"],
                    verbose=True,
                )
            elif choice == "4":
                return
            else:
                print("  Enter 1–4.")
                continue
        except ImportError as exc:
            print(f"ANN module unavailable: {exc}")
        except SmartCampusError as exc:
            print(f"ANN error: {exc}")
        except Exception as exc:
            print(f"ANN tools error: {exc}")
        pause()


def menu_logic_tools() -> None:
    """Menu 5: view KB, add fact, ask query, propositional demo."""
    while True:
        print("\n--- Logic / KB Tools ---")
        print("  1. View knowledge base")
        print("  2. Add fact")
        print("  3. Ask FOL query")
        print("  4. Propositional truth-table demo")
        print("  5. Back")
        choice = _prompt("Choice: ").strip()
        try:
            if choice == "1":
                from modules.logic_kb import print_kb_view

                print_kb_view()
            elif choice == "2":
                from modules.logic_kb import add_fact

                fact = ask_text("Fact (e.g. Completed(Sara, ProgrammingFundamentals)): ")
                result = add_fact(fact)
                print(result)
            elif choice == "3":
                from modules.logic_kb import answer_query

                query = ask_text("Query (e.g. UsesLab(DrKhan, Lab1)): ")
                result = answer_query(query)
                print(json.dumps(result, indent=2, default=str))
            elif choice == "4":
                from modules.logic_kb import run_propositional_demo

                expr = ask_text(
                    "Expression [default ~X & (Y | Z)]: ", allow_empty=True
                )
                if expr:
                    run_propositional_demo(expr)
                else:
                    run_propositional_demo()
            elif choice == "5":
                return
            else:
                print("  Enter 1–5.")
                continue
        except ImportError as exc:
            print(f"Logic module unavailable: {exc}")
        except SmartCampusError as exc:
            print(f"Logic error: {exc}")
        except Exception as exc:
            print(f"Logic tools error: {exc}")
        pause()


def menu_csp_demo() -> None:
    """Menu 6: run the CSP viva / booking demo."""
    try:
        from modules.csp_scheduler import demo_viva_csp

        demo_viva_csp()
    except ImportError as exc:
        print(f"CSP module unavailable: {exc}")
    except SmartCampusError as exc:
        print(f"CSP error: {exc}")
    except Exception as exc:
        print(f"CSP demo error: {exc}")


def menu_search_comparison() -> None:
    """Menu 7: compare all search algorithms on a chosen pair of nodes."""
    try:
        from modules.search_navigation import compare_algorithms
    except ImportError as exc:
        print(f"Search module unavailable: {exc}")
        return

    start = ask_choice("Start node:", CAMPUS_LOCATIONS)
    goal = ask_choice("Goal node:", CAMPUS_LOCATIONS)
    graph_type = ask_choice("Graph type:", ["weighted", "unweighted"])
    try:
        compare_algorithms(start, goal, graph_type=graph_type)
    except SmartCampusError as exc:
        print(f"Search error: {exc}")
    except Exception as exc:
        print(f"Search comparison error: {exc}")


def print_main_menu() -> None:
    """Display the top-level CLI menu."""
    print()
    print("=" * 60)
    print("Smart Campus AI Decision Support and Automation System")
    print("AL2002 — Fall 2026 | Azka (24F-3068), Noor (24F-3094)")
    print("=" * 60)
    print("  1. Submit new request (guided form)")
    print("  2. Run sample request from JSON")
    print("  3. Run all demo scenarios")
    print("  4. ANN tools (train / evaluate / compare)")
    print("  5. Logic tools (KB / query / propositional)")
    print("  6. CSP demo")
    print("  7. Search comparison demo")
    print("  8. Exit")


def main() -> None:
    """Run the interactive main menu loop with friendly error handling."""
    actions: Dict[str, Callable[[], None]] = {
        "1": menu_submit_request,
        "2": menu_run_sample,
        "3": menu_run_all_demos,
        "4": menu_ann_tools,
        "5": menu_logic_tools,
        "6": menu_csp_demo,
        "7": menu_search_comparison,
    }

    while True:
        try:
            print_main_menu()
            choice = _prompt("Select option: ").strip()
            if choice == "8":
                print("Goodbye.")
                return
            action = actions.get(choice)
            if action is None:
                print("  Please enter a number from 1 to 8.")
                continue
            action()
            if choice in {"1", "2", "3", "6", "7"}:
                pause()
        except KeyboardInterrupt:
            print("\nInterrupted. Returning to menu (choose 8 to exit).")
        except SmartCampusError as exc:
            print(f"\nSmart Campus error: {exc}")
            pause()
        except Exception as exc:
            print(f"\nUnexpected error: {exc}")
            pause()


if __name__ == "__main__":
    main()
