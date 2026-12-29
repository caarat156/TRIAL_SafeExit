"""Pembuat gedung kecil dari gambar teks agar tes mudah dibaca."""

from safeexit.models import Building, FloorGrid, StairLink

SYMBOLS: dict[str, str] = {
    ".": "OPEN",
    "#": "WALL",
    "+": "DOOR",
    "S": "STAIR",
    "E": "EXIT",
    " ": "VOID",
}


def make_building(lines: list[str]) -> Building:
    """Membuat gedung satu lantai bernama 'f1', semua sel masuk ruang 'R'."""
    cells = [[SYMBOLS[symbol] for symbol in line] for line in lines]
    rows, cols = len(cells), len(cells[0])
    floor = FloorGrid(
        schema_version="1.0",
        floor_id="f1",
        building="test",
        label="Lantai tes",
        is_ground_floor=True,
        elevation=0.0,
        cell_size_m=1.0,
        rows=rows,
        cols=cols,
        source={},
        cells=cells,
        room_id=[["R"] * cols for _ in range(rows)],
        rooms={"R": {"name": "Ruang tes", "type": "room"}},
    )
    return Building("test", {"f1": floor})


def make_two_floor_building(
    upper: list[str], lower: list[str], stairs: list[tuple[int, int, int, int]], cost_ticks: int = 6
) -> Building:
    """Gedung 'f2' di atas 'f1'; tiap tangga = (baris, kolom) di atas lalu (baris, kolom) di bawah."""
    building = make_building(lower)
    top = make_building(upper).floors["f1"]
    top.floor_id, top.is_ground_floor = "f2", False
    building.floors["f2"] = top
    for up_row, up_col, down_row, down_col in stairs:
        # Seperti JSON denah: link yang sama ditulis di kedua lantai.
        top.stairs_links.append(
            StairLink(up_row, up_col, "f1", down_row, down_col, cost_ticks=cost_ticks)
        )
        building.floors["f1"].stairs_links.append(
            StairLink(down_row, down_col, "f2", up_row, up_col, cost_ticks=cost_ticks)
        )
    return building
