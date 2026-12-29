"""Tabel denah UC Tower Lantai 14 (gb_lt14), dibaca dari "GB Lantai 14.pdf".

Cara membaca tabel dan cara menulis ulang JSON ada di tools/digitize_floors.py.
"""

from __future__ import annotations

Box = tuple[int, int, int, int]
Cell = tuple[int, int]

# Badan gedung, termasuk dinding luar.
BUILDING_BOXES: list[Box] = [
    (1, 1, 9, 12),      # Lift lobby dan lift
    (10, 0, 22, 12),    # Toilet, pantry, tangga barat
    (2, 12, 43, 38),    # Ruang utama
    (10, 38, 19, 41),   # Tangga timur
]

# room_id -> (nama, tipe, daftar kotak sel OPEN)
ROOMS: dict[str, tuple[str, str, list[Box]]] = {
    # Inti barat
    "LIFT_LOBBY": ("Lift Lobby", "lobby", [(2, 5, 9, 9)]),
    "LOBBY_TOILET": ("Lobby Toilet", "lobby", [(10, 7, 12, 8), (13, 6, 16, 8), (17, 8, 18, 8), (15, 9, 18, 11)]),
    "TOILET_M": ("Toilet Pria", "toilet", [(8, 2, 11, 3), (12, 3, 12, 3), (13, 1, 13, 3), (14, 2, 14, 4)]),
    "TOILET_F": ("Toilet Wanita", "toilet", [(16, 1, 16, 4), (17, 1, 17, 5), (18, 1, 18, 6)]),
    "TOILET_D": ("Toilet Difabel", "toilet", [(11, 5, 11, 5)]),
    "SERVICE_LIFT": ("Ruang servis lift", "service", [(10, 10, 10, 11)]),
    "1430": ("Pantry", "service", [(12, 10, 13, 11)]),
    "IT": ("R. IT", "service", [(20, 10, 21, 10)]),
    # Kantor utara
    "1431": ("Kantor 1431", "office", [(3, 17, 9, 29), (10, 17, 14, 19), (10, 21, 11, 29)]),
    "1431a": ("Rg. Tamu", "office", [(9, 13, 14, 15)]),
    "1431c": ("Ruang 1431c", "office", [(6, 13, 7, 15)]),
    "1431d": ("Ruang 1431d", "office", [(3, 13, 4, 15)]),
    "1431e": ("Ruang 1431e", "office", [(13, 21, 14, 22)]),
    "1431f": ("Ruang 1431f", "office", [(13, 24, 14, 29)]),
    "1432": ("Rg. Meeting 1", "meeting", [(3, 31, 9, 37)]),
    "1433": ("Rg. Meeting 2", "meeting", [(11, 31, 14, 37)]),
    # Koridor dan ruang selatan
    "CORRIDOR_EW": ("Koridor Barat-Timur", "corridor", [(16, 13, 17, 37)]),
    "1439": ("Lounge", "lobby", [(18, 13, 25, 26)]),
    "CORRIDOR_S": ("Koridor Selatan", "corridor", [(26, 24, 41, 26)]),
    "1434": ("Ruang 1434", "room", [(19, 28, 25, 37)]),
    "1435": ("Ruang 1435", "room", [(27, 28, 33, 37)]),
    "1436": ("Ruang 1436", "room", [(35, 28, 42, 37)]),
    "1437": ("Ruang 1437", "room", [(35, 13, 42, 22)]),
    "1438": ("Ruang 1438", "room", [(27, 13, 33, 22)]),
    # Lantai datar di depan tangga (+53.40)
    "STAIR_W": ("Tangga Kebakaran Barat", "stairwell", [(20, 7, 21, 8)]),
    "STAIR_E": ("Tangga Kebakaran Timur", "stairwell", [(17, 39, 18, 40)]),
}

# Dinding atau kolom yang berdiri di dalam kotak ROOMS.
WALLS: list[Box] = [
    (18, 20, 18, 20),    # Kolom di lounge
]

# Area yang tidak bisa dilalui penghuni.
VOID_AREAS: list[Box] = [
    (2, 2, 6, 4),        # Lift L2 dan S
    (2, 10, 8, 11),      # Lift L1 dan dua lift di selatannya
    (14, 1, 14, 1), (20, 1, 21, 1), (11, 39, 11, 40),  # Shaft
    (13, 4, 13, 4),      # Janitor
    # Ruas tangga selain sel STAIR (bukan lantai datar)
    (20, 3, 20, 6), (21, 3, 21, 5),
    (12, 39, 15, 40), (16, 40, 16, 40),
]

DOORS: list[Cell] = [
    # Inti barat
    (14, 5), (17, 6), (11, 6),           # Toilet pria, wanita, difabel
    (10, 9), (13, 9),                    # Ruang servis lift, 1430
    (19, 8), (19, 10),                   # Tangga barat, R. IT
    (16, 12), (17, 12),                  # Lobby toilet ke koridor
    # Kantor utara
    (4, 16), (6, 16), (9, 16), (14, 16),  # 1431d, 1431c, 1431a ke 1431
    (15, 17), (14, 20), (14, 23),        # 1431, 1431e, 1431f
    (9, 30), (10, 31), (15, 31),         # 1431 ke 1432, 1432 ke 1433, 1433
    # Ruang selatan
    (19, 27), (27, 27), (35, 27),        # 1434, 1435, 1436
    (27, 23), (35, 23),                  # 1438, 1437
    (17, 38),                            # Tangga timur
]

# Satu sel STAIR per tangga: anak tangga pertama arah TURUN (label T di denah).
STAIRS: dict[str, Cell] = {
    "STAIR_W": (21, 6),
    "STAIR_E": (16, 39),
}

# EXIT hanya di lantai dasar.
EXITS: dict[str, tuple[str, list[Box]]] = {}

ASSUMPTIONS: list[str] = [
    "# ASUMSI: cell_size_m = 1.0 m (dikalibrasi dari jarak kolom B-E = 26 m = 959 px pada 150 DPI; tidak memakai teks rasio 1:200).",
    "# ASUMSI: Elevasi 53.4 m diambil dari label HT1 +53.40 pada denah.",
    "# ASUMSI: Dinding tipis menempati satu sel penuh. Pintu tunggal = 1 sel, pintu ganda = 2 sel.",
    "# ASUMSI: Koridor servis di sekeliling fasad beserta pintu-pintunya tidak dimodelkan sebagai jalur evakuasi.",
    "# ASUMSI: Pintu toilet difabel dipindah dari sisi selatan ke sisi timur (selisih < 2 m) agar lobby toilet tetap selebar 2 sel.",
    "# ASUMSI: Janitor, lift, dan shaft ditandai VOID.",
    "# ASUMSI: Sekat meja kerja di 1431, bilik toilet, dan perabot lain tidak dimodelkan sebagai penghalang.",
    "# ASUMSI: Lantai parkir GB Lt 2-12 tidak didigitalkan; penghubung GB Lt 14 <-> Lt 1 hanya lewat inti tangga dengan floor_span = 13 (cost_ticks = 26).",
    "# ASUMSI: EXIT hanya berada di lantai dasar (gb_lt01).",
    "# ASUMSI: Detektor api & asap aktif di semua ruangan dan koridor.",
]
