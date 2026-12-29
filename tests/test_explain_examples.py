"""Menjaga angka contoh 5x5 di docs/explain/ tetap sama dengan hasil kode."""

import random

import pytest

from grid_helper import make_building
from safeexit.algorithms.astar import astar_search
from safeexit.algorithms.cost import RiskCost, build_neighbors
from safeexit.algorithms.dstar_lite import DStarLitePlanner
from safeexit.algorithms.flow_model import Trip, estimate_evacuation
from safeexit.algorithms.genetic import optimize_exit_assignment
from safeexit.fire import FireModel
from safeexit.models import Coord, SimConfig
from safeexit.simulation import run_simulation

RING = [".....", ".###.", ".###.", ".###.", "..E.."]


def at(row: int, col: int) -> Coord:
    return ("f1", row, col)


def test_fire_example() -> None:
    building = make_building(["..#..", "..#..", "..+..", "..#..", "..#.."])
    fire = FireModel(building, build_neighbors(building), SimConfig(), random.Random("3-fire"))
    fire.ignite(at(2, 1))
    assert at(2, 3) in fire.smoke() and at(1, 3) not in fire.smoke()
    fire.step()
    assert fire.burning == {at(2, 1), at(3, 1)}
    burning = {}
    for tick in range(2, 41):
        fire.step()
        burning[tick] = fire.burning
    assert at(2, 2) not in burning[10] and at(2, 2) in burning[20]
    assert at(2, 1) in burning[29] and at(2, 1) not in burning[30]
    assert {at(2, 3), at(2, 4), at(3, 3)} <= burning[40]


@pytest.mark.parametrize(
    ("fire", "smoke", "middle", "total"),
    [
        (set(), set(), [(1, 1), (1, 2), (1, 3)], 4.83),
        (set(), {at(1, 2)}, [(3, 1), (3, 2), (3, 3)], 4.83),
        ({at(3, 2)}, {at(1, 2)}, [(1, 1), (0, 2), (1, 3)], 5.66),
    ],
)
def test_astar_example(fire: set, smoke: set, middle: list, total: float) -> None:
    building = make_building([".....", ".....", "..#.E", ".....", "....."])
    cost = RiskCost(SimConfig())
    cost.update(fire, smoke, {})
    path, found = astar_search(build_neighbors(building), at(2, 0), building.get_exits(), cost)
    assert path == [at(2, 0), *[at(*cell) for cell in middle], at(2, 4)]
    assert found == pytest.approx(total, abs=0.01)


def test_dstar_lite_example() -> None:
    graph, cost = build_neighbors(make_building(RING)), RiskCost(SimConfig())
    planner = DStarLitePlanner(graph, at(0, 1), at(4, 2), cost)
    assert planner.next_step(at(0, 1)) == at(0, 0)
    assert (planner.expanded_count, planner.g[at(0, 1)]) == (9, 7)

    planner.update_changed_cells(cost.update({at(2, 0)}, set(), {}))
    assert (planner.g[at(1, 0)], planner.rhs[at(1, 0)]) == (5, 7)
    assert planner.next_step(at(0, 0)) == at(0, 1)
    assert (planner.expanded_count, planner.g[at(0, 0)], planner.km) == (9 + 12, 10, 1)
    fresh = DStarLitePlanner(graph, at(0, 0), at(4, 2), cost)
    fresh.next_step(at(0, 0))
    assert fresh.expanded_count == 15


def test_dstar_lite_example_with_irrelevant_change() -> None:
    graph, cost = build_neighbors(make_building(RING)), RiskCost(SimConfig())
    planner = DStarLitePlanner(graph, at(0, 1), at(4, 2), cost)
    planner.next_step(at(0, 1))
    planner.update_changed_cells(cost.update(set(), {at(0, 3)}, {}))
    assert planner.next_step(at(0, 1)) == at(0, 0)
    assert planner.expanded_count == 9


@pytest.mark.parametrize(
    ("strategy", "time", "exposure"), [("B1", 34, 29), ("B2", 9, 0), ("B3", 37, 9), ("P1", 9, 0)]
)
def test_baseline_example(strategy: str, time: int, exposure: int) -> None:
    config = SimConfig(occupants=1, seed=0, p_fire=0)
    metrics = run_simulation(make_building(RING), strategy, config, at(2, 0), [at(0, 1)])
    assert (metrics.total_evacuation_time, metrics.exposure_steps) == (time, exposure)


def test_genetic_example() -> None:
    def trips(door: str, times: list[int]) -> list[Trip]:
        return [Trip(time, 0.0, ((time, door),)) for time in times]

    groups = [
        [trips("kiri", [1, 2, 3]), trips("kanan", [4, 4, 4])],
        [trips("kiri", [1, 2, 3]), trips("kanan", [3, 3, 3])],
    ]
    service = {"kiri": 2.0, "kanan": 2.0}
    for assignment, fitness in [([0, 0], 6), ([0, 1], 4), ([1, 0], 4.5), ([1, 1], 8)]:
        assert estimate_evacuation(groups, assignment, service, 600) == pytest.approx(fitness)
    assert optimize_exit_assignment(groups, [0, 0], service, 600, random.Random(0)) == [0, 1]
