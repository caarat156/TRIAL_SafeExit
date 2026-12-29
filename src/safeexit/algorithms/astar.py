"""A* dengan biaya risiko dan heuristik jarak oktil ke EXIT terdekat."""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable

from safeexit.algorithms.cost import Graph, octile_distance
from safeexit.models import Coord


def astar_search(
    graph: Graph,
    start: Coord,
    goals: list[Coord],
    cost: Callable[[Coord, Coord], float],
    known_h: dict[Coord, float] | None = None,
) -> tuple[list[Coord], float]:
    """Mengembalikan (jalur, biaya) ke tujuan termurah, atau ([], tak hingga) jika buntu.

    `known_h` menyimpan nilai heuristik antarpencarian dengan tujuan yang sama. Hasilnya tidak
    berubah; hanya hitungan jarak oktil yang sama tidak diulang.
    """
    if known_h is None:
        known_h = {}

    def heuristic(cell: Coord) -> float:
        # Admissible: penalti api, asap, dan kepadatan tidak pernah negatif, dan biaya tangga
        # tidak pernah lebih kecil dari jarak oktil kedua ujungnya (diperiksa di stair_steps).
        if cell not in known_h:
            known_h[cell] = min(octile_distance(cell, goal) for goal in goals)
        return known_h[cell]

    g = {start: 0.0}
    parent: dict[Coord, Coord] = {}
    closed: set[Coord] = set()
    queue = [(heuristic(start), start)]

    while queue:
        _, cell = heapq.heappop(queue)
        if cell in closed:
            continue
        if cell in goals:
            return _build_path(parent, cell), g[cell]
        closed.add(cell)
        for neighbor in graph[cell]:
            new_g = g[cell] + cost(cell, neighbor)
            if new_g < g.get(neighbor, math.inf):
                g[neighbor] = new_g
                parent[neighbor] = cell
                heapq.heappush(queue, (new_g + heuristic(neighbor), neighbor))
    return [], math.inf


def _build_path(parent: dict[Coord, Coord], goal: Coord) -> list[Coord]:
    """Menyusun jalur dengan mundur dari tujuan ke titik awal."""
    path = [goal]
    while path[-1] in parent:
        path.append(parent[path[-1]])
    path.reverse()
    return path
