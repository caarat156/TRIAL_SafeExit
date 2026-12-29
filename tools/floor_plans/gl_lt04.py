"""Tabel denah Main Building Lantai 4 (gl_lt04), dibaca dari "GL Lantai 4.pdf".

Cara membaca tabel dan cara menulis ulang JSON ada di tools/digitize_floors.py.
"""

from __future__ import annotations

Box = tuple[int, int, int, int]
Cell = tuple[int, int]

# Badan gedung, termasuk dinding luar.
BUILDING_BOXES: list[Box] = [
    (2, 2, 12, 102),    # Deret ruang utara
    (13, 3, 15, 102),   # Koridor utama
    (16, 1, 23, 22),    # 422 dan 423 (lebih menjorok ke selatan)
    (16, 23, 22, 102),  # Deret ruang selatan
    (23, 83, 23, 102),  # 413 timur dan 412 (lebih menjorok ke selatan)
    (23, 42, 63, 63),   # Sayap selatan
]

# room_id -> (nama, tipe, daftar kotak sel OPEN)
ROOMS: dict[str, tuple[str, str, list[Box]]] = {
    # Koridor
    "CORRIDOR_MAIN": ("Koridor Utama", "corridor", [(13, 4, 15, 101)]),
    "CORRIDOR_S": ("Koridor Sayap Selatan", "corridor", [(16, 54, 62, 56)]),
    "HALL_LIFT": ("Hall Lift", "lobby", [(3, 52, 12, 56)]),
    "VESTIBULE_LIFT_W": ("Selasar toilet wanita", "corridor", [(4, 50, 4, 51)]),
    "VESTIBULE_TOILET_M": ("Selasar toilet pria", "corridor", [(9, 50, 9, 51)]),
    "VESTIBULE_PANTRY": ("Selasar pantry", "corridor", [(4, 57, 4, 58)]),
    # Deret utara
    "PANEL_W": ("R. Panel Barat", "service", [(3, 3, 3, 4)]),
    "421": ("Lab. Sensori", "lab", [(3, 6, 11, 10)]),
    "420": ("Lab. Penelitian", "lab", [(3, 12, 11, 22)]),
    "418": ("R. Steril & Autoclave", "lab", [(3, 24, 4, 25)]),
    "419": ("R. Laboran", "lab", [(6, 24, 7, 25)]),
    "419a": ("R. Penyimpanan", "service", [(9, 24, 11, 25)]),
    "417": ("Lab. Penelitian", "lab", [(3, 27, 11, 41)]),
    "TOILET_F": ("Toilet Wanita", "toilet", [(3, 43, 5, 48)]),
    "TOILET_M": ("Toilet Pria", "toilet", [(7, 43, 9, 48)]),
    "TOILET_S1": ("Toilet Kecil 1", "toilet", [(11, 43, 11, 44)]),
    "TOILET_S2": ("Toilet Kecil 2", "toilet", [(11, 46, 11, 48)]),
    "SERVICE_LIFT_W": ("Ruang servis lift barat", "service", [(11, 50, 11, 50)]),
    "PANTRY": ("Pantry", "service", [(3, 60, 4, 62)]),
    "408": ("FA", "office", [(3, 64, 11, 72)]),
    "409_FA": ("Pantry & Gudang FA", "service", [(3, 74, 6, 81)]),
    "409_PM": ("Pantry & Gudang PM", "service", [(8, 74, 11, 81), (8, 82, 9, 82)]),
    "410": ("PM", "office", [(3, 83, 11, 91)]),
    "411": ("ICT", "office", [(3, 93, 11, 98)]),
    "ME_E": ("R. M/E Timur", "service", [(3, 100, 3, 100)]),
    # Deret selatan
    "422": ("Kelas", "classroom", [(17, 2, 22, 12)]),
    "423": ("Kelas", "classroom", [(17, 14, 22, 22)]),
    "424": ("Storage Alat FTP", "service", [(17, 24, 21, 26)]),
    "425": ("Rg. Dosen FTP", "office", [(17, 28, 18, 37), (19, 28, 19, 41), (20, 28, 21, 49)]),
    "425b": ("R. Kaprogdi FTP", "office", [(17, 39, 17, 41)]),
    "425a": ("R. Dekan FTP", "office", [(17, 43, 18, 46)]),
    "407": ("Academic Support FTO", "office", [(17, 48, 18, 52), (19, 51, 21, 52)]),
    "401": ("Academic Support CB / HTB", "office", [(17, 58, 18, 62), (19, 58, 21, 59)]),
    "401_IN": ("Ruang dalam 401", "office", [(20, 61, 21, 62)]),
    "416": ("Rg. Kaprogdi CB / HTB", "office", [(17, 64, 19, 65)]),
    "415": ("Rg. Kaprogdi CB / HTB", "office", [(17, 67, 19, 68)]),
    "414": ("Rg. Kaprogdi CB / HTB", "office", [(17, 70, 19, 71)]),
    "PASSAGE_KAPROGDI": ("Selasar Rg. Kaprogdi", "corridor", [(21, 63, 21, 71)]),
    "413": ("R. Dosen CBZ", "office", [(17, 73, 21, 91), (22, 84, 22, 91)]),
    "412": ("ICT", "office", [(17, 93, 22, 101)]),
    # Sayap selatan
    "406": ("Kelas", "classroom", [(23, 43, 31, 52)]),
    "405B": ("Kelas", "classroom", [(33, 43, 41, 52)]),
    "404-405A": ("Lab. HTB", "lab", [(43, 43, 62, 52)]),
    "402": ("R. Dosen HTB", "office", [(23, 58, 34, 62)]),
    "403": ("Kantor 403", "office", [(36, 58, 59, 62)]),
    # Lantai datar di depan tangga (+16.00)
    "STAIR_W": ("Tangga Barat", "stairwell", [(11, 3, 11, 4)]),
    "STAIR_C": ("Tangga Tengah", "stairwell", [(11, 61, 11, 62)]),
    "STAIR_E": ("Tangga Timur", "stairwell", [(11, 100, 11, 101)]),
    "STAIR_S": ("Tangga Selatan", "stairwell", [(61, 58, 62, 62)]),
}

# Dinding atau kolom yang berdiri di dalam kotak ROOMS.
WALLS: list[Box] = [
    (22, 2, 22, 2),      # Kolom di 422
    (22, 22, 22, 22),    # Kolom di 423
    (22, 99, 22, 99),    # Kolom di 412
]

# Area yang tidak bisa dilalui penghuni.
VOID_AREAS: list[Box] = [
    (5, 50, 8, 51),      # Dua lift barat
    (5, 58, 11, 59),     # Tiga lift timur
    (5, 3, 5, 4), (5, 61, 5, 62), (5, 100, 5, 101), (3, 101, 3, 101),  # Shaft
    (7, 48, 8, 48),      # Shaft toilet pria
    (3, 27, 3, 28),      # Lemari tabung gas di 417
    (3, 50, 3, 51), (3, 57, 3, 58),  # Ruang servis kecil (lebar < 1 m) di samping lift
    # Ruas tangga selain sel STAIR (bukan lantai datar)
    (6, 3, 9, 4), (10, 3, 10, 3),
    (6, 61, 9, 62), (10, 61, 10, 61),
    (6, 100, 9, 101), (10, 101, 10, 101),
]

DOORS: list[Cell] = [
    # Deret utara
    (3, 5),                              # Panel barat ke 421
    (12, 4),                             # Tangga barat
    (12, 6), (12, 13), (12, 14),         # 421, 420
    (4, 23), (4, 26), (6, 23), (6, 26),  # 418 dan 419 ke 420 dan 417
    (11, 23), (11, 26),                  # 419a ke 420 dan 417
    (12, 33), (12, 34),                  # 417
    (4, 49), (9, 49), (10, 50),          # Toilet wanita, toilet pria, ruang servis lift
    (12, 44), (12, 48),                  # Toilet kecil 1 dan 2
    (4, 59), (12, 61),                   # Pantry, tangga tengah
    (12, 71), (12, 72), (4, 73),         # 408, 408 ke 409 FA
    (7, 74), (12, 80), (12, 81),         # 409 FA ke 409 PM, 409 PM
    (12, 90), (12, 91), (12, 93),        # 410, 411
    (3, 99), (12, 100),                  # M/E timur, tangga timur
    # Deret selatan
    (16, 12), (16, 14), (16, 26),        # 422, 423, 424
    (19, 27), (16, 32),                  # 424 ke 425, 425
    (18, 41), (19, 43), (19, 48),        # 425b, 425a, 407 ke 425
    (21, 53), (21, 57), (21, 60),        # 407, 401, ruang dalam 401
    (20, 65), (20, 68), (20, 71),        # 416, 415, 414
    (21, 72), (16, 82), (16, 83), (16, 93),  # Selasar kaprogdi ke 413, 413, 412
    # Sayap selatan
    (30, 53), (31, 53), (33, 53), (34, 53),  # 406, 405B
    (51, 53), (52, 53), (53, 53), (54, 53),  # 404-405A
    (23, 57), (22, 62), (35, 60), (46, 57),  # 402, 401 ke 402, 402 ke 403, 403
    (61, 57),                            # Tangga selatan
]

# Satu sel STAIR per tangga: anak tangga pertama arah TURUN.
STAIRS: dict[str, Cell] = {
    "STAIR_W": (10, 4),
    "STAIR_C": (10, 62),
    # # ASUMSI: denah tidak menulis N/T di tangga timur; sisi barat dianggap arah turun.
    "STAIR_E": (10, 100),
    "STAIR_S": (62, 63),
}

# EXIT hanya di lantai dasar.
EXITS: dict[str, tuple[str, list[Box]]] = {}

ASSUMPTIONS: list[str] = [
    "# ASUMSI: cell_size_m = 1.0 m (dikalibrasi dari scale bar 0m-10m = 164 px pada 150 DPI).",
    "# ASUMSI: Elevasi 16.0 m diambil dari label M/E +16.00 pada denah.",
    "# ASUMSI: Dinding tipis menempati satu sel penuh. Pintu tunggal = 1 sel, pintu ganda = 2 sel.",
    "# ASUMSI: Pintu ganda di ujung timur koridor utama menuju ke luar gedung, jadi tidak dimodelkan sebagai jalur keluar.",
    "# ASUMSI: Pintu balkon barat dan dua pintu ke rangka fasad (dekat 425 dan 416) tidak dimodelkan karena bukan jalur keluar.",
    "# ASUMSI: Tangga timur tidak berlabel N/T; sisi baratnya dianggap arah turun.",
    "# ASUMSI: Tangga selatan (di luar gedung) turun sampai plaza Lantai 1.",
    "# ASUMSI: Ruang 401 terbuka ke selasar 414-416 karena denah tidak menggambar dinding di antaranya.",
    "# ASUMSI: Bukaan antara 409 PM dan 410 tidak berpintu.",
    "# ASUMSI: Sekat bilik (421, 402, 413, 425), meja, dan perabot lain tidak dimodelkan sebagai penghalang.",
    "# ASUMSI: Lift, shaft, balkon, dan ruang servis selebar kurang dari 1 m ditandai VOID.",
    "# ASUMSI: Lift barat dan selasar toilet pria digeser 1 sel ke utara agar toilet kecil dan ruang servis di selatannya muat.",
    "# ASUMSI: Stair core bridge GL Lt 4 <-> Lt 1 memakai floor_span = 3 (cost_ticks = 6).",
    "# ASUMSI: EXIT hanya berada di lantai dasar (gl_lt01).",
    "# ASUMSI: Detektor api & asap aktif di semua ruangan dan koridor.",
]
