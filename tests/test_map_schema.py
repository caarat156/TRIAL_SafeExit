"""Unit test untuk memverifikasi skema JSON denah MVP (Fase 1A)."""

import json
from pathlib import Path

import pytest

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
MAPS_DIR: Path = PROJECT_ROOT / "data" / "maps"
BG_DIR: Path = PROJECT_ROOT / "data" / "backgrounds"

MVP_FLOOR_IDS: list[str] = ["gl_lt01", "gl_lt04", "gb_lt01", "gb_lt14"]
VALID_CELL_TYPES: set[str] = {"OPEN", "WALL", "DOOR", "STAIR", "EXIT", "VOID"}
REQUIRED_KEYS: set[str] = {
    "schema_version",
    "floor_id",
    "building",
    "label",
    "is_ground_floor",
    "elevation",
    "cell_size_m",
    "rows",
    "cols",
    "source",
    "cells",
    "room_id",
    "rooms",
    "stairs_links",
    "assumptions",
}


@pytest.mark.parametrize("floor_id", MVP_FLOOR_IDS)
def test_map_json_exists_and_has_required_schema(floor_id: str) -> None:
    """Memastikan setiap lantai MVP punya JSON lengkap sesuai skema rencana."""
    json_path = MAPS_DIR / f"{floor_id}.json"
    assert json_path.exists(), f"File JSON belum ada: {json_path}"

    data = json.loads(json_path.read_text(encoding="utf-8"))
    missing = REQUIRED_KEYS - set(data.keys())
    assert not missing, f"Field wajib hilang di {floor_id}: {missing}"

    assert data["floor_id"] == floor_id
    assert data["building"] in {"main_building", "uc_tower"}
    assert isinstance(data["is_ground_floor"], bool)
    assert isinstance(data["elevation"], (int, float))
    assert data["cell_size_m"] > 0
    assert data["rows"] > 0 and data["cols"] > 0
    assert isinstance(data["assumptions"], list) and len(data["assumptions"]) > 0


@pytest.mark.parametrize("floor_id", MVP_FLOOR_IDS)
def test_grid_dimensions_and_cell_types(floor_id: str) -> None:
    """Memastikan dimensi cells dan room_id tepat rows x cols dengan tipe sel valid."""
    data = json.loads((MAPS_DIR / f"{floor_id}.json").read_text(encoding="utf-8"))
    rows = data["rows"]
    cols = data["cols"]

    assert len(data["cells"]) == rows
    assert len(data["room_id"]) == rows

    for row_idx in range(rows):
        assert len(data["cells"][row_idx]) == cols
        assert len(data["room_id"][row_idx]) == cols
        for cell in data["cells"][row_idx]:
            assert cell in VALID_CELL_TYPES, f"Tipe sel tidak valid: {cell}"


@pytest.mark.parametrize("floor_id", MVP_FLOOR_IDS)
def test_no_exit_on_upper_floors(floor_id: str) -> None:
    """Memastikan lantai atas tidak memiliki sel EXIT (EXIT hanya di lantai dasar)."""
    data = json.loads((MAPS_DIR / f"{floor_id}.json").read_text(encoding="utf-8"))
    if not data["is_ground_floor"]:
        has_exit = any(cell == "EXIT" for row in data["cells"] for cell in row)
        assert not has_exit, f"Lantai atas {floor_id} tidak boleh punya EXIT"


@pytest.mark.parametrize("floor_id", MVP_FLOOR_IDS)
def test_background_and_overlay_png_exist(floor_id: str) -> None:
    """Memastikan gambar latar PNG dan PNG tumpukan grid tersedia."""
    data = json.loads((MAPS_DIR / f"{floor_id}.json").read_text(encoding="utf-8"))
    bg_path = PROJECT_ROOT / data["source"]["background_image"]
    overlay_path = BG_DIR / f"{floor_id}_overlay.png"

    assert bg_path.exists(), f"Background PNG tidak ditemukan: {bg_path}"
    assert overlay_path.exists(), f"Overlay PNG tidak ditemukan: {overlay_path}"


# gl_lt01 sudah didigitalkan manual: dinding asli yang tertindih teks label memang WALL,
# jadi pemeriksaan ini hanya untuk draft otomatis konverter.
@pytest.mark.parametrize("floor_id", [fid for fid in MVP_FLOOR_IDS if fid != "gl_lt01"])
def test_no_wall_inside_text_boxes(floor_id: str) -> None:
    """Memastikan konverter tidak membaca teks PDF sebagai sel WALL."""
    data = json.loads((MAPS_DIR / f"{floor_id}.json").read_text(encoding="utf-8"))
    vec_meta = data["source"]["vector_extraction"]
    text_boxes = vec_meta["text_boxes_grid"]
    cells = data["cells"]

    assert isinstance(vec_meta["stroke_width_histogram_pt"], dict)
    assert len(vec_meta["stroke_width_histogram_pt"]) > 0
    assert len(text_boxes) > 0

    violations: list[tuple[int, int]] = []
    for r0, c0, r1, c1 in text_boxes:
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                if cells[r][c] == "WALL":
                    violations.append((r, c))

    assert not violations, f"Ditemukan sel WALL di dalam kotak teks pada {floor_id}: {violations[:10]}"


@pytest.mark.parametrize("floor_id", MVP_FLOOR_IDS)
def test_exterior_marked_as_void_and_room_ids_valid(floor_id: str) -> None:
    """Memastikan area luar ditandai VOID dan seluruh room_id terdaftar di metadata rooms."""
    data = json.loads((MAPS_DIR / f"{floor_id}.json").read_text(encoding="utf-8"))
    void_count = sum(cell == "VOID" for row in data["cells"] for cell in row)
    assert void_count > 0, f"Tidak ada sel VOID di {floor_id}"

    rooms_meta = data["rooms"]
    for row in data["room_id"]:
        for rid in row:
            if rid is not None:
                assert rid in rooms_meta, f"room_id {rid} tidak ada di dictionary rooms ({floor_id})"


def test_png_fallback_filters_watermark_and_noise(tmp_path: Path) -> None:
    """Memastikan fallback PNG membuang watermark terang & komponen kecil (teks/noise)."""
    import sys
    from PIL import Image, ImageDraw

    tools_dir = PROJECT_ROOT / "tools"
    if str(tools_dir) not in sys.path:
        sys.path.insert(0, str(tools_dir))
    from convert_floorplan import convert_png_to_grid

    img = Image.new("L", (200, 200), 255)
    draw = ImageDraw.Draw(img)
    # Watermark abu-abu terang (harus terbuang oleh ambang gelap pekat 60)
    draw.rectangle([20, 20, 180, 180], fill=190)
    # Dinding kotak gelap pekat di dalam margin luar
    draw.rectangle([40, 40, 160, 160], outline=10, width=6)
    # Noise kecil 3x3 di tengah ruangan (harus terbuang oleh filter komponen kecil)
    draw.rectangle([98, 98, 100, 100], fill=0)

    png_path = tmp_path / "synthetic_plan.png"
    img.save(png_path)

    grid, meta = convert_png_to_grid(
        png_path=png_path,
        px_per_m=10.0,
        cell_size_m=1.0,
        dark_threshold=60,
        min_component_px=45,
    )
    assert "limitation" in meta
    # Sudut luar (0, 0) harus VOID
    assert grid[0][0] == "VOID"
    # Tengah ruangan (10, 10) harus OPEN (noise & watermark terbuang)
    assert grid[10][10] == "OPEN"
    # Harus ada WALL membentuk dinding kotak
    assert sum(cell == "WALL" for row in grid for cell in row) > 0
