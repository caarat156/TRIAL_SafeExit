"""Tes posisi awal penghuni per ruangan."""

from collections import Counter

import pytest

from safeexit.analysis.comparison import compare_strategies
from safeexit.map_io import load_building_floors
from safeexit.models import SimConfig
from safeexit.placement import open_cells_by_room, spawn_in_rooms
from grid_helper import make_building

FIRE = ("gl_lt01", 15, 3)


def test_people_start_in_the_chosen_rooms() -> None:
    """Jumlah per ruangan tepat, sel tidak dipakai dua kali, dan seed menentukan posisinya."""
    building = load_building_floors("main_building")
    people = {("gl_lt04", "403"): 40, ("gl_lt01", "114"): 7}
    starts = spawn_in_rooms(building, people, FIRE, seed=1)
    rooms = Counter((f, building.floors[f].room_id[r][c]) for f, r, c in starts)
    assert rooms == people
    assert len(set(starts)) == 47
    assert starts == spawn_in_rooms(building, people, FIRE, seed=1)
    assert starts != spawn_in_rooms(building, people, FIRE, seed=2)


def test_full_room_leaves_the_fire_cell_free() -> None:
    """Sel api tidak boleh diisi, jadi ruangan berapi muat satu orang lebih sedikit."""
    building = make_building(["E...#"])
    room = ("f1", "R")
    assert len(open_cells_by_room(building)[room]) == 3
    assert ("f1", 0, 2) not in spawn_in_rooms(building, {room: 2}, ("f1", 0, 2), seed=0)
    with pytest.raises(ValueError, match="hanya muat 2 orang"):
        spawn_in_rooms(building, {room: 3}, ("f1", 0, 2), seed=0)


def test_empty_rooms_are_rejected() -> None:
    """Tanpa penghuni tidak ada yang bisa disimulasikan."""
    with pytest.raises(ValueError, match="minimal satu ruangan"):
        spawn_in_rooms(make_building(["E..."]), {}, ("f1", 0, 3), seed=0)


def test_comparison_uses_the_chosen_rooms() -> None:
    """Tab perbandingan memakai jumlah orang dari ruangan, bukan sebaran acak."""
    building = make_building(["E....."])
    config = SimConfig(occupants=2, p_fire=0, smoke_radius=0, max_ticks=30)
    rows = compare_strategies(building, config, ("f1", 0, 5), 1, people={("f1", "R"): 2})
    assert [row.evacuated_percent for row in rows if row.strategy != "B3"] == [100.0] * 4
