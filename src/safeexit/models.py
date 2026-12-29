"""Tipe data bersama untuk model bangunan, grid lantai, link tangga, dan hasil validasi.

Seluruh struktur dibuat memakai dataclass dan Enum standar Python agar mudah
dibaca dan dijelaskan baris per baris saat demo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

# Tipe koordinat global: (floor_id, row, col)
Coord = tuple[str, int, int]

# # ASUMSI: Simpul tujuan buatan (virtual super-goal) untuk strategi P1.
SUPER_GOAL: Coord = ("__SUPER_GOAL__", -1, -1)

# # ASUMSI: Selisih nomor lantai (floor_span) untuk stair core bridge MVP.
# Biaya langkah tangga = 2 * floor_span.
DEFAULT_FLOOR_SPANS: dict[tuple[str, str], int] = {
    ("gl_lt01", "gl_lt04"): 3,
    ("gl_lt04", "gl_lt01"): 3,
    ("gb_lt01", "gb_lt14"): 13,
    ("gb_lt14", "gb_lt01"): 13,
}


class CellType(str, Enum):
    """Enam jenis sel valid pada grid denah SafeExit."""

    OPEN = "OPEN"
    WALL = "WALL"
    DOOR = "DOOR"
    STAIR = "STAIR"
    EXIT = "EXIT"
    VOID = "VOID"


VALID_CELL_VALUES: set[str] = {cell.value for cell in CellType}
WALKABLE_CELL_VALUES: set[str] = {
    CellType.OPEN.value,
    CellType.DOOR.value,
    CellType.STAIR.value,
    CellType.EXIT.value,
}


@dataclass
class StairLink:
    """Koneksi tangga antarlantai (dua arah, 2 langkah per lantai)."""

    from_row: int
    from_col: int
    to_floor: str
    to_row: int
    to_col: int
    stair_group_id: str = "stair_default"
    direction: str = "both"
    floor_span: int = 1
    cost_ticks: int = 2
    is_stair_core_bridge: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Mengubah StairLink ke dictionary JSON."""
        return {
            "from_row": self.from_row,
            "from_col": self.from_col,
            "to_floor": self.to_floor,
            "to_row": self.to_row,
            "to_col": self.to_col,
            "stair_group_id": self.stair_group_id,
            "direction": self.direction,
            "floor_span": self.floor_span,
            "cost_ticks": self.cost_ticks,
            "is_stair_core_bridge": self.is_stair_core_bridge,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StairLink:
        """Membaca StairLink dari dictionary JSON."""
        span = int(data.get("floor_span", 1))
        cost = int(data.get("cost_ticks", 2 * span))
        return cls(
            from_row=int(data["from_row"]),
            from_col=int(data["from_col"]),
            to_floor=str(data["to_floor"]),
            to_row=int(data["to_row"]),
            to_col=int(data["to_col"]),
            stair_group_id=str(data.get("stair_group_id", "stair_default")),
            direction=str(data.get("direction", "both")),
            floor_span=span,
            cost_ticks=cost,
            is_stair_core_bridge=bool(data.get("is_stair_core_bridge", span > 1)),
        )


@dataclass
class FloorGrid:
    """Representasi satu lantai gedung dalam bentuk grid 2D."""

    schema_version: str
    floor_id: str
    building: str
    label: str
    is_ground_floor: bool
    elevation: float
    cell_size_m: float
    rows: int
    cols: int
    source: dict[str, Any]
    cells: list[list[str]]
    room_id: list[list[str | None]]
    rooms: dict[str, dict[str, str]]
    stairs_links: list[StairLink] = field(default_factory=list)
    building_contour: list[list[int]] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)

    def in_bounds(self, row: int, col: int) -> bool:
        """Mengecek apakah koordinat (row, col) berada di dalam grid."""
        return 0 <= row < self.rows and 0 <= col < self.cols

    def cell_at(self, row: int, col: int) -> str:
        """Mengembalikan tipe sel di (row, col)."""
        return self.cells[row][col]

    def to_dict(self) -> dict[str, Any]:
        """Menyusun dictionary JSON lengkap siap simpan."""
        return {
            "schema_version": self.schema_version,
            "floor_id": self.floor_id,
            "building": self.building,
            "label": self.label,
            "is_ground_floor": self.is_ground_floor,
            "elevation": self.elevation,
            "cell_size_m": self.cell_size_m,
            "rows": self.rows,
            "cols": self.cols,
            "source": self.source,
            "cells": self.cells,
            "room_id": self.room_id,
            "rooms": self.rooms,
            "stairs_links": [link.to_dict() for link in self.stairs_links],
            "building_contour": self.building_contour,
            "assumptions": self.assumptions,
        }


@dataclass
class Building:
    """Kumpulan lantai dalam satu graf gedung (GL atau GB secara terpisah pada MVP)."""

    building_id: str
    floors: dict[str, FloorGrid] = field(default_factory=dict)

    def get_floor(self, floor_id: str) -> FloorGrid | None:
        """Mengambil objek FloorGrid berdasarkan floor_id."""
        return self.floors.get(floor_id)

    def get_exits(self) -> list[Coord]:
        """Mengembalikan seluruh koordinat sel EXIT di semua lantai gedung."""
        exits: list[Coord] = []
        for floor_id, floor in self.floors.items():
            for r in range(floor.rows):
                for c in range(floor.cols):
                    if floor.cells[r][c] == CellType.EXIT.value:
                        exits.append((floor_id, r, c))
        return exits


@dataclass(frozen=True)
class SimConfig:
    """Parameter satu run simulasi. # ASUMSI: nilai default dari docs/ASSUMPTIONS.md (A9-A13)."""

    occupants: int = 100
    seed: int = 0
    max_ticks: int = 600
    p_fire: float = 0.10
    door_fire_factor: float = 0.5
    burn_ticks: int = 30
    smoke_radius: int = 2
    smoke_penalty: float = 5.0
    alpha: float = 1.0
    beta: float = 2.0
    view_radius: int = 5
    detector_radius: int = 5


@dataclass(frozen=True)
class TickSnapshot:
    """Keadaan simulasi di akhir satu tick, untuk animasi dan pemeriksaan."""

    tick: int
    positions: dict[int, Coord]
    fire: set[Coord]
    smoke: set[Coord]
    # Rute tiap penghuni: dari posisinya sampai sel EXIT; kosong jika tidak ada jalur.
    routes: dict[int, list[Coord]]
    # Penghuni yang sedang di dalam tangga (tidak ada di positions) -> sel tangga tujuannya.
    on_stairs: dict[int, Coord]


@dataclass(frozen=True)
class RunMetrics:
    """Metrik satu run sesuai Bab 2.2 proposal."""

    strategy: str
    occupants: int
    evacuated: int
    ticks: int
    total_evacuation_time: int | None
    mean_evacuation_time: float | None
    exposure_steps: int
    peak_density: float
    planning_cpu_seconds: float
    exit_usage: dict[Coord, int]

    @property
    def evacuated_percent(self) -> float:
        """Persentase penghuni yang berhasil keluar."""
        return 100 * self.evacuated / self.occupants


@dataclass
class ValidationReport:
    """Hasil pemeriksaan konektivitas dan struktur gedung oleh validator BFS."""

    building_id: str
    floor_ids: list[str]
    is_valid: bool
    exit_count: int
    isolated_rooms: list[dict[str, Any]] = field(default_factory=list)
    unreachable_exits: list[dict[str, Any]] = field(default_factory=list)
    unpaired_stairs: list[dict[str, Any]] = field(default_factory=list)
    invalid_stair_links: list[dict[str, Any]] = field(default_factory=list)
    unreachable_open_cells: list[dict[str, Any]] = field(default_factory=list)
    exit_on_upper_floor: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Mengubah ValidationReport ke dictionary JSON untuk REST API dan UI editor."""
        return {
            "building_id": self.building_id,
            "floor_ids": self.floor_ids,
            "is_valid": self.is_valid,
            "exit_count": self.exit_count,
            "isolated_rooms": self.isolated_rooms,
            "unreachable_exits": self.unreachable_exits,
            "unpaired_stairs": self.unpaired_stairs,
            "invalid_stair_links": self.invalid_stair_links,
            "unreachable_open_cells": self.unreachable_open_cells,
            "exit_on_upper_floor": self.exit_on_upper_floor,
            "summary": self.summary,
        }
