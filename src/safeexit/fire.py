"""Automata seluler probabilistik untuk api, serta asap di sekitarnya."""

from __future__ import annotations

import math
import random

from safeexit.algorithms.cost import Graph, cells_within
from safeexit.models import Building, CellType, Coord, SimConfig


class FireModel:
    """Menyimpan sel yang terbakar dan menyebarkan api setiap tick."""

    def __init__(
        self, building: Building, graph: Graph, config: SimConfig, rng: random.Random
    ) -> None:
        if config.burn_ticks < 1:
            raise ValueError("Lama bakar dasar minimal satu tick.")
        if not 0 <= config.p_fire <= 1 or not 0 <= config.door_fire_factor <= 1:
            raise ValueError("Peluang api dan faktor pintu harus berada dalam rentang 0–1.")
        self.building = building
        self.graph = graph
        self.config = config
        self.rng = rng
        self.remaining: dict[Coord, int] = {}
        self.burned_out: set[Coord] = set()
        self.warming: dict[Coord, int] = {}
        self.susceptibility: dict[Coord, float] = {}
        self.patch: dict[Coord, float] = {}
        self.smoke_zone: dict[Coord, set[Coord]] = {}

    @property
    def burning(self) -> set[Coord]:
        """Sel yang sedang terbakar."""
        return set(self.remaining)

    def ignite(self, coord: Coord) -> None:
        """Menyalakan api di satu sel; dinding dan area luar tidak bisa terbakar."""
        if coord not in self.graph:
            raise ValueError(f"Titik api {coord} bukan sel yang bisa dilalui.")
        self.remaining[coord] = self.config.burn_ticks

    def step(self) -> None:
        """Menjalankan satu tick: sebarkan api, lalu kurangi sisa waktu bakar."""
        newly_burning = self._pick_new_cells()
        for cell in list(self.remaining):
            self.remaining[cell] -= 1
            if self.remaining[cell] == 0:
                del self.remaining[cell]
                self.burned_out.add(cell)
        for cell in newly_burning:
            self.ignite(cell)
            # ASUMSI: bahan bakar tidak seragam (A48). Api sekunder memerlukan
            # waktu untuk membesar dan tiap sel padam pada waktu berbeda.
            base = self.config.burn_ticks
            if base >= 4:
                spread = 3 * base // 4
                self.remaining[cell] = self.rng.randint(base - spread, base + spread)
                delay = self.rng.randint(0, min(3, self.remaining[cell] - 1))
                if delay:
                    self.warming[cell] = delay

    def _pick_new_cells(self) -> list[Coord]:
        """Memilih acak sel yang tersulut oleh tetangganya."""
        burning_neighbors: dict[Coord, int] = {}
        for cell in self.remaining:
            if cell in self.warming:
                self.warming[cell] -= 1
                if not self.warming[cell]:
                    del self.warming[cell]
                continue
            for neighbor in self.graph[cell]:
                if neighbor not in self.remaining and neighbor not in self.burned_out:
                    burning_neighbors[neighbor] = burning_neighbors.get(neighbor, 0) + 1

        # Diurutkan agar urutan bilangan acak selalu sama untuk seed yang sama.
        newly_burning: list[Coord] = []
        for cell in sorted(burning_neighbors):
            # Titik yang dikelilingi api menerima panas tambahan dengan efek
            # yang menurun. Tidak semua sel di tepi api menyala serentak.
            escape_chance = (1 - self._spread_probability(cell)) ** math.sqrt(burning_neighbors[cell])
            if self.rng.random() < 1 - escape_chance:
                newly_burning.append(cell)
        return newly_burning

    def _spread_probability(self, cell: Coord) -> float:
        """Probabilitas nyala dari satu tetangga; pintu lebih sulit terbakar."""
        floor_id, r, c = cell
        # Satu undian tetap per lokasi, bukan undian ulang bahan setiap detik.
        # p + p(1-p)x tetap dalam [0,1], dengan rata-rata p, dan menjaga p=0/1.
        if cell not in self.susceptibility:
            # Variasi lokal 4×4 sel membuat jalur api bercabang di ruang terbuka.
            area = (floor_id, r // 4, c // 4)
            if area not in self.patch:
                self.patch[area] = self.rng.uniform(-1.0, 1.0)
            self.susceptibility[cell] = 0.75 * self.patch[area] + 0.25 * self.rng.uniform(-1.0, 1.0)
        p = self.config.p_fire
        chance = p + p * (1.0 - p) * self.susceptibility[cell]
        if self.building.floors[floor_id].cells[r][c] == CellType.DOOR.value:
            chance *= self.config.door_fire_factor
        return chance

    def smoke(self) -> set[Coord]:
        """Sel dalam radius k dari api. # ASUMSI: asap juga tertahan dinding."""
        smoky: set[Coord] = set()
        for cell in self.remaining:
            if cell not in self.smoke_zone:
                self.smoke_zone[cell] = cells_within(self.graph, cell, self.config.smoke_radius)
            smoky |= self.smoke_zone[cell]
        return smoky - self.burning
