"""D* Lite (Koenig & Likhachev, 2002): pencarian mundur dari tujuan yang bisa diperbaiki.

g(s)   = biaya dari s ke tujuan menurut pencarian terakhir.
rhs(s) = biaya dari s ke tujuan dihitung ulang dari tetangganya.
Sel disebut konsisten jika g == rhs. Hanya sel yang tidak konsisten masuk antrean,
sehingga perubahan kecil tidak memicu pencarian dari awal.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Iterable

from safeexit.algorithms.cost import Graph, RiskCost, octile_distance
from safeexit.models import Coord

Key = tuple[float, float]

# Kunci berisi penjumlahan pecahan, jadi dua kunci yang seharusnya sama bisa beda sangat tipis.
KEY_TOLERANCE = 1e-9


def follow_route(steps: dict[Coord, Coord], start: Coord, goal: Coord) -> list[Coord]:
    """Daftar sel dari start sampai tepat sebelum goal; kosong jika tidak ada jalur.

    Titik awal yang belum ditanyakan ke perencana pada tick ini (baru turun dari tangga, atau
    dilayani perencana lain) bisa punya langkah lama yang berputar; itu juga dianggap kosong.
    """
    route: list[Coord] = []
    cell = start
    while cell in steps and len(route) <= len(steps):
        route.append(cell)
        cell = steps[cell]
    return route if cell == goal else []


class DStarLitePlanner:
    """Satu perencana untuk satu tujuan; dapat dipakai banyak titik awal bergantian."""

    def __init__(
        self, graph: Graph, start: Coord, goal: Coord, cost: Callable[[Coord, Coord], float]
    ) -> None:
        self.graph = graph
        self.start = start
        self.goal = goal
        self.cost = cost
        # Dengan banyak asal grid, koordinat dua lantai tidak bisa dibandingkan
        # langsung. h=0 tetap konsisten dan tidak menggeser antrean tiap ganti agen.
        self.multifloor = isinstance(cost, RiskCost) and bool(cost.stairs)
        self.km = 0.0
        self.g: dict[Coord, float] = {}
        self.rhs: dict[Coord, float] = {goal: 0.0}
        self.queue: list[tuple[Key, Coord]] = []
        self.queued_key: dict[Coord, Key] = {}
        self.expanded_count = 0
        self._push(goal)

    def cost_from(self, start: Coord) -> float:
        """Biaya jalur termurah dari start ke tujuan setelah peta terbaru."""
        self._move_start(start)
        self._compute_shortest_path()
        return self._rhs(start)

    def next_step(self, start: Coord) -> Coord | None:
        """Sel berikutnya di jalur termurah, atau None jika tidak ada jalur."""
        if self.cost_from(start) == math.inf:
            return None
        return self._cheapest_neighbor(start)

    def planned_steps(self, starts: Iterable[Coord]) -> dict[Coord, Coord]:
        """Rute dari tiap titik awal sampai tujuan, dalam bentuk sel -> sel berikutnya.

        Hanya membaca hasil next_step terakhir, jadi pencarian tidak berubah. Rute yang
        bertemu di satu sel berlanjut sama, sehingga tiap sel cukup dihitung sekali.
        """
        steps: dict[Coord, Coord] = {}
        for cell in starts:
            while cell != self.goal and cell not in steps and self._g(cell) < math.inf:
                steps[cell] = self._cheapest_neighbor(cell)
                cell = steps[cell]
        return steps

    def _cheapest_neighbor(self, cell: Coord) -> Coord:
        """Tetangga dengan total biaya terkecil sampai ke tujuan."""
        return min(self.graph[cell], key=lambda neighbor: self.cost(cell, neighbor) + self._g(neighbor))

    def update_changed_cells(self, changed: Iterable[Coord]) -> None:
        """Memeriksa ulang tetangga dari sel yang biaya masuknya berubah."""
        affected = {neighbor for cell in changed for neighbor in self.graph[cell]}
        for cell in affected:
            self._update_vertex(cell)

    def _g(self, cell: Coord) -> float:
        return self.g.get(cell, math.inf)

    def _rhs(self, cell: Coord) -> float:
        return self.rhs.get(cell, math.inf)

    def _key(self, cell: Coord) -> Key:
        """Prioritas sel: perkiraan panjang jalur lewat sel itu, lalu jaraknya ke tujuan."""
        best = min(self._g(cell), self._rhs(cell))
        if self.multifloor:
            return (best, best)
        return (best + octile_distance(self.start, cell) + self.km, best)

    def _move_start(self, start: Coord) -> None:
        """Memindahkan titik awal; km menjaga kunci lama tetap menjadi batas bawah."""
        if not self.multifloor:
            self.km += octile_distance(self.start, start)
        self.start = start

    def _push(self, cell: Coord) -> None:
        key = self._key(cell)
        self.queued_key[cell] = key
        heapq.heappush(self.queue, (key, cell))

    def _update_vertex(self, cell: Coord) -> None:
        """Menghitung ulang rhs lalu menaruh sel di antrean hanya jika tidak konsisten."""
        if cell != self.goal:
            self.rhs[cell] = min(
                (self.cost(cell, neighbor) + self._g(neighbor) for neighbor in self.graph[cell]),
                default=math.inf,
            )
        self._refresh_queue(cell)

    def _refresh_queue(self, cell: Coord) -> None:
        if self._g(cell) != self._rhs(cell):
            self._push(cell)
        else:
            self.queued_key.pop(cell, None)

    def _drop_outdated_entries(self) -> None:
        """Membuang entri antrean yang sudah digantikan kunci baru."""
        while self.queue and self.queued_key.get(self.queue[0][1]) != self.queue[0][0]:
            heapq.heappop(self.queue)

    def _needs_work(self) -> bool:
        """True selama jalur dari titik awal belum pasti termurah."""
        self._drop_outdated_entries()
        if not self.queue:
            return False
        first, second = self._key(self.start)
        top_key = self.queue[0][0]
        return top_key < (first + KEY_TOLERANCE, second) or self._g(self.start) != self._rhs(self.start)

    def _compute_shortest_path(self) -> None:
        """Memperbaiki sel tidak konsisten, dimulai dari prioritas terkecil."""
        while self._needs_work():
            old_key, cell = heapq.heappop(self.queue)
            del self.queued_key[cell]
            if old_key < self._key(cell):
                self._push(cell)
                continue
            self.expanded_count += 1
            old_g = self._g(cell)
            if old_g > self._rhs(cell):
                # Satu biaya turun. Hanya kandidat lewat sel ini yang bisa memperbaiki rhs.
                self.g[cell] = best = self._rhs(cell)
                for neighbor in self.graph[cell]:
                    candidate = self.cost(neighbor, cell) + best
                    if candidate < self._rhs(neighbor):
                        self.rhs[neighbor] = candidate
                        self._refresh_queue(neighbor)
            else:
                # Jika naik, pindai ulang hanya tetangga yang bergantung pada minimum lama.
                self.g[cell] = math.inf
                self._refresh_queue(cell)
                for neighbor in self.graph[cell]:
                    if self._rhs(neighbor) == self.cost(neighbor, cell) + old_g:
                        self._update_vertex(neighbor)
