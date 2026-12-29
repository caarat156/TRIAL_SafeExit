"""P2: P1 ditambah pembagian pintu keluar dengan algoritma genetika."""

from __future__ import annotations

import random

from safeexit.algorithms.cost import Graph, add_super_goal
from safeexit.algorithms.dstar_lite import DStarLitePlanner, follow_route
from safeexit.algorithms.flow_model import Trip
from safeexit.algorithms.genetic import optimize_exit_assignment
from safeexit.models import SUPER_GOAL, Building, CellType, Coord, SimConfig
from safeexit.strategies.p1 import P1Strategy

BOTTLENECK_TYPES = (CellType.DOOR.value, CellType.STAIR.value, CellType.EXIT.value)

# ASUMSI: sel harus kosong sebelum dimasuki, jadi satu sel mengalirkan 1 orang per 2 detik (A19).
SECONDS_PER_PERSON_PER_CELL = 2.0

# Selisih pembulatan pecahan saat membandingkan dua biaya jalur.
COST_TOLERANCE = 1e-6


def group_exit_cells(graph: Graph, exits: list[Coord]) -> list[list[Coord]]:
    """Menggabungkan sel EXIT (atau pintu) yang bersebelahan di satu lantai menjadi satu pintu."""
    remaining = set(exits)
    doors: list[list[Coord]] = []
    for exit_cell in exits:
        if exit_cell not in remaining:
            continue
        remaining.remove(exit_cell)
        door = [exit_cell]
        for cell in door:  # Daftar `door` bertambah selama perulangan ini.
            for neighbor in graph[cell]:
                if neighbor in remaining and neighbor[0] == cell[0]:
                    remaining.remove(neighbor)
                    door.append(neighbor)
        doors.append(door)
    return doors


class P2Strategy(P1Strategy):
    """Semua penghuni memakai rute P1, kecuali kelompok yang dialihkan GA ke pintu lain.

    Satu kelompok = penghuni seruangan yang pintu keluar terdekatnya sama. GA berjalan di awal
    dan diulang hanya saat sebuah pintu keluar tertutup api. Setiap pintu tujuan pengalihan
    punya satu perencana D* Lite sendiri.
    """

    def __init__(self, building: Building, graph: Graph, config: SimConfig) -> None:
        super().__init__(building, graph, config)
        self.building = building
        self.graph = graph
        self.config = config
        self.rng = random.Random(f"{config.seed}-ga")
        self.doors = group_exit_cells(graph, building.get_exits())
        self.door_planners: dict[int, DStarLitePlanner] = {}
        # Penghuni yang dialihkan -> (pintu, tambahan biaya jalur yang disetujui GA).
        self.diversions: dict[int, tuple[int, float]] = {}
        self.blocked_doors: set[int] = set()
        self.ga_run_count = 0

        # Pintu selebar n sel melayani n orang sekaligus, jadi waktunya per orang dibagi n.
        self.bottleneck_of: dict[Coord, Coord] = {}
        self.service_time: dict[Coord, float] = {}
        for cell_type in BOTTLENECK_TYPES:
            narrow_cells = [cell for cell in graph if self._cell_type(cell) == cell_type]
            for cells in group_exit_cells(graph, narrow_cells):
                self.service_time[cells[0]] = SECONDS_PER_PERSON_PER_CELL / len(cells)
                for cell in cells:
                    self.bottleneck_of[cell] = cells[0]

    def choose_moves(
        self,
        positions: dict[int, Coord],
        fire: set[Coord],
        smoke: set[Coord],
        density: dict[Coord, float],
    ) -> dict[int, Coord]:
        """Memilih sel berikutnya: pintu pengalihan jika masih layak, selain itu rute P1."""
        changed = self.cost.update(fire, smoke, density)
        for planner in [self.planner, *self.door_planners.values()]:
            planner.update_changed_cells(changed)

        blocked = {door for door, cells in enumerate(self.doors) if fire.issuperset(cells)}
        if positions and (self.ga_run_count == 0 or blocked - self.blocked_doors):
            self._assign_doors(positions, smoke)
        self.blocked_doors = blocked

        moves: dict[int, Coord] = {}
        for occupant_id, cell in positions.items():
            step = self._planner_for(occupant_id, cell).next_step(cell)
            if step is not None:
                moves[occupant_id] = step
        self._swap_diversions_of_head_on_pairs(positions, moves)
        return moves

    def planned_routes(self, positions: dict[int, Coord]) -> dict[int, list[Coord]]:
        """Rute tiap penghuni menurut perencana yang sedang dipakainya; kosong jika buntu."""
        cells_of: dict[DStarLitePlanner, dict[int, Coord]] = {}
        for occupant_id, cell in positions.items():
            planner = self._planner_for(occupant_id, cell)
            cells_of.setdefault(planner, {})[occupant_id] = cell

        routes: dict[int, list[Coord]] = {}
        for planner, cells in cells_of.items():
            steps = planner.planned_steps(cells.values())
            for occupant_id, cell in cells.items():
                routes[occupant_id] = follow_route(steps, cell, SUPER_GOAL)
        return routes

    def make_door_planner(self, door: int) -> DStarLitePlanner:
        """Perencana D* Lite yang tujuannya hanya satu pintu keluar."""
        cells = self.doors[door]
        return DStarLitePlanner(add_super_goal(self.graph, cells), cells[0], SUPER_GOAL, self.cost)

    def make_trip(self, route: list[Coord], smoke: set[Coord]) -> Trip | None:
        """Mengubah rute menjadi waktu tempuh, penalti asap, dan titik sempit yang dilewati."""
        if not route:
            return None
        time = 0
        penalty = 0.0
        bottlenecks: list[tuple[int, Coord]] = []
        for index, cell in enumerate(route):
            if index > 0:
                time += self.cost.stairs.get((route[index - 1], cell), 1)
            if cell in smoke:
                penalty += self.config.alpha * self.config.smoke_penalty
            place = self.bottleneck_of.get(cell)
            if place is not None and (not bottlenecks or bottlenecks[-1][1] != place):
                bottlenecks.append((time, place))
        return Trip(time, penalty, tuple(bottlenecks))

    def _planner_for(self, occupant_id: int, cell: Coord) -> DStarLitePlanner:
        """Pengalihan dibatalkan selama jalurnya lebih mahal daripada yang disetujui GA.

        Ini terjadi jika api, asap, atau kerumunan muncul di jalur ke pintu pengalihan.
        """
        if occupant_id in self.diversions:
            door, extra_cost = self.diversions[occupant_id]
            planner = self.door_planners[door]
            limit = self.planner.cost_from(cell) + extra_cost + COST_TOLERANCE
            if planner.cost_from(cell) <= limit:
                return planner
        return self.planner

    def _assign_doors(self, positions: dict[int, Coord], smoke: set[Coord]) -> None:
        """Mengelompokkan penghuni, menjalankan GA, lalu mencatat siapa yang dialihkan."""
        self.ga_run_count += 1
        planners = [self.make_door_planner(door) for door in range(len(self.doors))]
        costs: list[dict[int, float]] = []
        trips: list[dict[int, Trip | None]] = []
        for planner in planners:
            costs.append({person: planner.cost_from(cell) for person, cell in positions.items()})
            steps = planner.planned_steps(positions.values())
            trips.append(
                {
                    person: self.make_trip(follow_route(steps, cell, SUPER_GOAL), smoke)
                    for person, cell in positions.items()
                }
            )

        groups: dict[tuple[tuple[str, str | None], int], list[int]] = {}
        for person, cell in positions.items():
            nearest = min(range(len(planners)), key=lambda door: costs[door][person])
            groups.setdefault((self._room_of(cell), nearest), []).append(person)

        assignment = optimize_exit_assignment(
            [
                [[door_trips[person] for person in group] for door_trips in trips]
                for group in groups.values()
            ],
            [nearest for _, nearest in groups],
            self.service_time,
            self.config.max_ticks,
            self.rng,
        )
        for ((_, nearest), group), door in zip(groups.items(), assignment):
            for person in group:
                self.diversions.pop(person, None)
                if door != nearest and trips[door][person] is not None:
                    extra_cost = costs[door][person] - costs[nearest][person]
                    self.diversions[person] = (door, extra_cost)
        # Termasuk pintu milik penghuni yang sedang di dalam tangga (tidak ada di `positions`).
        self.door_planners = {door: planners[door] for door, _ in self.diversions.values()}

    def _cell_type(self, cell: Coord) -> str:
        floor_id, r, c = cell
        return self.building.floors[floor_id].cells[r][c]

    def _room_of(self, cell: Coord) -> tuple[str, str | None]:
        """Ruangan sebuah sel; sel pintu tidak punya ruangan, jadi ikut ruangan di sebelahnya."""
        for floor_id, r, c in [cell, *self.graph[cell]]:
            room = self.building.floors[floor_id].room_id[r][c]
            if room is not None:
                return floor_id, room
        return cell[0], None

    def _swap_diversions_of_head_on_pairs(
        self, positions: dict[int, Coord], moves: dict[int, Coord]
    ) -> None:
        """Dua orang yang saling berhadapan bertukar tujuan, supaya tidak macet selamanya.

        Jumlah orang yang dialihkan ke tiap pintu tetap sama.
        """
        occupant_at = {cell: occupant_id for occupant_id, cell in positions.items()}
        for occupant_id, target in moves.items():
            other = occupant_at.get(target)
            if other is None or other < occupant_id or target[0] != positions[occupant_id][0]:
                continue
            if moves.get(other) == positions[occupant_id]:
                mine = self.diversions.pop(occupant_id, None)
                theirs = self.diversions.pop(other, None)
                if mine is not None:
                    self.diversions[other] = mine
                if theirs is not None:
                    self.diversions[occupant_id] = theirs
