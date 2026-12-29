"""B1: A* sekali di awal ke EXIT terdekat, lalu rutenya tidak pernah berubah (peta evakuasi cetak)."""

from __future__ import annotations

from safeexit.algorithms.astar import astar_search
from safeexit.algorithms.cost import Graph, RiskCost, stair_steps
from safeexit.models import Building, Coord, SimConfig


class B1Strategy:
    """Setiap penghuni menyimpan satu rute tetap yang hanya memperhitungkan jarak."""

    def __init__(self, building: Building, graph: Graph, config: SimConfig) -> None:
        self.graph = graph
        self.exits = building.get_exits()
        # RiskCost.distance = jarak saja, tanpa penalti api, asap, atau kepadatan.
        self.distance = RiskCost(config, stair_steps(building)).distance
        self.known_h: dict[Coord, float] = {}
        # Untuk tiap penghuni: sel sekarang -> sel berikutnya di rutenya.
        self.next_cell: dict[int, dict[Coord, Coord]] = {}

    def choose_moves(
        self,
        positions: dict[int, Coord],
        fire: set[Coord],
        smoke: set[Coord],
        density: dict[Coord, float],
    ) -> dict[int, Coord]:
        """Mengikuti rute awal.

        # ASUMSI: jika sel berikutnya terbakar, penghuni menunggu sampai api di sel itu padam.
        """
        moves: dict[int, Coord] = {}
        for occupant_id, cell in positions.items():
            if occupant_id not in self.next_cell:
                path, _ = astar_search(
                    self.graph, cell, self.exits, self.distance, self.known_h
                )
                self.next_cell[occupant_id] = dict(zip(path, path[1:]))
            step = self.next_cell[occupant_id].get(cell)
            if step is not None and step not in fire:
                moves[occupant_id] = step
        return moves

    def planned_routes(self, positions: dict[int, Coord]) -> dict[int, list[Coord]]:
        """Sisa rute awal tiap penghuni, untuk ditampilkan; kosong jika tidak ada jalur."""
        routes: dict[int, list[Coord]] = {}
        for occupant_id, cell in positions.items():
            route = [cell]
            while route[-1] in self.next_cell[occupant_id]:
                route.append(self.next_cell[occupant_id][route[-1]])
            routes[occupant_id] = route if route[-1] in self.exits else []
        return routes
