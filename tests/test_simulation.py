"""Unit test pergerakan, pengamatan, metrik, dan run P1 satu lantai."""

import random
from dataclasses import replace

import pytest

from grid_helper import make_building
from safeexit.algorithms.cost import build_neighbors
from safeexit.map_io import MAPS_DIR, load_floor
from safeexit.models import Building, SimConfig
from safeexit.perception import Perception
from safeexit.simulation import resolve_moves, run_simulation

NO_SPREAD = SimConfig(p_fire=0.0, smoke_radius=0)


def main_building_floor_1() -> Building:
    return Building("main_building", {"gl_lt01": load_floor(MAPS_DIR / "gl_lt01.json")})


def test_contested_cell_goes_to_one_random_winner() -> None:
    a, b, target = ("f1", 0, 0), ("f1", 0, 2), ("f1", 0, 1)
    winners = set()
    for seed in range(20):
        result = resolve_moves({0: a, 1: b}, {0: target, 1: target}, random.Random(seed))
        assert sorted(result.values()) in ([a, target], [target, b])
        winners.add(0 if result[0] == target else 1)
    assert winners == {0, 1}


def test_occupied_cell_cannot_be_entered() -> None:
    a, b = ("f1", 0, 0), ("f1", 0, 1)
    assert resolve_moves({0: a, 1: b}, {0: b, 1: a}, random.Random(0)) == {0: a, 1: b}


def test_perception_is_local_and_remembers() -> None:
    building = make_building(["." * 21])
    config = SimConfig(view_radius=3, detector_radius=1, burn_ticks=5)
    perception = Perception(building, build_neighbors(building), config)
    assert perception.detectors == [("f1", 0, 10)]
    near, far = ("f1", 0, 2), ("f1", 0, 20)
    assert perception.observe(1, [("f1", 0, 0)], {near, far}, set()) == ({near}, set())
    # Penghuni pergi: api yang pernah terlihat tetap diingat selama durasi terbakar.
    assert perception.observe(2, [], {near, far}, set()) == ({near}, set())
    assert perception.observe(7, [], {far}, set()) == (set(), set())
    # Detektor melihat tanpa penghuni, dan api padam yang terlihat langsung dilupakan.
    assert perception.observe(8, [], {("f1", 0, 11)}, set()) == ({("f1", 0, 11)}, set())
    assert perception.observe(9, [], set(), set()) == (set(), set())


def test_single_occupant_metrics_are_exact() -> None:
    """Jalur lurus: 4 langkah ke EXIT, tanpa paparan karena api terpisah dinding."""
    building = make_building(["....E", "#####", "....."])
    result = run_simulation(building, "P1", NO_SPREAD, ("f1", 2, 0), starts=[("f1", 0, 0)])
    assert result.evacuated == 1
    assert result.total_evacuation_time == 4
    assert result.mean_evacuation_time == 4
    assert result.exposure_steps == 0
    assert result.exit_usage == {("f1", 0, 4): 1}
    assert result.peak_density == pytest.approx(1 / 9)


def test_smoke_exposure_is_counted() -> None:
    """Api diam di sel 0; asap radius 2 mencakup sel 1 dan 2, penghuni mulai di 1."""
    building = make_building(["......E"])
    config = SimConfig(p_fire=0.0, smoke_radius=2)
    result = run_simulation(building, "P1", config, ("f1", 0, 0), starts=[("f1", 0, 1)])
    # Tick 1 di sel 2 (asap), tick 2 di sel 3 (bersih).
    assert result.exposure_steps == 1
    assert result.total_evacuation_time == 5


def test_blocked_occupant_is_reported_not_evacuated() -> None:
    building = make_building(["..E"])
    config = replace(NO_SPREAD, max_ticks=10)
    result = run_simulation(building, "P1", config, ("f1", 0, 1), starts=[("f1", 0, 0)])
    assert result.evacuated == 0
    assert result.total_evacuation_time is None
    assert result.mean_evacuation_time is None
    assert result.ticks == 10


def test_unsupported_input_is_rejected() -> None:
    building = make_building(["..E"])
    with pytest.raises(ValueError):
        run_simulation(building, "P9", SimConfig(occupants=1), ("f1", 0, 0))
    with pytest.raises(ValueError):
        run_simulation(building, "P1", SimConfig(occupants=3), ("f1", 0, 0))
    with pytest.raises(ValueError, match="EXIT"):
        run_simulation(make_building(["..."]), "P1", SimConfig(occupants=1), ("f1", 0, 0))


def test_p1_runs_end_to_end_on_main_building_floor_1() -> None:
    """100 penghuni di denah asli: aturan gerak dipatuhi tiap tick dan hasil dapat diulang."""
    building = main_building_floor_1()
    neighbors = build_neighbors(building)
    config = SimConfig(occupants=100, seed=1)
    previous: dict = {}

    def check_tick(snapshot) -> None:
        positions = snapshot.positions
        assert len(set(positions.values())) == len(positions)
        for occupant_id, cell in positions.items():
            before = previous.get(occupant_id, cell)
            assert cell == before or cell in neighbors[before]
            if cell != before:
                assert cell not in snapshot.fire
        previous.clear()
        previous.update(positions)

    first = run_simulation(building, "P1", config, ("gl_lt01", 15, 44), on_tick=check_tick)
    second = run_simulation(building, "P1", config, ("gl_lt01", 15, 44))
    assert first.occupants == 100
    assert first.evacuated > 0
    assert sum(first.exit_usage.values()) == first.evacuated
    assert first.planning_cpu_seconds > 0
    assert replace(first, planning_cpu_seconds=0) == replace(second, planning_cpu_seconds=0)
