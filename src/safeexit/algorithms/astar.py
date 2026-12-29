"""A* dengan biaya risiko dan batas bawah biaya ke EXIT terdekat."""

from __future__ import annotations

import heapq
import math
from collections import deque
from collections.abc import Callable

from safeexit.algorithms.cost import Graph, RiskCost, StairSteps, octile_distance
from safeexit.models import Coord


def multifloor_octile(graph: Graph, goals: list[Coord], stairs: StairSteps) -> dict[Coord, float]:
    """Jarak oktil per lantai ditambah biaya tangga, tanpa dinding atau risiko.

    Setiap rute harus melewati bordes atau tujuan di lantai asal terlebih
    dahulu. Jarak oktil ke titik itu adalah batas bawah, demikian pula tiap
    ruas di lantai berikutnya, meski titik nol kedua denah berbeda.
    """
    targets: dict[str, set[Coord]] = {}
    for goal in goals:
        targets.setdefault(goal[0], set()).add(goal)
    for cell, _ in stairs:
        targets.setdefault(cell[0], set()).add(cell)

    # Hubungkan bordes dan pintu di lantai yang sama. Di antara lantai
    # hanya ada sisi tangga dua arah. Perbaiki jarak sampai stabil.
    edges = {
        u: [(v, octile_distance(u, v)) for v in points if v != u]
        for points in targets.values() for u in points
    }
    for (u, v), ticks in stairs.items():
        edges[u].append((v, ticks))

    distance = dict.fromkeys(goals, 0.0)
    pending = deque(goals)
    while pending:
        u = pending.popleft()
        for v, length in edges[u]:
            candidate = distance[u] + length
            if candidate < distance.get(v, math.inf):
                distance[v] = candidate
                pending.append(v)

    for cell in graph:
        if cell not in distance:
            distance[cell] = min(
                (octile_distance(cell, target) + distance.get(target, math.inf)
                 for target in targets.get(cell[0], ())),
                default=math.inf,
            )
    return distance


def astar_search(
    graph: Graph,
    start: Coord,
    goals: list[Coord],
    cost: Callable[[Coord, Coord], float],
    known_h: dict[Coord, float] | None = None,
) -> tuple[list[Coord], float]:
    """Mengembalikan (jalur, biaya) ke tujuan termurah, atau ([], tak hingga) jika buntu.

    `known_h` menyimpan batas bawah untuk graf dan himpunan tujuan yang sama.
    Setiap panggilan tetap menghitung ulang rute dengan biaya risiko saat ini.
    """
    if known_h is None:
        known_h = {}

    # ASUMSI: jarak oktil dihitung per denah, lalu dirangkai di tangga (A36).
    if isinstance(cost, RiskCost) and cost.stairs:
        if start not in known_h:
            known_h.update(multifloor_octile(graph, goals, cost.stairs))
        if known_h[start] == math.inf:
            return [], math.inf

    def heuristic(cell: Coord) -> float:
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
