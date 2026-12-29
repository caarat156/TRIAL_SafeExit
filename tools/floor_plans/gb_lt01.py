"""Tabel denah UC Tower Lantai 1 (gb_lt01), dibaca dari "GB Lantai 1.pdf".

Cara membaca tabel dan cara menulis ulang JSON ada di tools/digitize_floors.py.
Bagian Main Building yang ikut tergambar di pojok kiri atas denah tetap VOID.
"""

from __future__ import annotations

Box = tuple[int, int, int, int]
Cell = tuple[int, int]

# Badan gedung, termasuk dinding luar.
BUILDING_BOXES: list[Box] = [
    (2, 15, 7, 43),     # Genset, koridor servis, ramp
    (8, 15, 14, 37),    # Genset, ruang pompa
    (15, 8, 27, 37),    # Lift lobby, ruang panel, pompa, maintenance
    (11, 41, 19, 45),   # Pos parkir dan security (bangunan terpisah)
    (28, 8, 43, 18),    # Bangunan lama di sisi barat
    (43, 8, 46, 15),    # Tangga kebakaran barat
    (27, 18, 67, 45),   # Corepreneur, toilet, Ruang Inkubator
    (27, 45, 35, 48),   # Tangga kebakaran timur
]

# room_id -> (nama, tipe, daftar kotak sel OPEN)
ROOMS: dict[str, tuple[str, str, list[Box]]] = {
    # Lift lobby
    "LIFT_LOBBY": ("Lift Lobby", "lobby", [
        (16, 12, 23, 15), (24, 9, 27, 15), (27, 16, 27, 16), (28, 16, 28, 18),
        (29, 17, 29, 18), (30, 18, 30, 18),
    ]),
    # Area servis (-2.10)
    "GENSET": ("Gen-Set Room", "service", [(3, 16, 9, 26)]),
    "CORRIDOR_SERVICE": ("Koridor Servis", "corridor", [
        (3, 28, 7, 30), (3, 31, 7, 31), (3, 32, 6, 32), (8, 28, 13, 30), (11, 16, 12, 30),
        (13, 25, 19, 27), (20, 25, 21, 36), (22, 33, 22, 36),
    ]),
    "RAMP": ("Ramp servis ke luar", "corridor", [(3, 33, 6, 42)]),
    "ROOM_LIFT_N": ("Ruang tanpa label di utara lift", "service", [(14, 16, 15, 18)]),
    "PANEL_N": ("Ruang tanpa label di utara ruang panel", "service", [(14, 20, 15, 23)]),
    "PANEL": ("Panel Room", "service", [(17, 20, 26, 23)]),
    "ROOM_PUMP_W": ("Ruang tanpa label di barat ruang pompa", "service", [(15, 29, 18, 30)]),
    "PUMP": ("Pump Room", "service", [(8, 32, 10, 33), (11, 32, 18, 36)]),
    "MAINTENANCE": ("Maintenance Office", "office", [(23, 25, 23, 31), (24, 27, 26, 33)]),
    "MAINTENANCE_IN": ("Ruang dalam Maintenance Office", "service", [(25, 25, 26, 25)]),
    # Pos parkir dan security
    "PARKING_OPERATOR": ("Ruang Operator Parkir", "office", [(12, 42, 13, 44)]),
    "INTERROGATION": ("Ruang Interogasi", "office", [(15, 42, 15, 42)]),
    "SECURITY": ("Ruang Security", "office", [(15, 44, 16, 44), (17, 42, 18, 44)]),
    # Bangunan lama di sisi barat
    "HALL_W": ("Ruang besar tanpa label", "room", [(29, 9, 33, 15), (34, 9, 41, 12)]),
    "VESTIBULE_W": ("Ruang antara", "corridor", [(32, 17, 33, 17)]),
    "ROOM_W_S": ("Ruang tanpa label (+0.00)", "room", [(35, 14, 38, 17)]),
    "RAMP_W": ("Ramp ke teras barat", "corridor", [(40, 17, 42, 17)]),
    # Ruang utama
    "COREPRENEUR": ("Corepreneur", "hall", [
        (29, 19, 34, 24), (28, 25, 34, 32), (35, 19, 58, 37), (35, 38, 51, 44),
    ]),
    "TOKOPEDIA": ("Tokopedia", "hall", [(52, 38, 58, 44)]),
    "ESPORT": ("Rg. ESport", "room", [(28, 34, 33, 36)]),
    "INCUBATOR": ("Ruang Inkubator", "room", [(60, 19, 66, 43)]),
    # Toilet
    "TOILET_M": ("Toilet Pria", "toilet", [(28, 38, 29, 40), (30, 38, 31, 38)]),
    "TOILET_F": ("Toilet Wanita", "toilet", [(28, 42, 29, 44), (30, 44, 31, 44)]),
    "TOILET_D": ("Toilet Difabel", "toilet", [(33, 44, 34, 44)]),
    "TOILET_HALL": ("Area wastafel toilet", "corridor", [(31, 40, 34, 42)]),
    "JANITOR": ("Janitor", "service", [(33, 38, 33, 38)]),
    # Lantai datar di kaki tangga (±0.00)
    "STAIR_W": ("Fire Stair Barat", "stairwell", [(44, 14, 44, 14), (45, 11, 45, 14)]),
    "STAIR_E": ("Fire Stair Timur", "stairwell", [(33, 46, 34, 47)]),
}

# Dinding atau kolom yang berdiri di dalam kotak ROOMS.
WALLS: list[Box] = [
    (3, 19, 3, 19),      # Kolom di ruang genset
    (11, 19, 11, 19),    # Kolom di koridor servis utara
    (19, 20, 19, 20),    # Kolom di ruang panel
    (19, 27, 19, 27),    # Kolom di koridor servis
    # Kolom Corepreneur
    (35, 19, 35, 20), (35, 27, 35, 28), (35, 36, 35, 37), (35, 44, 35, 44),
    (43, 19, 43, 20), (43, 27, 43, 28), (43, 36, 43, 37), (43, 44, 43, 44),
    (51, 19, 51, 20), (51, 27, 51, 28), (51, 36, 51, 37), (51, 44, 51, 44),
]

# Area yang tidak bisa dilalui penghuni.
VOID_AREAS: list[Box] = [
    (16, 9, 22, 11),     # Tiga lift barat
    (17, 16, 25, 18),    # Empat lift timur
    (8, 34, 10, 36),     # Kolong ramp parkir di ruang pompa
    (28, 19, 28, 24),    # Tangga ke lantai 2 di dekat lift lobby
    (60, 44, 66, 44),    # Tangga ke lantai 2 di Ruang Inkubator
    (57, 38, 58, 38),    # Gudang kecil Tokopedia
    (40, 14, 41, 15),    # Undakan tanpa pintu di bangunan lama
    (44, 8, 45, 8), (28, 46, 28, 47),  # Shaft
    # Ruas tangga selain sel STAIR (bukan lantai datar)
    (44, 9, 44, 12), (45, 9, 45, 10),
    (29, 46, 31, 47), (32, 46, 32, 46),
]

DOORS: list[Cell] = [
    # Area servis
    (8, 27), (9, 27),                    # Genset
    (13, 17),                            # Ruang di utara lift
    (16, 21), (16, 22), (17, 24), (18, 24),  # Ruang panel
    (15, 28), (10, 31), (11, 31),        # Ruang barat pompa, ruang pompa
    (22, 26), (25, 26),                  # Maintenance office
    (15, 43),                            # Interogasi ke security
    # Bangunan lama
    (32, 16), (33, 16), (32, 18), (33, 18),  # Ruang besar ke ruang antara ke Corepreneur
    (39, 17),                            # Ruang +0.00 ke ramp
    # Ruang utama
    (33, 33),                            # ESport
    (59, 23), (59, 24),                  # Ruang Inkubator
    (31, 39), (31, 43), (33, 39), (33, 43),  # Toilet pria, wanita, janitor, difabel
]

# Satu sel STAIR per tangga: anak tangga pertama arah NAIK (label N di denah).
STAIRS: dict[str, Cell] = {
    "STAIR_W": (44, 13),
    "STAIR_E": (32, 47),
}

# room_id pintu keluar -> (nama, daftar kotak sel EXIT)
EXITS: dict[str, tuple[str, list[Box]]] = {
    # # ASUMSI: bukaan lebar tanpa simbol pintu dianggap selalu terbuka.
    "EXIT_LOBBY_N": ("Lift lobby ke teras utara", [(15, 12, 15, 15)]),
    "EXIT_CORE_W": ("Corepreneur ke teras barat", [(44, 18, 50, 18)]),
    "EXIT_CORE_E": ("Corepreneur ke teras timur", [(44, 45, 50, 45)]),
    "EXIT_STAIR_W": ("Pintu luar fire stair barat", [(46, 14, 46, 14)]),
    "EXIT_STAIR_E": ("Pintu luar fire stair timur", [(35, 46, 35, 46)]),
    "EXIT_RAMP_W": ("Pintu ramp ke teras barat", [(43, 17, 43, 17)]),
    "EXIT_RAMP_N": ("Ujung ramp servis", [(3, 43, 6, 43)]),
    "EXIT_SERVICE_E": ("Tangga koridor servis ke luar", [(20, 37, 21, 37)]),
    "EXIT_MAINTENANCE": ("Pintu luar maintenance office", [(24, 34, 24, 34)]),
    "EXIT_PARKING": ("Pintu luar ruang operator parkir", [(13, 41, 13, 41)]),
    "EXIT_SECURITY": ("Pintu luar ruang security", [(18, 41, 18, 41)]),
}

ASSUMPTIONS: list[str] = [
    "# ASUMSI: cell_size_m = 1.0 m (dikalibrasi dari jarak kolom B-E = 26 m = 553 px pada 150 DPI; tidak memakai teks rasio 1:110).",
    "# ASUMSI: Split-level GB Lt 1 (-2.10 m vs ±0.00 m) disederhanakan menjadi satu lantai datar (elevation = 0.0); ramp dan tangga pendek antar-elevasi menjadi sel OPEN.",
    "# ASUMSI: Dinding tipis menempati satu sel penuh. Pintu tunggal = 1 sel, pintu ganda = 2 sel.",
    "# ASUMSI: Lift lobby terbuka ke teras utara karena denah menggambar bukaan tanpa pintu.",
    "# ASUMSI: Corepreneur terbuka ke teras barat dan timur di antara kolom 3 dan 4 karena denah hanya menggambar garis tipis tanpa pintu; bentang kolom lainnya dianggap tertutup.",
    "# ASUMSI: Ruang Inkubator hanya keluar lewat pintu ke Corepreneur; tangga ke lantai 2 tidak dimodelkan.",
    "# ASUMSI: Ramp servis, tangga pendek koridor servis, dan pintu timur maintenance office menuju ke luar gedung.",
    "# ASUMSI: Pos parkir dan security adalah bangunan terpisah yang pintunya langsung ke luar.",
    "# ASUMSI: Ruang besar tanpa label di sisi barat hanya berpintu ke Corepreneur lewat ruang antara.",
    "# ASUMSI: Dinding miring di bangunan barat dibuat bertangga mengikuti sel.",
    "# ASUMSI: Tanaman pembatas Tokopedia, meja, undakan duduk, dan perabot lain tidak dimodelkan sebagai penghalang.",
    "# ASUMSI: Lift, shaft, dan gudang kecil tanpa ruang gerak ditandai VOID.",
    "# ASUMSI: Area teras dan jalan tidak dimasukkan ke grid; EXIT berada di batas gedung.",
    "# ASUMSI: GL dan GB dimodelkan sebagai dua graf terpisah pada MVP.",
    "# ASUMSI: Detektor api & asap aktif di semua ruangan dan koridor.",
]
