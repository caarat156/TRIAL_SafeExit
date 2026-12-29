"""P2: P1 ditambah pembagian pintu keluar per ruangan dengan algoritma genetika."""

from __future__ import annotations

import random

from safeexit.algorithms.cost import Graph, add_super_goal
from safeexit.algorithms.dstar_lite import DStarLitePlanner, follow_route
from safeexit.algorithms.genetic import optimize_exit_assignment
from safeexit.models import SUPER_GOAL, Building, Coord, SimConfig
from safeexit.strategies.p1 import P1Strategy

# ASUMSI: sel harus kosong sebelum dimasuki, jadi tiap sel EXIT mengalirkan 1 orang per 2 detik.
PEOPLE_PER_SECOND_PER_EXIT_CELL = 0.5


def group_exit_cells(graph: Graph, exits: list[Coord]) -> list[list[Coord]]:
    """Menggabungkan sel EXIT yang bersebelahan menjadi satu pintu."""
    remaining = set(exits)
    doors: list[list[Coord]] = []
    for exit_cell in exits:
        if exit_cell not in remaining:
            continue
        remaining.remove(exit_cell)
        door = [exit_cell]
        for cell in door:  # Daftar `door` bertambah selama perulangan ini.
            for neighbor in graph[cell]:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    door.append(neighbor)
        doors.append(door)
    return doors


class P2Strategy(P1Strategy):
    """GA memilih pintu tiap ruangan; satu perencana D* Lite per pintu menghitung rutenya.

    GA berjalan di awal dan diulang hanya saat sebuah pintu tertutup api. Penghuni yang
    pintunya sedang tidak bisa dicapai memakai rute P1.
    """

    def __init__(self, building: Building, graph: Graph, config: SimConfig) -> None:
        super().__init__(building, graph, config)
        self.building = building
        self.graph = graph
        self.max_ticks = config.max_ticks
        self.rng = random.Random(f"{config.seed}-ga")
        self.doors = group_exit_cells(graph, building.get_exits())
        self.door_planners: dict[int, DStarLitePlanner] = {}
        self.door_of: dict[int, int] = {}
        self.blocked_doors: set[int] = set()
        self.ga_run_count = 0

    def choose_moves(
        self,
        positions: dict[int, Coord],
        fire: set[Coord],
        smoke: set[Coord],
        density: dict[Coord, float],
    ) -> dict[int, Coord]:
        """Memilih sel berikutnya menuju pintu yang dibagikan GA."""
        changed = self.cost.update(fire, smoke, density)
        for planner in [self.planner, *self.door_planners.values()]:
            planner.update_changed_cells(changed)

        blocked = {door for door, cells in enumerate(self.doors) if fire.issuperset(cells)}
        if self.ga_run_count == 0 or blocked - self.blocked_doors:
            self._assign_doors(positions)
        self.blocked_doors = blocked

        moves: dict[int, Coord] = {}
        for occupant_id, cell in positions.items():
            step = self.door_planners[self.door_of[occupant_id]].next_step(cell)
            if step is None:
                step = self.planner.next_step(cell)
            if step is not None:
                moves[occupant_id] = step
        self._swap_doors_of_head_on_pairs(positions, moves)
        return moves

    def planned_routes(self, positions: dict[int, Coord]) -> dict[int, list[Coord]]:
        """Rute tiap penghuni ke pintu pilihan GA, atau rute P1 jika pintunya tak tercapai."""
        routes = super().planned_routes(positions)
        for door, planner in self.door_planners.items():
            steps = planner.planned_steps(
                cell for occupant_id, cell in positions.items() if self.door_of[occupant_id] == door
            )
            for occupant_id, cell in positions.items():
                if self.door_of[occupant_id] == door:
                    routes[occupant_id] = (
                        follow_route(steps, cell, SUPER_GOAL) or routes[occupant_id]
                    )
        return routes

    def _assign_doors(self, positions: dict[int, Coord]) -> None:
        """Mengelompokkan penghuni per ruangan lalu menjalankan GA."""
        self.ga_run_count += 1
        groups: dict[tuple[str, str | None], list[int]] = {}
        for occupant_id, cell in positions.items():
            groups.setdefault(self._room_of(cell), []).append(occupant_id)

        planners = [
            DStarLitePlanner(add_super_goal(self.graph, cells), cells[0], SUPER_GOAL, self.cost)
            for cells in self.doors
        ]
        # Biaya jalur = jarak + penalti api + kepadatan, dipakai sebagai perkiraan waktu tiba.
        arrivals = [
            [[planner.cost_from(positions[member]) for member in members] for planner in planners]
            for members in groups.values()
        ]
        capacities = [len(cells) * PEOPLE_PER_SECOND_PER_EXIT_CELL for cells in self.doors]
        assignment, _ = optimize_exit_assignment(arrivals, capacities, self.max_ticks, self.rng)

        for members, door in zip(groups.values(), assignment):
            for member in members:
                self.door_of[member] = door
        # Diambil dari door_of, bukan assignment, agar penghuni di luar `positions` tetap terlayani.
        self.door_planners = {door: planners[door] for door in set(self.door_of.values())}

    def _room_of(self, cell: Coord) -> tuple[str, str | None]:
        """Ruangan sebuah sel; sel pintu tidak punya ruangan, jadi ikut ruangan di sebelahnya."""
        for floor_id, r, c in [cell, *self.graph[cell]]:
            room = self.building.floors[floor_id].room_id[r][c]
            if room is not None:
                return floor_id, room
        return cell[0], None

    def _swap_doors_of_head_on_pairs(
        self, positions: dict[int, Coord], moves: dict[int, Coord]
    ) -> None:
        """Dua orang yang saling berhadapan bertukar pintu tujuan, supaya tidak macet selamanya.

        Jumlah orang per pintu tetap sama, jadi pembagian dari GA tidak berubah.
        """
        occupant_at = {cell: occupant_id for occupant_id, cell in positions.items()}
        for occupant_id, target in moves.items():
            other = occupant_at.get(target)
            if other is None or other < occupant_id:
                continue
            if moves.get(other) == positions[occupant_id]:
                self.door_of[occupant_id], self.door_of[other] = (
                    self.door_of[other],
                    self.door_of[occupant_id],
                )
