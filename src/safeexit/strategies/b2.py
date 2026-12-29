"""B2: A* diulang dari awal untuk setiap penghuni di setiap tick, dengan biaya api dan kepadatan."""

from __future__ import annotations

from safeexit.algorithms.astar import astar_search
from safeexit.algorithms.cost import Graph, RiskCost, stair_steps
from safeexit.models import Building, Coord, SimConfig


class B2Strategy:
    """Biayanya sama dengan P1, tetapi tidak ada hasil pencarian yang dipakai ulang."""

    def __init__(self, building: Building, graph: Graph, config: SimConfig) -> None:
        self.graph = graph
        self.exits = building.get_exits()
        self.cost = RiskCost(config, stair_steps(building))
        # Jarak dasar tidak bergantung pada api, jadi menyimpannya bukan perencanaan inkremental.
        self.known_h: dict[Coord, float] = {}
        self.paths: dict[int, list[Coord]] = {}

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
            path, _ = astar_search(self.graph, cell, self.exits, self.cost, self.known_h)
            self.paths[occupant_id] = path
            if path:
                moves[occupant_id] = path[1]
        return moves

    def planned_routes(self, positions: dict[int, Coord]) -> dict[int, list[Coord]]:
        """Sisa jalur A* terakhir tiap penghuni, untuk ditampilkan; kosong jika tidak ada jalur."""
        routes: dict[int, list[Coord]] = {}
        for occupant_id, cell in positions.items():
            path = self.paths[occupant_id]
            routes[occupant_id] = path[path.index(cell):] if path else []
        return routes
