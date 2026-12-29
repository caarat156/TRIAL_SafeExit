"""B2: A* diulang dari awal untuk setiap penghuni di setiap tick, dengan biaya api dan kepadatan."""

from __future__ import annotations

from safeexit.algorithms.astar import astar_search
from safeexit.algorithms.cost import Graph, RiskCost
from safeexit.models import Building, Coord, SimConfig


class B2Strategy:
    """Biayanya sama dengan P1, tetapi tidak ada hasil pencarian yang dipakai ulang."""

    def __init__(self, building: Building, graph: Graph, config: SimConfig) -> None:
        self.graph = graph
        self.exits = building.get_exits()
        self.cost = RiskCost(config)

    def choose_moves(
        self,
        positions: dict[int, Coord],
        fire: set[Coord],
        smoke: set[Coord],
        density: dict[Coord, float],
    ) -> dict[int, Coord]:
        """Memilih sel kedua pada jalur A* terbaru; penghuni tanpa jalur diam."""
        self.cost.update(fire, smoke, density)
        moves: dict[int, Coord] = {}
        for occupant_id, cell in positions.items():
            path, _ = astar_search(self.graph, cell, self.exits, self.cost)
            if path:
                moves[occupant_id] = path[1]
        return moves
