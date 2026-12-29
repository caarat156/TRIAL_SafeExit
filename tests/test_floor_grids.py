"""Unit test kelayakan grid empat lantai MVP hasil digitalisasi manual."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from digitize_floors import PLANS, build_grid, build_stair_links
from safeexit.map_io import MAPS_DIR, load_building_floors, load_floor
from safeexit.models import FloorGrid
from safeexit.validator import validate_building

FLOORS: dict[str, FloorGrid] = {fid: load_floor(MAPS_DIR / f"{fid}.json") for fid in PLANS}
PASSABLE = {"OPEN", "DOOR", "STAIR", "EXIT"}

# Pasangan area yang memang terbuka tanpa dinding dan pintu di denah.
OPEN_CONNECTIONS: dict[str, set[frozenset[str]]] = {
    "gl_lt01": {
        frozenset({"CORRIDOR_W", "LOBBY"}),
        frozenset({"CORRIDOR_W", "CLINIC_WAITING"}),
    },
    "gl_lt04": {
        frozenset({"CORRIDOR_MAIN", "HALL_LIFT"}),
        frozenset({"CORRIDOR_MAIN", "CORRIDOR_S"}),
        frozenset({"HALL_LIFT", "VESTIBULE_LIFT_W"}),
        frozenset({"HALL_LIFT", "VESTIBULE_TOILET_M"}),
        frozenset({"HALL_LIFT", "VESTIBULE_PANTRY"}),
        frozenset({"409_PM", "410"}),
        frozenset({"401_IN", "PASSAGE_KAPROGDI"}),
    },
    "gb_lt01": {
        frozenset({"CORRIDOR_SERVICE", "RAMP"}),
        frozenset({"COREPRENEUR", "LIFT_LOBBY"}),
        frozenset({"COREPRENEUR", "TOILET_HALL"}),
        frozenset({"COREPRENEUR", "TOKOPEDIA"}),
    },
    "gb_lt14": {
        frozenset({"LIFT_LOBBY", "LOBBY_TOILET"}),
        frozenset({"CORRIDOR_EW", "1439"}),
        frozenset({"CORRIDOR_S", "1439"}),
    },
}


@pytest.mark.parametrize("building_id", ["main_building", "uc_tower"])
def test_building_passes_validator(building_id: str) -> None:
    """Semua ruang di kedua lantai harus bisa keluar, dan semua tangga berpasangan."""
    report = validate_building(load_building_floors(building_id))
    assert len(report.floor_ids) == 2
    assert report.is_valid, report.summary


@pytest.mark.parametrize("floor_id", PLANS)
def test_json_matches_digitizing_tables(floor_id: str) -> None:
    """JSON harus sama dengan tabel denah, misalnya tidak tertimpa draft konverter."""
    floor = FLOORS[floor_id]
    cells, room_id, rooms = build_grid(PLANS[floor_id], floor.rows, floor.cols)
    assert floor.cells == cells
    assert floor.room_id == room_id
    assert floor.rooms == rooms
    assert [link.to_dict() for link in floor.stairs_links] == build_stair_links(floor_id, floor.building)


@pytest.mark.parametrize("floor_id", PLANS)
def test_every_door_connects_two_opposite_sides(floor_id: str) -> None:
    """Tiap pintu harus bisa dilewati lurus, bukan menghadap dinding di salah satu sisi."""
    cells = FLOORS[floor_id].cells
    for row, col in PLANS[floor_id].DOORS:
        vertical = cells[row - 1][col] in PASSABLE and cells[row + 1][col] in PASSABLE
        horizontal = cells[row][col - 1] in PASSABLE and cells[row][col + 1] in PASSABLE
        assert vertical or horizontal, f"Pintu ({row}, {col}) buntu"


@pytest.mark.parametrize("floor_id", PLANS)
def test_rooms_are_separated_by_walls(floor_id: str) -> None:
    """Dua ruang berbeda tidak boleh bersebelahan langsung kecuali memang terbuka di denah."""
    floor = FLOORS[floor_id]
    touching: set[frozenset[str]] = set()
    for row in range(floor.rows - 1):
        for col in range(floor.cols - 1):
            for next_row, next_col in ((row + 1, col), (row, col + 1)):
                if floor.cells[row][col] == "OPEN" and floor.cells[next_row][next_col] == "OPEN":
                    pair = frozenset({floor.room_id[row][col], floor.room_id[next_row][next_col]})
                    if len(pair) == 2:
                        touching.add(pair)
    assert touching == OPEN_CONNECTIONS[floor_id]


@pytest.mark.parametrize("floor_id", ["gl_lt04", "gb_lt14"])
def test_every_stair_is_enough_on_its_own(floor_id: str) -> None:
    """Tiap tangga lantai atas harus tetap mengarah ke EXIT bila tangga lain tertutup."""
    upper = FLOORS[floor_id]
    for link in upper.stairs_links:
        building = load_building_floors(upper.building)
        for floor in building.floors.values():
            floor.stairs_links = [item for item in floor.stairs_links if item.stair_group_id == link.stair_group_id]
        report = validate_building(building)
        assert report.isolated_rooms == [], link.stair_group_id
        assert report.unreachable_open_cells == [], link.stair_group_id
