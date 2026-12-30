"""Posisi awal penghuni yang diatur pengguna: jumlah orang per ruangan.

Terpisah dari simulation.py, yang tetap menyebar penghuni acak di seluruh gedung.
"""

from __future__ import annotations

import random

from safeexit.evacuation_plan import room_label
from safeexit.models import Building, CellType, Coord

# (floor_id, room_id) -> jumlah orang
RoomCounts = dict[tuple[str, str], int]


def open_cells_by_room(building: Building) -> dict[tuple[str, str], list[Coord]]:
    """Sel OPEN tiap ruangan; satu sel hanya muat satu orang."""
    rooms: dict[tuple[str, str], list[Coord]] = {}
    for floor_id, floor in building.floors.items():
        for r in range(floor.rows):
            for c in range(floor.cols):
                room_id = floor.room_id[r][c]
                if room_id is not None and floor.cells[r][c] == CellType.OPEN.value:
                    rooms.setdefault((floor_id, room_id), []).append((floor_id, r, c))
    return rooms


def spawn_in_rooms(
    building: Building, people: RoomCounts, fire_start: Coord, seed: int
) -> list[Coord]:
    """Memilih sel acak di dalam tiap ruangan sebanyak orang yang diminta."""
    rooms = open_cells_by_room(building)
    rng = random.Random(f"{seed}-rooms")
    starts: list[Coord] = []
    for room, count in sorted(people.items()):
        cells = [cell for cell in rooms[room] if cell != fire_start]
        if count > len(cells):
            name = room_label(building, rooms[room][0])
            raise ValueError(f"{name} hanya muat {len(cells)} orang, tetapi diisi {count}.")
        starts += rng.sample(cells, count)
    if not starts:
        raise ValueError("Isi jumlah orang di minimal satu ruangan.")
    return starts
