"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Campus search and navigation (BFS, UCS, A*, comparison algorithms).
"""

from __future__ import annotations

import heapq
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.campus_graph import (
    NODE_COORDINATES,
    admissible_heuristic,
    build_adjacency,
    get_nodes,
    heuristic_scale_factor,
)
from config import SEARCH_OUTPUT_TEMPLATE
from exceptions import SearchError, ValidationError

Adjacency = Dict[str, List[Tuple[str, float]]]
SearchResult = Dict[str, Any]

ALGORITHM_NAMES = (
    "bfs",
    "dfs",
    "dls",
    "ids",
    "ucs",
    "bidirectional_bfs",
    "greedy",
    "astar",
    "rbfs",
)


def _empty_result(algorithm_used: str = "") -> SearchResult:
    """Build a result dict copying SEARCH_OUTPUT_TEMPLATE plus timing fields."""
    result = dict(SEARCH_OUTPUT_TEMPLATE)
    result["algorithm_used"] = algorithm_used
    result["path"] = []
    result["cost"] = 0
    result["steps"] = 0
    result["nodes_expanded"] = 0
    result["execution_time"] = 0.0
    return result


def _validate_nodes(start: str, goal: str) -> None:
    """Raise SearchError if start or goal is not a known campus node."""
    if start not in NODE_COORDINATES:
        raise SearchError(f"Invalid start node: {start}")
    if goal not in NODE_COORDINATES:
        raise SearchError(f"Invalid goal node: {goal}")


def _path_cost(path: List[str], adjacency: Adjacency) -> float:
    """Sum edge weights along a reconstructed path."""
    if len(path) < 2:
        return 0.0
    total = 0.0
    for index in range(len(path) - 1):
        current = path[index]
        nxt = path[index + 1]
        found = False
        for neighbor, edge_cost in adjacency[current]:
            if neighbor == nxt:
                total += edge_cost
                found = True
                break
        if not found:
            raise SearchError(f"No edge between {current} and {nxt}")
    return total


def _reconstruct_path(parents: Dict[str, Optional[str]], goal: str) -> List[str]:
    """Rebuild a path from parent pointers ending at goal."""
    path: List[str] = []
    current: Optional[str] = goal
    while current is not None:
        path.append(current)
        current = parents.get(current)
    path.reverse()
    return path


def _finalize(
    algorithm_used: str,
    path: List[str],
    adjacency: Adjacency,
    nodes_expanded: int,
    start_time: float,
) -> SearchResult:
    """Assemble a standard search result from a reconstructed path.

    Cost is the sum of adjacency edge weights along the path. On an
    unweighted graph every edge is 1, so cost equals steps.
    """
    result = _empty_result(algorithm_used)
    result["path"] = path
    result["steps"] = max(0, len(path) - 1)
    result["cost"] = _path_cost(path, adjacency)
    result["nodes_expanded"] = nodes_expanded
    result["execution_time"] = time.perf_counter() - start_time
    return result


def _same_node_result(algorithm_used: str, node: str, start_time: float) -> SearchResult:
    """Return the trivial path when start equals goal."""
    result = _empty_result(algorithm_used)
    result["path"] = [node]
    result["cost"] = 0
    result["steps"] = 0
    result["nodes_expanded"] = 0
    result["execution_time"] = time.perf_counter() - start_time
    return result


def bfs(start: str, goal: str, adjacency: Adjacency) -> SearchResult:
    """Breadth-first search for an unweighted shortest hop path."""
    start_time = time.perf_counter()
    if start == goal:
        return _same_node_result("bfs", start, start_time)

    frontier: deque[str] = deque([start])
    parents: Dict[str, Optional[str]] = {start: None}
    nodes_expanded = 0

    while frontier:
        current = frontier.popleft()
        nodes_expanded += 1
        if current == goal:
            path = _reconstruct_path(parents, goal)
            return _finalize("bfs", path, adjacency, nodes_expanded, start_time)
        for neighbor, _edge_cost in adjacency[current]:
            if neighbor not in parents:
                parents[neighbor] = current
                frontier.append(neighbor)

    raise SearchError(f"No path from {start} to {goal} (BFS)")


def dfs(start: str, goal: str, adjacency: Adjacency) -> SearchResult:
    """Depth-first search using an explicit stack and parent pointers."""
    start_time = time.perf_counter()
    if start == goal:
        return _same_node_result("dfs", start, start_time)

    stack: List[str] = [start]
    parents: Dict[str, Optional[str]] = {start: None}
    visited = set()
    nodes_expanded = 0

    while stack:
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        nodes_expanded += 1
        if current == goal:
            path = _reconstruct_path(parents, goal)
            return _finalize("dfs", path, adjacency, nodes_expanded, start_time)
        for neighbor, _edge_cost in reversed(adjacency[current]):
            if neighbor not in visited:
                if neighbor not in parents:
                    parents[neighbor] = current
                stack.append(neighbor)

    raise SearchError(f"No path from {start} to {goal} (DFS)")


def dls(
    start: str,
    goal: str,
    adjacency: Adjacency,
    depth_limit: Optional[int] = None,
) -> SearchResult:
    """Depth-limited search; default limit is number of nodes minus one."""
    start_time = time.perf_counter()
    if start == goal:
        return _same_node_result("dls", start, start_time)

    if depth_limit is None:
        depth_limit = max(0, len(adjacency) - 1)

    nodes_expanded = 0
    parents: Dict[str, Optional[str]] = {start: None}
    found_path: Optional[List[str]] = None

    def recursive_dls(current: str, remaining: int, path_nodes: set) -> str:
        """Recursive DLS helper returning 'success', 'cutoff', or 'failure'."""
        nonlocal nodes_expanded, found_path
        nodes_expanded += 1
        if current == goal:
            found_path = _reconstruct_path(parents, goal)
            return "success"
        if remaining == 0:
            return "cutoff"
        cutoff_occurred = False
        for neighbor, _edge_cost in adjacency[current]:
            if neighbor in path_nodes:
                continue
            parents[neighbor] = current
            path_nodes.add(neighbor)
            outcome = recursive_dls(neighbor, remaining - 1, path_nodes)
            if outcome == "success":
                return "success"
            if outcome == "cutoff":
                cutoff_occurred = True
            path_nodes.discard(neighbor)
            if neighbor in parents and parents[neighbor] == current:
                del parents[neighbor]
        return "cutoff" if cutoff_occurred else "failure"

    outcome = recursive_dls(start, depth_limit, {start})
    if outcome == "success" and found_path is not None:
        return _finalize("dls", found_path, adjacency, nodes_expanded, start_time)
    raise SearchError(f"No path from {start} to {goal} (DLS, limit={depth_limit})")


def ids(start: str, goal: str, adjacency: Adjacency) -> SearchResult:
    """Iterative deepening search by increasing the DLS depth limit."""
    start_time = time.perf_counter()
    if start == goal:
        return _same_node_result("ids", start, start_time)

    max_depth = max(0, len(adjacency) - 1)
    total_expanded = 0

    for depth in range(max_depth + 1):
        nodes_expanded = 0
        parents: Dict[str, Optional[str]] = {start: None}
        found_path: Optional[List[str]] = None

        def recursive_dls(current: str, remaining: int, path_nodes: set) -> str:
            """Recursive DLS used inside one IDS iteration."""
            nonlocal nodes_expanded, found_path
            nodes_expanded += 1
            if current == goal:
                found_path = _reconstruct_path(parents, goal)
                return "success"
            if remaining == 0:
                return "cutoff"
            cutoff_occurred = False
            for neighbor, _edge_cost in adjacency[current]:
                if neighbor in path_nodes:
                    continue
                parents[neighbor] = current
                path_nodes.add(neighbor)
                outcome = recursive_dls(neighbor, remaining - 1, path_nodes)
                if outcome == "success":
                    return "success"
                if outcome == "cutoff":
                    cutoff_occurred = True
                path_nodes.discard(neighbor)
                if neighbor in parents and parents[neighbor] == current:
                    del parents[neighbor]
            return "cutoff" if cutoff_occurred else "failure"

        outcome = recursive_dls(start, depth, {start})
        total_expanded += nodes_expanded
        if outcome == "success" and found_path is not None:
            return _finalize(
                "ids",
                found_path,
                adjacency,
                total_expanded,
                start_time,
            )

    raise SearchError(f"No path from {start} to {goal} (IDS)")


def ucs(start: str, goal: str, adjacency: Adjacency) -> SearchResult:
    """Uniform-cost search (Dijkstra) for a minimum-cost path."""
    start_time = time.perf_counter()
    if start == goal:
        return _same_node_result("ucs", start, start_time)

    frontier: List[Tuple[float, str]] = [(0.0, start)]
    parents: Dict[str, Optional[str]] = {start: None}
    best_cost: Dict[str, float] = {start: 0.0}
    nodes_expanded = 0

    while frontier:
        cost_so_far, current = heapq.heappop(frontier)
        if cost_so_far > best_cost.get(current, float("inf")):
            continue
        nodes_expanded += 1
        if current == goal:
            path = _reconstruct_path(parents, goal)
            return _finalize("ucs", path, adjacency, nodes_expanded, start_time)
        for neighbor, edge_cost in adjacency[current]:
            new_cost = cost_so_far + edge_cost
            if new_cost < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = new_cost
                parents[neighbor] = current
                heapq.heappush(frontier, (new_cost, neighbor))

    raise SearchError(f"No path from {start} to {goal} (UCS)")


def bidirectional_bfs(start: str, goal: str, adjacency: Adjacency) -> SearchResult:
    """Bidirectional BFS meeting in the middle for hop-optimal paths."""
    start_time = time.perf_counter()
    if start == goal:
        return _same_node_result("bidirectional_bfs", start, start_time)

    forward_frontier: deque[str] = deque([start])
    backward_frontier: deque[str] = deque([goal])
    forward_parents: Dict[str, Optional[str]] = {start: None}
    backward_parents: Dict[str, Optional[str]] = {goal: None}
    nodes_expanded = 0
    meeting_node: Optional[str] = None

    while forward_frontier and backward_frontier:
        if len(forward_frontier) <= len(backward_frontier):
            current = forward_frontier.popleft()
            nodes_expanded += 1
            if current in backward_parents:
                meeting_node = current
                break
            for neighbor, _edge_cost in adjacency[current]:
                if neighbor not in forward_parents:
                    forward_parents[neighbor] = current
                    forward_frontier.append(neighbor)
                    if neighbor in backward_parents:
                        meeting_node = neighbor
                        break
            if meeting_node is not None:
                break
        else:
            current = backward_frontier.popleft()
            nodes_expanded += 1
            if current in forward_parents:
                meeting_node = current
                break
            for neighbor, _edge_cost in adjacency[current]:
                if neighbor not in backward_parents:
                    backward_parents[neighbor] = current
                    backward_frontier.append(neighbor)
                    if neighbor in forward_parents:
                        meeting_node = neighbor
                        break
            if meeting_node is not None:
                break

    if meeting_node is None:
        raise SearchError(f"No path from {start} to {goal} (Bidirectional BFS)")

    forward_path = _reconstruct_path(forward_parents, meeting_node)
    backward_path = _reconstruct_path(backward_parents, meeting_node)
    backward_path = list(reversed(backward_path[:-1]))
    path = forward_path + backward_path
    return _finalize(
        "bidirectional_bfs",
        path,
        adjacency,
        nodes_expanded,
        start_time,
    )


def greedy_best_first(start: str, goal: str, adjacency: Adjacency) -> SearchResult:
    """Greedy best-first search ordered by the admissible heuristic only."""
    start_time = time.perf_counter()
    if start == goal:
        return _same_node_result("greedy", start, start_time)

    frontier: List[Tuple[float, str]] = [(admissible_heuristic(start, goal), start)]
    parents: Dict[str, Optional[str]] = {start: None}
    visited = set()
    nodes_expanded = 0

    while frontier:
        _heuristic, current = heapq.heappop(frontier)
        if current in visited:
            continue
        visited.add(current)
        nodes_expanded += 1
        if current == goal:
            path = _reconstruct_path(parents, goal)
            return _finalize("greedy", path, adjacency, nodes_expanded, start_time)
        for neighbor, _edge_cost in adjacency[current]:
            if neighbor not in visited and neighbor not in parents:
                parents[neighbor] = current
                heapq.heappush(
                    frontier,
                    (admissible_heuristic(neighbor, goal), neighbor),
                )

    raise SearchError(f"No path from {start} to {goal} (Greedy)")


def astar(start: str, goal: str, adjacency: Adjacency) -> SearchResult:
    """A* search using g(n) + admissible scaled Euclidean heuristic."""
    start_time = time.perf_counter()
    if start == goal:
        return _same_node_result("astar", start, start_time)

    start_h = admissible_heuristic(start, goal)
    # (f, g, node) — g breaks ties toward paths already closer in cost
    frontier: List[Tuple[float, float, str]] = [(start_h, 0.0, start)]
    parents: Dict[str, Optional[str]] = {start: None}
    best_g: Dict[str, float] = {start: 0.0}
    nodes_expanded = 0

    while frontier:
        _f_score, g_cost, current = heapq.heappop(frontier)
        if g_cost > best_g.get(current, float("inf")):
            continue
        nodes_expanded += 1
        if current == goal:
            path = _reconstruct_path(parents, goal)
            return _finalize("astar", path, adjacency, nodes_expanded, start_time)
        for neighbor, edge_cost in adjacency[current]:
            new_g = g_cost + edge_cost
            if new_g < best_g.get(neighbor, float("inf")):
                best_g[neighbor] = new_g
                parents[neighbor] = current
                f_score = new_g + admissible_heuristic(neighbor, goal)
                heapq.heappush(frontier, (f_score, new_g, neighbor))

    raise SearchError(f"No path from {start} to {goal} (A*)")


def rbfs(start: str, goal: str, adjacency: Adjacency) -> SearchResult:
    """Recursive best-first search with f-cost backup (AIMA RBFS)."""
    start_time = time.perf_counter()
    if start == goal:
        return _same_node_result("rbfs", start, start_time)

    nodes_expanded = 0
    infinity = float("inf")

    def recursive_best_first(
        current: str,
        g_cost: float,
        f_cost: float,
        f_limit: float,
        path_nodes: set,
        parents: Dict[str, Optional[str]],
    ) -> Tuple[Optional[List[str]], float]:
        """
        RBFS recursion returning (solution_path_or_None, best_alternative_f).

        f_cost is the f-value inherited / backed up for the current node.
        """
        nonlocal nodes_expanded
        nodes_expanded += 1
        if current == goal:
            return _reconstruct_path(parents, goal), f_cost

        successors: List[Tuple[str, float, float]] = []
        for neighbor, edge_cost in adjacency[current]:
            if neighbor in path_nodes:
                continue
            child_g = g_cost + edge_cost
            child_h = admissible_heuristic(neighbor, goal)
            child_f = max(child_g + child_h, f_cost)
            successors.append((neighbor, child_g, child_f))

        if not successors:
            return None, infinity

        # Sort by f, then by node name for deterministic tie-breaking
        successors.sort(key=lambda item: (item[2], item[0]))

        while True:
            best_neighbor, best_g, best_f = successors[0]
            if best_f > f_limit:
                return None, best_f

            if len(successors) > 1:
                alternative = successors[1][2]
            else:
                alternative = infinity

            parents[best_neighbor] = current
            path_nodes.add(best_neighbor)
            result_path, new_f = recursive_best_first(
                best_neighbor,
                best_g,
                best_f,
                min(f_limit, alternative),
                path_nodes,
                parents,
            )
            path_nodes.discard(best_neighbor)
            successors[0] = (best_neighbor, best_g, new_f)
            successors.sort(key=lambda item: (item[2], item[0]))

            if result_path is not None:
                return result_path, new_f

    parents: Dict[str, Optional[str]] = {start: None}
    start_f = admissible_heuristic(start, goal)
    path, _final_f = recursive_best_first(
        start,
        0.0,
        start_f,
        infinity,
        {start},
        parents,
    )
    if path is None:
        raise SearchError(f"No path from {start} to {goal} (RBFS)")
    return _finalize("rbfs", path, adjacency, nodes_expanded, start_time)


def _normalize_algorithm(algorithm: str) -> str:
    """Map user-facing algorithm names to internal registry keys."""
    key = algorithm.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "auto": "auto",
        "bfs": "bfs",
        "dfs": "dfs",
        "dls": "dls",
        "ids": "ids",
        "ucs": "ucs",
        "uniform_cost": "ucs",
        "uniform_cost_search": "ucs",
        "bidirectional": "bidirectional_bfs",
        "bidirectional_bfs": "bidirectional_bfs",
        "bi_bfs": "bidirectional_bfs",
        "greedy": "greedy",
        "greedy_best_first": "greedy",
        "gbfs": "greedy",
        "astar": "astar",
        "a_star": "astar",
        "a*": "astar",
        "rbfs": "rbfs",
        "recursive_best_first": "rbfs",
    }
    if key not in aliases:
        raise ValidationError(f"Unknown algorithm: {algorithm}")
    return aliases[key]


def _resolve_algorithm(graph_type: str, algorithm: str) -> str:
    """
    Apply operational policy when algorithm is 'auto'.

    unweighted -> BFS;
    weighted with heuristic available -> A*;
    weighted without heuristic -> UCS.
    """
    normalized = _normalize_algorithm(algorithm)
    if normalized != "auto":
        return normalized

    graph_key = graph_type.strip().lower()
    if graph_key == "unweighted":
        return "bfs"
    if graph_key == "weighted":
        # Heuristic is available for every campus coordinate node.
        if NODE_COORDINATES and heuristic_scale_factor() > 0:
            return "astar"
        return "ucs"
    raise ValidationError(f"Unknown graph_type: {graph_type}")


def _get_adjacency(graph_type: str) -> Adjacency:
    """Build the adjacency list for the requested graph type."""
    graph_key = graph_type.strip().lower()
    if graph_key == "weighted":
        return build_adjacency(weighted=True)
    if graph_key == "unweighted":
        return build_adjacency(weighted=False)
    raise ValidationError(f"Unknown graph_type: {graph_type}")


def _run_algorithm(
    algorithm_key: str,
    start: str,
    goal: str,
    adjacency: Adjacency,
) -> SearchResult:
    """Dispatch to a concrete search implementation by registry key."""
    runners: Dict[str, Callable[[str, str, Adjacency], SearchResult]] = {
        "bfs": bfs,
        "dfs": dfs,
        "dls": dls,
        "ids": ids,
        "ucs": ucs,
        "bidirectional_bfs": bidirectional_bfs,
        "greedy": greedy_best_first,
        "astar": astar,
        "rbfs": rbfs,
    }
    if algorithm_key not in runners:
        raise ValidationError(f"Unknown algorithm key: {algorithm_key}")
    return runners[algorithm_key](start, goal, adjacency)


def find_route(
    start: str,
    goal: str,
    graph_type: str = "weighted",
    algorithm: str = "auto",
) -> SearchResult:
    """
    Find a campus route using the operational search policy.

    Default graph is weighted. Auto selects BFS / A* / UCS by graph type.
    Raises SearchError for invalid nodes or when no path exists.
    """
    _validate_nodes(start, goal)
    adjacency = _get_adjacency(graph_type)
    algorithm_key = _resolve_algorithm(graph_type, algorithm)
    return _run_algorithm(algorithm_key, start, goal, adjacency)


def compare_algorithms(
    start: str,
    goal: str,
    graph_type: str = "weighted",
) -> List[SearchResult]:
    """
    Run all nine algorithms and return a side-by-side comparison table.

    Marks is_optimal using the UCS path cost as the optimal reference.
    Prints a readable table and returns the list of result dicts.
    """
    _validate_nodes(start, goal)
    adjacency = _get_adjacency(graph_type)

    try:
        ucs_result = ucs(start, goal, adjacency)
        optimal_cost = float(ucs_result["cost"])
    except SearchError:
        optimal_cost = float("inf")

    rows: List[SearchResult] = []
    for name in ALGORITHM_NAMES:
        try:
            result = _run_algorithm(name, start, goal, adjacency)
            result["is_optimal"] = abs(float(result["cost"]) - optimal_cost) < 1e-9
            result["error"] = ""
        except SearchError as error:
            result = _empty_result(name)
            result["is_optimal"] = False
            result["error"] = error.message
        rows.append(result)

    header = (
        f"{'Algorithm':<20} {'Cost':>8} {'Steps':>6} {'Expanded':>10} "
        f"{'Time(s)':>10} {'Optimal':>8}  Path"
    )
    print(header)
    print("-" * len(header))
    for row in rows:
        if row.get("error"):
            print(f"{row['algorithm_used']:<20} ERROR: {row['error']}")
            continue
        path_str = " -> ".join(row["path"]) if row["path"] else "(none)"
        print(
            f"{row['algorithm_used']:<20} "
            f"{float(row['cost']):>8.2f} "
            f"{int(row['steps']):>6} "
            f"{int(row['nodes_expanded']):>10} "
            f"{float(row['execution_time']):>10.6f} "
            f"{str(bool(row['is_optimal'])):>8}  "
            f"{path_str}"
        )
    return rows


def verify_astar_matches_ucs() -> bool:
    """
    Compare A* cost to UCS cost for every pair among the 13 campus nodes.

    Returns True only when all 13x13 pairs agree (including start == goal).
    """
    nodes = get_nodes()
    adjacency = build_adjacency(weighted=True)
    all_match = True
    for start in nodes:
        for goal in nodes:
            ucs_result = ucs(start, goal, adjacency)
            astar_result = astar(start, goal, adjacency)
            if abs(float(ucs_result["cost"]) - float(astar_result["cost"])) > 1e-9:
                print(
                    f"Mismatch {start} -> {goal}: "
                    f"UCS={ucs_result['cost']} A*={astar_result['cost']}"
                )
                all_match = False
    return all_match


def _print_graph_sanity() -> None:
    """Print node and edge counts plus heuristic scale for a quick check."""
    nodes = get_nodes()
    adjacency = build_adjacency(weighted=True)
    edge_pairs = set()
    for node, neighbors in adjacency.items():
        for neighbor, _cost in neighbors:
            edge_pairs.add(tuple(sorted((node, neighbor))))
    print(f"Nodes ({len(nodes)}): {', '.join(nodes)}")
    print(f"Undirected edges: {len(edge_pairs)}")
    print(f"Heuristic scale factor: {heuristic_scale_factor():.6f}")


if __name__ == "__main__":
    _print_graph_sanity()

    hostel_to_lab = find_route("Hostel", "AI_Lab", graph_type="weighted", algorithm="astar")
    print("\nHostel -> AI_Lab (A*):")
    print(f"  path  = {hostel_to_lab['path']}")
    print(f"  cost  = {hostel_to_lab['cost']}")
    print(f"  steps = {hostel_to_lab['steps']}")

    expected_path = ["Hostel", "Cafeteria", "Science_Block", "AI_Lab"]
    assert hostel_to_lab["path"] == expected_path, (
        f"Expected path {expected_path}, got {hostel_to_lab['path']}"
    )
    assert float(hostel_to_lab["cost"]) == 6.0, (
        f"Expected cost 6, got {hostel_to_lab['cost']}"
    )
    assert int(hostel_to_lab["steps"]) == 3, (
        f"Expected steps 3, got {hostel_to_lab['steps']}"
    )
    print("  assertions passed")

    print("\nverify_astar_matches_ucs() ...")
    matches = verify_astar_matches_ucs()
    print(f"  A* matches UCS for all 13x13 pairs: {matches}")
    assert matches, "A* and UCS costs diverge on at least one pair"

    print("\ncompare_algorithms(Hostel, AI_Lab):")
    compare_algorithms("Hostel", "AI_Lab", graph_type="weighted")
