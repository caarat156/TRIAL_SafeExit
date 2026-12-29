"""Loop simulasi satu gedung: api, pengamatan, perencanaan, gerak, lalu metrik (1 tick = 1 detik)."""

from __future__ import annotations

import random
import time
from collections.abc import Callable

from safeexit.algorithms.cost import Graph, add_stairs, build_neighbors, stair_steps
from safeexit.fire import FireModel
from safeexit.metrics import MetricsRecorder, density_map
from safeexit.models import Building, CellType, Coord, RunMetrics, SimConfig, TickSnapshot
from safeexit.perception import Perception
from safeexit.strategies.b1 import B1Strategy
from safeexit.strategies.b2 import B2Strategy
from safeexit.strategies.b3 import B3Strategy
from safeexit.strategies.p1 import P1Strategy
from safeexit.strategies.p2 import P2Strategy

STRATEGIES = {
    "B1": B1Strategy,
    "B2": B2Strategy,
    "B3": B3Strategy,
    "P1": P1Strategy,
    "P2": P2Strategy,
}


def spawn_occupants(
    building: Building, graph: Graph, fire_start: Coord, config: SimConfig
) -> list[Coord]:
    """Menyebar penghuni acak di sel OPEN; ruangan luas otomatis mendapat lebih banyak."""
    open_cells = [
        cell
        for cell in graph
        if building.floors[cell[0]].cells[cell[1]][cell[2]] == CellType.OPEN.value
        and cell != fire_start
    ]
    if config.occupants > len(open_cells):
        raise ValueError(f"{config.occupants} penghuni melebihi {len(open_cells)} sel kosong.")
    return random.Random(f"{config.seed}-spawn").sample(open_cells, config.occupants)


def resolve_moves(
    positions: dict[int, Coord], moves: dict[int, Coord], rng: random.Random
) -> dict[int, Coord]:
    """Menjalankan gerak serentak: sel harus kosong di awal tick, rebutan diundi acak."""
    occupied = set(positions.values())
    contenders: dict[Coord, list[int]] = {}
    for occupant_id, target in moves.items():
        if target not in occupied:
            contenders.setdefault(target, []).append(occupant_id)

    result = dict(positions)
    for target, occupant_ids in contenders.items():
        result[rng.choice(occupant_ids)] = target
    return result


def run_simulation(
    building: Building,
    strategy_name: str,
    config: SimConfig,
    fire_start: Coord,
    starts: list[Coord] | None = None,
    on_tick: Callable[[TickSnapshot], None] | None = None,
) -> RunMetrics:
    """Menjalankan satu run sampai semua penghuni keluar atau batas waktu tercapai.

    Penghuni yang memakai tangga hilang dari grid, lalu muncul di sel tangga lantai tujuan
    setelah `cost_ticks` tick (2 per lantai).
    # ASUMSI: di dalam tangga tidak ada api, asap, antrean, atau putar balik.
    """
    if strategy_name not in STRATEGIES:
        raise ValueError(f"Strategi '{strategy_name}' belum tersedia. Pilihan: {list(STRATEGIES)}")

    graph = build_neighbors(building)
    stairs = stair_steps(building)
    if not building.get_exits():
        raise ValueError("Denah belum memiliki EXIT.")
    exits = set(building.get_exits())
    # Aliran acak terpisah: seed sama memberi api dan posisi awal sama untuk semua strategi.
    fire_model = FireModel(building, graph, config, random.Random(f"{config.seed}-fire"))
    fire_model.ignite(fire_start)
    if starts is None:
        starts = spawn_occupants(building, graph, fire_start, config)
    positions = dict(enumerate(starts))
    # Penghuni di dalam tangga -> (sel tujuan, tick tiba paling cepat).
    on_stairs: dict[int, tuple[Coord, int]] = {}
    conflict_rng = random.Random(f"{config.seed}-conflict")

    perception = Perception(building, graph, config)
    recorder = MetricsRecorder(building, graph)
    cpu_start = time.thread_time()
    strategy = STRATEGIES[strategy_name](building, add_stairs(graph, stairs), config)
    recorder.planning_cpu_seconds += time.thread_time() - cpu_start

    tick = 0
    while (positions or on_stairs) and tick < config.max_ticks:
        tick += 1
        fire_model.step()
        fire, smoke = fire_model.burning, fire_model.smoke()
        known_fire, known_smoke = perception.observe(tick, positions.values(), fire, smoke)
        density = density_map(graph, positions)

        cpu_start = time.thread_time()
        moves = strategy.choose_moves(positions, known_fire, known_smoke, density)
        recorder.planning_cpu_seconds += time.thread_time() - cpu_start

        entering = {
            person: target for person, target in moves.items() if (positions[person], target) in stairs
        }
        walking = {person: cell for person, cell in moves.items() if person not in entering}
        # Yang tiba ikut berebut sel seperti pejalan kaki; jika kalah atau sel terbakar, menunggu.
        arriving = {
            person: landing
            for person, (landing, arrival) in on_stairs.items()
            if arrival <= tick and landing not in fire
        }
        positions = resolve_moves(positions, walking | arriving, conflict_rng)
        for person in arriving:
            if person in positions:
                del on_stairs[person]
        for person, landing in entering.items():
            # Tick ini sudah terhitung sebagai langkah pertama.
            on_stairs[person] = (landing, tick + stairs[positions.pop(person), landing] - 1)

        recorder.record_tick(positions, fire | smoke)
        if on_tick is not None:
            routes = strategy.planned_routes(positions)
            landings = {person: landing for person, (landing, _) in on_stairs.items()}
            on_tick(TickSnapshot(tick, dict(positions), fire, smoke, routes, landings))
        for occupant_id, cell in list(positions.items()):
            if cell in exits:
                recorder.record_exit(tick, cell)
                del positions[occupant_id]

    return recorder.summarize(strategy_name, len(starts), tick)
