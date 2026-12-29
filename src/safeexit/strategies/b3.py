"""B3: agen reaktif yang menuju EXIT terdekat yang terlihat, atau bergerak acak jika tidak ada."""

from __future__ import annotations

import random

from safeexit.algorithms.astar import astar_search
from safeexit.algorithms.cost import Graph, RiskCost, cells_within
from safeexit.models import Building, Coord, SimConfig


class B3Strategy:
    """Keputusan hanya dari keadaan sekarang di sekitar penghuni, tanpa ingatan dan tanpa rencana."""

    def __init__(self, building: Building, graph: Graph, config: SimConfig) -> None:
        self.graph = graph
        self.exits = set(building.get_exits())
        self.view_radius = config.view_radius
        self.cost = RiskCost(config)
        self.rng = random.Random(f"{config.seed}-b3")
        self.visible_exits: dict[Coord, list[Coord]] = {}

    def choose_moves(
        self,
        positions: dict[int, Coord],
        fire: set[Coord],
        smoke: set[Coord],
        density: dict[Coord, float],
    ) -> dict[int, Coord]:
        """Melangkah ke EXIT yang terlihat atau ke tetangga acak; api selalu dihindari."""
        self.cost.update(fire, set(), {})
        moves: dict[int, Coord] = {}
        for occupant_id, cell in positions.items():
            step = self._step_to_visible_exit(cell)
            if step is None:
                safe_neighbors = [neighbor for neighbor in self.graph[cell] if neighbor not in fire]
                if not safe_neighbors:
                    continue
                step = self.rng.choice(safe_neighbors)
            moves[occupant_id] = step
        return moves

    def _step_to_visible_exit(self, cell: Coord) -> Coord | None:
        """Langkah pertama ke EXIT terdekat dalam radius pandang, atau None."""
        if cell not in self.visible_exits:
            in_view = cells_within(self.graph, cell, self.view_radius)
            self.visible_exits[cell] = sorted(self.exits & in_view)
        if not self.visible_exits[cell]:
            return None
        path, _ = astar_search(self.graph, cell, self.visible_exits[cell], self.cost)
        return path[1] if path else None
