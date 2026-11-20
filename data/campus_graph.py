"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Campus graph nodes, coordinates and weighted / unweighted edges.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

# 13 nodes with coordinates from Campus Weighted Graph.png
NODE_COORDINATES: Dict[str, Tuple[float, float]] = {
    "Main_Gate": (0, 4),
    "Parking": (2, 4),
    "Admin_Block": (3, 5),
    "Student_Services": (6, 5),
    "Exam_Hall": (8, 5),
    "Seminar_Room": (10, 4),
    "Library": (6, 2),
    "AI_Lab": (9, 2),
    "Science_Block": (7, 1),
    "Cafeteria": (4, 1),
    "Hostel": (2, 0),
    "Medical_Center": (1, 1),
    "Bus_Stop": (0, 1),
}

# 19 undirected weighted edges confirmed against Campus Weighted Graph.png
WEIGHTED_EDGES: List[Tuple[str, str, float]] = [
    ("Main_Gate", "Bus_Stop", 1),
    ("Main_Gate", "Parking", 2),
    ("Main_Gate", "Admin_Block", 4),
    ("Main_Gate", "Hostel", 5),
    ("Bus_Stop", "Parking", 2),
    ("Bus_Stop", "Medical_Center", 2),
    ("Medical_Center", "Hostel", 3),
    ("Hostel", "Cafeteria", 2),
    ("Parking", "Science_Block", 3),
    ("Exam_Hall", "Seminar_Room", 1),
    ("Exam_Hall", "Science_Block", 3),
    ("Seminar_Room", "Science_Block", 2),
    ("Student_Services", "Library", 2),
    ("Library", "AI_Lab", 3),
    ("Library", "Cafeteria", 2),
    ("AI_Lab", "Science_Block", 1),
    ("Cafeteria", "Science_Block", 3),
    ("Admin_Block", "Student_Services", 1),
    ("Admin_Block", "Exam_Hall", 2),
]


def get_nodes() -> List[str]:
    """Return the sorted list of campus node names."""
    return sorted(NODE_COORDINATES.keys())


def build_adjacency(weighted: bool = True) -> Dict[str, List[Tuple[str, float]]]:
    """
    Build an undirected adjacency list.

    If weighted is True, edge costs come from WEIGHTED_EDGES.
    If weighted is False, every edge has cost 1 (hop count for BFS).
    """
    adjacency: Dict[str, List[Tuple[str, float]]] = {node: [] for node in NODE_COORDINATES}
    for node_a, node_b, weight in WEIGHTED_EDGES:
        cost = float(weight) if weighted else 1.0
        adjacency[node_a].append((node_b, cost))
        adjacency[node_b].append((node_a, cost))
    for node in adjacency:
        adjacency[node].sort(key=lambda item: item[0])
    return adjacency


def euclidean_distance(node_a: str, node_b: str) -> float:
    """Compute Euclidean distance between two campus nodes."""
    x1, y1 = NODE_COORDINATES[node_a]
    x2, y2 = NODE_COORDINATES[node_b]
    return math.hypot(x2 - x1, y2 - y1)


def heuristic_scale_factor() -> float:
    """
    Return min(edge_cost / euclidean_length) over all edges.

    Plain Euclidean is inadmissible on this graph (e.g. Bus_Stop–Main_Gate
    Euclidean ≈ 3 but cost 1). Scaling by the minimum ratio keeps A*
    admissible and consistent. Expected value ≈ 1/3.
    """
    ratios: List[float] = []
    for node_a, node_b, weight in WEIGHTED_EDGES:
        length = euclidean_distance(node_a, node_b)
        if length > 0:
            ratios.append(float(weight) / length)
    return min(ratios) if ratios else 1.0


def admissible_heuristic(node: str, goal: str) -> float:
    """Scaled Euclidean heuristic that is admissible on the campus graph."""
    return heuristic_scale_factor() * euclidean_distance(node, goal)


def edge_count() -> int:
    """Return the number of undirected edges (should be 19)."""
    return len(WEIGHTED_EDGES)


def node_count() -> int:
    """Return the number of campus nodes (should be 13)."""
    return len(NODE_COORDINATES)


def get_neighbors(node: str, weighted: bool = True) -> List[Tuple[str, float]]:
    """Return neighbor list for a node, or empty if the node is unknown."""
    adjacency = build_adjacency(weighted=weighted)
    return list(adjacency.get(node, []))


def shortest_path_cost(start: str, goal: str) -> float:
    """
    Return the UCS shortest-path cost on the weighted graph.

    Used by preprocessing for the ANN Distance feature.
    """
    # Local import avoided; simple Dijkstra here to keep data layer independent.
    import heapq

    if start not in NODE_COORDINATES or goal not in NODE_COORDINATES:
        raise KeyError(f"Unknown node: {start} or {goal}")
    adjacency = build_adjacency(weighted=True)
    frontier: List[Tuple[float, str]] = [(0.0, start)]
    best_cost = {start: 0.0}
    while frontier:
        cost_so_far, current = heapq.heappop(frontier)
        if current == goal:
            return cost_so_far
        if cost_so_far > best_cost.get(current, float("inf")):
            continue
        for neighbor, edge_cost in adjacency[current]:
            new_cost = cost_so_far + edge_cost
            if new_cost < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = new_cost
                heapq.heappush(frontier, (new_cost, neighbor))
    raise ValueError(f"No path from {start} to {goal}")


def maximum_shortest_path_cost() -> float:
    """Return the maximum pairwise shortest-path cost (ANN Distance scale)."""
    nodes = get_nodes()
    max_cost = 0.0
    for index, start in enumerate(nodes):
        for goal in nodes[index + 1 :]:
            try:
                cost = shortest_path_cost(start, goal)
                if cost > max_cost:
                    max_cost = cost
            except ValueError:
                continue
    return max_cost


if __name__ == "__main__":
    print(f"Nodes: {node_count()}")
    print(f"Edges: {edge_count()}")
    print(f"Heuristic scale: {heuristic_scale_factor():.6f}")
    print(f"Hostel -> AI_Lab cost: {shortest_path_cost('Hostel', 'AI_Lab')}")
    print(f"Max shortest-path cost: {maximum_shortest_path_cost()}")
