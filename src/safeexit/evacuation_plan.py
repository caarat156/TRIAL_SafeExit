"""Rencana evakuasi per ruangan dan rekaman run untuk ditampilkan di web."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from safeexit.models import SUPER_GOAL, Building, Coord, TickSnapshot


@dataclass
class EvacuationPlanRow:
    """Rencana satu ruangan: pintu tujuan, perkiraan waktu, dan hasil sebenarnya."""

    room: str
    occupants: int
    first_exit: str | None = None
    estimated_time: int | None = None
    used_exits: Counter[str] = field(default_factory=Counter)
    finished_at: int | None = None


def room_label(building: Building, cell: Coord) -> str:
    """Nama ruangan sebuah sel; nomor ruang ikut ditulis karena ada nama yang kembar."""
    floor_id, r, c = cell
    floor = building.floors[floor_id]
    room_id = floor.room_id[r][c]
    if room_id is None:
        return f"Sel ({r}, {c})"
    name = floor.rooms[room_id]["name"]
    return f"{room_id} {name}" if room_id[0].isdigit() else name


def follow_route(next_cell: dict[Coord, Coord], start: Coord) -> list[Coord]:
    """Daftar sel dari start sampai EXIT; kosong jika tidak ada jalur."""
    route: list[Coord] = []
    cell = start
    while cell in next_cell:
        route.append(cell)
        cell = next_cell[cell]
    return route if cell == SUPER_GOAL else []


class RunRecorder:
    """Mengubah TickSnapshot menjadi frame animasi dan tabel rencana evakuasi."""

    def __init__(self, building: Building, starts: list[Coord]) -> None:
        self.building = building
        self.exits = set(building.get_exits())
        self.origin = {person: room_label(building, cell) for person, cell in enumerate(starts)}
        self.rows = {
            room: EvacuationPlanRow(room, count)
            for room, count in Counter(self.origin.values()).items()
        }
        self.remaining = Counter(self.origin.values())
        self.frames: list[dict[str, Any]] = []

    def record(self, snapshot: TickSnapshot) -> None:
        """Menyimpan satu tick. Dipasang sebagai on_tick di run_simulation."""
        routes = {
            person: follow_route(snapshot.next_cell, cell)
            for person, cell in snapshot.positions.items()
        }
        if not self.frames:
            self._record_first_plan(snapshot.tick, routes)
        self._record_exits(snapshot)
        self.frames.append(
            {
                "tick": snapshot.tick,
                "people": [[person, r, c] for person, (_, r, c) in snapshot.positions.items()],
                "fire": _rows_and_cols(snapshot.fire),
                "smoke": _rows_and_cols(snapshot.smoke),
                "routes": _route_segments(routes.values()),
            }
        )

    def _record_first_plan(self, tick: int, routes: dict[int, list[Coord]]) -> None:
        """Rencana awal: pintu terbanyak dipilih dan waktu tempuh penghuni terjauh.

        # ASUMSI: perkiraan tidak menghitung antrean, jadi merupakan batas bawah.
        """
        exits: dict[str, Counter[str]] = {}
        for person, route in routes.items():
            if not route:
                continue
            row = self.rows[self.origin[person]]
            exits.setdefault(row.room, Counter())[room_label(self.building, route[-1])] += 1
            row.estimated_time = max(row.estimated_time or 0, tick + len(route) - 1)
        for room, counts in exits.items():
            self.rows[room].first_exit = counts.most_common(1)[0][0]

    def _record_exits(self, snapshot: TickSnapshot) -> None:
        """Mencatat pintu yang benar-benar dipakai dan kapan ruangan asal kosong."""
        for person, cell in snapshot.positions.items():
            if cell in self.exits:
                room = self.origin[person]
                self.rows[room].used_exits[room_label(self.building, cell)] += 1
                self.remaining[room] -= 1
                if self.remaining[room] == 0:
                    self.rows[room].finished_at = snapshot.tick


def _rows_and_cols(cells: Iterable[Coord]) -> list[list[int]]:
    """Membuang floor_id. shortcut: hanya satu lantai, sertakan lantai saat multi-lantai."""
    return [[r, c] for _, r, c in sorted(cells)]


def _route_segments(routes: Iterable[list[Coord]]) -> list[list[int]]:
    """Potongan rute [baris, kolom, baris, kolom, jumlah penghuni yang akan lewat]."""
    traffic: Counter[tuple[Coord, Coord]] = Counter()
    for route in routes:
        traffic.update(zip(route, route[1:]))
    return [[u[1], u[2], v[1], v[2], count] for (u, v), count in traffic.items()]
