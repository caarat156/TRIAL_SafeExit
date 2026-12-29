"""UC Tower: P1–P16 (GB 2 sampai 6) dan pelat terbuka GB 7."""

from __future__ import annotations

from floor_plans.plan import Plan


def podium(level: str) -> Plan:
    # ASUMSI: setiap pasangan dek pada satu lembar PDF jadi satu grid, elevasi dek bawah.
    elevation = {"2": 1.9, "2A": 5.4, "2B": 8.4, "3": 11.4, "4": 14.4,
                 "5": 17.4, "5A": 20.4, "6": 23.4, "7": 28.4}[level]
    # B–E = 26 m. GB 2A juga menggambar potongan gedung di sebelah barat.
    if level == "2A":
        p = Plan(71, 44, elevation, (318, 185), 20.1)
    elif level in ("2", "2B"):
        p = Plan(71, 44, elevation, (114, 74), 23.32)
    else:
        p = Plan(71, 44, elevation, (111, 74 if level != "7" else 62), 23.56)
    p.ASSUMPTIONS = [
        "# ASUMSI: Dek kiri dan kanan satu tingkat simulasi. Ramp hanya menghubungkan kedua sisi dalam lembar ini.",
        "# ASUMSI: Kendaraan, garis petak, lift dan akses ke gedung lain bukan rute vertikal. Kolom menahan gerak.",
    ]
    if level == "2":
        mezzanine(p)
    else:
        if level == "7":
            p.BUILDING_BOXES.append((3, 8, 67, 41))
            p.room("HALL", "Area terbuka lantai 7", "hall", (4, 9, 66, 40))
            p.WALLS.extend((r, c, r, c) for r in (11, 19, 27, 35, 43, 51, 59)
                           for c in (12, 20, 30, 38) if c > 12 or r >= 43)
            p.ASSUMPTIONS = ["# ASUMSI: Pelat tanpa sekat di GB 7 adalah ruang terbuka di dalam batas fasad."]
        else:
            parking_decks(p, level)
        if level == "2A":
            inventory(p)
        else:
            west_core(p, level)
    p.BUILDING_BOXES.append((27, 38, 35, 41))
    p.stair("STAIR_E", "Tangga kebakaran timur", (33, 39), (34, 39, 34, 40), doors=((34, 38),))
    p.VOID_AREAS.extend([(28, 39, 32, 40), (33, 40, 33, 40)])
    p.WALLS.extend([(27, 38, 33, 38), (35, 38, 35, 40), (27, 39, 27, 40)])
    return p


def mezzanine(p: Plan) -> None:
    # Dua sumber menunjukkan mezanin yang sama, termasuk posisi ramp +1.90 / +3.90.
    p.BUILDING_BOXES.extend([(3, 8, 27, 41), (27, 12, 35, 38), (35, 25, 59, 38),
                             (59, 12, 67, 38), (43, 1, 46, 8)])
    p.room("P1", "Parkir P1", "parking", (4, 9, 13, 18), (14, 13, 26, 18), (12, 19, 18, 24))
    p.room("P2", "Parkir P2", "parking", (4, 31, 26, 40), (12, 26, 18, 30))
    p.room("RAMP_N", "Ramp utara", "corridor", (4, 19, 10, 30))
    p.room("RAMP_S", "Ramp tengah", "corridor", (20, 19, 26, 30))
    p.room("MEZZ", "Mezanin Corepreneur", "hall", (28, 13, 34, 30), (33, 31, 34, 37),
           (35, 26, 59, 37), (60, 13, 66, 37), doors=((27, 14), (27, 15), (27, 30)))
    p.room("WUDHU", "Wudhu", "service", (28, 34, 31, 35), doors=((32, 34),))
    p.room("STORE_W", "Storage barat", "service", (28, 32, 31, 32), doors=((32, 32),))
    p.room("STORE_E", "Storage timur", "service", (28, 37, 31, 37), doors=((32, 37),))
    p.stair("STAIR_W", "Tangga barat • tanpa akses mezanin", (44, 6))
    p.VOID_AREAS.extend([(44, 2, 45, 5), (29, 23, 32, 27)])
    p.ASSUMPTIONS.append("# ASUMSI: Void ke Corepreneur tidak dilalui. Tangga barat hanya menerus, tanpa pintu ke mezanin.")


def parking_decks(p: Plan, level: str) -> None:
    n = {"2A": 3, "2B": 5, "3": 7, "4": 9, "5": 11, "5A": 13, "6": 15}[level]
    p.BUILDING_BOXES.append((3, 8, 67, 41))
    p.room(f"P{n}", f"Parkir P{n}", "parking", (4, 9, 66, 18), (12, 19, 58, 24))
    p.room(f"P{n + 1}", f"Parkir P{n + 1}", "parking", (4, 31, 66, 40), (12, 26, 58, 30))
    p.room("RAMP_N", "Ramp utara", "corridor", (4, 19, 10, 30))
    p.room("RAMP_S", "Ramp selatan", "corridor", (60, 19, 66, 30))
    for r in (11, 19, 27, 35, 43, 51, 59):
        for c in (12, 20, 30, 38):
            if level != "2A" or c > 12 or r > 43:
                p.WALLS.append((r, c, r, c))
    if level == "6":
        p.room("GENSET", "Genset", "service", (5, 10, 6, 12), doors=((7, 11),))
        p.WALLS.extend([(4, 9, 7, 9), (4, 9, 4, 13), (4, 13, 7, 13), (7, 9, 7, 13)])
    if level in ("4", "5"):
        p.BUILDING_BOXES.extend([(1, 12, 3, 20), (67, 12, 69, 20)])
        p.room("BORDES_N", "Bordes utara", "service", (2, 13, 2, 19), doors=((3, 14),))
        p.room("BORDES_S", "Bordes selatan", "service", (68, 13, 68, 19), doors=((67, 14),))
    if level == "5":
        p.BUILDING_BOXES.extend([(1, 30, 3, 38), (67, 30, 69, 38)])
        p.room("BORDES_NE", "Bordes timur laut", "service", (2, 31, 2, 37), doors=((3, 36),))
        p.room("BORDES_SE", "Bordes tenggara", "service", (68, 31, 68, 37), doors=((67, 36),))


def inventory(p: Plan) -> None:
    # GB 2A: kantor HK dan gudang menempati area barat, sisi timur tetap parkir.
    p.ROOMS["P3"] = ("Parkir P3", "parking", [(4, 13, 66, 18), (12, 19, 58, 24), (47, 9, 66, 12)])
    p.BUILDING_BOXES.append((15, 1, 46, 12))
    p.VOID_AREAS.extend([(3, 8, 14, 11), (15, 2, 26, 11), (28, 8, 31, 11), (44, 2, 45, 5)])
    p.room("HK", "Kantor HK UC-4", "office", (28, 2, 31, 4), doors=((30, 5),))
    p.room("INVENTORY", "Gudang inventori", "service", (28, 6, 32, 6), (33, 2, 41, 8),
           doors=((35, 9), (42, 7)))
    p.room("AISLE", "Selasar gudang", "corridor", (32, 10, 32, 12), (33, 10, 33, 10),
           (34, 10, 43, 10), (43, 7, 43, 9))
    p.WALLS.extend([(36, 13, 42, 13), (35, 12, 35, 13), (39, 12, 39, 13), (43, 12, 43, 13)])
    p.room("WATER", "Gudang air mineral", "service", (36, 12, 38, 12), doors=((37, 11),))
    p.room("CS", "Gudang HK / CS", "service", (40, 12, 42, 12), doors=((41, 11),))
    p.stair("STAIR_W", "Tangga kebakaran barat", (44, 6), (45, 6, 45, 9), doors=((44, 8),))
    p.room("WC", "Toilet parkir", "toilet", (28, 17, 31, 21), doors=((32, 20),))
    p.WALLS.extend([(27, 16, 27, 22), (28, 16, 32, 16), (28, 22, 32, 22), (32, 17, 32, 21)])


def west_core(p: Plan, level: str) -> None:
    p.BUILDING_BOXES.append((12, 1, 38, 12))
    p.WALLS.extend([(12, 8, 12, 12), (12, 12, 29, 12), (13, 9, 15, 11), (27, 9, 27, 11), (30, 8, 30, 12), (31, 8, 38, 8)])
    p.room("LIFT_LOBBY", "Lift lobby", "lobby", (13, 2, 15, 8), (16, 5, 26, 8))
    p.VOID_AREAS.extend([(16, 2, 23, 4), (16, 9, 26, 11), (36, 2, 37, 5)])
    p.room("LOBBY", "Lobi dan akses parkir", "lobby", (28, 6, 34, 7), (28, 8, 29, 11),
           doors=((27, 6), (27, 7), (29, 12)))
    p.stair("STAIR_W", "Tangga kebakaran barat", (37, 6), (36, 6, 36, 7), doors=((35, 7),))
    if level in ("3", "5A"):
        p.room("VESTIBULE", "Selasar tangga", "corridor", (28, 2, 34, 5))
    else:
        p.room("WC_M", "Toilet pria", "toilet", (28, 2, 30, 4), doors=((29, 5),))
        p.room("WC_F", "Toilet wanita", "toilet", (32, 2, 34, 4), doors=((33, 5),))
    if level == "2B":
        p.BUILDING_BOXES.append((39, 1, 46, 8))
        p.room("STORE", "Storage", "service", (39, 2, 42, 5), doors=((40, 6),))
        p.room("DESCENT", "Bordes tangga bawah", "stairwell", (38, 7, 45, 7), (44, 4, 45, 6))
        p.ROOMS["STAIR_W"][2].append((37, 7, 37, 7))
        p.UP_LANDINGS["STAIR_W"] = p.STAIRS["STAIR_W"]
        p.STAIRS["STAIR_W"] = (44, 6)
        p.ASSUMPTIONS.append(
            "# ASUMSI: Di GB 2B tangga barat bergeser. Bordes dari GB 3 terhubung ke tangga "
            "turun menuju GB 2A lewat selasar di samping storage."
        )
    if level == "7":
        p.room("WC_D", "Toilet difabel", "toilet", (25, 3, 26, 3), doors=((25, 4),))
