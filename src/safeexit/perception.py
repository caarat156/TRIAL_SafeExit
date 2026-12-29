"""Sensor sistem: detektor di sel tertentu dan pandangan lokal penghuni (partially observable)."""

from __future__ import annotations

from collections.abc import Iterable

from safeexit.algorithms.cost import Graph, cells_within
from safeexit.models import Building, Coord, SimConfig


def place_detectors(building: Building, graph: Graph) -> list[Coord]:
    """Menaruh satu detektor di sel paling tengah tiap ruangan dan koridor.

    # ASUMSI: posisi detektor asli tidak tersedia, jadi dipilih sel terdekat ke titik tengah.
    """
    room_cells: dict[tuple[str, str], list[Coord]] = {}
    for floor_id, r, c in graph:
        floor = building.floors[floor_id]
        room = floor.room_id[r][c]
        if room is not None and floor.rooms[room]["type"] != "exit":
            room_cells.setdefault((floor_id, room), []).append((floor_id, r, c))

    detectors: list[Coord] = []
    for cells in room_cells.values():
        mid_row = sum(cell[1] for cell in cells) / len(cells)
        mid_col = sum(cell[2] for cell in cells) / len(cells)
        detectors.append(
            min(cells, key=lambda cell: (cell[1] - mid_row) ** 2 + (cell[2] - mid_col) ** 2)
        )
    return detectors


class Perception:
    """Gabungan pengetahuan detektor dan penghuni tentang api dan asap."""

    def __init__(self, building: Building, graph: Graph, config: SimConfig) -> None:
        self.graph = graph
        self.config = config
        self.detectors = place_detectors(building, graph)
        self.detector_view: set[Coord] = set()
        for detector in self.detectors:
            self.detector_view |= cells_within(graph, detector, config.detector_radius)
        self.view_cache: dict[Coord, set[Coord]] = {}
        # Tick terakhir kali tiap sel terlihat terbakar atau berasap.
        self.fire_seen: dict[Coord, int] = {}
        self.smoke_seen: dict[Coord, int] = {}

    def observe(
        self, tick: int, occupant_cells: Iterable[Coord], fire: set[Coord], smoke: set[Coord]
    ) -> tuple[set[Coord], set[Coord]]:
        """Memperbarui ingatan lalu mengembalikan (api, asap) yang diketahui sistem."""
        visible = set(self.detector_view)
        for cell in occupant_cells:
            if cell not in self.view_cache:
                self.view_cache[cell] = cells_within(self.graph, cell, self.config.view_radius)
            visible |= self.view_cache[cell]

        self._remember(self.fire_seen, tick, visible, fire)
        self._remember(self.smoke_seen, tick, visible, smoke)
        known_fire = set(self.fire_seen)
        return known_fire, set(self.smoke_seen) - known_fire

    def _remember(
        self, seen: dict[Coord, int], tick: int, visible: set[Coord], actual: set[Coord]
    ) -> None:
        """Sel terlihat mengikuti kenyataan; sel tak terlihat dilupakan setelah api pasti padam."""
        for cell in list(seen):
            if cell in visible or tick - seen[cell] > self.config.burn_ticks:
                del seen[cell]
        for cell in visible & actual:
            seen[cell] = tick
