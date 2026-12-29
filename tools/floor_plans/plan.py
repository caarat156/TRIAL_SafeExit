"""Tabel digitalisasi. Kotak = (baris atas, kolom kiri, baris bawah, kolom kanan), inklusif."""

from __future__ import annotations

from dataclasses import dataclass, field

Box = tuple[int, int, int, int]
Cell = tuple[int, int]


@dataclass
class Plan:
    rows: int
    cols: int
    elevation: float
    # Pojok kiri atas grid dan skala pada PDF 150 dpi atau PNG asli.
    origin: Cell
    px_per_m: float
    BUILDING_BOXES: list[Box] = field(default_factory=list)
    ROOMS: dict[str, tuple[str, str, list[Box]]] = field(default_factory=dict)
    WALLS: list[Box] = field(default_factory=list)
    VOID_AREAS: list[Box] = field(default_factory=list)
    DOORS: list[Cell] = field(default_factory=list)
    STAIRS: dict[str, Cell] = field(default_factory=dict)
    # Hanya jika bordes untuk naik berbeda dari bordes untuk turun.
    UP_LANDINGS: dict[str, Cell] = field(default_factory=dict)
    EXITS: dict[str, tuple[str, list[Box]]] = field(default_factory=dict)
    ASSUMPTIONS: list[str] = field(default_factory=list)

    def room(self, key: str, name: str, kind: str, *boxes: Box, doors: tuple[Cell, ...] = ()) -> None:
        if key in self.ROOMS:
            raise ValueError(f"ID ruangan berulang: {key}")
        self.ROOMS[key] = (name, kind, list(boxes))
        self.DOORS.extend(doors)

    def stair(self, key: str, name: str, landing: Cell, *boxes: Box, doors: tuple[Cell, ...] = ()) -> None:
        self.room(key, name, "stairwell", *boxes, doors=doors)
        self.STAIRS[key] = landing
