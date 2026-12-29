"""B3: agen reaktif yang menuju EXIT (atau tangga turun) terdekat yang terlihat, atau bergerak acak jika tidak ada."""

from __future__ import annotations

import random

from safeexit.algorithms.astar import astar_search
from safeexit.algorithms.cost import Graph, RiskCost, cells_within
from safeexit.models import Building, Coord, SimConfig


class B3Strategy:
    """Keputusan hanya dari keadaan sekarang di sekitar penghuni, tanpa ingatan dan tanpa rencana."""

    def __init__(self, building: Building, graph: Graph, config: SimConfig) -> None:
        # Penghuni hanya melihat dan berjalan di lantainya sendiri.
        self.graph = {
            cell: [neighbor for neighbor in neighbors if neighbor[0] == cell[0]]
            for cell, neighbors in graph.items()
        }
        exits = building.get_exits()
        exit_floors = {floor_id for floor_id, _, _ in exits}
        # ASUMSI: di lantai tanpa EXIT, penghuni menuju tangga yang terlihat lalu turun.
        # Di lantai yang punya EXIT, tangga tidak pernah dipakai.
        self.stairs_down = {
            cell: neighbor
            for cell, neighbors in graph.items()
            for neighbor in neighbors
            if neighbor[0] != cell[0]
            and cell[0] not in exit_floors
            and (
                neighbor[0] in exit_floors
                or building.floors[neighbor[0]].elevation < building.floors[cell[0]].elevation
            )
        }
        self.exits = {*exits, *self.stairs_down}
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
        """Melangkah ke EXIT atau tangga yang terlihat, atau ke tetangga acak; api selalu dihindari."""
        self.cost.update(fire, set(), {})
        moves: dict[int, Coord] = {}
        for occupant_id, cell in positions.items():
            path = self._path_to_visible_exit(cell)
            if cell in self.stairs_down:
                step = self.stairs_down[cell]
            elif path:
                step = path[1]
            else:
                safe_neighbors = [neighbor for neighbor in self.graph[cell] if neighbor not in fire]
                if not safe_neighbors:
                    continue
                step = self.rng.choice(safe_neighbors)
            moves[occupant_id] = step
        return moves

    def planned_routes(self, positions: dict[int, Coord]) -> dict[int, list[Coord]]:
        """Jalur ke EXIT atau tangga yang terlihat, untuk ditampilkan; kosong selama bergerak acak."""
        return {
            occupant_id: self._path_to_visible_exit(cell) for occupant_id, cell in positions.items()
        }

    def _path_to_visible_exit(self, cell: Coord) -> list[Coord]:
        """Jalur ke EXIT atau tangga terdekat dalam radius pandang, atau kosong."""
        if cell not in self.visible_exits:
            in_view = cells_within(self.graph, cell, self.view_radius)
            self.visible_exits[cell] = sorted(self.exits & in_view)
        if not self.visible_exits[cell]:
            return []
        path, _ = astar_search(self.graph, cell, self.visible_exits[cell], self.cost)
        return path
