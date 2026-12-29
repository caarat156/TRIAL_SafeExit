"""Validator konektivitas gedung berbasis BFS (ditulis sendiri tanpa library graf).

Aturan yang diperiksa:
1. Setiap room_id yang memiliki sel walkable (OPEN/DOOR/STAIR) wajib punya jalur
   ke minimal satu EXIT (melewati OPEN, DOOR, STAIR, dan stairs_links).
2. EXIT yang tidak memiliki jalur masuk (tidak terhubung ke sel OPEN/DOOR/STAIR).
3. Sel STAIR tanpa pasangan valid di stairs_links (dan link tidak valid/asimetris).
4. Sel OPEN yang tidak terjangkau dari mana pun menuju EXIT.
5. EXIT hanya boleh ditempatkan di lantai dasar (is_ground_floor=True).

Catatan gerak: 8 arah TANPA corner-cutting (langkah diagonal dilarang jika salah
satu sel ortogonal tetangganya WALL atau VOID). # ASUMSI: Sesuai keputusan rencana.
"""

from __future__ import annotations

from collections import deque
from typing import Any

from safeexit.models import Building, CellType, Coord, FloorGrid, ValidationReport

# Arah 4 ortogonal dan 4 diagonal
ORTHO_DIRS: tuple[tuple[int, int], ...] = ((-1, 0), (1, 0), (0, -1), (0, 1))
DIAG_DIRS: tuple[tuple[int, int], ...] = ((-1, -1), (-1, 1), (1, -1), (1, 1))
PASSABLE_TYPES: set[str] = {
    CellType.OPEN.value,
    CellType.DOOR.value,
    CellType.STAIR.value,
    CellType.EXIT.value,
}


def _is_passable(floor: FloorGrid, row: int, col: int) -> bool:
    """Mengecek apakah sel dapat dilalui penghuni."""
    if not floor.in_bounds(row, col):
        return False
    return floor.cells[row][col] in PASSABLE_TYPES


def _build_stair_adjacency(
    building: Building,
) -> tuple[dict[Coord, list[Coord]], list[dict[str, Any]], set[Coord]]:
    """Membangun peta koneksi antarlantai dari stairs_links sekaligus mengecek validitasnya."""
    adjacency: dict[Coord, list[Coord]] = {}
    invalid_links: list[dict[str, Any]] = []
    paired_stairs: set[Coord] = set()

    for floor_id, floor in building.floors.items():
        for link in floor.stairs_links:
            src: Coord = (floor_id, link.from_row, link.from_col)
            dst: Coord = (link.to_floor, link.to_row, link.to_col)
            dst_floor = building.get_floor(link.to_floor)

            if not floor.in_bounds(link.from_row, link.from_col) or floor.cells[link.from_row][link.from_col] != CellType.STAIR.value:
                invalid_links.append(
                    {"floor_id": floor_id, "row": link.from_row, "col": link.from_col, "reason": "Sel asal bukan STAIR."}
                )
                continue
            if dst_floor is None:
                invalid_links.append(
                    {"floor_id": floor_id, "row": link.from_row, "col": link.from_col, "reason": f"Lantai tujuan '{link.to_floor}' tidak ditemukan."}
                )
                continue
            if not dst_floor.in_bounds(link.to_row, link.to_col) or dst_floor.cells[link.to_row][link.to_col] != CellType.STAIR.value:
                invalid_links.append(
                    {"floor_id": floor_id, "row": link.from_row, "col": link.from_col, "reason": f"Sel tujuan di {link.to_floor} ({link.to_row},{link.to_col}) bukan STAIR."}
                )
                continue

            # Tambah koneksi sesuai arah link (default: dua arah)
            adjacency.setdefault(src, []).append(dst)
            paired_stairs.add(src)
            if link.direction == "both":
                adjacency.setdefault(dst, []).append(src)
                paired_stairs.add(dst)

    return adjacency, invalid_links, paired_stairs


def _neighbors_for_bfs(
    building: Building,
    coord: Coord,
    stair_adj: dict[Coord, list[Coord]],
) -> list[Coord]:
    """Mengembalikan tetangga 8 arah (tanpa corner-cutting) + koneksi tangga lintas lantai."""
    floor_id, r, c = coord
    floor = building.floors[floor_id]
    neighbors: list[Coord] = []

    for dr, dc in ORTHO_DIRS:
        nr, nc = r + dr, c + dc
        if _is_passable(floor, nr, nc):
            neighbors.append((floor_id, nr, nc))

    # # ASUMSI: Diagonal dilarang bila salah satu tetangga ortogonal tidak passable (WALL/VOID).
    for dr, dc in DIAG_DIRS:
        nr, nc = r + dr, c + dc
        if not _is_passable(floor, nr, nc):
            continue
        if _is_passable(floor, r + dr, c) and _is_passable(floor, r, c + dc):
            neighbors.append((floor_id, nr, nc))

    for linked in stair_adj.get(coord, []):
        neighbors.append(linked)

    return neighbors


def _bfs_reachable_from_exits(
    building: Building,
    exits: list[Coord],
    stair_adj: dict[Coord, list[Coord]],
) -> set[Coord]:
    """Menjalankan multi-source BFS dari seluruh EXIT untuk menemukan semua sel yang punya jalur keluar."""
    visited: set[Coord] = set(exits)
    queue: deque[Coord] = deque(exits)

    while queue:
        current = queue.popleft()
        for neighbor in _neighbors_for_bfs(building, current, stair_adj):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    return visited


def validate_building(building: Building) -> ValidationReport:
    """Menjalankan seluruh pemeriksaan validator BFS pada satu Building."""
    floor_ids = sorted(building.floors.keys())
    exits = building.get_exits()
    stair_adj, invalid_stair_links, paired_stairs = _build_stair_adjacency(building)

    # 1. Periksa EXIT di lantai atas
    exit_on_upper_floor: list[dict[str, Any]] = []
    for floor_id, r, c in exits:
        if not building.floors[floor_id].is_ground_floor:
            exit_on_upper_floor.append({"floor_id": floor_id, "row": r, "col": c})

    # 2. Multi-source BFS dari semua EXIT
    reachable = _bfs_reachable_from_exits(building, exits, stair_adj)

    # 3. Periksa setiap room_id apakah punya minimal 1 sel walkable yang mencapai EXIT
    room_cells: dict[tuple[str, str], list[dict[str, int]]] = {}
    for floor_id, floor in building.floors.items():
        for r in range(floor.rows):
            for c in range(floor.cols):
                rid = floor.room_id[r][c]
                cell_type = floor.cells[r][c]
                if rid is not None and cell_type in PASSABLE_TYPES:
                    room_cells.setdefault((floor_id, rid), []).append({"row": r, "col": c})

    isolated_rooms: list[dict[str, Any]] = []
    for (floor_id, rid), coords in sorted(room_cells.items()):
        has_path = any((floor_id, item["row"], item["col"]) in reachable for item in coords)
        if not has_path:
            room_name = building.floors[floor_id].rooms.get(rid, {}).get("name", rid)
            isolated_rooms.append(
                {
                    "floor_id": floor_id,
                    "room_id": rid,
                    "name": room_name,
                    "cell_count": len(coords),
                    "sample_cells": coords[:50],
                }
            )

    # 4. Periksa EXIT tanpa jalur masuk (tidak bertetangga dengan sel OPEN/DOOR/STAIR)
    unreachable_exits: list[dict[str, Any]] = []
    for coord in exits:
        neighbors = _neighbors_for_bfs(building, coord, stair_adj)
        has_entry = any(
            building.floors[n[0]].cells[n[1]][n[2]] != CellType.EXIT.value
            for n in neighbors
        )
        if not has_entry:
            unreachable_exits.append({"floor_id": coord[0], "row": coord[1], "col": coord[2]})

    # 5. Periksa sel STAIR tanpa pasangan di stairs_links
    unpaired_stairs: list[dict[str, Any]] = []
    for floor_id, floor in building.floors.items():
        for r in range(floor.rows):
            for c in range(floor.cols):
                if floor.cells[r][c] == CellType.STAIR.value:
                    if (floor_id, r, c) not in paired_stairs:
                        unpaired_stairs.append({"floor_id": floor_id, "row": r, "col": c})

    # 6. Periksa sel OPEN yang tidak terjangkau dari EXIT mana pun
    unreachable_open_cells: list[dict[str, Any]] = []
    for floor_id, floor in building.floors.items():
        for r in range(floor.rows):
            for c in range(floor.cols):
                if floor.cells[r][c] == CellType.OPEN.value and (floor_id, r, c) not in reachable:
                    unreachable_open_cells.append({"floor_id": floor_id, "row": r, "col": c})

    is_valid = (
        len(exits) > 0
        and not isolated_rooms
        and not unreachable_exits
        and not unpaired_stairs
        and not invalid_stair_links
        and not unreachable_open_cells
        and not exit_on_upper_floor
    )

    if is_valid:
        summary = f"Valid: {len(exits)} EXIT, seluruh ruangan dan sel OPEN terjangkau."
    else:
        summary = (
            f"Perlu perbaikan: {len(isolated_rooms)} ruang terisolasi, "
            f"{len(unreachable_exits)} EXIT tanpa jalur masuk, "
            f"{len(unpaired_stairs)} sel STAIR tanpa pasangan, "
            f"{len(invalid_stair_links)} link tangga tidak valid, "
            f"{len(unreachable_open_cells)} sel OPEN tidak terjangkau, "
            f"{len(exit_on_upper_floor)} EXIT di lantai atas."
        )

    return ValidationReport(
        building_id=building.building_id,
        floor_ids=floor_ids,
        is_valid=is_valid,
        exit_count=len(exits),
        isolated_rooms=isolated_rooms,
        unreachable_exits=unreachable_exits,
        unpaired_stairs=unpaired_stairs,
        invalid_stair_links=invalid_stair_links,
        unreachable_open_cells=unreachable_open_cells,
        exit_on_upper_floor=exit_on_upper_floor,
        summary=summary,
    )
