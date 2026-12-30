"""Menjalankan evaluasi massal Bab 2.2 proposal secara paralel, satu baris CSV per run.

CSV ditulis setiap run selesai. Jika program terhenti, jalankan perintah yang sama lagi:
run yang sudah ada di CSV dilewati.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor, as_completed
from copy import deepcopy
from dataclasses import astuple, asdict, dataclass, fields
from functools import lru_cache
from pathlib import Path
from typing import Any

from safeexit.algorithms.cost import add_stairs, add_super_goal, build_neighbors, cells_within
from safeexit.algorithms.cost import stair_steps
from safeexit.map_io import MAPS_DIR, PROJECT_ROOT, load_building_floors
from safeexit.models import SUPER_GOAL, Building, CellType, SimConfig
from safeexit.simulation import STRATEGIES, run_simulation
from safeexit.strategies.p2 import group_exit_cells

FIRE_POINTS_PATH = PROJECT_ROOT / "data" / "scenarios" / "fire_points.json"
RESULTS_PATH = PROJECT_ROOT / "results" / "evaluation_runs.csv"
OCCUPANT_COUNTS = (100, 250, 500)
SEEDS = 30

# ASUMSI: proposal menyebut faktor yang diuji tetapi tidak nilainya (A37).
SENSITIVITY_VALUES: dict[str, tuple[float, ...]] = {
    "p_fire": (0.05, 0.20),
    "alpha": (0.0, 3.0),
    "beta": (0.0, 5.0),
    "closed_exits": (2, 4),
}
SENSITIVITY_OCCUPANTS = 250
SENSITIVITY_SEEDS = 5


@dataclass(frozen=True)
class RunSpec:
    """Satu run. Lima strategi dengan isian lain yang sama membentuk satu pasangan."""

    fire_id: str
    occupants: int
    seed: int
    strategy: str
    p_fire: float = SimConfig.p_fire
    alpha: float = SimConfig.alpha
    beta: float = SimConfig.beta
    closed_exits: int = 0
    experiment: str = "main"


SPEC_COLUMNS = [f.name for f in fields(RunSpec)]
COLUMNS = SPEC_COLUMNS + [
    "building",
    "evacuated",
    "ticks",
    "total_evacuation_time",
    "mean_evacuation_time",
    "exposure_steps",
    "peak_density",
    "planning_cpu_seconds",
    "code_version",
]


def load_fire_points() -> list[dict[str, Any]]:
    """Membaca 10 titik api evaluasi."""
    return json.loads(FIRE_POINTS_PATH.read_text(encoding="utf-8"))["points"]


def main_specs(seeds: Iterable[int]) -> list[RunSpec]:
    """Titik api x jumlah penghuni x seed x strategi; seed terluar agar hasil sementara seimbang."""
    return [
        RunSpec(point["id"], occupants, seed, strategy)
        for seed in seeds
        for point in load_fire_points()
        for occupants in OCCUPANT_COUNTS
        for strategy in STRATEGIES
    ]


def sensitivity_specs(seeds: Iterable[int]) -> list[RunSpec]:
    """Mengubah satu faktor setiap kali; nilai default sudah tercakup di eksperimen utama.

    B1 dan B3 tidak memakai alpha dan beta, jadi hasilnya sama dengan nilai default.
    """
    return [
        RunSpec(
            point["id"],
            SENSITIVITY_OCCUPANTS,
            seed,
            strategy,
            **{factor: value},
            experiment="sensitivity",
        )
        for seed in seeds
        for point in load_fire_points()
        for factor, values in SENSITIVITY_VALUES.items()
        for value in values
        for strategy in STRATEGIES
        if factor not in ("alpha", "beta") or strategy not in ("B1", "B3")
    ]


def close_exits(building: Building, count: int, seed: int) -> Building:
    """Menutup `count` pintu keluar acak tanpa mengurung siapa pun; seed sama, pintu sama.

    # ASUMSI: pintu terkunci sejak awal dan semua strategi mengetahuinya.
    """
    closed = deepcopy(building)
    doors = group_exit_cells(build_neighbors(building), building.get_exits())
    random.Random(f"{seed}-doors").shuffle(doors)
    for door in doors:
        if count == 0:
            break
        for floor_id, r, c in door:
            closed.floors[floor_id].cells[r][c] = CellType.WALL.value
        graph = add_stairs(build_neighbors(closed), stair_steps(closed))
        reachable = cells_within(
            add_super_goal(graph, closed.get_exits()), SUPER_GOAL, radius=len(graph)
        )
        if len(reachable) == len(graph) + 1:
            count -= 1
            continue
        for floor_id, r, c in door:
            closed.floors[floor_id].cells[r][c] = CellType.EXIT.value
    if count:
        raise ValueError(f"{count} pintu lagi tidak bisa ditutup tanpa mengurung penghuni.")
    return closed


@lru_cache
def _load_building(building_id: str, closed_exits: int, seed: int) -> Building:
    building = load_building_floors(building_id)
    return close_exits(building, closed_exits, seed) if closed_exits else building


@lru_cache
def code_version() -> str:
    """Sidik jari kode simulasi, denah, dan titik api, agar hasil beda versi tidak tercampur."""
    source = Path(__file__).parent
    names = ("models", "map_io", "validator", "simulation", "fire", "perception", "metrics")
    files = [source / f"{name}.py" for name in names]
    files += sorted((source / "strategies").glob("*.py"))
    files += sorted((source / "algorithms").glob("*.py"))
    files += [*sorted(MAPS_DIR.glob("*.json")), FIRE_POINTS_PATH]
    return hashlib.sha256(b"".join(path.read_bytes() for path in files)).hexdigest()[:12]


def run_spec(spec: RunSpec) -> dict[str, Any]:
    """Menjalankan satu run dan mengembalikan satu baris CSV."""
    point = next(p for p in load_fire_points() if p["id"] == spec.fire_id)
    building = _load_building(
        point["building"], spec.closed_exits, spec.seed if spec.closed_exits else 0
    )
    config = SimConfig(
        occupants=spec.occupants,
        seed=spec.seed,
        p_fire=spec.p_fire,
        alpha=spec.alpha,
        beta=spec.beta,
    )
    fire = (point["floor"], point["row"], point["col"])
    metrics = asdict(run_simulation(building, spec.strategy, config, fire))
    row = metrics | asdict(spec)
    row |= {"building": point["building"], "code_version": code_version()}
    return {column: row[column] for column in COLUMNS}


def _finished_runs(path: Path) -> set[tuple[str, ...]]:
    """Membaca run yang sudah ada dan membuang baris terakhir yang belum selesai ditulis."""
    if not path.exists():
        return set()
    content = path.read_bytes()
    complete = content[: content.rfind(b"\n") + 1]
    if complete != content:
        path.write_bytes(complete)
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    if any(row["code_version"] != code_version() for row in rows):
        raise ValueError(f"{path} berisi hasil dari versi simulator lain; pakai file baru.")
    return {tuple(row[column] for column in SPEC_COLUMNS) for row in rows}


def run_all(specs: list[RunSpec], path: Path, workers: int) -> int:
    """Menjalankan run yang belum ada di CSV; mengembalikan jumlah run baru."""
    finished = _finished_runs(path)
    pending = [spec for spec in specs if tuple(map(str, astuple(spec))) not in finished]
    path.parent.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    is_new = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, COLUMNS)
        if is_new:
            writer.writeheader()
        with ProcessPoolExecutor(workers) as pool:
            futures = {pool.submit(run_spec, spec): spec for spec in pending}
            for done, future in enumerate(as_completed(futures), start=1):
                # Satu run yang gagal tidak boleh membuang hasil run lain.
                if error := future.exception():
                    failures.append(f"{futures[future]}: {error!r}")
                    print(f"GAGAL {failures[-1]}", flush=True)
                    continue
                writer.writerow(future.result())
                file.flush()
                if done % 50 == 0 or done == len(pending):
                    print(f"{done}/{len(pending)} run selesai", flush=True)
    if failures:
        raise ValueError(f"{len(failures)} run gagal:\n" + "\n".join(failures))
    return len(pending)


def main() -> None:
    """Membaca pilihan dari baris perintah lalu menjalankan eksperimen."""
    parser = argparse.ArgumentParser(description="Jalankan evaluasi massal SafeExit ke CSV.")
    parser.add_argument("experiment", choices=["main", "sensitivity"])
    parser.add_argument("--seeds", type=int, help="Jumlah seed per kombinasi (untuk uji coba).")
    parser.add_argument("--output", type=Path, default=RESULTS_PATH)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    args = parser.parse_args()
    if args.experiment == "main":
        specs = main_specs(range(args.seeds or SEEDS))
    else:
        specs = sensitivity_specs(range(args.seeds or SENSITIVITY_SEEDS))
    try:
        run_all(specs, args.output, args.workers)
    except ValueError as error:
        raise SystemExit(f"Gagal: {error}") from error


if __name__ == "__main__":
    main()
