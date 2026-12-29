"""Utilitas baca/tulis file JSON denah per lantai dan draf autosave."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from safeexit.models import Building, FloorGrid, StairLink, VALID_CELL_VALUES

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
MAPS_DIR: Path = PROJECT_ROOT / "data" / "maps"
DRAFTS_DIR: Path = MAPS_DIR / "drafts"


def floor_json_path(floor_id: str, maps_dir: Path = MAPS_DIR) -> Path:
    """Mengembalikan path file JSON resmi untuk satu lantai."""
    return maps_dir / f"{floor_id}.json"


def draft_json_path(floor_id: str, drafts_dir: Path = DRAFTS_DIR) -> Path:
    """Mengembalikan path file draf autosave untuk satu lantai."""
    return drafts_dir / f"{floor_id}.draft.json"


def validate_floor_payload(data: dict[str, Any]) -> None:
    """Memeriksa struktur dasar dictionary JSON denah sebelum dimuat atau disimpan."""
    required_keys = {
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
    missing = required_keys - set(data.keys())
    if missing:
        raise ValueError(f"Field JSON denah kurang: {sorted(missing)}")

    rows = int(data["rows"])
    cols = int(data["cols"])
    cells = data["cells"]
    room_grid = data["room_id"]

    if rows <= 0 or cols <= 0:
        raise ValueError("rows dan cols harus lebih besar dari 0.")
    if len(cells) != rows or len(room_grid) != rows:
        raise ValueError("Jumlah baris cells atau room_id tidak sesuai field rows.")

    for r in range(rows):
        if len(cells[r]) != cols or len(room_grid[r]) != cols:
            raise ValueError(f"Jumlah kolom baris {r} tidak sesuai field cols.")
        for c in range(cols):
            if cells[r][c] not in VALID_CELL_VALUES:
                raise ValueError(f"Tipe sel tidak valid di ({r}, {c}): {cells[r][c]}")


def dict_to_floor(data: dict[str, Any]) -> FloorGrid:
    """Mengonversi dictionary JSON tervalidasi menjadi objek FloorGrid."""
    validate_floor_payload(data)
    links = [StairLink.from_dict(item) for item in data.get("stairs_links", [])]
    raw_contour = data.get("building_contour", [])
    contour = [[int(pt[0]), int(pt[1])] for pt in raw_contour if len(pt) == 2]

    return FloorGrid(
        schema_version=str(data.get("schema_version", "1.0")),
        floor_id=str(data["floor_id"]),
        building=str(data["building"]),
        label=str(data["label"]),
        is_ground_floor=bool(data["is_ground_floor"]),
        elevation=float(data["elevation"]),
        cell_size_m=float(data["cell_size_m"]),
        rows=int(data["rows"]),
        cols=int(data["cols"]),
        source=dict(data["source"]),
        cells=[[str(cell) for cell in row] for row in data["cells"]],
        room_id=[[str(rid) if rid is not None else None for rid in row] for row in data["room_id"]],
        rooms={str(k): dict(v) for k, v in data["rooms"].items()},
        stairs_links=links,
        building_contour=contour,
        assumptions=[str(a) for a in data.get("assumptions", [])],
    )


def load_floor(path: Path) -> FloorGrid:
    """Membaca satu file JSON denah menjadi FloorGrid."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return dict_to_floor(data)


def save_floor(floor: FloorGrid, path: Path) -> None:
    """Menyimpan FloorGrid ke satu file JSON dengan format rapi."""
    payload = floor.to_dict()
    validate_floor_payload(payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def list_floor_metadata(
    maps_dir: Path = MAPS_DIR,
    drafts_dir: Path = DRAFTS_DIR,
) -> list[dict[str, Any]]:
    """Mendaftar ringkasan seluruh file JSON lantai di data/maps/."""
    items: list[dict[str, Any]] = []
    if not maps_dir.exists():
        return items
    for path in sorted(maps_dir.glob("*.json")):
        floor = load_floor(path)
        items.append(
            {
                "floor_id": floor.floor_id,
                "building": floor.building,
                "label": floor.label,
                "is_ground_floor": floor.is_ground_floor,
                "elevation": floor.elevation,
                "rows": floor.rows,
                "cols": floor.cols,
                "has_draft": draft_json_path(floor.floor_id, drafts_dir).exists(),
            }
        )
    return items


def load_building_floors(building_id: str, maps_dir: Path = MAPS_DIR) -> Building:
    """Memuat seluruh lantai milik satu building_id menjadi objek Building."""
    building = Building(building_id=building_id)
    if not maps_dir.exists():
        return building
    for path in sorted(maps_dir.glob("*.json")):
        floor = load_floor(path)
        if floor.building == building_id:
            building.floors[floor.floor_id] = floor
    return building
