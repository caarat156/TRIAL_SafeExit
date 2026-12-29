"""Unit test kelayakan grid Main Building Lantai 1 hasil digitalisasi manual."""

import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from digitize_gl_lt01 import DOORS, EXITS, ROOMS, STAIRS, build_grid
from safeexit.map_io import MAPS_DIR, load_floor
from safeexit.models import Building
from safeexit.validator import validate_building

FLOOR = load_floor(MAPS_DIR / "gl_lt01.json")
PASSABLE = {"OPEN", "DOOR", "STAIR", "EXIT"}


def test_every_room_and_open_cell_reaches_an_exit() -> None:
    """Tidak boleh ada ruang terisolasi, sel OPEN terputus, atau EXIT tanpa jalur masuk."""
    report = validate_building(Building("main_building", {"gl_lt01": FLOOR}))
    assert report.exit_count > 0
    assert report.isolated_rooms == []
    assert report.unreachable_open_cells == []
    assert report.unreachable_exits == []


def test_json_matches_digitizing_tables() -> None:
    """JSON harus sama dengan tabel skrip, misalnya tidak tertimpa draft konverter."""
    cells, room_id, rooms = build_grid(FLOOR.rows, FLOOR.cols)
    assert FLOOR.cells == cells
    assert FLOOR.room_id == room_id
    assert FLOOR.rooms == rooms
    assert set(rooms) == set(ROOMS) | set(EXITS)
    for rid, (row, col) in STAIRS.items():
        assert cells[row][col] == "STAIR", rid


def test_every_door_connects_two_opposite_sides() -> None:
    """Tiap pintu harus bisa dilewati lurus, bukan menghadap dinding di salah satu sisi."""
    for row, col in DOORS:
        vertical = FLOOR.cells[row - 1][col] in PASSABLE and FLOOR.cells[row + 1][col] in PASSABLE
        horizontal = FLOOR.cells[row][col - 1] in PASSABLE and FLOOR.cells[row][col + 1] in PASSABLE
        assert vertical or horizontal, f"Pintu ({row}, {col}) buntu"
