"""P1: pintu termurah menurut biaya risiko, rutenya diperbaiki D* Lite setiap tick.

Pencarian pertama D* Lite identik dengan A* mundur dari tujuan; sesudahnya hanya
bagian yang terdampak api, asap, atau kepadatan yang dihitung ulang.
"""

from __future__ import annotations

from safeexit.algorithms.cost import Graph, RiskCost, add_super_goal, stair_steps
from safeexit.algorithms.dstar_lite import DStarLitePlanner, follow_route
from safeexit.models import SUPER_GOAL, Building, Coord, SimConfig


class P1Strategy:
    """Satu perencana D* Lite untuk satu kelompok, yaitu semua penghuni dengan tujuan yang sama.

    Di P1 semua penghuni menuju SUPER_GOAL, jadi cukup satu perencana. Hasil rutenya sama
    dengan satu perencana per ruangan, tetapi perbaikan peta tidak diulang per ruangan.
    """

    def __init__(self, building: Building, graph: Graph, config: SimConfig) -> None:
        exits = building.get_exits()
        self.cost = RiskCost(config, stair_steps(building))
        self.planner = DStarLitePlanner(
            add_super_goal(graph, exits), exits[0], SUPER_GOAL, self.cost
        )

    def choose_moves(
        self,
        positions: dict[int, Coord],
        fire: set[Coord],
        smoke: set[Coord],
        density: dict[Coord, float],
    ) -> dict[int, Coord]:
        """Memilih sel berikutnya; penghuni tanpa jalur tidak masuk hasil (diam)."""
        self.planner.update_changed_cells(self.cost.update(fire, smoke, density))
        moves: dict[int, Coord] = {}
        for occupant_id, cell in positions.items():
            step = self.planner.next_step(cell)
            if step is not None:
                moves[occupant_id] = step
        return moves

    def planned_routes(self, positions: dict[int, Coord]) -> dict[int, list[Coord]]:
        """Rute tiap penghuni sampai EXIT, untuk ditampilkan; kosong jika tidak ada jalur."""
        steps = self.planner.planned_steps(positions.values())
        return {
            occupant_id: follow_route(steps, cell, SUPER_GOAL)
            for occupant_id, cell in positions.items()
        }
