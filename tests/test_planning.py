"""Unit test A* dan D* Lite pada grid acak kecil."""

import math
import random

import pytest

from grid_helper import make_building
from safeexit.algorithms.astar import astar_search
from safeexit.algorithms.cost import RiskCost, add_super_goal, build_neighbors, octile_distance
from safeexit.algorithms.dijkstra import dijkstra_cost
from safeexit.algorithms.dstar_lite import DStarLitePlanner, follow_route
from safeexit.models import SUPER_GOAL, SimConfig


def random_building(rng: random.Random, size: int = 9):
    """Grid acak dengan sekitar 25% dinding dan 3 EXIT."""
    grid = [["#" if rng.random() < 0.25 else "." for _ in range(size)] for _ in range(size)]
    for r, c in ((0, 0), (0, size - 1), (size - 1, size // 2)):
        grid[r][c] = "E"
    return make_building(["".join(row) for row in grid])


def randomize_risk(cost: RiskCost, cells: list, rng: random.Random):
    """Mengubah api, asap, dan kepadatan; mengembalikan sel yang biayanya berubah."""
    fire = set(rng.sample(cells, 5))
    smoke = set(rng.sample(cells, 10)) - fire
    density = {cell: rng.randint(1, 9) / 9 for cell in rng.sample(cells, 12)}
    return cost.update(fire, smoke, density)


def test_risk_cost_follows_formula() -> None:
    cost = RiskCost(SimConfig(alpha=2.0, beta=3.0, smoke_penalty=5.0))
    u, straight, diagonal = ("f1", 1, 1), ("f1", 1, 2), ("f1", 2, 2)
    cost.update(fire={diagonal}, smoke={straight}, density={straight: 1 / 3})
    assert cost(u, straight) == pytest.approx(1 + 2 * 5 + 3 / 3)
    assert cost(u, diagonal) == math.inf
    changed = cost.update(fire=set(), smoke={straight}, density={straight: 1 / 3})
    assert changed == {diagonal}
    assert cost(u, diagonal) == pytest.approx(math.sqrt(2))


def test_no_corner_cutting() -> None:
    neighbors = build_neighbors(make_building([".#", ".."]))
    assert ("f1", 1, 1) not in neighbors[("f1", 0, 0)]


@pytest.mark.parametrize("seed", range(40))
def test_astar_equals_dijkstra(seed: int) -> None:
    rng = random.Random(seed)
    building = random_building(rng)
    neighbors = build_neighbors(building)
    cost = RiskCost(SimConfig())
    cells = sorted(neighbors)
    randomize_risk(cost, cells, rng)
    exits = building.get_exits()
    for start in rng.sample(cells, 8):
        path, total = astar_search(neighbors, start, exits, cost)
        assert total == pytest.approx(dijkstra_cost(neighbors, start, exits, cost))
        if path:
            assert path[0] == start and path[-1] in exits
            assert sum(cost(a, b) for a, b in zip(path, path[1:])) == pytest.approx(total)


@pytest.mark.parametrize("seed", range(40))
def test_dstar_lite_equals_fresh_astar_after_every_change(seed: int) -> None:
    """Satu perencana dipakai terus: biaya berubah dan titik awal melompat antar penghuni."""
    rng = random.Random(seed)
    building = random_building(rng)
    exits = building.get_exits()
    plain = build_neighbors(building)
    cells = sorted(plain)
    cost = RiskCost(SimConfig())
    planner = DStarLitePlanner(add_super_goal(plain, exits), cells[0], SUPER_GOAL, cost)
    for _ in range(12):
        planner.update_changed_cells(randomize_risk(cost, cells, rng))
        for start in rng.sample(cells, 5):
            expected = astar_search(plain, start, exits, cost)[1]
            assert planner.cost_from(start) == pytest.approx(expected)


def test_dstar_lite_switches_exit_when_nearest_is_on_fire() -> None:
    building = make_building(["E.....E"])
    plain = build_neighbors(building)
    cost = RiskCost(SimConfig())
    start = ("f1", 0, 2)
    planner = DStarLitePlanner(add_super_goal(plain, building.get_exits()), start, SUPER_GOAL, cost)
    assert planner.next_step(start) == ("f1", 0, 1)
    planner.update_changed_cells(cost.update({("f1", 0, 0)}, set(), {}))
    assert planner.next_step(start) == ("f1", 0, 3)
    planner.update_changed_cells(cost.update({("f1", 0, 0), ("f1", 0, 6)}, set(), {}))
    assert planner.next_step(start) is None


def test_dstar_lite_ignores_changes_that_cannot_affect_the_route() -> None:
    """Api di belakang penghuni tidak memicu pencarian ulang sama sekali."""
    building = make_building(["E" + "." * 59] * 3)
    cost = RiskCost(SimConfig())
    graph = add_super_goal(build_neighbors(building), building.get_exits())
    far_end, near_exit = ("f1", 1, 59), ("f1", 1, 5)
    planner = DStarLitePlanner(graph, far_end, SUPER_GOAL, cost)
    planner.next_step(far_end)
    first_search = planner.expanded_count
    planner.update_changed_cells(cost.update({("f1", 1, 50)}, set(), {}))
    assert planner.cost_from(near_exit) == pytest.approx(5)
    assert planner.expanded_count == first_search


def test_octile_distance() -> None:
    assert octile_distance(("f1", 0, 0), ("f1", 2, 5)) == pytest.approx(3 + 2 * math.sqrt(2))


def test_follow_route_stops_on_outdated_steps_that_loop() -> None:
    a, b, c = ("f1", 0, 0), ("f1", 0, 1), ("f1", 0, 2)
    assert follow_route({a: b, b: SUPER_GOAL}, a, SUPER_GOAL) == [a, b]
    assert follow_route({a: b, b: c, c: b}, a, SUPER_GOAL) == []


def test_shared_heuristic_values_do_not_change_astar_results() -> None:
    rng = random.Random(7)
    building = random_building(rng)
    graph = build_neighbors(building)
    goals = building.get_exits()
    cost = RiskCost(SimConfig())
    shared: dict = {}
    for start in graph:
        randomize_risk(cost, list(graph), rng)
        assert astar_search(graph, start, goals, cost, shared) == astar_search(
            graph, start, goals, cost
        )
    assert shared
