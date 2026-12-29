"""Tetangga sel, jarak oktil, dan biaya langkah c(u, v) = d(u, v) + alpha*F(v) + beta*rho(v)."""

from __future__ import annotations

import math

from safeexit.models import SUPER_GOAL, Building, Coord, SimConfig
from safeexit.validator import walkable_neighbors

Graph = dict[Coord, list[Coord]]


def build_neighbors(building: Building) -> Graph:
    """Mendaftar tetangga 8 arah (tanpa corner-cutting) untuk setiap sel yang bisa dilalui."""
    graph: Graph = {}
    for floor_id, floor in building.floors.items():
        for r in range(floor.rows):
            for c in range(floor.cols):
                if floor.cells[r][c] not in ("WALL", "VOID"):
                    coord = (floor_id, r, c)
                    # shortcut: tangga antarlantai belum dihitung, isi saat multi-lantai (Fase 4)
                    graph[coord] = walkable_neighbors(building, coord, {})
    return graph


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
    """Jarak pada grid kosong: lurus berbiaya 1, diagonal akar 2. Ke SUPER_GOAL dianggap 0."""
    if u == SUPER_GOAL or v == SUPER_GOAL:
        return 0.0
    row_gap = abs(u[1] - v[1])
    col_gap = abs(u[2] - v[2])
    shorter, longer = min(row_gap, col_gap), max(row_gap, col_gap)
    return (longer - shorter) + math.sqrt(2) * shorter


class RiskCost:
    """Fungsi biaya langkah yang isinya diperbarui setiap tick."""

    def __init__(self, config: SimConfig) -> None:
        self.config = config
        self.penalty: dict[Coord, float] = {}

    def __call__(self, u: Coord, v: Coord) -> float:
        """Biaya melangkah dari u ke tetangga v; tak hingga jika v terbakar."""
        return octile_distance(u, v) + self.penalty.get(v, 0.0)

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
