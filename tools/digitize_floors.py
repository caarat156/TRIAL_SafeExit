"""Menulis grid empat lantai MVP dari tabel denah di tools/floor_plans/.

Tiap berkas di tools/floor_plans/ berisi hasil pembacaan satu denah PDF. Grid
disusun dengan urutan:

1. BUILDING_BOXES: isi badan gedung dengan WALL (luar gedung tetap VOID).
2. ROOMS: "lubangi" WALL dengan sel OPEN untuk tiap ruangan.
3. WALLS: pasang kembali kolom atau dinding di dalam kotak ruangan.
4. VOID_AREAS: tandai lift, shaft, ruas tangga, dan ruang yang tidak dimodelkan.
5. DOORS, STAIRS, dan EXITS.

Semua kotak ditulis (baris_awal, kolom_awal, baris_akhir, kolom_akhir) dan kedua
ujungnya ikut terisi. Satu sel = 1 m x 1 m, dihitung dari pojok kiri atas crop_box.

Tangga antarlantai dihubungkan lewat nama yang sama, misalnya STAIR_W di gl_lt04
terhubung ke STAIR_W di gl_lt01.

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
from safeexit.map_io import floor_json_path
from safeexit.models import DEFAULT_FLOOR_SPANS, StairLink

Box = tuple[int, int, int, int]
Cell = tuple[int, int]

PLANS: dict[str, ModuleType] = {
    "gl_lt01": gl_lt01,
    "gl_lt04": gl_lt04,
    "gb_lt01": gb_lt01,
    "gb_lt14": gb_lt14,
}

# Lantai yang inti tangganya saling terhubung (dua arah).
LINKED_FLOORS: dict[str, str] = {
    "gl_lt01": "gl_lt04",
    "gl_lt04": "gl_lt01",
    "gb_lt01": "gb_lt14",
    "gb_lt14": "gb_lt01",
}


def cells_in_box(box: Box) -> list[Cell]:
    """Mendaftar semua sel (baris, kolom) di dalam satu kotak."""
    row_start, col_start, row_end, col_end = box
    cells: list[Cell] = []
    for row in range(row_start, row_end + 1):
        for col in range(col_start, col_end + 1):
            cells.append((row, col))
    return cells


def build_grid(
    plan: ModuleType, rows: int, cols: int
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

    for rid, (row, col) in plan.STAIRS.items():
        cells[row][col] = "STAIR"
        room_id[row][col] = rid

    for rid, (name, boxes) in plan.EXITS.items():
        rooms[rid] = {"name": name, "type": "exit"}
        fill(boxes, "EXIT", rid)

    return cells, room_id, rooms


def build_stair_links(floor_id: str, building: str) -> list[dict[str, Any]]:
    """Menghubungkan tiap tangga ke tangga bernama sama di lantai pasangannya."""
    to_floor = LINKED_FLOORS[floor_id]
    span = DEFAULT_FLOOR_SPANS[(floor_id, to_floor)]
    links: list[dict[str, Any]] = []
    for name, (from_row, from_col) in PLANS[floor_id].STAIRS.items():
        to_row, to_col = PLANS[to_floor].STAIRS[name]
        link = StairLink(
            from_row=from_row,
            from_col=from_col,
            to_floor=to_floor,
            to_row=to_row,
            to_col=to_col,
            stair_group_id=f"{building}_{name.lower()}",
            floor_span=span,
            cost_ticks=2 * span,
            is_stair_core_bridge=True,
        )
        links.append(link.to_dict())
    return links


def main() -> None:
    """Menimpa bagian grid pada JSON tiap lantai; metadata sumber denah dipertahankan."""
    for floor_id, plan in PLANS.items():
        path = floor_json_path(floor_id)
        floor = json.loads(path.read_text(encoding="utf-8"))
        floor["cells"], floor["room_id"], floor["rooms"] = build_grid(plan, floor["rows"], floor["cols"])
        floor["stairs_links"] = build_stair_links(floor_id, floor["building"])
        floor["assumptions"] = plan.ASSUMPTIONS
        floor["source"]["notes"] = f"Digitalisasi manual: tools/digitize_floors.py + tools/floor_plans/{floor_id}.py."
        path.write_text(json.dumps(floor, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(
            f"[{floor_id}] {len(plan.ROOMS)} ruang, {len(plan.DOORS)} sel DOOR, "
            f"{len(plan.STAIRS)} STAIR, {len(plan.EXITS)} pintu keluar"
        )


if __name__ == "__main__":
    main()
