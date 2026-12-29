"""Unit test kelayakan grid seluruh lantai hasil digitalisasi manual."""

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from digitize_floors import PLANS, floor_payload
from safeexit.algorithms.cost import add_stairs, build_neighbors, stair_steps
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


# Hubungan terbuka pada gambar baru. Setiap pasangan lain harus dipisah dinding.
for level in ("02", "02a", "03", "05", "06", "07"):
    target = "HALL" if level in ("02", "02a") else "CORRIDOR_S"
    OPEN_CONNECTIONS["gl_lt" + level] = {
        frozenset({"CORRIDOR_MAIN", "HALL_LIFT"}), frozenset({"CORRIDOR_MAIN", target})
    }
OPEN_CONNECTIONS["gl_lt02"].add(frozenset({"CORRIDOR_MAIN", "202"}))
OPEN_CONNECTIONS["gl_lt03"].add(frozenset({"CORRIDOR_MAIN", "LAB_HALL"}))

for i, level in enumerate(("02", "02a", "02b", "03", "04", "05", "05a", "06")):
    OPEN_CONNECTIONS["gb_lt" + level] = {
        frozenset({f"P{2*i+j}", ramp}) for j in (1, 2) for ramp in ("RAMP_N", "RAMP_S")
    }
OPEN_CONNECTIONS["gb_lt02a"].add(frozenset({"AISLE", "P3"}))
OPEN_CONNECTIONS["gb_lt02b"].add(frozenset({"DESCENT", "STAIR_W"}))
for level in ("03", "05a"):
    OPEN_CONNECTIONS["gb_lt" + level].add(frozenset({"LOBBY", "VESTIBULE"}))
OPEN_CONNECTIONS["gb_lt07"] = set()

for level, rooms in {
    "08": ["837"], "09": ["SOUTH"], "10": ["SOUTH"], "11": ["SOUTH"],
    "12": ["TRANSITION"], "15": [], "16": ["HALL"], "17": ["1735"],
    "18": ["1836"], "19": ["LOUNGE"], "20": ["HALL"], "21": ["2140", "SOUTH", "HALL_PSC"],
}.items():
    OPEN_CONNECTIONS["gb_lt" + level] = {frozenset({"LIFT_LOBBY", "LOBBY_TOILET"})}
    OPEN_CONNECTIONS["gb_lt" + level].update(frozenset({"EW", rid}) for rid in rooms)
OPEN_CONNECTIONS["gb_lt21"].add(frozenset({"2140", "SOUTH"}))


@pytest.mark.parametrize("building_id", ["main_building", "uc_tower"])
def test_building_passes_validator(building_id: str) -> None:
    """Semua ruang di semua lantai harus bisa keluar, dan semua tangga berpasangan."""
    report = validate_building(load_building_floors(building_id))
    assert len(report.floor_ids) == {"main_building": 8, "uc_tower": 23}[building_id]
    assert report.is_valid, report.summary


@pytest.mark.parametrize("floor_id", PLANS)
def test_json_matches_digitizing_tables(floor_id: str) -> None:
    """JSON harus sama dengan tabel denah, misalnya tidak tertimpa draft konverter."""
    payload = json.loads((MAPS_DIR / f"{floor_id}.json").read_text(encoding="utf-8"))
    assert payload == floor_payload(floor_id, PLANS[floor_id])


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
    # Tutup jalur alternatif pada batas ini di kedua arah. Lantai lainnya
    # tetap memiliki tangga masing-masing, termasuk bordes tanpa akses lokal.
    lower = {"gl_lt04": "gl_lt03", "gb_lt14": "gb_lt12"}[floor_id]
    groups = {link.stair_group_id for link in upper.stairs_links if link.to_floor == lower}
    assert len(groups) == (4 if floor_id == "gl_lt04" else 2)
    for group in groups:
        building = load_building_floors(upper.building)
        for first, second in ((floor_id, lower), (lower, floor_id)):
            floor = building.floors[first]
            floor.stairs_links = [
                link for link in floor.stairs_links
                if link.to_floor != second or link.stair_group_id == group
            ]
        report = validate_building(building)
        assert not report.isolated_rooms, (group, report.isolated_rooms)
        assert not report.unreachable_open_cells, (group, report.unreachable_open_cells)


@pytest.mark.parametrize("building_id", ["main_building", "uc_tower"])
def test_all_cells_can_exit_without_going_upstairs(building_id: str) -> None:
    """Telusuri arah terbalik dari EXIT. Tangga hanya boleh mengarah ke atas."""
    building = load_building_floors(building_id)
    floors = building.floors
    ordered = sorted(floors, key=lambda key: floors[key].elevation)
    assert len({floor.elevation for floor in floors.values()}) == len(floors)
    assert [key for key in ordered if floors[key].is_ground_floor] == [ordered[0]]
    stairs = stair_steps(building)
    links = {
        ((key, link.from_row, link.from_col), (link.to_floor, link.to_row, link.to_col))
        for key, floor in floors.items() for link in floor.stairs_links
    }
    assert links == stairs.keys()
    for (u, v), ticks in stairs.items():
        assert abs(ordered.index(u[0]) - ordered.index(v[0])) == 1
        assert ticks == stairs[v, u] == 2

    graph = add_stairs(build_neighbors(building), stairs)
    pending = list(building.get_exits())
    seen = set(pending)
    while pending:
        cell = pending.pop()
        for neighbor in graph[cell]:
            if neighbor not in seen and floors[neighbor[0]].elevation >= floors[cell[0]].elevation:
                seen.add(neighbor)
                pending.append(neighbor)
    assert seen == graph.keys()


def test_west_stair_crosses_the_landing_at_2b() -> None:
    """Turun dari 3 ke 2A lewat sisi barat harus melewati selasar GB 2B."""
    stairs = stair_steps(load_building_floors("uc_tower"))
    assert (("gb_lt03", 37, 6), ("gb_lt02b", 37, 6)) in stairs
    assert (("gb_lt02b", 44, 6), ("gb_lt02a", 44, 6)) in stairs
    assert (("gb_lt03", 37, 6), ("gb_lt02b", 44, 6)) not in stairs
