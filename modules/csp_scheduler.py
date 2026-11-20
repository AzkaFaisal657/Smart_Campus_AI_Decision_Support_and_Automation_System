"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: CSP room/slot booking and G1–G6 viva scheduling with backtracking heuristics.
"""

from __future__ import annotations

import json
import sys
from collections import deque
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import CATEGORY_TO_ROOMS, CSP_OUTPUT_TEMPLATE, VALID_SLOTS
from exceptions import CSPNoSolutionError

ConstraintFn = Callable[[Any, Any], bool]
BinaryConstraint = Tuple[str, str, ConstraintFn, str]
Assignment = Dict[str, Any]
DomainMap = Dict[str, List[Any]]

SCENARIOS_PATH = ROOT / "data" / "csp_scenarios.json"
URGENT_PRIORITIES = {"urgent", "high"}
DEFAULT_PRIORITY = "normal"


# ---------------------------------------------------------------------------
# Scenario data loading
# ---------------------------------------------------------------------------


def load_scenarios(path: Optional[Path] = None) -> Dict[str, Any]:
    """Load CSP scenario JSON (bookings, viva groups, constraints)."""
    target = path or SCENARIOS_PATH
    with target.open(encoding="utf-8") as handle:
        return json.load(handle)


def _booked_pairs(bookings: Sequence[Dict[str, Any]]) -> set:
    """Return the set of (room, slot) pairs already taken."""
    pairs = set()
    for item in bookings:
        pairs.add((item["room"], int(item["slot"])))
    return pairs


def _person_slot_set(
    person: str,
    person_bookings: Dict[str, Any],
    existing_bookings: Sequence[Dict[str, Any]],
) -> set:
    """Collect slots already held by a person from both booking maps."""
    held: set = set()
    raw = person_bookings.get(person, [])
    if isinstance(raw, dict):
        if "slot" in raw:
            held.add(int(raw["slot"]))
        elif "slots" in raw:
            held.update(int(s) for s in raw["slots"])
    else:
        held.update(int(s) for s in raw)
    for item in existing_bookings:
        if item.get("person") == person:
            held.add(int(item["slot"]))
    return held


# ---------------------------------------------------------------------------
# Generic CSP solver
# ---------------------------------------------------------------------------


class CSPSolver:
    """Backtracking CSP solver with optional MRV, DH, LCV, FC, and AC-3."""

    def __init__(
        self,
        variables: Sequence[str],
        domains: DomainMap,
        constraints: Sequence[BinaryConstraint],
        use_heuristics: bool = True,
    ) -> None:
        """Store variables, deep-copied domains, binary constraints, and flags."""
        self.variables: List[str] = list(variables)
        self.domains: DomainMap = {var: list(values) for var, values in domains.items()}
        self.constraints: List[BinaryConstraint] = list(constraints)
        self.use_heuristics = use_heuristics
        self.neighbors: Dict[str, List[str]] = {var: [] for var in self.variables}
        for left, right, _pred, _label in self.constraints:
            if right not in self.neighbors[left]:
                self.neighbors[left].append(right)
            if left not in self.neighbors[right]:
                self.neighbors[right].append(left)
        self.stats: Dict[str, int] = {
            "nodes_explored": 0,
            "backtracks": 0,
            "values_pruned": 0,
        }

    def reset_stats(self) -> None:
        """Zero exploration counters before a fresh solve."""
        self.stats = {
            "nodes_explored": 0,
            "backtracks": 0,
            "values_pruned": 0,
        }

    def _constraint_holds(
        self,
        var_a: str,
        val_a: Any,
        var_b: str,
        val_b: Any,
    ) -> bool:
        """Return True when every binary constraint on the pair is satisfied."""
        for left, right, predicate, _label in self.constraints:
            if left == var_a and right == var_b:
                if not predicate(val_a, val_b):
                    return False
            elif left == var_b and right == var_a:
                if not predicate(val_b, val_a):
                    return False
        return True

    def is_consistent(self, var: str, value: Any, assignment: Assignment) -> bool:
        """Check that assigning value to var does not break assigned neighbors."""
        for other, other_value in assignment.items():
            if other == var:
                continue
            if other not in self.neighbors[var] and var not in self.neighbors.get(other, []):
                # Still evaluate if a constraint names this unordered pair.
                pass
            if not self._constraint_holds(var, value, other, other_value):
                return False
        return True

    def revise(self, xi: str, xj: str, domains: DomainMap) -> bool:
        """Remove values from domains[xi] that have no support in domains[xj]."""
        revised = False
        to_remove: List[Any] = []
        for x in domains[xi]:
            supported = any(
                self._constraint_holds(xi, x, xj, y) for y in domains[xj]
            )
            if not supported:
                to_remove.append(x)
        if to_remove:
            for value in to_remove:
                domains[xi].remove(value)
                self.stats["values_pruned"] += 1
            revised = True
        return revised

    def ac3(self, domains: Optional[DomainMap] = None) -> bool:
        """Run AC-3 arc consistency; return False if a domain is emptied."""
        working = domains if domains is not None else self.domains
        queue: deque = deque()
        for left, right, _pred, _label in self.constraints:
            queue.append((left, right))
            queue.append((right, left))
        while queue:
            xi, xj = queue.popleft()
            if self.revise(xi, xj, working):
                if not working[xi]:
                    return False
                for xk in self.neighbors[xi]:
                    if xk != xj:
                        queue.append((xk, xi))
        return True

    def select_unassigned_variable(
        self,
        assignment: Assignment,
        domains: DomainMap,
    ) -> str:
        """Choose next variable via MRV, breaking ties with the degree heuristic."""
        unassigned = [v for v in self.variables if v not in assignment]
        if not self.use_heuristics:
            return unassigned[0]

        def mrv_key(var: str) -> Tuple[int, int]:
            """Return MRV key (domain size, -degree) for heuristic variable ordering."""
            domain_size = len(domains[var])
            degree = sum(1 for n in self.neighbors[var] if n not in assignment)
            # MRV: smallest domain; DH: largest degree among ties (negate degree).
            return (domain_size, -degree)

        return min(unassigned, key=mrv_key)

    def order_domain_values(
        self,
        var: str,
        assignment: Assignment,
        domains: DomainMap,
    ) -> List[Any]:
        """Order values with LCV when heuristics are on; otherwise keep domain order."""
        values = list(domains[var])
        if not self.use_heuristics:
            return values

        def conflicts(value: Any) -> int:
            """Count how many neighbor-domain pairs value would rule out (LCV)."""
            count = 0
            for neighbor in self.neighbors[var]:
                if neighbor in assignment:
                    continue
                for other_value in domains[neighbor]:
                    if not self._constraint_holds(var, value, neighbor, other_value):
                        count += 1
            return count

        return sorted(values, key=conflicts)

    def forward_check(
        self,
        var: str,
        value: Any,
        assignment: Assignment,
        domains: DomainMap,
    ) -> Optional[DomainMap]:
        """Prune neighbor domains inconsistent with var=value; None if empty."""
        local = {v: list(vals) for v, vals in domains.items()}
        local[var] = [value]
        for neighbor in self.neighbors[var]:
            if neighbor in assignment:
                continue
            kept: List[Any] = []
            for candidate in local[neighbor]:
                if self._constraint_holds(var, value, neighbor, candidate):
                    kept.append(candidate)
                else:
                    self.stats["values_pruned"] += 1
            if not kept:
                return None
            local[neighbor] = kept
        return local

    def _backtrack(
        self,
        assignment: Assignment,
        domains: DomainMap,
    ) -> Optional[Assignment]:
        """Recursive backtracking search returning a complete assignment or None."""
        if len(assignment) == len(self.variables):
            return dict(assignment)

        var = self.select_unassigned_variable(assignment, domains)
        for value in self.order_domain_values(var, assignment, domains):
            self.stats["nodes_explored"] += 1
            if not self.is_consistent(var, value, assignment):
                continue
            assignment[var] = value
            if self.use_heuristics:
                pruned = self.forward_check(var, value, assignment, domains)
                if pruned is None:
                    self.stats["backtracks"] += 1
                    del assignment[var]
                    continue
                result = self._backtrack(assignment, pruned)
            else:
                result = self._backtrack(assignment, domains)
            if result is not None:
                return result
            self.stats["backtracks"] += 1
            del assignment[var]
        return None

    def solve(self) -> Optional[Assignment]:
        """Run AC-3 (if enabled) then backtracking; return assignment or None."""
        self.reset_stats()
        domains = {var: list(values) for var, values in self.domains.items()}
        if self.use_heuristics:
            if not self.ac3(domains):
                return None
        return self._backtrack({}, domains)


# ---------------------------------------------------------------------------
# Slot ordering helpers (Scenario A business policy)
# ---------------------------------------------------------------------------


def order_slots_for_priority(
    preferred_slot: Optional[int],
    priority: str,
    available_slots: Sequence[int],
) -> List[int]:
    """
    Order free slots: preferred first, then earliest (urgent/high)
    or nearest-after-preferred (normal/low).
    """
    free = [int(s) for s in available_slots]
    if not free:
        return []

    preferred = int(preferred_slot) if preferred_slot is not None else None
    remaining = list(free)
    ordered: List[int] = []

    preferred_was_available = False
    if preferred is not None and preferred in remaining:
        ordered.append(preferred)
        remaining.remove(preferred)
        preferred_was_available = True

    level = (priority or DEFAULT_PRIORITY).strip().lower()
    if preferred is None:
        # No preference stated: earliest free slot.
        ordered.extend(sorted(remaining))
    elif preferred_was_available and level in URGENT_PRIORITIES:
        # Preferred kept first; remaining ordered earliest for urgent/high.
        ordered.extend(sorted(remaining))
    else:
        # Preferred missing or normal/low: nearest free after preferred,
        # then earlier slots (so preferred 2 taken → try 3 before 1).
        # This keeps REQ203/REQ205 on AI_Lab slot 3 when slot 2 is booked.
        after = sorted(s for s in remaining if s > preferred)
        before = sorted(s for s in remaining if s < preferred)
        ordered.extend(after)
        ordered.extend(before)
    return ordered


def _empty_csp_output() -> Dict[str, Any]:
    """Return a fresh copy of CSP_OUTPUT_TEMPLATE."""
    result = dict(CSP_OUTPUT_TEMPLATE)
    result["decision"] = ""
    result["assigned_room"] = ""
    result["assigned_slot"] = None
    result["destination"] = ""
    result["notes"] = ""
    return result


def _rejection(notes: str) -> Dict[str, Any]:
    """Build a rejected CSP output with explanatory notes."""
    result = _empty_csp_output()
    result["decision"] = "rejected"
    result["notes"] = notes
    return result


def _approval(room: str, slot: int, notes: str) -> Dict[str, Any]:
    """Build an approved CSP output with room, slot, and destination."""
    result = _empty_csp_output()
    result["decision"] = "approved"
    result["assigned_room"] = room
    result["assigned_slot"] = int(slot)
    result["destination"] = room
    result["notes"] = notes
    return result


# ---------------------------------------------------------------------------
# Scenario A — room / slot booking
# ---------------------------------------------------------------------------


def _build_booking_csp(
    rooms: Sequence[str],
    slot_order: Sequence[int],
    booked: set,
    person_slots: set,
    use_heuristics: bool,
) -> CSPSolver:
    """Construct a two-variable room/slot CSP with conflict constraints."""

    def room_slot_ok(room: Any, slot: Any) -> bool:
        """True when (room, slot) is free and the person is free at that slot."""
        s = int(slot)
        if s in person_slots:
            return False
        return (room, s) not in booked

    constraints: List[BinaryConstraint] = [
        ("room", "slot", room_slot_ok, "no double booking"),
    ]
    domains: DomainMap = {
        "room": list(rooms),
        "slot": list(slot_order),
    }
    return CSPSolver(["room", "slot"], domains, constraints, use_heuristics)


def solve_room_booking(
    category: str,
    person: str,
    preferred_slot: Optional[int],
    priority: str,
    existing_bookings: Sequence[Dict[str, Any]],
    person_bookings: Dict[str, Any],
    use_heuristics: bool = True,
    extra_bookings: Optional[Sequence[Dict[str, Any]]] = None,
) -> Tuple[Dict[str, Any], Dict[str, int]]:
    """
    Scenario A: assign a conflict-free (room, slot) for a booking request.
    Never bumps existing bookings. Raises CSPNoSolutionError if unsatisfiable.
    """
    if category not in CATEGORY_TO_ROOMS:
        raise CSPNoSolutionError(f"Unknown booking category: {category}")

    rooms = list(CATEGORY_TO_ROOMS[category])
    bookings = list(existing_bookings)
    if extra_bookings:
        bookings.extend(extra_bookings)

    booked = _booked_pairs(bookings)
    person_slots = _person_slot_set(person, person_bookings, bookings)

    # Candidate slots are those not already held by this person (unary filter).
    base_slots = [s for s in VALID_SLOTS if s not in person_slots]
    # A slot is usable if at least one candidate room is free at that slot.
    feasible_slots = [
        s
        for s in base_slots
        if any((room, s) not in booked for room in rooms)
    ]
    slot_order = order_slots_for_priority(preferred_slot, priority, feasible_slots)

    if not rooms or not slot_order:
        raise CSPNoSolutionError(
            f"No feasible room/slot for category={category}, person={person}."
        )

    solver = _build_booking_csp(
        rooms, slot_order, booked, person_slots, use_heuristics
    )
    assignment = solver.solve()
    if assignment is None:
        raise CSPNoSolutionError(
            f"No conflict-free assignment for {person} ({category})."
        )

    room = assignment["room"]
    slot = int(assignment["slot"])
    preferred = int(preferred_slot) if preferred_slot is not None else None
    if preferred is not None and slot != preferred:
        notes = (
            f"Preferred slot {preferred} was unavailable. "
            f"Slot {slot} is the next feasible conflict-free assignment."
        )
    elif preferred is not None:
        notes = f"Assigned preferred slot {slot} in {room}."
    else:
        notes = f"Assigned slot {slot} in {room}."

    return _approval(room, slot, notes), dict(solver.stats)


# ---------------------------------------------------------------------------
# Scenario B — G1–G6 viva scheduling
# ---------------------------------------------------------------------------


def _ne(a: Any, b: Any) -> bool:
    """Inequality constraint helper."""
    return a != b


def _precedence(earlier: Any, later: Any) -> bool:
    """True when earlier slot is strictly less than later slot."""
    return int(earlier) < int(later)


def build_viva_constraints(
    constraint_specs: Sequence[Dict[str, Any]],
) -> List[BinaryConstraint]:
    """Convert JSON viva constraint specs into solver binary constraints."""
    built: List[BinaryConstraint] = []
    for spec in constraint_specs:
        ctype = spec["type"]
        if ctype == "ne":
            label = spec.get("label", "ne")
            built.append((spec["a"], spec["b"], _ne, label))
        elif ctype == "precedence":
            earlier = spec["earlier"]
            later = spec["later"]
            built.append((earlier, later, _precedence, "precedence"))
        else:
            raise ValueError(f"Unknown viva constraint type: {ctype}")
    return built


def _first_free_viva_room(
    slot: int,
    booked: set,
    viva_rooms: Sequence[str],
) -> Optional[str]:
    """Return the first viva room not booked at this slot, or None if all are taken."""
    for room in viva_rooms:
        if (room, slot) not in booked:
            return room
    return None


def _solve_viva_groups(
    groups: Sequence[str],
    domain_values: Sequence[int],
    constraints: Sequence[BinaryConstraint],
    use_heuristics: bool,
    pinned_group: Optional[str] = None,
    pinned_slot: Optional[int] = None,
) -> Tuple[Optional[Assignment], Dict[str, int]]:
    """
    Solve the G1-G6 CSP once and return (assignment or None, solver statistics).

    When pinned_group is given, that group's domain is reduced to the single
    value pinned_slot. This is a unary constraint, so the solver can only
    succeed if the whole schedule is valid with that group in that slot.
    """
    domains: DomainMap = {group: list(domain_values) for group in groups}
    if pinned_group is not None and pinned_slot is not None:
        domains[pinned_group] = [int(pinned_slot)]
    solver = CSPSolver(groups, domains, constraints, use_heuristics)
    assignment = solver.solve()
    return assignment, dict(solver.stats)


def _add_stats(total: Dict[str, int], extra: Dict[str, int]) -> None:
    """Add the counters of one solver run to a running total."""
    for key, value in extra.items():
        total[key] = total.get(key, 0) + value


def solve_viva_scheduling(
    scenarios: Dict[str, Any],
    group_id: Optional[str] = None,
    preferred_slot: Optional[int] = None,
    use_heuristics: bool = True,
    existing_bookings: Optional[Sequence[Dict[str, Any]]] = None,
) -> Tuple[Dict[str, Any], Dict[str, int], Assignment]:
    """
    Scenario B: assign slots to all viva groups under the nine constraints.

    When group_id and preferred_slot are given, the group is first pinned to
    its preferred slot (unary constraint). If a full valid schedule exists with
    that pin and a viva room is free, the preferred slot is honored. Otherwise
    the remaining slots are tried from nearest to farthest, and the first
    feasible one is used, so the note about an unavailable slot is always true.
    """
    groups: List[str] = list(scenarios["viva_groups"])
    domain_values: List[int] = [int(s) for s in scenarios["viva_domain"]]
    constraints = build_viva_constraints(scenarios["viva_constraints"])

    if group_id and group_id not in groups:
        raise CSPNoSolutionError(f"Unknown viva group: {group_id}")

    bookings = list(existing_bookings or scenarios.get("existing_bookings", []))
    booked = _booked_pairs(bookings)
    viva_rooms = list(CATEGORY_TO_ROOMS["Viva_Scheduling"])
    stats: Dict[str, int] = {"nodes_explored": 0, "backtracks": 0, "values_pruned": 0}

    assignment: Optional[Assignment] = None
    unavailable_reason = ""
    target_group = group_id if group_id else groups[0]

    if group_id and preferred_slot is not None:
        pref = int(preferred_slot)
        # Try the preferred slot first, then the others nearest-first (ties: later slot).
        others = sorted(
            (s for s in domain_values if s != pref),
            key=lambda s: (abs(s - pref), -s),
        )
        for candidate in [pref] + others:
            if _first_free_viva_room(candidate, booked, viva_rooms) is None:
                if candidate == pref:
                    unavailable_reason = f"no viva room is free at slot {pref}"
                continue
            attempt, attempt_stats = _solve_viva_groups(
                groups, domain_values, constraints, use_heuristics,
                pinned_group=group_id, pinned_slot=candidate,
            )
            _add_stats(stats, attempt_stats)
            if attempt is not None:
                assignment = attempt
                break
            if candidate == pref:
                unavailable_reason = (
                    f"no conflict-free viva schedule exists with {group_id} in slot {pref}"
                )
    else:
        assignment, attempt_stats = _solve_viva_groups(
            groups, domain_values, constraints, use_heuristics
        )
        _add_stats(stats, attempt_stats)

    if assignment is None:
        raise CSPNoSolutionError("Viva CSP has no feasible slot assignment.")

    # Enforce documented precedence for callers / demos.
    if int(assignment["G4"]) >= int(assignment["G3"]):
        raise CSPNoSolutionError("Viva solution violates G4 < G3 precedence.")

    target_slot = int(assignment[target_group])
    assigned_room = _first_free_viva_room(target_slot, booked, viva_rooms)
    if assigned_room is None:
        raise CSPNoSolutionError(
            f"No free viva room at slot {target_slot} for {target_group}."
        )

    assignment_text = ", ".join(f"{g}=slot {assignment[g]}" for g in groups)
    notes = (
        f"Full viva assignment: {assignment_text}. "
        f"Returned group {target_group} → slot {target_slot} in {assigned_room}."
    )
    if preferred_slot is not None and group_id and target_slot != int(preferred_slot):
        notes = (
            f"Preferred slot {int(preferred_slot)} for {group_id} was unavailable "
            f"({unavailable_reason}). Nearest feasible slot {target_slot} was used. {notes}"
        )

    return _approval(assigned_room, target_slot, notes), stats, dict(assignment)


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------


def _resolve_logic_approved(
    logic_approved: bool,
    context: Optional[Dict[str, Any]],
) -> bool:
    """Prefer context['logic_approved'] when provided; else use the flag."""
    if context is not None and "logic_approved" in context:
        return bool(context["logic_approved"])
    return bool(logic_approved)


def solve_schedule(
    request: Dict[str, Any],
    priority: Optional[str] = None,
    use_heuristics: bool = True,
    logic_approved: bool = True,
    context: Optional[Dict[str, Any]] = None,
    scenarios: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Entry point for Scenario A (room booking) or Scenario B (viva scheduling).

    Refuses when logic_approved is False (argument or context dict).
    Attaches solver statistics under the 'stats' key of the returned dict.
    """
    approved = _resolve_logic_approved(logic_approved, context)
    if not approved:
        return _rejection("Refused: Logic / KB did not approve this request.")

    data = scenarios if scenarios is not None else load_scenarios()
    category = request.get("category") or ""
    person = request.get("name") or request.get("person") or "Unknown"
    preferred = request.get("preferred_slot")
    if preferred is not None and preferred != "":
        preferred = int(preferred)
    else:
        preferred = None

    level = priority or request.get("priority") or DEFAULT_PRIORITY
    if isinstance(level, dict):
        level = (
            level.get("final_priority")
            or level.get("binary_priority")
            or DEFAULT_PRIORITY
        )
    level = str(level).strip().lower() or DEFAULT_PRIORITY

    if category == "Viva_Scheduling":
        group_id = request.get("group_id") or None
        if group_id == "":
            group_id = None
        output, stats, _assignment = solve_viva_scheduling(
            scenarios=data,
            group_id=group_id,
            preferred_slot=preferred,
            use_heuristics=use_heuristics,
            existing_bookings=data.get("existing_bookings", []),
        )
        output["stats"] = stats
        output["assignment"] = _assignment
        return output

    # Default: Scenario A room/slot booking for mapped categories.
    if category not in CATEGORY_TO_ROOMS:
        return _rejection(f"Unsupported CSP category: {category}")

    try:
        output, stats = solve_room_booking(
            category=category,
            person=person,
            preferred_slot=preferred,
            priority=level,
            existing_bookings=data.get("existing_bookings", []),
            person_bookings=data.get("person_bookings", {}),
            use_heuristics=use_heuristics,
        )
    except CSPNoSolutionError as exc:
        result = _rejection(str(exc.message if hasattr(exc, "message") else exc))
        result["stats"] = {
            "nodes_explored": 0,
            "backtracks": 0,
            "values_pruned": 0,
        }
        raise CSPNoSolutionError(result["notes"]) from exc

    output["stats"] = stats
    return output


def solve_full_room_no_solution(
    use_heuristics: bool = True,
    scenarios: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Demonstrate Scenario A rejection when Admin_Block slots 1–4 are all booked.
    Always raises CSPNoSolutionError.
    """
    data = scenarios if scenarios is not None else load_scenarios()
    full = data["full_room_scenario"]
    room = full["room"]
    extras = [
        {"room": room, "slot": int(s), "person": "Blocked"}
        for s in full["booked_slots"]
    ]
    # Maintenance maps only to Admin_Block — every slot blocked → no solution.
    solve_room_booking(
        category="Maintenance",
        person="StaffUser",
        preferred_slot=1,
        priority="urgent",
        existing_bookings=data.get("existing_bookings", []),
        person_bookings=data.get("person_bookings", {}),
        use_heuristics=use_heuristics,
        extra_bookings=extras,
    )


# ---------------------------------------------------------------------------
# Demo / self-check
# ---------------------------------------------------------------------------


def demo_viva_csp() -> None:
    """
    Run demo cases:
    - Ali AI_Lab_Support preferred slot 2 → assigned slot 3
    - G1–G6 viva with G4 < G3 assertion
    - Heuristic vs non-heuristic stats
    - Full-room no-solution case
    """
    data = load_scenarios()
    print("=== CSP Demo: Scenario A (Ali / AI_Lab) ===")
    ali_request = {
        "name": "Ali",
        "category": "AI_Lab_Support",
        "preferred_slot": 2,
        "request_type": "Booking_or_Scheduling",
    }
    ali_result = solve_schedule(
        ali_request,
        priority="normal",
        use_heuristics=True,
        logic_approved=True,
        scenarios=data,
    )
    print(
        f"decision={ali_result['decision']}, "
        f"room={ali_result['assigned_room']}, "
        f"slot={ali_result['assigned_slot']}"
    )
    print(f"notes: {ali_result['notes']}")
    print(f"stats: {ali_result.get('stats')}")
    assert ali_result["assigned_slot"] == 3, "Ali preferred 2 must fall back to slot 3"
    assert ali_result["assigned_room"] == "AI_Lab"

    print("\n=== CSP Demo: Scenario B (G1–G6 viva) ===")
    viva_request = {
        "name": "Coordinator",
        "category": "Viva_Scheduling",
        "group_id": "G1",
        "preferred_slot": 1,
    }
    viva_h = solve_schedule(
        viva_request,
        priority="normal",
        use_heuristics=True,
        logic_approved=True,
        scenarios=data,
    )
    assignment = viva_h["assignment"]
    print(f"assignment: {assignment}")
    print(f"returned: room={viva_h['assigned_room']} slot={viva_h['assigned_slot']}")
    print(f"notes: {viva_h['notes']}")
    assert int(assignment["G4"]) < int(assignment["G3"]), "G4 must be earlier than G3"
    print("G4 < G3 asserted OK")

    print("\n=== Heuristics ON vs OFF (viva) ===")
    viva_plain = solve_schedule(
        viva_request,
        priority="normal",
        use_heuristics=False,
        logic_approved=True,
        scenarios=data,
    )
    print(f"with heuristics:    {viva_h.get('stats')}")
    print(f"without heuristics: {viva_plain.get('stats')}")

    print("\n=== Logic gate refusal ===")
    refused = solve_schedule(
        ali_request,
        priority="normal",
        logic_approved=False,
        scenarios=data,
    )
    print(f"logic_approved=False → {refused['decision']}: {refused['notes']}")
    assert refused["decision"] == "rejected"

    print("\n=== Full room no-solution (Admin_Block 1–4) ===")
    try:
        solve_full_room_no_solution(use_heuristics=True, scenarios=data)
        raise AssertionError("Expected CSPNoSolutionError for full room")
    except CSPNoSolutionError as exc:
        print(f"CSPNoSolutionError (expected): {exc}")

    print("\nAll CSP demos passed.")


if __name__ == "__main__":
    demo_viva_csp()