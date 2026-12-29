"""Unit test strategi B1, B2, B3, dan P2 (P1 diuji di test_simulation.py)."""

from dataclasses import replace

import pytest

from grid_helper import make_building, make_two_floor_building
from safeexit.algorithms.cost import add_stairs, build_neighbors, stair_steps
from safeexit.map_io import MAPS_DIR, load_floor
from safeexit.models import Building, SimConfig
from safeexit.simulation import STRATEGIES, run_simulation

ALL_STRATEGIES = ["B1", "B2", "B3", "P1", "P2"]
NO_SPREAD = SimConfig(p_fire=0.0, smoke_radius=0)


def make_strategy(name: str, building: Building, config: SimConfig = NO_SPREAD):
    return STRATEGIES[name](building, build_neighbors(building), config)


def test_all_five_strategies_are_available() -> None:
    assert list(STRATEGIES) == ALL_STRATEGIES


def test_b1_keeps_its_first_route_and_waits_in_front_of_fire() -> None:
    """EXIT kiri terdekat tertutup api: B1 tetap menunggu, B2 langsung pindah ke EXIT kanan."""
    building = make_building(["E.......E"])
    start, fire = {0: ("f1", 0, 3)}, {("f1", 0, 2)}
    b1, b2 = make_strategy("B1", building), make_strategy("B2", building)
    assert b1.choose_moves(start, set(), set(), {}) == {0: ("f1", 0, 2)}
    assert b1.choose_moves(start, fire, set(), {}) == {}
    assert b1.choose_moves(start, set(), set(), {}) == {0: ("f1", 0, 2)}
    assert b2.choose_moves(start, set(), set(), {}) == {0: ("f1", 0, 2)}
    assert b2.choose_moves(start, fire, set(), {}) == {0: ("f1", 0, 4)}


def test_b2_avoids_crowded_and_smoky_cells() -> None:
    building = make_building(["...", ".#.", "...", "#E#"])
    start = ("f1", 0, 1)
    left, right = ("f1", 0, 0), ("f1", 0, 2)
    b2 = make_strategy("B2", building)
    assert b2.choose_moves({0: start}, set(), {left}, {}) == {0: right}
    assert b2.choose_moves({0: start}, set(), set(), {right: 1.0}) == {0: left}


def test_b3_walks_to_visible_exit() -> None:
    building = make_building(["E.........E"])
    config = replace(NO_SPREAD, view_radius=3)
    b3 = make_strategy("B3", building, config)
    for _ in range(10):
        assert b3.choose_moves({0: ("f1", 0, 3)}, set(), set(), {}) == {0: ("f1", 0, 2)}


def test_b3_moves_randomly_without_visible_exit_but_not_into_fire() -> None:
    building = make_building(["E.........E"])
    b3 = make_strategy("B3", building, replace(NO_SPREAD, view_radius=3))
    here, left, right = ("f1", 0, 5), ("f1", 0, 4), ("f1", 0, 6)
    seen = {b3.choose_moves({0: here}, set(), set(), {})[0] for _ in range(30)}
    assert seen == {left, right}
    seen = {b3.choose_moves({0: here}, {left}, set(), {})[0] for _ in range(30)}
    assert seen == {right}
    assert b3.choose_moves({0: here}, {left, right}, set(), {}) == {}


def test_p2_is_faster_than_p1_when_the_nearest_exit_is_too_narrow() -> None:
    """60 orang lebih dekat ke EXIT 1 sel di kiri, padahal EXIT selebar 4 sel ada di kanan."""
    room = "#..............###############"
    corridor = ".............................E"
    building = make_building(
        ["#" * 30, *[room] * 5, "######++++####################", "E" + "." * 29, *[corridor] * 4]
    )
    starts = [("f1", r, c) for r in range(1, 6) for c in range(1, 13)]
    fire = ("f1", 11, 0)
    p1 = run_simulation(building, "P1", NO_SPREAD, fire, starts=starts)
    p2 = run_simulation(building, "P2", NO_SPREAD, fire, starts=starts)
    assert p1.evacuated == p2.evacuated == 60
    assert p1.exit_usage == {("f1", 7, 0): 60}
    assert p2.exit_usage[("f1", 7, 0)] < 60
    assert p2.mean_evacuation_time < 0.9 * p1.mean_evacuation_time


def test_p2_reruns_ga_only_when_an_exit_becomes_blocked() -> None:
    building = make_building(["E.......E"])
    p2 = make_strategy("P2", building)
    start, left_exit = {0: ("f1", 0, 3)}, ("f1", 0, 0)
    assert p2.choose_moves(start, set(), set(), {}) == {0: ("f1", 0, 2)}
    p2.choose_moves(start, {("f1", 0, 7)}, set(), {})
    assert p2.ga_run_count == 1
    assert p2.choose_moves(start, {left_exit}, set(), {}) == {0: ("f1", 0, 4)}
    p2.choose_moves(start, {left_exit}, set(), {})
    assert p2.ga_run_count == 2


def test_p2_takes_another_exit_when_the_corridor_to_its_exit_burns() -> None:
    """EXIT-nya sendiri tidak terbakar, jadi GA tidak diulang, tetapi penghuni tidak terjebak."""
    p2 = make_strategy("P2", make_building(["E.......E"]))
    start = {0: ("f1", 0, 3)}
    p2.choose_moves(start, set(), set(), {})
    assert p2.choose_moves(start, {("f1", 0, 1)}, set(), {}) == {0: ("f1", 0, 4)}
    assert p2.ga_run_count == 1


def test_p2_head_on_occupants_swap_diversions_instead_of_deadlocking() -> None:
    """Di lorong 1 sel, orang yang dialihkan ke kanan bertemu orang yang menuju kiri."""
    p2 = make_strategy("P2", make_building(["E........E"]))
    positions = {0: ("f1", 0, 3), 1: ("f1", 0, 4)}
    p2.choose_moves(positions, set(), set(), {})
    right = p2.doors.index([("f1", 0, 9)])
    p2.door_planners[right] = p2.make_door_planner(right)
    p2.diversions = {0: (right, 3.0)}
    assert p2.choose_moves(positions, set(), set(), {}) == {0: ("f1", 0, 4), 1: ("f1", 0, 3)}
    assert p2.choose_moves(positions, set(), set(), {}) == {0: ("f1", 0, 2), 1: ("f1", 0, 5)}


def test_p2_drops_a_diversion_that_became_longer_than_planned() -> None:
    p2 = make_strategy("P2", make_building(["E........E"]))
    positions = {0: ("f1", 0, 3)}
    p2.choose_moves(positions, set(), set(), {})
    right = p2.doors.index([("f1", 0, 9)])
    p2.door_planners[right] = p2.make_door_planner(right)
    p2.diversions = {0: (right, 3.0)}
    assert p2.choose_moves(positions, set(), set(), {}) == {0: ("f1", 0, 4)}
    smoke = {("f1", 0, 7)}
    assert p2.choose_moves(positions, set(), smoke, {}) == {0: ("f1", 0, 2)}


def test_p2_trip_counts_stairs_doors_and_smoke() -> None:
    """2 langkah ke tangga, 6 langkah turun, 1 langkah ke EXIT; satu sel di jalur berasap."""
    building = make_two_floor_building(["..S"], ["SE."], [(0, 2, 0, 0)])
    graph = add_stairs(build_neighbors(building), stair_steps(building))
    p2 = STRATEGIES["P2"](building, graph, NO_SPREAD)
    route = [("f2", 0, 0), ("f2", 0, 1), ("f2", 0, 2), ("f1", 0, 0), ("f1", 0, 1)]
    trip = p2.make_trip(route, smoke={("f2", 0, 1)})
    assert (trip.travel_time, trip.fire_penalty) == (9, 5.0)
    assert [time for time, _ in trip.bottlenecks] == [2, 8, 9]
    assert p2.make_trip([], smoke=set()) is None


@pytest.mark.parametrize("name", ["B1", "B2", "P1", "P2"])
def test_planned_routes_lead_to_an_exit(name: str) -> None:
    """Rute untuk layar dimulai di posisi penghuni setelah bergerak; tanpa jalur = kosong."""
    strategy = make_strategy(name, make_building(["E...#..."]))
    positions = {0: ("f1", 0, 2), 1: ("f1", 0, 6)}
    assert strategy.choose_moves(positions, set(), set(), {}) == {0: ("f1", 0, 1)}
    routes = strategy.planned_routes({0: ("f1", 0, 1), 1: ("f1", 0, 6)})
    assert routes == {0: [("f1", 0, 1), ("f1", 0, 0)], 1: []}


def test_b3_has_a_route_only_while_an_exit_is_visible() -> None:
    b3 = make_strategy("B3", make_building(["E........"]), replace(NO_SPREAD, view_radius=2))
    routes = b3.planned_routes({0: ("f1", 0, 2), 1: ("f1", 0, 6)})
    assert routes == {0: [("f1", 0, 2), ("f1", 0, 1), ("f1", 0, 0)], 1: []}


@pytest.mark.parametrize("name", ["B1", "B2", "B3", "P2"])
def test_strategy_runs_on_main_building_floor_1(name: str) -> None:
    """Denah asli: gerak selalu sah, tidak masuk api, dan hasil sama untuk seed sama."""
    building = Building("main_building", {"gl_lt01": load_floor(MAPS_DIR / "gl_lt01.json")})
    neighbors = build_neighbors(building)
    config = SimConfig(occupants=60, seed=2, max_ticks=150)
    previous: dict = {}

    def check_tick(snapshot) -> None:
        positions = snapshot.positions
        assert len(set(positions.values())) == len(positions)
        for occupant_id, cell in positions.items():
            before = previous.get(occupant_id, cell)
            assert cell == before or (cell in neighbors[before] and cell not in snapshot.fire)
        previous.clear()
        previous.update(positions)

    first = run_simulation(building, name, config, ("gl_lt01", 15, 44), on_tick=check_tick)
    second = run_simulation(building, name, config, ("gl_lt01", 15, 44))
    assert first.evacuated > 0
    assert replace(first, planning_cpu_seconds=0) == replace(second, planning_cpu_seconds=0)
