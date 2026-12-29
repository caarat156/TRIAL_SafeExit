"""Pencatat metrik per tick: waktu, paparan, kepadatan pintu/tangga, dan pemakaian EXIT."""

from __future__ import annotations

from safeexit.algorithms.cost import Graph
from safeexit.models import Building, Coord, RunMetrics


def density_map(graph: Graph, positions: dict[int, Coord]) -> dict[Coord, float]:
    """rho(v): fraksi sel terisi pada jendela 3x3 di sekitar v.

    # ASUMSI: penghuni di balik dinding tidak dihitung karena tidak menghalangi jalan.
    """
    counts: dict[Coord, int] = {}
    for cell in positions.values():
        for affected in [cell, *graph[cell]]:
            counts[affected] = counts.get(affected, 0) + 1
    return {cell: count / 9 for cell, count in counts.items()}


class MetricsRecorder:
    """Mengumpulkan angka selama run lalu merangkumnya menjadi RunMetrics."""

    def __init__(self, building: Building, graph: Graph) -> None:
        self.graph = graph
        self.bottlenecks = [
            (floor_id, r, c)
            for floor_id, r, c in graph
            if building.floors[floor_id].cells[r][c] in ("DOOR", "STAIR", "EXIT")
        ]
        self.exit_ticks: list[int] = []
        self.exit_usage: dict[Coord, int] = {}
        self.exposure_steps = 0
        self.peak_density = 0.0
        self.planning_cpu_seconds = 0.0

    def record_tick(self, positions: dict[int, Coord], hazard: set[Coord]) -> None:
        """Mencatat paparan dan kepadatan puncak setelah semua penghuni bergerak."""
        self.exposure_steps += sum(cell in hazard for cell in positions.values())
        density = density_map(self.graph, positions)
        busiest = max((density.get(cell, 0.0) for cell in self.bottlenecks), default=0.0)
        self.peak_density = max(self.peak_density, busiest)

    def record_exit(self, tick: int, exit_cell: Coord) -> None:
        """Mencatat satu penghuni yang keluar."""
        self.exit_ticks.append(tick)
        self.exit_usage[exit_cell] = self.exit_usage.get(exit_cell, 0) + 1

    def summarize(self, strategy: str, occupants: int, ticks: int) -> RunMetrics:
        """Merangkum run. Waktu total kosong (None) jika ada penghuni yang belum keluar."""
        evacuated = len(self.exit_ticks)
        return RunMetrics(
            strategy=strategy,
            occupants=occupants,
            evacuated=evacuated,
            ticks=ticks,
            total_evacuation_time=max(self.exit_ticks) if evacuated == occupants else None,
            mean_evacuation_time=sum(self.exit_ticks) / evacuated if evacuated else None,
            exposure_steps=self.exposure_steps,
            peak_density=self.peak_density,
            planning_cpu_seconds=self.planning_cpu_seconds,
            exit_usage=self.exit_usage,
        )
