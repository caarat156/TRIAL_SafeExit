"""GL 2, 2A, 3, 5, 6, 7. Inti utara tetap, sayap dan sekat dibaca per PDF GL."""

from __future__ import annotations

from floor_plans.plan import Plan


def main_floor(level: str) -> Plan:
    # ASUMSI: 1 m/sel, acuan sumbu kolom dan batang ukur 10 m seperti GL 4.
    elevation, origin = {
        "2": (4, (48, 76)), "2A": (8, (35, 72)), "3": (12, (13, 73)),
        "5": (20, (35, 76)), "6": (24, (33, 83)), "7": (28, (35, 78)),
    }[level]
    p = Plan(68, 104, elevation, origin, 16.40)
    p.BUILDING_BOXES = [(2, 2, 22, 102), (16, 1, 23, 22), (16, 83, 23, 102)]
    p.room("CORRIDOR_MAIN", "Koridor utama", "corridor", (13, 4, 15, 101))
    p.room("HALL_LIFT", "Hall lift", "lobby", (3, 52, 12, 56), (4, 50, 4, 51), (9, 50, 9, 51))
    p.room("TOILET_F", "Toilet wanita", "toilet", (3, 43, 5, 48), doors=((4, 49),))
    p.room("TOILET_M", "Toilet pria", "toilet", (7, 43, 9, 48), doors=((9, 49),))
    p.room("WC_W", "Toilet kecil barat", "toilet", (11, 43, 11, 44), doors=((12, 44),))
    p.room("WC_E", "Toilet kecil timur", "toilet", (11, 46, 11, 48), doors=((12, 48),))
    p.VOID_AREAS = [(5, 50, 8, 51), (5, 58, 11, 59), (3, 57, 3, 58)]
    for side, name, col, landing in (("W", "Barat", 3, 4), ("C", "Tengah", 61, 62), ("E", "Timur", 100, 100)):
        p.stair("STAIR_" + side, "Tangga " + name, (10, landing), (11, col, 11, col + 1),
                doors=((12, col if side != "W" else landing),))
        p.VOID_AREAS.append((5, col, 9, col + 1))
    p.ASSUMPTIONS = [
        "# ASUMSI: Inti lift dan tangga utara mengikuti modul GL 4. Lift, shaft dan balkon tidak dilalui.",
        "# ASUMSI: Bukaan dibulatkan ke sel 1 m. Sekat meja, perabot, dan bilik toilet diabaikan.",
        "# ASUMSI: Tidak ada perpindahan gedung melalui bukaan timur.",
    ]
    if level in ("2", "2A"):
        # Teras yang diberi tanda silang di tengah adalah lubang atrium.
        p.room("HALL", "Selasar atrium", "lobby", (16, 44, 18, 63), (19, 44, 21, 46), (19, 61, 21, 62))
        p.VOID_AREAS.append((19, 47, 22, 60))
        p.BUILDING_BOXES.append((61, 60, 64, 65))
        p.stair("STAIR_S", "Tangga luar selatan", (62, 63))
        p.ASSUMPTIONS.append("# ASUMSI: Tangga selatan melewati plaza tanpa pintu ke deret ruang lantai ini.")
    else:
        end = 52 if level == "7" else 62
        p.BUILDING_BOXES.append((23, 42, end + 1, 63))
        p.room("CORRIDOR_S", "Koridor sayap selatan", "corridor", (16, 54, end, 56))
        if level != "7":
            p.stair("STAIR_S", "Tangga selatan", (62, 63), (61, 58, 62, 62), doors=((61, 57),))
    layouts = {"2": library, "2A": offices, "3": medical, "5": informatics, "6": psychology, "7": auditorium}
    layouts[level](p)
    return p


def library(p: Plan) -> None:
    # GL Lantai 2, Library & Student Lounge. Tidak ada koridor menerus di sisi barat.
    p.ROOMS["CORRIDOR_MAIN"] = ("Koridor timur", "corridor", [(13, 44, 15, 101)])
    p.room("222", "Library • koleksi", "library", (3, 13, 11, 25), (7, 6, 11, 12), (8, 26, 11, 31),
           doors=((12, 11), (12, 12)))
    p.room("223", "Koleksi FK", "library", (3, 6, 5, 11), doors=((6, 10),))
    p.room("222A", "Audio visual", "library", (3, 27, 6, 31), doors=((5, 26),))
    p.room("221", "Live Action Laboratory", "lab", (3, 33, 11, 41), doors=((12, 38),))
    p.room("224", "Library lounge", "lobby", (13, 3, 22, 14), (13, 15, 18, 21), doors=((14, 22),))
    p.room("225", "Pengolahan", "office", (20, 16, 22, 21), doors=((19, 17),))
    p.room("226", "Student lounge", "lobby", (13, 23, 21, 36), (13, 37, 16, 42), doors=((14, 43),))
    p.room("226A", "Bursa Efek", "room", (18, 38, 21, 41), doors=((19, 37),))
    for n, title, r in [("201C", "Tax Center", 3), ("201B", "SRB", 6), ("201A", "SC", 9)]:
        p.room(n, title, "office", (r, 64, r + 1, 67), doors=((r, 68),))
    p.room("202", "Student lounge", "lobby", (3, 69, 11, 84), (12, 70, 12, 77))
    p.room("203", "BAA", "office", (3, 86, 11, 94), doors=((12, 89),))
    p.room("203A", "Produksi", "office", (3, 96, 5, 98), doors=((4, 95),))
    p.room("203B", "Arsip BAA", "service", (7, 96, 11, 98), doors=((9, 95),))
    p.room("208", "Gudang BMA", "service", (19, 64, 21, 66), doors=((20, 63),))
    p.room("201", "Meeting", "meeting", (17, 68, 21, 71), doors=((16, 69),))
    p.room("207", "BMA", "office", (17, 73, 21, 74), (20, 75, 21, 79), doors=((16, 74),))
    p.room("206", "Konseling BMA", "office", (17, 76, 18, 79), doors=((19, 77),))
    p.room("205", "MNA", "office", (17, 81, 21, 98), doors=((16, 82),))
    p.room("204", "Gudang MNA", "service", (17, 100, 22, 101), doors=((20, 99),))
    p.ASSUMPTIONS.append("# ASUMSI: Akses lounge ke atrium di samping tangga internal dibulatkan menjadi satu pintu.")


def offices(p: Plan) -> None:
    for key, title, left, right, door in [
        ("230", "FK", 6, 11, 11), ("229", "Kelas", 13, 21, 13), ("228", "Kelas", 23, 31, 31),
        ("227", "Kelas", 33, 41, 33), ("210", "HCM", 64, 72, 72), ("211", "UC Online", 74, 81, 74),
        ("212", "Directors", 83, 87, 86), ("214", "EBO", 93, 98, 93),
    ]:
        p.room(key, title, "classroom" if title == "Kelas" else "office",
               (3, left, 11, right), doors=((12, door),))
    p.ROOMS["212"][2].append((3, 88, 5, 91))
    p.room("213", "Meeting", "meeting", (7, 89, 11, 91), doors=((12, 91),))
    for key, title, left, right, door in [
        ("231", "FK", 2, 11, 11), ("232", "Meeting", 13, 21, 13), ("234", "Dosen FK", 23, 31, 31),
        ("235", "Dosen FK", 33, 42, 33), ("220", "Audio-visual", 65, 68, 68),
        ("219", "University Development Center", 70, 73, 73), ("218", "QA", 75, 79, 75),
        ("217", "NNP", 81, 87, 87), ("216", "University Office", 89, 91, 91),
        ("215", "University Meeting", 93, 101, 93),
    ]:
        p.room(key, title, "meeting" if "Meeting" in title else "office",
               (17, left, 21, right), doors=((16, door),))


def medical(p: Plan) -> None:
    # Dua baris bilik keterampilan dipisahkan selasar kecil dan akses ke koridor.
    p.room("LAB_HALL", "Selasar laboratorium medik", "corridor", (7, 6, 7, 41), (8, 6, 12, 6),
           (8, 26, 12, 26))
    for i, suffix in enumerate("GHIJKL"):
        c = 6 + 3 * i
        p.room("324" + suffix, "Keterampilan medik", "lab", (3, c, 5, c + 1), doors=((6, c),))
    for i, suffix in enumerate("FEDCBA"):
        c = 8 + 3 * i
        p.room("324" + suffix, "Keterampilan medik", "lab", (9, c, 11, c + 1), doors=((8, c),))
    for key, a, b in [("321E", 25, 28), ("321D", 30, 33), ("321C", 35, 38), ("323", 40, 41)]:
        p.room(key, "Keterampilan medik" if key != "323" else "Gudang", "lab", (3, a, 5, b), doors=((6, a),))
    for key, a, b in [("321A", 28, 31), ("321B", 33, 36), ("322", 38, 41)]:
        p.room(key, "Ruang tutor" if key != "322" else "Penguji dan kendali",
               "room", (9, a, 11, b), doors=((8, a),))
    for key, left, right in [("311", 64, 72), ("312", 74, 81), ("313", 83, 91)]:
        p.room(key, "Laboratorium komputer", "lab", (3, left, 11, right), doors=((12, right - 2),))
    p.room("314", "Server", "service", (3, 93, 11, 98), doors=((12, 94),))
    for key, title, left, right in [
        ("325", "Gudang manekin", 2, 21), ("326", "Gudang penyimpanan", 23, 27),
        ("327", "Belajar manekin", 29, 31), ("328", "Wakil dekan 1", 33, 35),
        ("329", "Wakil dekan 2", 37, 38), ("330", "Dekan", 40, 42), ("WD3", "Wakil dekan 3", 44, 45),
        ("331", "Academic Support", 47, 52), ("301", "Academic Support", 58, 62),
        ("320", "HOD MDP", 64, 66), ("319", "Wakil dekan 3", 68, 70), ("318", "Wakil dekan 2", 72, 73),
        ("317", "Lounge IMT", 75, 81), ("316", "Laboratorium", 83, 91),
        ("LAB", "Kepala lab", 93, 94), ("315", "Lab komputer", 96, 101),
    ]:
        p.room(key, title, "room", (17, left, 21, right), doors=((16, (left + right) // 2),))
    for key, title, top, end in [
        ("310", "Dosen MED", 23, 31), ("309", "Kelas", 33, 41), ("308", "Kelas", 43, 51),
        ("307", "Briefing dan karantina", 53, 62),
    ]:
        p.room(key, title, "classroom", (top, 43, end, 52), doors=((top + 1, 53),))
    for key, title, top, end in [("302-303", "Dosen MDP", 23, 36), ("304-305", "Dosen MED", 38, 51),
                                 ("306", "Meeting", 53, 59)]:
        p.room(key, title, "office", (top, 58, end, 62), doors=((top + 1, 57),))


def informatics(p: Plan) -> None:
    for key, left, right, door in [("516-517", 6, 27, 12), ("515", 29, 41, 29),
                                   ("507", 64, 76, 76), ("508", 78, 91, 78), ("509", 93, 98, 96)]:
        p.room(key, "Mini theater" if key == "509" else "Kelas", "classroom",
               (3, left, 11, right), doors=((12, door),))
    for key, title, a, b, door in [
        ("518", "Kelas", 2, 22, 12), ("519", "Kelas", 24, 41, 24),
        ("501", "Academic Support", 58, 62, 59), ("513", "Lounge", 64, 71, 66),
        ("512", "Meeting", 73, 77, 77), ("511", "Meeting", 79, 81, 79), ("510", "Lounge", 83, 101, 88),
    ]:
        p.room(key, title, "room", (17, a, 21, b), doors=((16, door),))
    for key, top, bottom, door in [("506", 17, 31, 30), ("505", 33, 50, 42), ("504", 52, 62, 52)]:
        p.room(key, "Kelas", "classroom", (top, 43, bottom, 52), doors=((door, 53), (door + 1, 53)))
    p.room("503", "Dosen FTI", "office", (33, 58, 59, 62), (23, 62, 32, 62),
           doors=((33, 57), (58, 57)))
    for n, name, r in [("502A", "HOD IMT", 23), ("502B", "Dekan FTI", 26), ("502C", "HOD ISB", 29)]:
        p.room(n, name, "office", (r, 58, r + 1, 60), doors=((r, 61),))


def psychology(p: Plan) -> None:
    for key, title, left, right, door in [
        ("619", "Storage", 6, 11, 11), ("618", "Kelas", 13, 21, 13), ("617", "Kelas", 23, 31, 31),
        ("616", "Kelas", 33, 41, 33), ("608", "Kelas", 64, 72, 71), ("609", "Kelas", 74, 81, 74),
        ("610-611", "TLC", 83, 91, 90), ("TLC_IN", "Ruang dalam TLC", 93, 98, 93),
    ]:
        p.room(key, title, "room", (3, left, 11, right), doors=((12, door),))
    for key, title, left, right, door in [
        ("620", "Kelas", 2, 11, 11), ("621", "Kelas", 13, 21, 13), ("622", "Kelas", 23, 31, 31),
        ("623", "Kelas", 33, 41, 41), ("625", "Meeting", 43, 46, 44), ("601", "AS", 58, 60, 59),
        ("615B", "Kaprodi", 62, 63, 62), ("615A", "Dekan", 65, 67, 66), ("614", "Dosen PSY", 69, 81, 81),
        ("613", "Kelas", 83, 91, 83), ("612", "UKM", 93, 101, 93),
    ]:
        p.room(key, title, "room", (17, left, 21, right), doors=((16, door),))
    p.room("PSY", "Lab PSY", "lab", (17, 48, 18, 52), doors=((17, 53),))
    p.room("626", "Lab PSY", "lab", (20, 48, 21, 52), doors=((21, 53),))
    for key, title, top, bottom, door in [("607-627", "LPPM", 23, 41, 31),
                                          ("606", "Kelas", 43, 51, 50), ("605", "Psikotes UC PSC", 53, 62, 53)]:
        p.room(key, title, "room", (top, 43, bottom, 52), doors=((door, 53), (door + 1, 53)))
    for key, title, top, bottom in [("615C", "Ruang tamu dan gudang", 23, 25), ("602A", "Monitor", 27, 28),
                                    ("602", "Lab PSY", 30, 40), ("603", "Lab PSY", 42, 50),
                                    ("604", "UC-PSC", 52, 59)]:
        p.room(key, title, "lab", (top, 58, bottom, 62), doors=((top, 57),))


def auditorium(p: Plan) -> None:
    p.room("713", "Teater dan ruang penguji", "hall", (3, 6, 11, 31),
           doors=((12, 13), (12, 14), (12, 23), (12, 24)))
    p.room("712", "Depo manekin dan alat", "service", (3, 33, 11, 41), doors=((12, 33),))
    p.room("707", "Kelas", "classroom", (3, 64, 11, 69), doors=((12, 65),))
    p.room("708", "Gudang", "service", (3, 71, 7, 78), doors=((6, 70),))
    p.room("709", "Ruang 709", "room", (9, 72, 13, 78), doors=((13, 71),))
    p.room("710", "Storage audit", "service", (18, 72, 21, 78), doors=((19, 71),))
    p.ROOMS["CORRIDOR_MAIN"] = ("Prefunction", "lobby", [(13, 4, 15, 70), (16, 43, 21, 52), (16, 58, 21, 70)])
    p.room("711", "Auditorium • panggung dan tribun", "hall", (3, 80, 21, 96), (3, 97, 12, 98), (13, 97, 15, 101),
           (16, 97, 16, 97), (15, 72, 16, 79), doors=((15, 71), (16, 71)))
    p.room("CHANGING", "Changing room", "service", (17, 98, 21, 101), doors=((16, 99),))
    p.WALLS.extend([(16, 98, 16, 101), (17, 97, 21, 97)])
    for i, suffix in enumerate("ABCDEFGHIJKL"):
        start = 3 + i * 40 // 12
        end = 3 + (i + 1) * 40 // 12 - 2
        p.room("714" + suffix, f"Tutor {i + 1}", "classroom", (17, start, 21, end), doors=((16, end),))
    p.room("705-706", "Metrodata dan briefing", "classroom", (23, 43, 41, 52), doors=((31, 53), (32, 53)))
    p.room("704", "Kelas", "classroom", (43, 43, 51, 52), doors=((43, 53),))
    for key, name, r in [("701A", "Tutor 10", 23), ("701B", "Tutor 11", 26), ("701C", "Tutor 12", 29)]:
        p.room(key, name, "classroom", (r, 58, r + 1, 62), doors=((r, 57),))
    p.room("702-703", "Gudang alat FK", "service", (32, 58, 51, 62), doors=((40, 57),))
    p.ASSUMPTIONS.append("# ASUMSI: Tidak ada akses ke tangga selatan dari GL 7. Panggung dan tribun satu area.")
