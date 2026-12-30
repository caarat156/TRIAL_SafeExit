"""Rencana evakuasi per ruangan dan rekaman run untuk ditampilkan di web."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from safeexit.algorithms.cost import stair_steps
from safeexit.models import Building, Coord, TickSnapshot


@dataclass
class EvacuationPlanRow:
    """Rencana satu ruangan: pintu tujuan, perkiraan waktu, dan hasil sebenarnya."""

    floor: str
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


class RunRecorder:
    """Mengubah TickSnapshot menjadi frame animasi dan tabel rencana evakuasi."""

    def __init__(self, building: Building, starts: list[Coord]) -> None:
        self.building = building
        self.exits = set(building.get_exits())
        self.stairs = stair_steps(building)
        # Ruangan asal = (floor_id, nama), karena nama ruangan bisa sama di dua lantai.
        self.origin = {
            person: (cell[0], room_label(building, cell)) for person, cell in enumerate(starts)
        }
        self.rows = {
            (floor_id, room): EvacuationPlanRow(building.floors[floor_id].label, room, count)
            for (floor_id, room), count in Counter(self.origin.values()).items()
        }
        self.remaining = Counter(self.origin.values())
        self.frames: list[dict[str, Any]] = []

    def record(self, snapshot: TickSnapshot) -> None:
        """Menyimpan satu tick. Dipasang sebagai on_tick di run_simulation."""
        if not self.frames:
            self._record_first_plan(snapshot.tick, snapshot.routes)
        self._record_exits(snapshot)
        walking = sum(cell not in self.exits for cell in snapshot.positions.values())
        self.frames.append(
            {
                "tick": snapshot.tick,
                "inside": walking + len(snapshot.on_stairs),
                "on_stairs": len(snapshot.on_stairs),
                "floors": {floor_id: _floor_view(snapshot, floor_id) for floor_id in self.building.floors},
            }
        )

    def _record_first_plan(self, tick: int, routes: dict[int, list[Coord]]) -> None:
        """Rencana awal: pintu terbanyak dipilih dan waktu tempuh penghuni terjauh.

        # ASUMSI: perkiraan tidak menghitung antrean, jadi merupakan batas bawah.
        """
        exits: dict[tuple[str, str], Counter[str]] = {}
        for person, route in routes.items():
            # Rute B3 bisa berakhir di tangga; itu belum rencana sampai pintu keluar.
            if not route or route[-1] not in self.exits:
                continue
            row = self.rows[self.origin[person]]
            exits.setdefault(self.origin[person], Counter())[room_label(self.building, route[-1])] += 1
            travel_time = sum(self.stairs.get(step, 1) for step in zip(route, route[1:]))
            row.estimated_time = max(row.estimated_time or 0, tick + travel_time)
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


def _floor_view(snapshot: TickSnapshot, floor_id: str) -> dict[str, list[list[int]]]:
    """Isi satu lantai pada satu tick, tanpa floor_id agar data ke browser kecil."""
    return {
        "people": [
            [person, r, c] for person, (floor, r, c) in snapshot.positions.items() if floor == floor_id
        ],
        "fire": _rows_and_cols(snapshot.fire, floor_id),
        "smoke": _rows_and_cols(snapshot.smoke, floor_id),
        "routes": _route_segments(snapshot.routes.values(), floor_id),
    }


def _rows_and_cols(cells: Iterable[Coord], floor_id: str) -> list[list[int]]:
    """Baris dan kolom sel yang berada di satu lantai."""
    return [[r, c] for floor, r, c in sorted(cells) if floor == floor_id]


def _route_segments(routes: Iterable[list[Coord]], floor_id: str) -> list[list[int]]:
    """Potongan rute [baris, kolom, baris, kolom, jumlah penghuni yang akan lewat].

    Langkah di dalam tangga berpindah lantai, jadi tidak digambar sebagai garis.
    """
    traffic: Counter[tuple[Coord, Coord]] = Counter()
    for route in routes:
        traffic.update(zip(route, route[1:]))
    return [
        [u[1], u[2], v[1], v[2], count]
        for (u, v), count in traffic.items()
        if u[0] == v[0] == floor_id
    ]
