"""Menulis grid GL dan GB dari tabel denah di tools/floor_plans/.

Tabel di tools/floor_plans/ berasal dari denah PDF dan PNG. Grid disusun dengan urutan:

1. BUILDING_BOXES: isi badan gedung dengan WALL (luar gedung tetap VOID).
2. ROOMS: "lubangi" WALL dengan sel OPEN untuk tiap ruangan.
3. WALLS: pasang kembali kolom atau dinding di dalam kotak ruangan.
4. VOID_AREAS: tandai lift, shaft, ruas tangga, dan ruang yang tidak dimodelkan.
5. DOORS, STAIRS, dan EXITS.

Semua kotak ditulis (baris_awal, kolom_awal, baris_akhir, kolom_akhir) dan kedua
ujungnya ikut terisi. Satu sel = 1 m x 1 m, dihitung dari pojok kiri atas crop_box.

Poros tangga bernama sama disambungkan hanya ke lantai terdekat di atas/bawahnya.

Jalankan ulang skrip ini setiap kali tools/convert_floorplan.py dijalankan, karena
konverter menimpa JSON dengan draft tanpa pintu, tangga, dan EXIT:
    python tools/digitize_floors.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from floor_plans import gb_lt01, gb_lt14, gl_lt01, gl_lt04
from floor_plans.main_building import main_floor
from floor_plans.plan import Plan
from floor_plans.tower_parking import podium
from floor_plans.tower_upper import upper_floor
from safeexit.map_io import floor_json_path
from safeexit.models import StairLink

Box = tuple[int, int, int, int]
Cell = tuple[int, int]

# Urutan fisik, termasuk dek berhuruf. Tidak menyisipkan denah yang tidak tersedia.
LEVELS = {
    "gl": ("1", "2", "2A", "3", "4", "5", "6", "7"),
    "gb": ("1", "2", "2A", "2B", "3", "4", "5", "5A", "6", "7", "8", "9", "10", "11", "12",
           "14", "15", "16", "17", "18", "19", "20", "21"),
}
NAMES = {"gl": ("main_building", "Main Building"), "gb": ("uc_tower", "UC Tower")}
ORIGINALS = {"gl_lt01": gl_lt01, "gl_lt04": gl_lt04, "gb_lt01": gb_lt01, "gb_lt14": gb_lt14}


def floor_key(prefix: str, level: str) -> str:
    return f"{prefix}_lt{level.zfill(2) if level.isdigit() else '0' + level.lower()}"


def load_plans() -> dict[str, Plan | ModuleType]:
    plans = {}
    for prefix, levels in LEVELS.items():
        for level in levels:
            key = floor_key(prefix, level)
            if key in ORIGINALS:
                plans[key] = ORIGINALS[key]
            elif prefix == "gl":
                plans[key] = main_floor(level)
            elif level in ("2", "2A", "2B", "3", "4", "5", "5A", "6", "7"):
                plans[key] = podium(level)
            else:
                plans[key] = upper_floor(int(level))
    return plans


PLANS = load_plans()


def cells_in_box(box: Box) -> list[Cell]:
    """Mendaftar semua sel (baris, kolom) di dalam satu kotak."""
    row_start, col_start, row_end, col_end = box
    cells: list[Cell] = []
    for row in range(row_start, row_end + 1):
        for col in range(col_start, col_end + 1):
            cells.append((row, col))
    return cells


def build_grid(
    plan: Plan | ModuleType, rows: int, cols: int
) -> tuple[list[list[str]], list[list[str | None]], dict[str, dict[str, str]]]:
    """Menyusun cells, room_id, dan metadata rooms dari tabel satu lantai."""
    cells: list[list[str]] = [["VOID"] * cols for _ in range(rows)]
    room_id: list[list[str | None]] = [[None] * cols for _ in range(rows)]
    rooms: dict[str, dict[str, str]] = {}

    def fill(boxes: list[Box], cell_type: str, rid: str | None = None) -> None:
        for box in boxes:
            for row, col in cells_in_box(box):
                cells[row][col] = cell_type
                room_id[row][col] = rid

    fill(plan.BUILDING_BOXES, "WALL")

    for rid, (name, room_type, boxes) in plan.ROOMS.items():
        rooms[rid] = {"name": name, "type": room_type}
        fill(boxes, "OPEN", rid)

    fill(plan.WALLS, "WALL")
    fill(plan.VOID_AREAS, "VOID")

    for row, col in plan.DOORS:
        cells[row][col] = "DOOR"
        room_id[row][col] = None

    landings = [plan.STAIRS]
    if isinstance(plan, Plan):
        landings.append(plan.UP_LANDINGS)
    for group in landings:
        for rid, (row, col) in group.items():
            cells[row][col] = "STAIR"
            room_id[row][col] = rid

    for rid, (name, boxes) in plan.EXITS.items():
        rooms[rid] = {"name": name, "type": "exit"}
        fill(boxes, "EXIT", rid)

    return cells, room_id, rooms


def landings_toward(plan: Plan | ModuleType, going_up: bool) -> dict[str, Cell]:
    """Di sebagian besar lantai satu bordes melayani kedua arah."""
    if going_up and isinstance(plan, Plan):
        return plan.STAIRS | plan.UP_LANDINGS
    return plan.STAIRS


def build_stair_links(floor_id: str, building: str) -> list[dict[str, Any]]:
    """Hubungkan bordes yang berurutan, termasuk titik transit tanpa pintu."""
    prefix = floor_id[:2]
    floors = [floor_key(prefix, level) for level in LEVELS[prefix]]
    i = floors.index(floor_id)
    links = []
    for j in (i - 1, i + 1):
        if not 0 <= j < len(floors):
            continue
        other = floors[j]
        here = landings_toward(PLANS[floor_id], going_up=j > i)
        there = landings_toward(PLANS[other], going_up=i > j)
        for name, (row, col) in here.items():
            if name in there:
                link = StairLink(
                    row, col, other, *there[name], stair_group_id=f"{building}_{name.lower()}"
                )
                links.append(link.to_dict())
    return links


def floor_payload(floor_id: str, plan: Plan | ModuleType) -> dict[str, Any]:
    """Pertahankan kalibrasi awal keempat grid, buat yang lain langsung dari tabel."""
    if isinstance(plan, ModuleType):
        floor = json.loads(floor_json_path(floor_id).read_text(encoding="utf-8"))
        floor["source"]["notes"] = f"Digitalisasi manual: tools/digitize_floors.py + tools/floor_plans/{floor_id}.py."
        if floor_id == "gb_lt01":
            floor["source"]["reference"] = "data/raw/PNG - Denah Corepreneur (kosongan).png"
    else:
        prefix, level = floor_id[:2], floor_id[5:].lstrip("0").upper()
        building, name = NAMES[prefix]
        png = level in ("19", "20", "21")
        raw = f"PNG - Denah Lt {level}.png" if png else f"{prefix.upper()} Lantai {level}.pdf"
        x, y = plan.origin
        scale = plan.px_per_m
        floor = {
            "schema_version": "1.0", "floor_id": floor_id, "building": building,
            "label": f"{name} - Lantai {level}", "is_ground_floor": False,
            "elevation": plan.elevation, "cell_size_m": 1.0, "rows": plan.rows, "cols": plan.cols,
            "source": {
                "raw_file": f"data/raw/{raw}",
                "background_image": f"data/backgrounds/{floor_id}.png",
                "scale_calibration": {
                    "method": "scale_bar_0_10m" if prefix == "gl" else "matched_column_grid_B_to_E_26m",
                    "dpi": None if png else 150, "px_per_m": scale,
                    "crop_box": [x, y, x + round(plan.cols * scale), y + round(plan.rows * scale)],
                },
                "notes": "Digitalisasi manual pada grid 1 m. Perlu verifikasi lapangan.",
            },
        }
        if floor_id == "gb_lt02":
            floor["source"]["reference"] = "data/raw/PNG - Denah Mezanin.png"
    floor["cells"], floor["room_id"], floor["rooms"] = build_grid(plan, floor["rows"], floor["cols"])
    floor["stairs_links"] = build_stair_links(floor_id, floor["building"])
    floor["assumptions"] = plan.ASSUMPTIONS
    return floor


def main() -> None:
    """Hanya menulis peta yang didefinisikan dalam tabel."""
    for floor_id, plan in PLANS.items():
        floor = floor_payload(floor_id, plan)
        path = floor_json_path(floor_id)
        # Grid baru: satu baris teks per baris denah agar mudah dibandingkan.
        if isinstance(plan, Plan):
            grids = {key: floor.pop(key) for key in ("cells", "room_id")}
            payload = json.dumps(floor, indent=2, ensure_ascii=False).removesuffix("\n}")
            for key, grid in grids.items():
                rows = ",\n".join("    " + json.dumps(row) for row in grid)
                payload += f',\n  "{key}": [\n{rows}\n  ]'
            payload += "\n}"
        else:
            payload = json.dumps(floor, indent=2, ensure_ascii=False)
        path.write_text(payload + "\n", encoding="utf-8")
        print(
            f"[{floor_id}] {len(plan.ROOMS)} ruang, {len(plan.DOORS)} sel DOOR, "
            f"{len(plan.STAIRS)} poros tangga, {len(plan.EXITS)} pintu keluar"
        )


if __name__ == "__main__":
    main()
