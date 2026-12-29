"""Pembuat gedung kecil dari gambar teks agar tes mudah dibaca."""

from safeexit.models import Building, FloorGrid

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
