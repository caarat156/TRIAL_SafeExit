"""Dijkstra, HANYA sebagai pembanding kebenaran A* di unit test."""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable

from safeexit.algorithms.cost import Graph
from safeexit.models import Coord


def dijkstra_cost(
    graph: Graph, start: Coord, goals: list[Coord], cost: Callable[[Coord, Coord], float]
) -> float:
    """Biaya jalur termurah dari start ke tujuan mana pun; tak hingga jika tidak ada jalur."""
    distance = {start: 0.0}
    queue = [(0.0, start)]
    while queue:
        current_cost, cell = heapq.heappop(queue)
        if current_cost > distance[cell]:
            continue
        for neighbor in graph[cell]:
            new_cost = current_cost + cost(cell, neighbor)
            if new_cost < distance.get(neighbor, math.inf):
                distance[neighbor] = new_cost
                heapq.heappush(queue, (new_cost, neighbor))
    return min(distance.get(goal, math.inf) for goal in goals)
