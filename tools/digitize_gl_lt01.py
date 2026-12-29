"""Digitalisasi manual Main Building Lantai 1 (gl_lt01) di atas draft konverter.

Draft otomatis tidak punya pintu, tangga, dan EXIT, serta salah menandai lobi,
restoran, dan dapur sebagai VOID. Skrip ini menggambar ulang grid dari hasil
pembacaan denah "GL Lantai 1.pdf" dengan urutan:

1. Isi seluruh badan gedung dengan WALL (luar gedung tetap VOID).
2. "Lubangi" WALL dengan sel OPEN untuk tiap ruangan pada tabel ROOMS.
3. Tandai lift, shaft, dan ruang teknis sebagai VOID (tabel VOID_AREAS).
4. Pasang DOOR, STAIR, dan EXIT.

Semua kotak ditulis (baris_awal, kolom_awal, baris_akhir, kolom_akhir) dan kedua
ujungnya ikut terisi. Satu sel = 1 m x 1 m, dihitung dari pojok kiri atas crop_box.

Jalankan ulang skrip ini setiap kali tools/convert_floorplan.py dijalankan untuk
gl_lt01, karena konverter menimpa JSON dengan draft kosong:
    python tools/digitize_gl_lt01.py
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
JSON_PATH: Path = PROJECT_ROOT / "data" / "maps" / "gl_lt01.json"

Box = tuple[int, int, int, int]
Cell = tuple[int, int]

# Badan gedung, termasuk dinding luar.
BUILDING_BOX: Box = (4, 2, 24, 102)

# room_id -> (nama, tipe, daftar kotak sel OPEN)
ROOMS: dict[str, tuple[str, str, list[Box]]] = {
    # Sayap barat
    "112": ("Lab Mikrobiologi + Biokimia", "lab", [(5, 9, 13, 25)]),
    "113a": ("Loker Mikroskop", "lab", [(10, 6, 13, 7)]),
    "113b": ("R. Biosafety", "lab", [(7, 6, 8, 7)]),
    "113c": ("R. Autoclave", "lab", [(5, 6, 5, 7)]),
    "111": ("Lab PK + Farmakologi", "lab", [(5, 27, 13, 35)]),
    "114": ("Lab Histologi + PA", "lab", [(18, 3, 23, 15)]),
    "115": ("Lab Faal + Parasitologi", "lab", [(18, 17, 23, 30)]),
    "115a": ("Lab Penelitian", "lab", [(18, 32, 23, 38)]),
    "116": ("Klinik", "clinic", [(20, 40, 23, 41)]),
    "CLINIC_WAITING": ("Ruang Tunggu Klinik", "lobby", [(17, 40, 18, 41)]),
    "CORRIDOR_W": ("Koridor Barat", "corridor", [(15, 3, 16, 42), (8, 37, 14, 37)]),
    "TOILET_W1": ("Toilet Barat 1", "toilet", [(5, 37, 6, 38), (6, 39, 8, 41)]),
    "TOILET_W2": ("Toilet Barat 2", "toilet", [(10, 39, 13, 41)]),
    # Tengah
    "101": ("LOT", "room", [(9, 43, 13, 47), (10, 48, 13, 48)]),
    "102": ("Musholla", "prayer", [(5, 43, 7, 46)]),
    "PASSAGE_102": ("Selasar Musholla", "corridor", [(5, 48, 7, 48)]),
    "103": ("R. Server", "service", [(5, 50, 5, 51)]),
    "ROOM_LIFT_W": ("Ruang tanpa label dekat lift", "service", [(12, 50, 13, 51)]),
    "LOBBY": ("Lobi / Entrance", "lobby", [(5, 53, 14, 56), (15, 43, 23, 62)]),
    "PANEL_C": ("R. Panel Tengah", "service", [(5, 58, 5, 59)]),
    "PANEL_MAIN_C": ("R. Panel Utama Tengah", "service", [(5, 61, 5, 62)]),
    # Sayap timur
    "104": ("Workshop & Business Unit", "kitchen", [(5, 64, 13, 72)]),
    "105": ("CBZ Hot Kitchen Laboratory", "kitchen", [(5, 74, 13, 80)]),
    "106": ("Restaurant & Bar", "restaurant", [(15, 64, 23, 72), (15, 73, 16, 80)]),
    "107": ("CBZ Kitchen Studio Laboratory", "kitchen", [(5, 82, 19, 91), (20, 85, 23, 91)]),
    "107A": ("Laboratorium Support", "lab", [(21, 82, 23, 83)]),
    "108": ("CBZ Pastry Kitchen Laboratory", "kitchen", [(18, 74, 23, 80)]),
    "109": ("CBZ Kitchen Studio Laboratory", "kitchen", [(14, 93, 15, 101), (16, 93, 23, 99), (19, 100, 23, 101)]),
    "110": ("CBZ Beverages Laboratory", "kitchen", [(10, 93, 12, 98), (9, 94, 9, 98)]),
    "STORAGE_E": ("Storage", "service", [(7, 95, 7, 98)]),
    "TOILET_E": ("Toilet Timur", "toilet", [(5, 93, 5, 95)]),
    "JANITOR_E": ("Janitor", "service", [(7, 93, 8, 93)]),
    # Lantai datar di kaki tangga (±0.00)
    "STAIR_W": ("Tangga Barat", "stairwell", [(13, 3, 13, 4)]),
    "STAIR_C": ("Tangga Tengah", "stairwell", [(12, 61, 13, 61), (11, 62, 13, 62)]),
    "STAIR_E": ("Tangga Timur", "stairwell", [(12, 100, 12, 101)]),
}

# Area yang tidak bisa dilalui penghuni.
VOID_AREAS: list[Box] = [
    (7, 50, 10, 51),     # Dua lift sisi barat lobi
    (7, 58, 13, 59),     # Tiga lift sisi timur lobi
    (9, 48, 9, 48),      # Shaft di samping ruang 101
    # Ruas tangga di atas sel STAIR (bukan lantai datar)
    (8, 3, 11, 4), (12, 4, 12, 4),
    (8, 61, 10, 62),
    (8, 100, 10, 101), (11, 100, 11, 100),
    # # ASUMSI: ruang teknis yang pintunya hanya ke luar gedung tidak berpenghuni.
    (5, 3, 5, 4),        # R. Panel Utama barat
    (4, 40, 4, 41),      # LPG storage barat
    (5, 97, 5, 101),     # R. Panel + R. Panel Utama timur
    (17, 101, 17, 101),  # LPG storage timur
]

DOORS: list[Cell] = [
    # Sayap barat
    (14, 7), (5, 8), (7, 8), (10, 8),   # 113a ke koridor; 113c, 113b, 113a ke 112
    (14, 15), (14, 16),                 # 112
    (14, 27),                           # 111
    (17, 15), (17, 17), (17, 33),       # 114, 115, 115a
    (19, 41),                           # 116
    (8, 38), (10, 38),                  # Toilet barat 1 dan 2
    # Tengah
    (14, 45), (14, 46),                 # 101
    (6, 47),                            # 102 (# ASUMSI: pintu tidak digambar di denah)
    (5, 49),                            # 103
    (12, 52),                           # Ruang tanpa label
    (5, 57), (5, 60),                   # R. Panel dan R. Panel Utama tengah
    (14, 61),                           # Tangga tengah ke lobi
    # Sayap timur
    (18, 63), (19, 63),                 # Lobi ke 106
    (14, 71), (14, 72), (12, 73),       # 104 ke 106, 104 ke 105
    (14, 74),                           # 105 ke 106
    (17, 79), (17, 80),                 # 108
    (15, 81), (16, 81),                 # 106 ke 107
    (20, 83),                           # 107A
    (5, 92), (6, 93),                   # Toilet timur, janitor
    (10, 92), (11, 92), (8, 95), (8, 96),  # 110, storage
    (19, 92), (20, 92),                 # 107 ke 109
]

# Satu sel STAIR per tangga: anak tangga pertama (arah NAIK).
STAIRS: dict[str, Cell] = {
    "STAIR_W": (12, 3),
    "STAIR_C": (11, 61),
    "STAIR_E": (11, 101),
}

# room_id pintu keluar -> (nama, daftar kotak sel EXIT)
EXITS: dict[str, tuple[str, list[Box]]] = {
    "EXIT_CORRIDOR_W": ("Pintu ujung koridor barat", [(15, 2, 16, 2)]),
    "EXIT_STAIR_W": ("Pintu luar tangga barat", [(13, 2, 13, 2)]),
    "EXIT_102": ("Pintu luar selasar musholla", [(4, 48, 4, 48)]),
    # # ASUMSI: bukaan lebar tanpa simbol pintu dianggap selalu terbuka.
    "EXIT_LOBBY_N": ("Lobi sisi utara", [(4, 53, 4, 56)]),
    "EXIT_LOBBY_S": ("Entrance utama ke plaza", [(24, 44, 24, 52), (24, 54, 24, 62)]),
    "EXIT_104": ("Pintu luar 104", [(4, 71, 4, 71)]),
    "EXIT_105": ("Pintu luar 105", [(4, 74, 4, 75)]),
    "EXIT_107_N": ("Pintu utara 107", [(4, 88, 4, 89)]),
    "EXIT_107_S": ("Pintu selatan 107", [(24, 89, 24, 90)]),
    # # ASUMSI: celah dinding timur 109 adalah pintu keluar.
    "EXIT_109": ("Bukaan timur 109", [(14, 102, 15, 102)]),
    "EXIT_STAIR_E": ("Pintu luar tangga timur", [(12, 102, 12, 102)]),
}

ASSUMPTIONS: list[str] = [
    "# ASUMSI: cell_size_m = 1.0 m (dikalibrasi dari scale bar 0m-10m = 164 px pada 150 DPI).",
    "# ASUMSI: Dinding tipis menempati satu sel penuh, sehingga ruang jalan sedikit lebih sempit dari aslinya (contoh: koridor barat 3 m menjadi 2 sel). Pintu tunggal = 1 sel, pintu ganda = 2 sel.",
    "# ASUMSI: Musholla (102) diberi pintu ke selasar di sebelah timurnya karena denah tidak menggambar pintunya.",
    "# ASUMSI: Lobi terbuka ke luar di sisi utara dan selatan karena denah menggambar bukaan tanpa pintu.",
    "# ASUMSI: Celah dinding timur ruang 109 adalah pintu keluar; denah tidak menggambar daun pintunya.",
    "# ASUMSI: Sisi selatan Restaurant & Bar (106) tertutup; denah hanya menggambar garis tipis tanpa pintu.",
    "# ASUMSI: Ruang panel dan LPG yang pintunya hanya ke luar gedung ditandai VOID (tanpa penghuni).",
    "# ASUMSI: Tangga barat dan timur hanya berpintu ke luar gedung, sehingga hanya dipakai penghuni lantai atas.",
    "# ASUMSI: Tiap tangga diwakili satu sel STAIR di anak tangga pertama; ruas tangga lainnya VOID.",
    "# ASUMSI: Meja, wastafel, dan perabot lain tidak dimodelkan sebagai penghalang.",
    "# ASUMSI: Lift dan shaft ditandai VOID.",
    "# ASUMSI: Area plaza luar tidak dimasukkan ke grid; EXIT berada di batas gedung.",
    "# ASUMSI: GL dan GB dimodelkan sebagai dua graf terpisah pada MVP.",
    "# ASUMSI: Detektor api & asap aktif di semua ruangan dan koridor.",
]


def cells_in_box(box: Box) -> list[Cell]:
    """Mendaftar semua sel (baris, kolom) di dalam satu kotak."""
    row_start, col_start, row_end, col_end = box
    cells: list[Cell] = []
    for row in range(row_start, row_end + 1):
        for col in range(col_start, col_end + 1):
            cells.append((row, col))
    return cells


def build_grid(rows: int, cols: int) -> tuple[list[list[str]], list[list[str | None]], dict[str, dict[str, str]]]:
    """Menyusun cells, room_id, dan metadata rooms dari tabel di atas."""
    cells: list[list[str]] = [["VOID"] * cols for _ in range(rows)]
    room_id: list[list[str | None]] = [[None] * cols for _ in range(rows)]
    rooms: dict[str, dict[str, str]] = {}

    for row, col in cells_in_box(BUILDING_BOX):
        cells[row][col] = "WALL"

    for rid, (name, room_type, boxes) in ROOMS.items():
        rooms[rid] = {"name": name, "type": room_type}
        for box in boxes:
            for row, col in cells_in_box(box):
                cells[row][col] = "OPEN"
                room_id[row][col] = rid

    for box in VOID_AREAS:
        for row, col in cells_in_box(box):
            cells[row][col] = "VOID"

    for row, col in DOORS:
        cells[row][col] = "DOOR"

    for rid, (row, col) in STAIRS.items():
        cells[row][col] = "STAIR"
        room_id[row][col] = rid

    for rid, (name, boxes) in EXITS.items():
        rooms[rid] = {"name": name, "type": "exit"}
        for box in boxes:
            for row, col in cells_in_box(box):
                cells[row][col] = "EXIT"
                room_id[row][col] = rid

    return cells, room_id, rooms


def main() -> None:
    """Menimpa bagian grid pada gl_lt01.json; metadata sumber denah dipertahankan."""
    floor = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    floor["cells"], floor["room_id"], floor["rooms"] = build_grid(floor["rows"], floor["cols"])
    floor["assumptions"] = ASSUMPTIONS
    floor["source"]["notes"] = (
        "Digitalisasi manual lewat tools/digitize_gl_lt01.py. "
        "stairs_links diisi setelah gl_lt04 punya sel STAIR."
    )
    JSON_PATH.write_text(json.dumps(floor, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[gl_lt01] {len(ROOMS)} ruang, {len(DOORS)} sel DOOR, {len(STAIRS)} STAIR, {len(EXITS)} pintu keluar")


if __name__ == "__main__":
    main()
