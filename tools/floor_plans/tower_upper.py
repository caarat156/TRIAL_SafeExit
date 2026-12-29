"""UC Tower: ruang dan pintu di atas podium, berskala menurut kolom B–E (26 m)."""

from __future__ import annotations

from floor_plans import gb_lt14
from floor_plans.plan import Plan


def upper_floor(level: int) -> Plan:
    # ASUMSI: beberapa gambar menyalin elevasi lantai lain. Gunakan interval 4 m
    # antar denah di atas GB 8 dan tanpa pelat tambahan antara 12 dan 14.
    elevation = 33.4 + 4 * (level - 8 - (level > 12))
    if level == 8:
        p = Plan(47, 45, elevation, (105, 469), 23.5)
    elif level <= 12:
        p = Plan(47, 45, elevation, (124 if level == 12 else 214, 707), 30.55)
    elif level <= 18:
        p = Plan(51, 45, elevation, (50, 370 if level == 18 else 290), 36.88)
    else:
        origin, scale = {19: ((0, 63), 30.5), 20: ((226, 8), 26.7), 21: ((258, 14), 26.7)}[level]
        p = Plan(47, 45, elevation, origin, scale)
    # Modul lift, dua tangga, toilet dan shaft berulang di tiap gambar.
    p.BUILDING_BOXES = gb_lt14.BUILDING_BOXES.copy()
    p.VOID_AREAS = gb_lt14.VOID_AREAS.copy()
    p.STAIRS = gb_lt14.STAIRS.copy()
    for rid in ("LIFT_LOBBY", "LOBBY_TOILET", "TOILET_M", "TOILET_F", "TOILET_D",
                "SERVICE_LIFT", "IT", "STAIR_W", "STAIR_E"):
        p.ROOMS[rid] = gb_lt14.ROOMS[rid]
    p.DOORS = [(14, 5), (17, 6), (11, 6), (10, 9), (19, 8), (19, 10), (16, 12), (17, 12), (17, 38)]
    service = {18: "Printing", 19: "Ruang arsip", 20: "Ruang servis", 21: "Pantry"}
    if level != 21:
        p.room(f"{level}30" if level in (15, 16, 17, 18) else "SERVICE",
               service.get(level, "Pantry" if level >= 15 else "Ruang servis"),
               "service", (12, 10, 13, 11), doors=((13, 9),))
    p.ASSUMPTIONS = [
        "# ASUMSI: Inti tangga, lift dan toilet dinormalisasi terhadap modul GB 14. Lift dan shaft tidak dilalui.",
        "# ASUMSI: Elevasi di atas lantai 8 mengikuti urutan denah dengan beda 4 m, tanpa pelat lantai 13.",
        "# ASUMSI: Koridor perawatan fasad bukan jalur keluar. Perabot dan sekat rendah tidak menghalangi gerak.",
    ]
    if level in (9, 10, 11):
        classrooms(p, level)
    else:
        layouts = {8: ibm, 12: media, 15: theater, 16: design, 17: final_studios,
                   18: textile, 19: vcd, 20: faculty, 21: psychology}
        layouts[level](p)
    return p


def crossing(p: Plan, top: int = 16) -> None:
    p.room("EW", "Koridor barat–timur", "corridor", (top, 13, 17, 37))


def ibm(p: Plan) -> None:
    crossing(p)
    p.room("831", "Dosen IBM", "office", (3, 17, 11, 37), (12, 17, 14, 19), (12, 31, 14, 37),
           doors=((15, 17), (15, 31)))
    p.room("ADMIN", "Admin support", "office", (13, 21, 14, 29), doors=((12, 25),))
    for i, r in enumerate((3, 6, 9, 12, 14)):
        last = (4, 7, 10, 12, 14)[i]
        p.room(f"KAP_{5-i}", f"Kaprodi {5-i}", "office", (r, 13, last, 15), doors=((r, 16),))
    p.room("837", "Lounge", "lobby", (18, 13, 24, 26), (25, 17, 34, 26), (35, 13, 42, 26))
    for key, top in [("836a", 26), ("836b", 31)]:
        p.room(key, "Meeting kecil", "meeting", (top, 13, top + 2, 15), doors=((top + 1, 16),))
    p.room("834", "Dosen", "office", (19, 28, 33, 33), (28, 34, 33, 37), doors=((27, 27),))
    for i, r in enumerate((19, 22, 25)):
        p.room(f"E{i}", f"Kaprodi timur {i + 1}", "office", (r, 35, r + 1, 37), doors=((r, 34),))
    p.room("836", "Meeting", "meeting", (35, 28, 42, 37), doors=((35, 27),))


def classrooms(p: Plan, level: int) -> None:
    crossing(p)
    if level == 9:
        p.room("931", "Teater", "hall", (3, 13, 14, 37), doors=((15, 13), (15, 36)))
    elif level == 10:
        p.room("1031", "Lab akuntansi", "lab", (3, 13, 14, 19), doors=((15, 19),))
        p.room("1032", "Lab simulasi bisnis", "lab", (3, 21, 14, 37), doors=((15, 29), (15, 31)))
    else:
        for suffix, left, right, door in [(31, 13, 19, 19), (32, 21, 29, 29), (33, 31, 37, 31)]:
            p.room(f"{level}{suffix}", "Kelas", "classroom", (3, left, 14, right), doors=((15, door),))
    south_classes(p, level)


def south_classes(p: Plan, level: int, lounge: bool = False) -> None:
    p.room("SOUTH", "Koridor selatan", "corridor", (18, 24, 41, 26))
    for i, top in enumerate((19, 27, 35)):
        bottom = top + (7 if i == 2 else 6)
        p.room(f"{level}{34+i}", "Kelas", "classroom", (top, 28, bottom, 37), doors=((top, 27),))
        if i or not lounge:
            p.room(f"{level}{39-i}", "Kelas", "classroom", (top, 13, bottom, 22), doors=((top, 23),))


def media(p: Plan) -> None:
    crossing(p, 11)
    for i, title in enumerate(("Lab tekstil", "SINGER Creative Center", "Lab VR", "Lab visual merchandising",
                               "Lab product development", "Lab material")):
        left = (13, 17, 21, 25, 29, 35)[i]
        right = (15, 19, 23, 27, 33, 37)[i]
        p.room(("1230", "1231", "1232", "1233", "1234", "1234A")[i], title, "lab",
               (3, left, 9, right), doors=((10, right),))
    p.room("TRANSITION", "Transisi barat", "lobby", (18, 13, 32, 19), (33, 16, 33, 19))
    p.room("1242", "Studio foto", "lab", (35, 13, 42, 19), doors=((34, 18),))
    p.room("1241", "Lab komputer FIK", "lab", (19, 31, 42, 37), doors=((18, 32), (18, 33)))
    p.room("1235", "Lobby", "lobby", (23, 21, 33, 22), (25, 23, 30, 24), (31, 23, 31, 23),
           doors=((29, 20), (30, 20)))
    p.room("1236", "Lab public relations", "lab", (19, 21, 21, 25), doors=((22, 22),))
    p.room("1237", "Lab audio visual editing", "lab", (19, 27, 23, 29), (23, 24, 23, 26),
           doors=((23, 23),))
    p.room("1238", "Master control room", "room", (25, 26, 28, 26), doors=((26, 25),))
    p.room("1238A", "Lab recording", "lab", (25, 28, 25, 29), doors=((25, 27),))
    p.room("1238B", "Lab radio", "lab", (27, 28, 28, 29), doors=((28, 27),))
    p.room("1239", "Storage", "service", (30, 26, 30, 29), doors=((30, 25),))
    p.room("1240A", "Master control room TV", "room", (32, 24, 33, 29), doors=((33, 23),))
    p.room("1240", "Lab TV", "lab", (35, 21, 42, 29), doors=((34, 22),))
    p.ASSUMPTIONS.append("# ASUMSI: Area transisi terbuka ke selasar barat. Sekat studio kecil disederhanakan.")


def theater(p: Plan) -> None:
    p.room("LOUNGE", "Resepsi dan lobi", "lobby", (13, 13, 17, 31), (16, 32, 17, 37),
           (18, 13, 19, 20), (18, 22, 30, 27), (27, 28, 30, 32))
    for key, left, right, door in [("1531", 13, 20, 20), ("1532", 22, 28, 28), ("1533", 30, 37, 30)]:
        p.room(key, "Kelas", "classroom", (3, left, 11, right), doors=((12, door),))
    p.room("1534", "Ruang 1534", "room", (13, 33, 14, 37), doors=((15, 33),))
    p.room("1535", "Kelas", "classroom", (19, 29, 25, 37), doors=((20, 28),))
    p.room("1536", "Ruang 1536", "room", (27, 34, 30, 37), doors=((28, 33),))
    p.room("1540", "Teater", "hall", (21, 13, 28, 20), (29, 13, 30, 18), doors=((23, 21), (24, 21)))
    for key, left, right, door in [("1539", 13, 20, 20), ("1538", 22, 28, 28), ("1537", 30, 37, 30)]:
        p.room(key, "Kelas", "classroom", (32, left, 42, right), doors=((31, door),))
    p.ROOMS["LOUNGE"][2].append((30, 20, 30, 21))


def north_studios(p: Plan, level: int) -> None:
    crossing(p)
    label = "Studio TA " if level == 17 else "Studio "
    p.room(f"{level}31", label + "VCD", "lab", (3, 13, 14, 24), doors=((15, 23), (15, 24)))
    p.room(f"{level}32", label + "INA", "lab", (3, 26, 14, 37), doors=((15, 26), (15, 27)))
    p.WALLS.extend([(10, 20, 10, 20), (10, 30, 10, 30)])


def design(p: Plan) -> None:
    north_studios(p, 16)
    p.room("HALL", "Area tunggu", "lobby", (18, 13, 33, 16))
    p.room("1637", "Meeting utara", "meeting", (19, 18, 21, 24), doors=((21, 17),))
    p.room("1636", "Meeting tengah", "meeting", (23, 18, 25, 24), doors=((23, 17),))
    p.room("1635", "Meeting selatan", "meeting", (27, 18, 33, 24), doors=((27, 17),))
    p.room("1633", "Studio pola FPD", "lab", (19, 26, 33, 37), doors=((18, 26), (18, 27)))
    p.room("1634", "Studio jahit FPD", "lab", (35, 13, 42, 37), doors=((34, 14), (34, 15), (34, 27)))


def final_studios(p: Plan) -> None:
    north_studios(p, 17)
    p.room("1735", "Lounge tutor", "lobby", (18, 13, 22, 19))
    p.room("1736", "Ruang tutor", "office", (19, 21, 22, 24), (23, 22, 25, 24),
           doors=((18, 24), (26, 22)))
    p.room("1733", "Studio TA FPD", "lab", (19, 26, 29, 37), doors=((18, 27), (18, 28)))
    p.room("1734", "Area kerja dan material", "lab", (24, 13, 42, 20), (27, 21, 42, 24), (31, 25, 42, 32),
           doors=((23, 14), (23, 15)))
    for i, top in enumerate((31, 34, 37, 40)):
        p.room(f"BOX_{i+1}", f"Bilik timur {i+1}", "office", (top, 34, top + 1, 37), doors=((top, 33),))


def textile(p: Plan) -> None:
    north_studios(p, 18)
    p.room("1836", "Lobi dan meja studio", "lobby", (18, 13, 25, 25), (26, 24, 29, 25))
    p.room("1833", "Studio VCD", "lab", (19, 27, 29, 37), doors=((19, 26), (20, 26)))
    p.room("1834", "Studio INA", "lab", (31, 24, 42, 37), doors=((30, 24), (30, 25)))
    p.room("1835", "Studio tekstil FPD", "lab", (27, 13, 42, 22), doors=((26, 21), (26, 22)))


def vcd(p: Plan) -> None:
    north_studios(p, 19)
    p.room("LOUNGE", "Lounge studio", "lobby", (18, 13, 25, 26), (26, 23, 32, 26))
    p.room("1933", "Studio VCD", "lab", (19, 28, 25, 37), doors=((19, 27), (20, 27)))
    p.room("1934", "Studio VCD", "lab", (27, 28, 32, 37), doors=((27, 27), (28, 27)))
    p.room("1935", "Studio 1935", "lab", (34, 22, 42, 37), doors=((33, 24), (33, 25)))
    p.room("1936", "Studio VCD", "lab", (27, 13, 32, 21), (33, 13, 42, 20), doors=((27, 22), (28, 22)))


def faculty(p: Plan) -> None:
    crossing(p, 12)
    for key, a, b, door in [("2031", 13, 20, 19), ("2032", 22, 28, 22), ("2033", 30, 37, 30)]:
        p.room(key, "Kelas", "classroom", (3, a, 10, b), doors=((11, door),))
    p.room("HALL", "Selasar tengah", "lobby", (18, 24, 34, 28), (33, 21, 34, 23), (34, 29, 34, 30), (35, 29, 35, 29))
    for key, title, a, b in [("2034", "Meeting", 19, 21), ("2035", "Meeting", 23, 25), ("2036", "Kelas", 27, 32)]:
        p.room(key, title, "room", (a, 30, b, 37), doors=((a, 29),))
    p.room("2037", "Kelas", "classroom", (35, 31, 42, 37), doors=((35, 30),))
    p.room("2038", "Kelas", "classroom", (36, 21, 42, 28), (37, 29, 42, 29), doors=((35, 27),))
    p.room("2039", "Kelas", "classroom", (35, 13, 42, 19), doors=((34, 19),))
    p.room("2041", "Academic Support", "office", (19, 13, 21, 18), doors=((18, 18), (22, 18)))
    p.room("2040", "Dosen", "office", (23, 18, 33, 18), (26, 19, 31, 22), (32, 19, 33, 19), doors=((30, 23),))
    for suffix, top in zip("abcd", (23, 26, 29, 32)):
        p.room("2040" + suffix, "Guru besar", "office", (top, 13, top + 1, 16), doors=((top + 1, 17),))
    p.room("2040e", "Kaprodi S2", "office", (23, 20, 24, 22), doors=((24, 19),))


def psychology(p: Plan) -> None:
    crossing(p)
    south_classes(p, 21, lounge=True)
    p.room("2140", "Lounge", "lobby", (18, 13, 22, 22), (23, 13, 25, 16), (22, 23, 25, 23))
    p.room("2139", "Small meeting", "meeting", (24, 18, 25, 21), doors=((23, 20),))
    p.room("2131", "Dosen", "office", (3, 17, 9, 26), (10, 17, 11, 19), doors=((12, 18),))
    for suffix, top, end in (("a", 3, 4), ("b", 6, 7), ("c", 9, 9), ("d", 11, 11)):
        p.room("2131" + suffix, "Ruang dosen", "office", (top, 13, end, 15),
               doors=((top, 16),))
    p.room("2131e", "Ruang dosen", "office", (13, 13, 14, 18), doors=((15, 18),))
    p.room("2131f", "Ruang dosen", "office", (13, 10, 13, 11), doors=((13, 12),))
    p.room("2133b", "Area tes", "lab", (11, 21, 11, 26), doors=((10, 24),))
    p.room("2133a", "Area konsultasi", "office", (13, 20, 14, 23), doors=((13, 19),))
    p.room("2133", "UC-PSC", "office", (13, 25, 14, 30), doors=((13, 31), (13, 24)))
    p.room("HALL_PSC", "Selasar UC-PSC", "corridor", (11, 32, 15, 33), (10, 33, 10, 33))
    p.room("2132a", "Kelas", "classroom", (3, 28, 9, 32), doors=((10, 32),))
    p.room("2132b", "Ruang meeting", "meeting", (3, 35, 10, 37), doors=((10, 34),))
    p.room("2132c", "Kids consultation", "office", (12, 35, 14, 37), doors=((15, 35),))
