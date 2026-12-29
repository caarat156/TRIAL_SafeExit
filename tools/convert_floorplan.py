"""Konversi denah PDF (berbasis vektor) dan PNG (raster) ke PNG latar dan JSON grid awal.

Catatan penting:
- Skrip ini KHUSUS utilitas offline di folder tools/ (memakai pymupdf, Pillow, numpy).
- Inti simulasi di src/safeexit/ TIDAK mengimpor skrip maupun pustaka ini.
- Untuk PDF, dinding dan kolom diekstrak dari objek vektor (ketebalan garis, bidang
  berisi gelap, atau pasangan garis sejajar untuk PDF ekspor AutoCAD berketebalan 0 pt),
  sementara seluruh kotak teks dikeluarkan agar tidak terbaca sebagai WALL.
- Untuk PNG (tanpa vektor), dipakai ambang gelap pekat dan pembuangan komponen kecil
  (teks/noise). Keterbatasan PNG: watermark tebal, huruf besar, atau teks yang menempel
  pada dinding tidak dapat dipisahkan sebersih vektor PDF.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from PIL import Image, ImageDraw

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
RAW_DIR: Path = PROJECT_ROOT / "data" / "raw"
BG_DIR: Path = PROJECT_ROOT / "data" / "backgrounds"
MAPS_DIR: Path = PROJECT_ROOT / "data" / "maps"

# Pola label nomor ruang (contoh: 112, 107A, 404-405A, 1431a)
ROOM_NUMBER_RE: re.compile = re.compile(r"^\d{3,4}[A-Za-z]?(?:-\d{3,4}[A-Za-z]?)?$")


@dataclass(frozen=True)
class FloorSpec:
    """Spesifikasi konversi untuk satu lantai denah."""

    floor_id: str
    raw_filename: str
    building: str
    label: str
    is_ground_floor: bool
    elevation: float
    dpi: int
    px_per_m: float
    scale_method: str
    cell_size_m: float
    # Koordinat crop (left, top, right, bottom) dalam piksel pada DPI di atas
    crop_box: tuple[int, int, int, int]
    stroke_width_threshold_pt: float
    assumptions: list[str]
    notes: str


# Daftar 4 lantai MVP beserta kalibrasi skala hasil pengukuran langsung.
# # ASUMSI: cell_size_m = 1.0 m dipakai seragam untuk semua lantai MVP.
MVP_FLOORS: dict[str, FloorSpec] = {
    "gl_lt01": FloorSpec(
        floor_id="gl_lt01",
        raw_filename="GL Lantai 1.pdf",
        building="main_building",
        label="Main Building - Lantai 1",
        is_ground_floor=True,
        elevation=0.0,
        dpi=150,
        # Diukur dari scale bar 0m-10m pada 150 DPI (= 164 px)
        px_per_m=16.40,
        scale_method="scale_bar_0_10m",
        cell_size_m=1.0,
        crop_box=(30, 80, 1730, 1179),
        stroke_width_threshold_pt=0.5,
        assumptions=[
            "# ASUMSI: cell_size_m = 1.0 m (dikalibrasi dari scale bar 0m-10m = 164 px pada 150 DPI).",
            "# ASUMSI: PDF GL Lt 1 mengekspor seluruh garis dengan width=0 pt, sehingga dinding dideteksi dari bidang isi gelap dan pasangan garis sejajar (ketebalan dinding 0.06-0.38 m).",
            "# ASUMSI: Lift akan ditandai VOID pada editor Fase 1B.",
            "# ASUMSI: Area plaza luar tidak dimasukkan ke grid utama (dipotong agar fokus ke bangunan).",
            "# ASUMSI: GL dan GB dimodelkan sebagai dua graf terpisah pada MVP.",
            "# ASUMSI: Detektor api & asap aktif di semua ruangan dan koridor.",
        ],
        notes="Draft vektor Fase 1A.2 (WALL, VOID, OPEN, room_id awal). DOOR, STAIR, EXIT, VOID tambahan, dan stairs_links dilengkapi di Fase 1B.",
    ),
    "gl_lt04": FloorSpec(
        floor_id="gl_lt04",
        raw_filename="GL Lantai 4.pdf",
        building="main_building",
        label="Main Building - Lantai 4",
        is_ground_floor=False,
        elevation=16.0,
        dpi=150,
        # Diukur dari scale bar 0m-10m pada 150 DPI (= 164 px)
        px_per_m=16.40,
        scale_method="scale_bar_0_10m",
        cell_size_m=1.0,
        crop_box=(30, 80, 1735, 1175),
        stroke_width_threshold_pt=0.5,
        assumptions=[
            "# ASUMSI: cell_size_m = 1.0 m (dikalibrasi dari scale bar 0m-10m = 164 px pada 150 DPI).",
            "# ASUMSI: PDF GL Lt 4 mengekspor seluruh garis dengan width=0 pt, sehingga dinding dideteksi dari bidang isi gelap dan pasangan garis sejajar (ketebalan dinding 0.06-0.38 m).",
            "# ASUMSI: Elevasi 16.0 m diambil dari label M/E +16.00 pada denah.",
            "# ASUMSI: Stair core bridge GL Lt 4 <-> Lt 1 memakai floor_span = 3 (cost_ticks = 6); link diisi di Fase 1B.",
            "# ASUMSI: EXIT hanya berada di lantai dasar (gl_lt01).",
            "# ASUMSI: Detektor api & asap aktif di semua ruangan dan koridor.",
        ],
        notes="Draft vektor Fase 1A.2 (WALL, VOID, OPEN, room_id awal). DOOR, STAIR, dan stairs_links dilengkapi di Fase 1B.",
    ),
    "gb_lt01": FloorSpec(
        floor_id="gb_lt01",
        raw_filename="GB Lantai 1.pdf",
        building="uc_tower",
        label="UC Tower - Lantai 1",
        is_ground_floor=True,
        elevation=0.0,
        dpi=150,
        # Diukur dari jarak kolom B-C (8m=170px), C-D (10m=213px), D-E (8m=170px) -> 553px/26m
        px_per_m=21.27,
        scale_method="column_grid_B_to_E_26m",
        cell_size_m=1.0,
        crop_box=(10, 90, 1180, 1610),
        stroke_width_threshold_pt=0.5,
        assumptions=[
            "# ASUMSI: cell_size_m = 1.0 m (dikalibrasi dari jarak kolom B-E = 26 m = 553 px pada 150 DPI; tidak memakai teks rasio 1:110).",
            "# ASUMSI: PDF GB Lt 1 memakai width=0 pt untuk garis, namun kolom & dinding beton tebal berupa bidang isi gelap (fill hitam).",
            "# ASUMSI: Split-level GB Lt 1 (-2.10 m vs ±0.00 m) disederhanakan menjadi satu lantai datar (elevation = 0.0).",
            "# ASUMSI: Tidak ada teks berpola nomor ruang di GB Lt 1, sehingga room_id awal dibiarkan kosong.",
            "# ASUMSI: GL dan GB dimodelkan sebagai dua graf terpisah pada MVP.",
            "# ASUMSI: Detektor api & asap aktif di semua ruangan dan koridor.",
        ],
        notes="Draft vektor Fase 1A.2 (WALL, VOID, OPEN). Label ruangan bernama teks (COREPRENEUR, dll.) dan EXIT/STAIR dilengkapi di Fase 1B.",
    ),
    "gb_lt14": FloorSpec(
        floor_id="gb_lt14",
        raw_filename="GB Lantai 14.pdf",
        building="uc_tower",
        label="UC Tower - Lantai 14 (FIKOM)",
        is_ground_floor=False,
        elevation=53.4,
        dpi=150,
        # Diukur dari kolom B-C (8m=295px), C-D (10m=369px), D-E (8m=295px) -> 959px/26m
        px_per_m=36.88,
        scale_method="matched_column_grid_B_to_E_26m",
        cell_size_m=1.0,
        crop_box=(50, 290, 1690, 2170),
        stroke_width_threshold_pt=0.5,
        assumptions=[
            "# ASUMSI: cell_size_m = 1.0 m (dikalibrasi dari jarak kolom B-E = 26 m = 959 px pada 150 DPI; tidak memakai teks rasio 1:200).",
            "# ASUMSI: PDF GB Lt 14 memiliki ketebalan garis nyata (0.72 pt & 0.84 pt) yang dipisahkan dari hatching (0.0 pt) dan garis tipis (<= 0.48 pt).",
            "# ASUMSI: Elevasi 53.4 m diambil dari label HT1 +53.40 pada denah.",
            "# ASUMSI: Lantai parkir GB Lt 2-12 tidak didigitalkan; penghubung GB Lt 14 <-> Lt 1 hanya lewat inti tangga dengan floor_span = 13 (cost_ticks = 26).",
            "# ASUMSI: EXIT hanya berada di lantai dasar (gb_lt01).",
            "# ASUMSI: Detektor api & asap aktif di semua ruangan dan koridor.",
        ],
        notes="Draft vektor Fase 1A.2 (WALL, VOID, OPEN, room_id awal). DOOR, STAIR, VOID lift, dan stairs_links dilengkapi di Fase 1B.",
    ),
}


def color_luminance(color: tuple[float, ...] | list[float] | None) -> float:
    """Menghitung tingkat kecerahan warna RGB/grayscale PDF dalam rentang 0..1."""
    if color is None:
        return 1.0
    if isinstance(color, (int, float)):
        return float(color)
    if len(color) == 0:
        return 1.0
    return float(sum(color[:3]) / min(3, len(color)))


def format_stroke_histogram(drawings: list[dict[str, Any]]) -> dict[str, int]:
    """Menghitung histogram ketebalan garis (pt) dari seluruh objek vektor PDF."""
    counter: Counter[float] = Counter()
    for item in drawings:
        if item.get("color") is None:
            continue
        width = round(float(item.get("width") or 0.0), 2)
        counter[width] += 1
    return {f"{width:.2f}": count for width, count in sorted(counter.items())}


def extract_text_boxes_and_room_seeds(
    page: pymupdf.Page,
    crop_box: tuple[int, int, int, int],
    dpi: int,
    px_per_m: float,
    cell_size_m: float,
    rows: int,
    cols: int,
) -> tuple[list[tuple[int, int, int, int]], list[tuple[int, int, int, int]], list[dict[str, Any]]]:
    """Mengekstrak kotak pembatas semua teks (piksel & grid) serta kandidat label nomor ruang.

    Koordinat teks ditransformasikan dengan page.rotation_matrix agar selaras dengan
    hasil render get_pixmap(dpi=...) pada halaman yang diputar (mis. GB Lt 14 rot=180).
    """
    scale = dpi / 72.0
    left, top, right, bottom = crop_box
    crop_w = right - left
    crop_h = bottom - top
    cell_px = px_per_m * cell_size_m
    rot_mat = page.rotation_matrix

    text_boxes_px: list[tuple[int, int, int, int]] = []
    text_boxes_grid: list[tuple[int, int, int, int]] = []
    room_seeds: list[dict[str, Any]] = []

    for word in page.get_text("words"):
        raw_rect = pymupdf.Rect(word[:4])
        rot_rect = raw_rect * rot_mat
        raw_text = str(word[4]).strip()

        x0 = rot_rect.x0 * scale - left
        y0 = rot_rect.y0 * scale - top
        x1 = rot_rect.x1 * scale - left
        y1 = rot_rect.y1 * scale - top

        # Lewati teks di luar area crop
        if x1 < 0 or y1 < 0 or x0 >= crop_w or y0 >= crop_h:
            continue

        px0 = max(0, int(np.floor(x0)) - 1)
        py0 = max(0, int(np.floor(y0)) - 1)
        px1 = min(crop_w, int(np.ceil(x1)) + 1)
        py1 = min(crop_h, int(np.ceil(y1)) + 1)
        text_boxes_px.append((px0, py0, px1, py1))

        # Catat sel grid yang pusatnya jatuh di dalam kotak teks (padding 1 px)
        r0 = max(0, int(np.floor(py0 / cell_px)))
        r1 = min(rows - 1, int(np.floor(max(py0, py1 - 1) / cell_px)))
        c0 = max(0, int(np.floor(px0 / cell_px)))
        c1 = min(cols - 1, int(np.floor(max(px0, px1 - 1) / cell_px)))
        text_boxes_grid.append((r0, c0, r1, c1))

        # Kandidat nomor ruang: cocok pola dan tinggi font >= 2.5 pt (buang kode alat kecil)
        if raw_text and rot_rect.height >= 2.5 and ROOM_NUMBER_RE.match(raw_text):
            center_r = int(np.floor(((y0 + y1) / 2.0) / cell_px))
            center_c = int(np.floor(((x0 + x1) / 2.0) / cell_px))
            if 0 <= center_r < rows and 0 <= center_c < cols:
                room_seeds.append(
                    {
                        "room_id": raw_text,
                        "name": raw_text,
                        "row": center_r,
                        "col": center_c,
                    }
                )

    return text_boxes_px, text_boxes_grid, room_seeds


def _dedupe_segments(
    segments: list[tuple[float, float, float]],
    pos_tol: float = 0.35,
    span_tol: float = 1.0,
) -> list[tuple[float, float, float]]:
    """Menghapus segmen garis duplikat hasil ekspor AutoCAD sebelum pencocokan dinding."""
    seen: set[tuple[int, int, int]] = set()
    unique: list[tuple[float, float, float]] = []
    for pos, start, end in segments:
        key = (
            int(round(pos / pos_tol)),
            int(round(start / span_tol)),
            int(round(end / span_tol)),
        )
        if key not in seen:
            seen.add(key)
            unique.append((pos, start, end))
    return unique


def _filter_non_repetitive_segments(
    segments: list[tuple[float, float, float]],
    min_distinct_gap: float,
    max_gap: float,
    min_overlap: float,
    max_stack: int = 5,
) -> list[tuple[float, float, float]]:
    """Membuang deretan garis sejajar rapat (mis. anak tangga atau hatching kisi).

    Dua garis baru dihitung terpisah bila jarak tegak lurusnya >= min_distinct_gap
    agar garis dobel hasil ekspor AutoCAD tidak disalahartikan sebagai anak tangga.
    """
    if not segments:
        return []
    ordered = sorted(segments, key=lambda s: s[0])
    keep = [True] * len(ordered)
    for i, (pos_i, a_i, b_i) in enumerate(ordered):
        neighbors = 1
        j = i + 1
        prev_pos = pos_i
        while j < len(ordered) and ordered[j][0] - prev_pos <= max_gap:
            if ordered[j][0] - prev_pos >= min_distinct_gap:
                ov = min(b_i, ordered[j][2]) - max(a_i, ordered[j][1])
                if ov >= min_overlap:
                    neighbors += 1
                    prev_pos = ordered[j][0]
            j += 1
        k = i - 1
        prev_pos = pos_i
        while k >= 0 and prev_pos - ordered[k][0] <= max_gap:
            if prev_pos - ordered[k][0] >= min_distinct_gap:
                ov = min(b_i, ordered[k][2]) - max(a_i, ordered[k][1])
                if ov >= min_overlap:
                    neighbors += 1
                    prev_pos = ordered[k][0]
            k -= 1
        if neighbors >= max_stack:
            keep[i] = False
    return [seg for seg, is_ok in zip(ordered, keep) if is_ok]


def detect_double_line_walls(
    segments: list[tuple[float, float, float]],
    pt_per_m: float,
    min_thickness_m: float = 0.05,
    max_thickness_m: float = 0.40,
    min_overlap_m: float = 0.40,
) -> list[tuple[float, float, float, float]]:
    """Mendeteksi pasangan garis sejajar yang membentuk dinding ganda di AutoCAD.

    Mengembalikan daftar (pos1, pos2, start, end) dalam satuan PDF point.
    """
    min_d = min_thickness_m * pt_per_m
    max_d = max_thickness_m * pt_per_m
    min_ov = min_overlap_m * pt_per_m

    unique_segs = _dedupe_segments(segments)
    cleaned = _filter_non_repetitive_segments(
        unique_segs,
        min_distinct_gap=min_d * 0.9,
        max_gap=0.45 * pt_per_m,
        min_overlap=min_ov,
        max_stack=5,
    )
    cleaned.sort(key=lambda s: s[0])

    pairs: list[tuple[float, float, float, float]] = []
    count = len(cleaned)
    for i in range(count):
        pos_i, a_i, b_i = cleaned[i]
        for j in range(i + 1, count):
            pos_j, a_j, b_j = cleaned[j]
            dist = pos_j - pos_i
            if dist > max_d:
                break
            if dist < min_d:
                continue
            ov_start = max(a_i, a_j)
            ov_end = min(b_i, b_j)
            if ov_end - ov_start >= min_ov:
                pairs.append((pos_i, pos_j, ov_start, ov_end))
    return pairs


def _collect_axis_aligned_line(
    p0: pymupdf.Point,
    p1: pymupdf.Point,
    min_seg_len_pt: float,
    h_segs: list[tuple[float, float, float]],
    v_segs: list[tuple[float, float, float]],
) -> None:
    """Menambahkan segmen garis horizontal atau vertikal ke daftar kandidat dinding."""
    dx = abs(p1.x - p0.x)
    dy = abs(p1.y - p0.y)
    if dy <= 0.4 and dx >= min_seg_len_pt:
        h_segs.append(((p0.y + p1.y) / 2.0, min(p0.x, p1.x), max(p0.x, p1.x)))
    elif dx <= 0.4 and dy >= min_seg_len_pt:
        v_segs.append(((p0.x + p1.x) / 2.0, min(p0.y, p1.y), max(p0.y, p1.y)))


def _is_thin_wall_rect(rect: pymupdf.Rect, pt_per_m: float) -> bool:
    """Mengecek apakah persegi tipis memanjang berbentuk segmen dinding (0.05-0.42 m)."""
    short_side = min(rect.width, rect.height)
    long_side = max(rect.width, rect.height)
    return (0.05 * pt_per_m <= short_side <= 0.42 * pt_per_m) and (long_side >= 0.45 * pt_per_m)


def build_vector_wall_mask(
    page: pymupdf.Page,
    crop_box: tuple[int, int, int, int],
    dpi: int,
    px_per_m: float,
    stroke_width_threshold_pt: float,
) -> tuple[np.ndarray, dict[str, int], str]:
    """Membangun masker biner piksel dinding/kolom dari objek vektor PDF."""
    left, top, right, bottom = crop_box
    crop_w = right - left
    crop_h = bottom - top
    scale = dpi / 72.0
    pt_per_m = px_per_m * 72.0 / dpi
    rot_mat = page.rotation_matrix

    drawings = page.get_drawings()
    histogram = format_stroke_histogram(drawings)

    mask_img = Image.new("L", (crop_w, crop_h), 0)
    draw = ImageDraw.Draw(mask_img)

    # Cek apakah PDF memiliki ketebalan garis nyata (>= stroke_width_threshold_pt)
    thick_count = sum(
        count
        for width_str, count in histogram.items()
        if float(width_str) >= stroke_width_threshold_pt
    )
    use_stroke_width = thick_count >= 20
    mode_used = (
        f"thick_strokes(>={stroke_width_threshold_pt:.2f}pt)+wall_quads+double_line+filled"
        if use_stroke_width
        else "double_line_walls+wall_quads+filled"
    )

    h_segs: list[tuple[float, float, float]] = []
    v_segs: list[tuple[float, float, float]] = []
    min_seg_len_pt = 0.45 * pt_per_m

    def to_px(pt: pymupdf.Point) -> tuple[float, float]:
        rp = pt * rot_mat
        return (rp.x * scale - left, rp.y * scale - top)

    def draw_filled_rect(rect: pymupdf.Rect) -> None:
        x0 = rect.x0 * scale - left
        y0 = rect.y0 * scale - top
        x1 = rect.x1 * scale - left
        y1 = rect.y1 * scale - top
        if x1 >= 0 and y1 >= 0 and x0 < crop_w and y0 < crop_h:
            draw.rectangle([x0, y0, x1, y1], fill=255)

    for item in drawings:
        fill = item.get("fill")
        stroke = item.get("color")
        width = float(item.get("width") or 0.0)

        # 1. Selalu ambil bidang berisi gelap berukuran kolom/dinding (bukan titik panah)
        if fill is not None and color_luminance(fill) < 0.5:
            rect = item["rect"] * rot_mat
            if max(rect.width, rect.height) >= 4.0 and min(rect.width, rect.height) >= 1.5:
                draw_filled_rect(rect)

        if stroke is None or color_luminance(stroke) >= 0.25:
            continue

        # 2A. PDF dengan ketebalan garis nyata (mis. GB Lt 14: 0.72 pt & 0.84 pt)
        if use_stroke_width and width >= stroke_width_threshold_pt:
            line_px = max(2, int(round(width * scale * 1.5)))
            for sub in item["items"]:
                kind = sub[0]
                if kind == "l":
                    draw.line([to_px(sub[1]), to_px(sub[2])], fill=255, width=line_px)
                elif kind == "re":
                    r = sub[1] * rot_mat
                    draw.rectangle(
                        [r.x0 * scale - left, r.y0 * scale - top, r.x1 * scale - left, r.y1 * scale - top],
                        outline=255,
                        width=line_px,
                    )
                elif kind == "qu":
                    quad = sub[1]
                    pts = [to_px(quad.ul), to_px(quad.ur), to_px(quad.lr), to_px(quad.ll)]
                    draw.polygon(pts, outline=255, width=line_px)

        # 2B. Tangkap persegi/quad dinding tipis panjang (mis. dinding partisi GB Lt 14 & GB Lt 1)
        #     serta kumpulkan segmen lurus H/V untuk pencocokan pasangan dinding ganda.
        for sub in item["items"]:
            kind = sub[0]
            if kind == "l":
                _collect_axis_aligned_line(sub[1] * rot_mat, sub[2] * rot_mat, min_seg_len_pt, h_segs, v_segs)
            elif kind == "qu":
                quad = sub[1]
                qrect = pymupdf.Rect(quad.ul, quad.lr) | pymupdf.Rect(quad.ur, quad.ll)
                qrect = qrect * rot_mat
                if _is_thin_wall_rect(qrect, pt_per_m):
                    draw_filled_rect(qrect)
            elif kind == "re":
                r = sub[1] * rot_mat
                if _is_thin_wall_rect(r, pt_per_m):
                    draw_filled_rect(r)

    # Tambahkan pasangan dinding ganda H/V (setelah deduplikasi)
    for y1, y2, x0, x1 in detect_double_line_walls(h_segs, pt_per_m):
        px0 = x0 * scale - left
        px1 = x1 * scale - left
        py0 = y1 * scale - top
        py1 = y2 * scale - top
        if px1 >= 0 and py1 >= 0 and px0 < crop_w and py0 < crop_h:
            draw.rectangle([px0, py0, px1, py1], fill=255)

    for x1, x2, y0, y1 in detect_double_line_walls(v_segs, pt_per_m):
        px0 = x1 * scale - left
        px1 = x2 * scale - left
        py0 = y0 * scale - top
        py1 = y1 * scale - top
        if px1 >= 0 and py1 >= 0 and px0 < crop_w and py0 < crop_h:
            draw.rectangle([px0, py0, px1, py1], fill=255)

    mask = (np.asarray(mask_img) > 0).astype(np.uint8)
    return mask, histogram, mode_used


def dilate_mask(mask: np.ndarray, radius: int) -> np.ndarray:
    """Dilasi biner sederhana dengan elemen struktur persegi (2*radius+1)."""
    if radius <= 0:
        return mask.copy()
    height, width = mask.shape
    padded = np.pad(mask, radius, mode="constant", constant_values=0)
    out = np.zeros_like(mask)
    for dy in range(2 * radius + 1):
        for dx in range(2 * radius + 1):
            out = np.maximum(out, padded[dy : dy + height, dx : dx + width])
    return out


def erode_mask(mask: np.ndarray, radius: int) -> np.ndarray:
    """Erosi biner sederhana dengan elemen struktur persegi (2*radius+1)."""
    if radius <= 0:
        return mask.copy()
    height, width = mask.shape
    padded = np.pad(mask, radius, mode="constant", constant_values=0)
    out = np.ones_like(mask)
    for dy in range(2 * radius + 1):
        for dx in range(2 * radius + 1):
            out = np.minimum(out, padded[dy : dy + height, dx : dx + width])
    return out


def close_mask(mask: np.ndarray, radius: int) -> np.ndarray:
    """Operasi penutupan morfologi (dilasi lalu erosi) untuk menutup celah kecil."""
    return erode_mask(dilate_mask(mask, radius), radius)


def mask_to_wall_grid(
    wall_mask: np.ndarray,
    px_per_m: float,
    cell_size_m: float,
    wall_coverage_threshold: float = 0.08,
) -> list[list[str]]:
    """Menyusutkan masker piksel dinding menjadi grid WALL/OPEN."""
    height, width = wall_mask.shape
    cell_px = px_per_m * cell_size_m
    rows = max(1, int(np.ceil(height / cell_px)))
    cols = max(1, int(np.ceil(width / cell_px)))

    grid: list[list[str]] = []
    for row in range(rows):
        y0 = int(round(row * cell_px))
        y1 = min(height, int(round((row + 1) * cell_px)))
        grid_row: list[str] = []
        for col in range(cols):
            x0 = int(round(col * cell_px))
            x1 = min(width, int(round((col + 1) * cell_px)))
            patch = wall_mask[y0:y1, x0:x1]
            if patch.size == 0:
                grid_row.append("OPEN")
                continue
            ratio = float(np.mean(patch))
            grid_row.append("WALL" if ratio >= wall_coverage_threshold else "OPEN")
        grid.append(grid_row)
    return grid


def close_single_cell_wall_gaps(grid: list[list[str]], max_gap: int = 1) -> list[list[str]]:
    """Menutup celah sempit (1..max_gap sel OPEN) di antara dua sel WALL segaris.

    Hanya dipakai sementara untuk membendung flood fill area luar gedung (VOID)
    supaya pintu atau kolom terarsir yang kosong tidak membocorkan VOID ke dalam ruangan.
    """
    rows = len(grid)
    cols = len(grid[0])
    closed = [row[:] for row in grid]
    # Cek celah horizontal
    for r in range(rows):
        c = 0
        while c < cols:
            if grid[r][c] == "WALL":
                end = c + 1
                while end < cols and end - (c + 1) <= max_gap and grid[r][end] == "OPEN":
                    end += 1
                gap_len = end - (c + 1)
                if 1 <= gap_len <= max_gap and end < cols and grid[r][end] == "WALL":
                    for gc in range(c + 1, end):
                        closed[r][gc] = "WALL"
                c = max(c + 1, end)
            else:
                c += 1
    # Cek celah vertikal
    for c in range(cols):
        r = 0
        while r < rows:
            if grid[r][c] == "WALL":
                end = r + 1
                while end < rows and end - (r + 1) <= max_gap and grid[end][c] == "OPEN":
                    end += 1
                gap_len = end - (r + 1)
                if 1 <= gap_len <= max_gap and end < rows and grid[end][c] == "WALL":
                    for gr in range(r + 1, end):
                        closed[gr][c] = "WALL"
                r = max(r + 1, end)
            else:
                r += 1
    return closed


def clear_text_cells(
    grid: list[list[str]],
    text_boxes_grid: list[tuple[int, int, int, int]],
) -> None:
    """Memastikan tidak ada sel WALL di dalam kotak pembatas teks mana pun."""
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    for r0, c0, r1, c1 in text_boxes_grid:
        for r in range(max(0, r0), min(rows - 1, r1) + 1):
            for c in range(max(0, c0), min(cols - 1, c1) + 1):
                if grid[r][c] == "WALL":
                    grid[r][c] = "OPEN"


def flood_fill_exterior_void(grid: list[list[str]], close_gap_passes: int = 1) -> list[list[str]]:
    """Menandai area luar gedung sebagai VOID melalui BFS dari tepi grid.

    Untuk mencegah kebocoran lewat pintu luar selebar 1 sel, masker batas
    sementara ditutup dengan close_single_cell_wall_gaps sebanyak close_gap_passes.
    Sel WALL asli pada grid keluaran TIDAK diubah oleh penutupan sementara ini.
    """
    rows = len(grid)
    cols = len(grid[0])
    barrier_grid = [row[:] for row in grid]
    for _ in range(close_gap_passes):
        barrier_grid = close_single_cell_wall_gaps(barrier_grid, max_gap=2)

    visited: list[list[bool]] = [[False] * cols for _ in range(rows)]
    queue: deque[tuple[int, int]] = deque()

    # Masukkan seluruh sel tepi grid yang bukan dinding pembatas sementara
    for r in range(rows):
        for c in (0, cols - 1):
            if barrier_grid[r][c] != "WALL" and not visited[r][c]:
                visited[r][c] = True
                queue.append((r, c))
    for c in range(cols):
        for r in (0, rows - 1):
            if barrier_grid[r][c] != "WALL" and not visited[r][c]:
                visited[r][c] = True
                queue.append((r, c))

    while queue:
        r, c = queue.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not visited[nr][nc]:
                if barrier_grid[nr][nc] != "WALL":
                    visited[nr][nc] = True
                    queue.append((nr, nc))

    result = [row[:] for row in grid]
    for r in range(rows):
        for c in range(cols):
            if visited[r][c] and result[r][c] == "OPEN":
                result[r][c] = "VOID"
    return result


def assign_room_ids_bfs(
    grid: list[list[str]],
    room_seeds: list[dict[str, Any]],
) -> tuple[list[list[str | None]], dict[str, dict[str, str]]]:
    """Mengisi room_id awal dengan multi-source BFS dari tiap label nomor ruang.

    BFS berhenti di batas WALL dan VOID. Sel OPEN yang tidak terkurung bersama
    label nomor ruang mana pun dibiarkan None.
    """
    rows = len(grid)
    cols = len(grid[0])
    room_grid: list[list[str | None]] = [[None] * cols for _ in range(rows)]
    rooms_meta: dict[str, dict[str, str]] = {}
    queue: deque[tuple[int, int, str]] = deque()

    # Gunakan barrier sementara 1-sel agar label tidak mudah bocor lewat pintu 1 sel
    barrier = close_single_cell_wall_gaps(grid, max_gap=2)

    for seed in room_seeds:
        rid = seed["room_id"]
        sr, sc = seed["row"], seed["col"]
        target: tuple[int, int] | None = None

        if grid[sr][sc] == "OPEN":
            target = (sr, sc)
        else:
            # Bila titik tengah teks jatuh di dinding/void, cari tetangga OPEN terdekat
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = sr + dr, sc + dc
                if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == "OPEN":
                    target = (nr, nc)
                    break

        if target is None:
            continue

        tr, tc = target
        rooms_meta[rid] = {"name": seed["name"], "type": "unknown"}
        if room_grid[tr][tc] is None:
            room_grid[tr][tc] = rid
            queue.append((tr, tc, rid))

    while queue:
        r, c, rid = queue.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue
            if room_grid[nr][nc] is not None:
                continue
            if grid[nr][nc] != "OPEN":
                continue
            if barrier[nr][nc] == "WALL":
                continue
            room_grid[nr][nc] = rid
            queue.append((nr, nc, rid))

    return room_grid, rooms_meta


def remove_small_components(mask: np.ndarray, min_pixels: int) -> np.ndarray:
    """Membuang komponen piksel terhubung berukuran kecil (teks/noise pada denah PNG)."""
    height, width = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    cleaned = np.zeros_like(mask, dtype=np.uint8)

    for r in range(height):
        for c in range(width):
            if mask[r, c] == 0 or visited[r, c]:
                continue
            queue: deque[tuple[int, int]] = deque([(r, c)])
            visited[r, c] = True
            component: list[tuple[int, int]] = [(r, c)]
            while queue:
                cr, cc = queue.popleft()
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < height and 0 <= nc < width and not visited[nr, nc] and mask[nr, nc] > 0:
                        visited[nr, nc] = True
                        queue.append((nr, nc))
                        component.append((nr, nc))
            if len(component) >= min_pixels:
                for pr, pc in component:
                    cleaned[pr, pc] = 1
    return cleaned


def convert_png_to_grid(
    png_path: Path,
    px_per_m: float,
    cell_size_m: float = 1.0,
    dark_threshold: int = 60,
    min_component_px: int = 45,
) -> tuple[list[list[str]], dict[str, Any]]:
    """Konversi fallback untuk denah PNG (tanpa vektor).

    Menggunakan ambang gelap pekat agar watermark abu-abu terang terbuang, lalu
    membuang komponen terhubung kecil (teks dan noise).
    Keterbatasan: teks tebal/besar yang menyatu dengan dinding, atau garis dinding
    berwarna abu-abu tipis, tetap memerlukan perbaikan manual di editor web.
    """
    gray = np.asarray(Image.open(png_path).convert("L"))
    binary = (gray < dark_threshold).astype(np.uint8)
    filtered = remove_small_components(binary, min_pixels=min_component_px)
    closed = close_mask(filtered, radius=2)
    grid = mask_to_wall_grid(closed, px_per_m=px_per_m, cell_size_m=cell_size_m)
    grid = flood_fill_exterior_void(grid, close_gap_passes=1)
    metadata = {
        "method": "png_dark_threshold_no_small_components",
        "dark_threshold": dark_threshold,
        "min_component_px": min_component_px,
        "limitation": "PNG tidak memiliki vektor maupun teks terstruktur; watermark tebal, huruf besar, dan dinding abu-abu dapat salah klasifikasi.",
    }
    return grid, metadata


def compute_cell_stats(grid: list[list[str]]) -> dict[str, Any]:
    """Menghitung jumlah dan persentase WALL, VOID, dan OPEN pada grid."""
    counts: Counter[str] = Counter(cell for row in grid for cell in row)
    total = sum(counts.values()) or 1
    return {
        "total": total,
        "WALL": counts.get("WALL", 0),
        "VOID": counts.get("VOID", 0),
        "OPEN": counts.get("OPEN", 0),
        "WALL_pct": round(counts.get("WALL", 0) / total * 100.0, 1),
        "VOID_pct": round(counts.get("VOID", 0) / total * 100.0, 1),
        "OPEN_pct": round(counts.get("OPEN", 0) / total * 100.0, 1),
    }


def render_pdf_to_image(pdf_path: Path, dpi: int) -> Image.Image:
    """Merender halaman pertama PDF ke PIL Image RGB sesuai rotasi halaman."""
    with pymupdf.open(pdf_path) as document:
        page = document[0]
        pixmap = page.get_pixmap(dpi=dpi, alpha=False)
        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    return image


def build_floor_json(
    spec: FloorSpec,
    grid: list[list[str]],
    room_grid: list[list[str | None]],
    rooms_meta: dict[str, dict[str, str]],
    bg_rel_path: str,
    histogram: dict[str, int],
    vector_mode: str,
    text_boxes_grid: list[tuple[int, int, int, int]],
) -> dict[str, Any]:
    """Menyusun dictionary JSON denah lengkap sesuai skema proyek."""
    rows = len(grid)
    cols = len(grid[0]) if rows > 0 else 0
    return {
        "schema_version": "1.0",
        "floor_id": spec.floor_id,
        "building": spec.building,
        "label": spec.label,
        "is_ground_floor": spec.is_ground_floor,
        "elevation": spec.elevation,
        "cell_size_m": spec.cell_size_m,
        "rows": rows,
        "cols": cols,
        "source": {
            "raw_file": f"data/raw/{spec.raw_filename}",
            "background_image": bg_rel_path,
            "scale_calibration": {
                "method": spec.scale_method,
                "dpi": spec.dpi,
                "px_per_m": spec.px_per_m,
                "crop_box": list(spec.crop_box),
            },
            "vector_extraction": {
                "mode": vector_mode,
                "stroke_width_threshold_pt": spec.stroke_width_threshold_pt,
                "stroke_width_histogram_pt": histogram,
                "text_boxes_grid": [list(box) for box in text_boxes_grid],
            },
            "replicated_from": None,
            "notes": spec.notes,
        },
        "cells": grid,
        "room_id": room_grid,
        "rooms": rooms_meta,
        "stairs_links": [],
        "assumptions": spec.assumptions,
    }


def convert_floor(spec: FloorSpec) -> tuple[Path, Path]:
    """Menjalankan konversi vektor PDF satu lantai ke PNG latar dan JSON grid."""
    raw_path = RAW_DIR / spec.raw_filename
    if not raw_path.exists():
        raise FileNotFoundError(f"File denah tidak ditemukan: {raw_path}")

    BG_DIR.mkdir(parents=True, exist_ok=True)
    MAPS_DIR.mkdir(parents=True, exist_ok=True)

    full_image = render_pdf_to_image(raw_path, spec.dpi)
    left, top, right, bottom = spec.crop_box
    right = min(right, full_image.width)
    bottom = min(bottom, full_image.height)
    safe_crop = (left, top, right, bottom)
    cropped_image = full_image.crop(safe_crop)

    bg_path = BG_DIR / f"{spec.floor_id}.png"
    cropped_image.save(bg_path)

    with pymupdf.open(raw_path) as document:
        page = document[0]
        wall_mask, histogram, vector_mode = build_vector_wall_mask(
            page=page,
            crop_box=safe_crop,
            dpi=spec.dpi,
            px_per_m=spec.px_per_m,
            stroke_width_threshold_pt=spec.stroke_width_threshold_pt,
        )

        cell_px = spec.px_per_m * spec.cell_size_m
        rows = max(1, int(np.ceil(cropped_image.height / cell_px)))
        cols = max(1, int(np.ceil(cropped_image.width / cell_px)))

        text_boxes_px, text_boxes_grid, room_seeds = extract_text_boxes_and_room_seeds(
            page=page,
            crop_box=safe_crop,
            dpi=spec.dpi,
            px_per_m=spec.px_per_m,
            cell_size_m=spec.cell_size_m,
            rows=rows,
            cols=cols,
        )

    # Tutup celah mikro pada masker dinding piksel (skala proporsional px_per_m)
    # agar dinding tipis pada PDF resolusi tinggi (mis. GB Lt 14) tetap terdeteksi.
    close_radius = max(2, int(round(spec.px_per_m * 0.08)))
    wall_mask = close_mask(wall_mask, radius=close_radius)
    # Tebalkan sedikit masker dinding (~2 px) agar dinding tipis selalu melewati ambang sel
    wall_mask = dilate_mask(wall_mask, radius=2)

    # Hapus seluruh area kotak teks pada masker piksel dinding
    for px0, py0, px1, py1 in text_boxes_px:
        wall_mask[py0:py1, px0:px1] = 0

    grid = mask_to_wall_grid(
        wall_mask=wall_mask,
        px_per_m=spec.px_per_m,
        cell_size_m=spec.cell_size_m,
        wall_coverage_threshold=0.06,
    )

    # Pastikan tidak ada sel WALL di dalam kotak pembatas teks mana pun
    clear_text_cells(grid, text_boxes_grid)

    # Flood fill area luar gedung dari tepi grid -> VOID
    # Gunakan penutupan sementara 2 pass agar celah kolom/pintu luar tidak membocorkan VOID.
    grid = flood_fill_exterior_void(grid, close_gap_passes=2)

    # Isi room_id awal lewat multi-source BFS dari label nomor ruang
    room_grid, rooms_meta = assign_room_ids_bfs(grid, room_seeds)

    bg_rel_path = f"data/backgrounds/{spec.floor_id}.png"
    floor_data = build_floor_json(
        spec=spec,
        grid=grid,
        room_grid=room_grid,
        rooms_meta=rooms_meta,
        bg_rel_path=bg_rel_path,
        histogram=histogram,
        vector_mode=vector_mode,
        text_boxes_grid=text_boxes_grid,
    )
    json_path = MAPS_DIR / f"{spec.floor_id}.json"
    json_path.write_text(
        json.dumps(floor_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    stats = compute_cell_stats(grid)
    labeled_cells = sum(cell is not None for row in room_grid for cell in row)
    print(f"[{spec.floor_id}] mode={vector_mode} | img={cropped_image.width}x{cropped_image.height}px | grid={rows}x{cols}")
    print(f"  histogram ketebalan garis (pt): {histogram}")
    print(
        f"  WALL={stats['WALL']} ({stats['WALL_pct']}%) | "
        f"VOID={stats['VOID']} ({stats['VOID_pct']}%) | "
        f"OPEN={stats['OPEN']} ({stats['OPEN_pct']}%) | "
        f"rooms={len(rooms_meta)} ({labeled_cells} sel berlabel)"
    )
    return bg_path, json_path


def parse_args() -> argparse.Namespace:
    """Membaca argumen CLI untuk memilih lantai MVP yang dikonversi."""
    parser = argparse.ArgumentParser(description="Konversi vektor PDF MVP (Fase 1A.2) ke PNG latar dan JSON grid.")
    parser.add_argument(
        "--floors",
        nargs="+",
        choices=list(MVP_FLOORS.keys()),
        default=list(MVP_FLOORS.keys()),
        help="Daftar floor_id yang akan dikonversi.",
    )
    return parser.parse_args()


def main() -> None:
    """Titik masuk CLI konversi denah Fase 1A.2."""
    args = parse_args()
    for floor_id in args.floors:
        convert_floor(MVP_FLOORS[floor_id])


if __name__ == "__main__":
    main()
