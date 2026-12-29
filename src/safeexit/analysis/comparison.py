"""Perbandingan semua strategi pada skenario yang sama, dirata-rata dari beberapa seed."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

from safeexit.models import Building, Coord, RunMetrics, SimConfig
from safeexit.placement import RoomCounts, spawn_in_rooms
from safeexit.simulation import STRATEGIES, run_simulation


@dataclass(frozen=True)
class ComparisonRow:
    """Rata-rata metrik satu strategi."""

    strategy: str
    runs: int
    completed_runs: int
    evacuated_percent: float
    evacuation_time: float | None
    exposure_steps: float
    peak_density: float
    planning_cpu_seconds: float


def compare_strategies(
    building: Building,
    config: SimConfig,
    fire_start: Coord,
    runs: int,
    on_progress: Callable[[str, float], None] | None = None,
    people: RoomCounts | None = None,
) -> list[ComparisonRow]:
    """Menjalankan tiap strategi `runs` kali; run ke-i memakai seed yang sama di semua strategi.

    `people` = jumlah orang per ruangan; None berarti disebar acak di seluruh gedung.
    """
    rows: list[ComparisonRow] = []
    total = len(STRATEGIES) * runs
    done = 0
    for strategy in STRATEGIES:
        results: list[RunMetrics] = []
        for i in range(runs):
            if on_progress is not None:
                on_progress(strategy, done / total)
            run_config = replace(config, seed=config.seed + i)
            starts = None
            if people is not None:
                starts = spawn_in_rooms(building, people, fire_start, run_config.seed)
            results.append(run_simulation(building, strategy, run_config, fire_start, starts))
            done += 1
        rows.append(summarize_runs(strategy, results))
    return rows


def summarize_runs(strategy: str, results: list[RunMetrics]) -> ComparisonRow:
    """Merata-rata metrik. Waktu evakuasi kosong jika ada run yang tidak tuntas.

    Merata-rata hanya run yang tuntas akan membuat strategi yang gagal tampak cepat.
    """
    times = [m.total_evacuation_time for m in results if m.total_evacuation_time is not None]
    count = len(results)
    return ComparisonRow(
        strategy=strategy,
        runs=count,
        completed_runs=len(times),
        evacuated_percent=sum(m.evacuated_percent for m in results) / count,
        evacuation_time=sum(times) / count if len(times) == count else None,
        exposure_steps=sum(m.exposure_steps for m in results) / count,
        peak_density=sum(m.peak_density for m in results) / count,
        planning_cpu_seconds=sum(m.planning_cpu_seconds for m in results) / count,
    )
