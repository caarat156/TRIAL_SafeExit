"""Menumpuk grid JSON di atas gambar latar denah sebagai file PNG inspeksi visual.

Fase 1A.2 menampilkan warna berbeda untuk:
- WALL   : merah tua semi-transparan
- VOID   : abu-abu gelap semi-transparan (area luar gedung)
- OPEN   : warna lembut per room_id (biru muda bila room_id kosong)
- DOOR   : kuning
- STAIR  : ungu
- EXIT   : hijau

Indeks baris/kolom ditampilkan setiap 5 sel, serta label room_id di pusat tiap
area ruangan agar hasil flood fill mudah diperiksa dengan mata.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
MAPS_DIR: Path = PROJECT_ROOT / "data" / "maps"
BG_DIR: Path = PROJECT_ROOT / "data" / "backgrounds"

# Warna RGBA semi-transparan untuk tiap tipe sel utama
CELL_COLORS: dict[str, tuple[int, int, int, int]] = {
    "WALL": (220, 38, 38, 135),    # Merah pekat
    "OPEN": (59, 130, 246, 28),    # Biru sangat tipis (untuk OPEN tanpa room_id)
    "DOOR": (234, 179, 8, 155),    # Kuning
    "STAIR": (147, 51, 234, 155),  # Ungu
    "EXIT": (22, 163, 74, 165),    # Hijau
    "VOID": (71, 85, 105, 110),    # Abu-abu gelap (luar gedung)
}

# Palet warna pastel berbeda untuk membedakan tiap room_id
ROOM_PALETTE: list[tuple[int, int, int, int]] = [
    (14, 165, 233, 72),   # Sky
    (16, 185, 129, 72),   # Emerald
    (245, 158, 11, 72),   # Amber
    (168, 85, 247, 72),   # Purple
    (236, 72, 153, 72),   # Pink
    (20, 184, 166, 72),   # Teal
    (132, 204, 22, 72),   # Lime
    (249, 115, 22, 72),   # Orange
    (99, 102, 241, 72),   # Indigo
    (6, 182, 212, 72),    # Cyan
]

DEFAULT_FLOORS = sorted(path.stem for path in MAPS_DIR.glob("*.json"))


def color_for_room(room_id: str) -> tuple[int, int, int, int]:
    """Memilih warna deterministik untuk satu room_id."""
    digest = hashlib.md5(room_id.encode("utf-8")).digest()
    index = int.from_bytes(digest[:2], "big") % len(ROOM_PALETTE)
    return ROOM_PALETTE[index]


def compute_room_centroids(
    room_grid: list[list[str | None]],
) -> dict[str, tuple[float, float]]:
    """Menghitung rata-rata koordinat (row, col) setiap room_id untuk menempatkan label."""
    sums: dict[str, list[float]] = {}
    for row_idx, row in enumerate(room_grid):
        for col_idx, room_id in enumerate(row):
            if room_id is None:
                continue
            if room_id not in sums:
                sums[room_id] = [0.0, 0.0, 0.0]
            sums[room_id][0] += row_idx
            sums[room_id][1] += col_idx
            sums[room_id][2] += 1.0
    return {
        rid: (total[0] / total[2], total[1] / total[2])
        for rid, total in sums.items()
    }


def draw_legend(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    """Menggambar legenda ringkas tipe sel di pojok kanan bawah."""
    items = [
        ("WALL", CELL_COLORS["WALL"]),
        ("VOID (luar)", CELL_COLORS["VOID"]),
        ("OPEN (tanpa label)", CELL_COLORS["OPEN"]),
        ("OPEN (room_id)", ROOM_PALETTE[1]),
        ("DOOR", CELL_COLORS["DOOR"]),
        ("STAIR", CELL_COLORS["STAIR"]),
        ("EXIT", CELL_COLORS["EXIT"]),
    ]
    box_w = 175
    box_h = 18 * len(items) + 12
    x0 = max(4, width - box_w - 8)
    y0 = max(4, height - box_h - 8)
    draw.rectangle([x0, y0, x0 + box_w, y0 + box_h], fill=(255, 255, 255, 225), outline=(51, 65, 85, 180))
    for i, (label, color) in enumerate(items):
        iy = y0 + 8 + i * 18
        solid = (color[0], color[1], color[2], 210)
        draw.rectangle([x0 + 8, iy, x0 + 22, iy + 12], fill=solid, outline=(30, 41, 59, 140))
        draw.text((x0 + 28, iy + 1), label, fill=(15, 23, 42, 255))


def render_overlay(json_path: Path, output_path: Path) -> Path:
    """Menggambar grid JSON (WALL, VOID, room_id) di atas background PNG."""
    floor_data = json.loads(json_path.read_text(encoding="utf-8"))
    bg_path = PROJECT_ROOT / floor_data["source"]["background_image"]
    if not bg_path.exists():
        # Bentuk cache dari kalibrasi yang sudah ada. Tidak menulis ulang grid.
        from convert_floorplan import render_pdf_to_image

        calibration = floor_data["source"]["scale_calibration"]
        raw = (PROJECT_ROOT / floor_data["source"]["raw_file"]).resolve()
        if not raw.is_relative_to(PROJECT_ROOT / "data" / "raw") or bg_path.resolve().parent != BG_DIR:
            raise ValueError("Lokasi berkas denah di luar folder data.")
        source = render_pdf_to_image(raw, calibration["dpi"]) if raw.suffix == ".pdf" else Image.open(raw)
        with source:
            bg_path.parent.mkdir(parents=True, exist_ok=True)
            source.crop(calibration["crop_box"]).save(bg_path)

    base = Image.open(bg_path).convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    px_per_m = float(floor_data["source"]["scale_calibration"]["px_per_m"])
    cell_size_m = float(floor_data["cell_size_m"])
    cell_px = px_per_m * cell_size_m

    rows = int(floor_data["rows"])
    cols = int(floor_data["cols"])
    cells = floor_data["cells"]
    room_grid = floor_data["room_id"]

    for row in range(rows):
        y0 = int(round(row * cell_px))
        y1 = min(base.height, int(round((row + 1) * cell_px)))
        for col in range(cols):
            x0 = int(round(col * cell_px))
            x1 = min(base.width, int(round((col + 1) * cell_px)))
            cell_type = cells[row][col]
            room_id = room_grid[row][col]
            if cell_type == "OPEN" and room_id is not None:
                fill_color = color_for_room(room_id)
            else:
                fill_color = CELL_COLORS.get(cell_type, (0, 0, 0, 0))
            draw.rectangle([x0, y0, x1, y1], fill=fill_color, outline=(30, 41, 59, 45))

    # Tampilkan label room_id di pusat area masing-masing
    centroids = compute_room_centroids(room_grid)
    for rid, (avg_r, avg_c) in centroids.items():
        cx = int(round((avg_c + 0.5) * cell_px)) - 10
        cy = int(round((avg_r + 0.5) * cell_px)) - 5
        draw.rectangle([cx - 2, cy - 1, cx + len(rid) * 6 + 3, cy + 12], fill=(255, 255, 255, 190))
        draw.text((cx, cy), rid, fill=(15, 23, 42, 255))

    # Indeks baris/kolom setiap 5 sel
    for row in range(0, rows, 5):
        y = int(round(row * cell_px)) + 2
        draw.text((2, y), str(row), fill=(15, 23, 42, 235))
    for col in range(0, cols, 5):
        x = int(round(col * cell_px)) + 2
        draw.text((x, 2), str(col), fill=(15, 23, 42, 235))

    draw_legend(draw, base.width, base.height)

    combined = Image.alpha_composite(base, overlay).convert("RGB")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    combined.save(output_path)
    print(f"[{floor_data['floor_id']}] overlay disimpan -> {output_path.relative_to(PROJECT_ROOT)}")
    return output_path


def parse_args() -> argparse.Namespace:
    """Membaca argumen CLI untuk memilih lantai overlay."""
    parser = argparse.ArgumentParser(description="Buat PNG tumpukan grid (WALL, VOID, room_id) di atas denah asli.")
    parser.add_argument(
        "--floors",
        nargs="+",
        choices=DEFAULT_FLOORS,
        default=DEFAULT_FLOORS,
        help="Daftar floor_id yang akan dirender overlay-nya.",
    )
    return parser.parse_args()


def main() -> None:
    """Titik masuk CLI pembuatan PNG overlay."""
    args = parse_args()
    for floor_id in args.floors:
        json_path = MAPS_DIR / f"{floor_id}.json"
        output_path = BG_DIR / f"{floor_id}_overlay.png"
        render_overlay(json_path, output_path)


if __name__ == "__main__":
    main()
