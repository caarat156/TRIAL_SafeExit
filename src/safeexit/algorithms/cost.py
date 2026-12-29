"""Tetangga sel, jarak oktil, dan biaya langkah c(u, v) = d(u, v) + alpha*F(v) + beta*rho(v)."""

from __future__ import annotations

import math

from safeexit.models import SUPER_GOAL, Building, Coord, SimConfig
from safeexit.validator import walkable_neighbors

DIAGONAL = math.sqrt(2)
Graph = dict[Coord, list[Coord]]
# (sel tangga asal, sel tangga tujuan di lantai lain) -> lama turun atau naik dalam tick.
StairSteps = dict[tuple[Coord, Coord], int]


def build_neighbors(building: Building) -> Graph:
    """Mendaftar tetangga 8 arah di lantai yang sama untuk setiap sel yang bisa dilalui.

    Tangga sengaja tidak masuk: api, asap, pandangan, dan kepadatan tidak menembus lantai.
    """
    graph: Graph = {}
    for floor_id, floor in building.floors.items():
        for r in range(floor.rows):
            for c in range(floor.cols):
                if floor.cells[r][c] not in ("WALL", "VOID"):
                    coord = (floor_id, r, c)
                    graph[coord] = walkable_neighbors(building, coord, {})
    return graph


def stair_steps(building: Building) -> StairSteps:
    """Membaca semua tangga yang kedua lantainya ada di gedung ini, untuk arah turun dan naik."""
    steps: StairSteps = {}
    for floor_id, floor in building.floors.items():
        for link in floor.stairs_links:
            if link.to_floor not in building.floors:
                continue
            here = (floor_id, link.from_row, link.from_col)
            there = (link.to_floor, link.to_row, link.to_col)
            # D* Lite mencari mundur, jadi setiap sisi graf harus bisa dilewati dua arah.
            if link.direction != "both":
                raise ValueError(f"Tangga {here} harus dua arah (A8).")
            if link.cost_ticks < 1 or here[0] == there[0]:
                raise ValueError(f"Tangga {here} harus menuju lantai lain dengan biaya positif.")
            if (here, there) in steps and steps[here, there] != link.cost_ticks:
                raise ValueError(f"Biaya tangga {here} dan {there} tidak simetris.")
            steps[here, there] = steps[there, here] = link.cost_ticks
    return steps


def add_stairs(graph: Graph, stairs: StairSteps) -> Graph:
    """Menyalin graf per lantai lalu menyambungnya dengan tangga, untuk pencarian rute."""
    result = {cell: list(neighbors) for cell, neighbors in graph.items()}
    for here, there in stairs:
        result[here].append(there)
    return result


def add_super_goal(graph: Graph, exits: list[Coord]) -> Graph:
    """Menyalin graf lalu menghubungkan semua EXIT ke satu tujuan buatan."""
    result = {cell: list(neighbors) for cell, neighbors in graph.items()}
    for exit_cell in exits:
        result[exit_cell].append(SUPER_GOAL)
    result[SUPER_GOAL] = list(exits)
    return result


def cells_within(graph: Graph, start: Coord, radius: int) -> set[Coord]:
    """Sel yang tercapai dalam `radius` langkah tanpa menembus dinding, termasuk `start`."""
    found = {start}
    frontier = [start]
    for _ in range(radius):
        next_frontier: list[Coord] = []
        for cell in frontier:
            for neighbor in graph[cell]:
                if neighbor not in found:
                    found.add(neighbor)
                    next_frontier.append(neighbor)
        frontier = next_frontier
    return found


def octile_distance(u: Coord, v: Coord) -> float:
    """Jarak pada grid kosong: lurus berbiaya 1, diagonal akar 2. Ke SUPER_GOAL dianggap 0.

    Gunakan untuk geometri satu lantai. Titik asal grid bisa berbeda antarlantai.
    """
    if u == SUPER_GOAL or v == SUPER_GOAL:
        return 0.0
    row_gap = abs(u[1] - v[1])
    col_gap = abs(u[2] - v[2])
    shorter, longer = min(row_gap, col_gap), max(row_gap, col_gap)
    return (longer - shorter) + DIAGONAL * shorter


class RiskCost:
    """Fungsi biaya langkah yang isinya diperbarui setiap tick."""

    def __init__(self, config: SimConfig, stairs: StairSteps | None = None) -> None:
        self.config = config
        self.stairs = stairs or {}
        self.penalty: dict[Coord, float] = {}

    def __call__(self, u: Coord, v: Coord) -> float:
        """Biaya melangkah dari u ke tetangga v; tak hingga jika v terbakar."""
        return self.distance(u, v) + self.penalty.get(v, 0.0)

    def distance(self, u: Coord, v: Coord) -> float:
        """d(u, v): jarak di lantai yang sama, atau 2 langkah per lantai lewat tangga."""
        if u[0] != v[0]:
            return 0.0 if u == SUPER_GOAL or v == SUPER_GOAL else self.stairs[u, v]
        # Pencarian rute hampir selalu menanyakan sel yang bersebelahan.
        dr, dc = abs(u[1] - v[1]), abs(u[2] - v[2])
        if dr <= 1 and dc <= 1:
            return DIAGONAL if dr and dc else float(dr + dc)
        return octile_distance(u, v)

    def update(self, fire: set[Coord], smoke: set[Coord], density: dict[Coord, float]) -> set[Coord]:
        """Mengganti kondisi bangunan dan mengembalikan sel yang biayanya berubah."""
        new_penalty = {cell: self.config.beta * rho for cell, rho in density.items()}
        for cell in smoke:
            smoke_cost = self.config.alpha * self.config.smoke_penalty
            new_penalty[cell] = new_penalty.get(cell, 0.0) + smoke_cost
        for cell in fire:
            new_penalty[cell] = math.inf

        changed = {
            cell
            for cell in self.penalty.keys() | new_penalty.keys()
            if self.penalty.get(cell, 0.0) != new_penalty.get(cell, 0.0)
        }
        self.penalty = new_penalty
        return changed
