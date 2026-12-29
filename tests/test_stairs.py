"""Unit test gerak lewat tangga: lama turun, antrean di pintu tangga, dan rute antarlantai."""

import random
from dataclasses import replace

import pytest

from grid_helper import make_two_floor_building
from safeexit.algorithms.astar import astar_search, multifloor_octile
from safeexit.algorithms.cost import (
    RiskCost,
    add_stairs,
    add_super_goal,
    build_neighbors,
    stair_steps,
)
from safeexit.algorithms.dijkstra import dijkstra_cost
from safeexit.algorithms.dstar_lite import DStarLitePlanner
from safeexit.map_io import load_building_floors
from safeexit.models import SUPER_GOAL, SimConfig
from safeexit.simulation import STRATEGIES, run_simulation
from test_planning import randomize_risk

NO_SPREAD = SimConfig(p_fire=0.0, smoke_radius=0)
# Sel api terpisah dinding di lantai bawah, supaya tidak memengaruhi siapa pun.
SMALL = (["..S"], ["S.E", "###", "..."], [(0, 2, 0, 0)])
FAR_FIRE = ("f1", 2, 2)


@pytest.mark.parametrize("name", list(STRATEGIES))
def test_stairs_take_exactly_cost_ticks(name: str) -> None:
    """2 langkah ke tangga + 6 langkah turun + 2 langkah ke EXIT = 10 tick."""
    snapshots = []
    result = run_simulation(
        make_two_floor_building(*SMALL), name, NO_SPREAD, FAR_FIRE, [("f2", 0, 0)], snapshots.append
    )
    assert result.total_evacuation_time == 10
    cells = [snapshot.positions.get(0) for snapshot in snapshots]
    assert cells == [
        ("f2", 0, 1), ("f2", 0, 2), None, None, None, None, None,
        ("f1", 0, 0), ("f1", 0, 1), ("f1", 0, 2),
    ]  # fmt: skip
    for cell, snapshot in zip(cells, snapshots):
        assert snapshot.on_stairs == ({0: ("f1", 0, 0)} if cell is None else {})


def test_occupant_waits_inside_while_the_landing_burns() -> None:
    """B3 tidak tahu keadaan di bawah; ia baru keluar dari tangga setelah api di sana padam."""
    config = replace(NO_SPREAD, burn_ticks=20)
    building = make_two_floor_building(*SMALL)
    seen: dict = {}
    run_simulation(
        building, "B3", config, ("f1", 0, 0), [("f2", 0, 2)],
        lambda snapshot: seen.setdefault(snapshot.positions.get(0), snapshot.tick),
    )  # fmt: skip
    assert seen[None] == 1
    assert seen["f1", 0, 0] == 20


def test_people_leave_a_stair_one_by_one() -> None:
    """Sel harus kosong sebelum dimasuki, jadi satu tangga mengalirkan 1 orang per 2 tick."""
    building = make_two_floor_building(["....S"], ["S.E", "###", "..."], [(0, 4, 0, 0)])
    exits: list[int] = []
    starts = [("f2", 0, c) for c in range(5)]
    result = run_simulation(
        building, "P1", NO_SPREAD, FAR_FIRE, starts,
        lambda snapshot: exits.extend(
            snapshot.tick for cell in snapshot.positions.values() if cell == ("f1", 0, 2)
        ),
    )  # fmt: skip
    assert result.evacuated == 5
    assert exits == [8, 10, 12, 14, 16]


def test_other_stair_is_used_when_the_near_one_burns() -> None:
    building = make_two_floor_building(
        ["S.....S"], ["S.....S", "...E..."], [(0, 0, 0, 0), (0, 6, 0, 6)]
    )
    graph = add_stairs(build_neighbors(building), stair_steps(building))
    start = {0: ("f2", 0, 2)}
    for name, blocked_step in {"B1": {}, "B2": {0: ("f2", 0, 3)}, "P1": {0: ("f2", 0, 3)}}.items():
        strategy = STRATEGIES[name](building, graph, NO_SPREAD)
        assert strategy.choose_moves(start, set(), set(), {}) == {0: ("f2", 0, 1)}
        # Api di sel tangga lantai BAWAH pun mengubah rute orang di atas.
        assert strategy.choose_moves(start, {("f1", 0, 0), ("f2", 0, 1)}, set(), {}) == blocked_step


def test_b3_never_climbs_from_a_floor_with_exits() -> None:
    building = make_two_floor_building(["S.."], ["S......E"], [(0, 0, 0, 0)])
    graph = add_stairs(build_neighbors(building), stair_steps(building))
    b3 = STRATEGIES["B3"](building, graph, replace(NO_SPREAD, view_radius=2))
    moves = {b3.choose_moves({0: ("f1", 0, 0)}, set(), set(), {})[0] for _ in range(20)}
    assert moves == {("f1", 0, 1)}


def test_b3_descends_at_every_intermediate_landing() -> None:
    building = load_building_floors("uc_tower")
    graph = add_stairs(build_neighbors(building), stair_steps(building))
    b3 = STRATEGIES["B3"](building, graph, NO_SPREAD)
    landings = {
        cell: neighbor for cell, neighbor in stair_steps(building)
        if building.floors[neighbor[0]].elevation < building.floors[cell[0]].elevation
    }
    positions = dict(enumerate(landings))
    assert b3.choose_moves(positions, set(), set(), {}) == dict(enumerate(landings.values()))


def test_different_grid_origins_preserve_optimal_cost() -> None:
    # Titik nol denah berbeda. Tangga dua detik bisa menghubungkan kolom 0 dan 30.
    building = make_two_floor_building(
        ["S" + "." * 29 + "S"], ["S" + "." * 28 + "ES"],
        [(0, 0, 0, 30), (0, 30, 0, 0)], cost_ticks=2,
    )
    stairs = stair_steps(building)
    graph = add_stairs(build_neighbors(building), stairs)
    starts, exits = [("f2", 0, c) for c in (0, 4, 25, 30)], building.get_exits()
    cost = RiskCost(SimConfig(), stairs)
    planner = DStarLitePlanner(add_super_goal(graph, exits), starts[0], SUPER_GOAL, cost)
    known_h = {}
    for fire in (set(), {("f1", 0, 30)}, set()):
        planner.update_changed_cells(cost.update(fire, set(), {}))
        for start in starts:
            expected = dijkstra_cost(graph, start, exits, cost)
            assert astar_search(graph, start, exits, cost, known_h)[1] == pytest.approx(expected)
            assert planner.cost_from(start) == pytest.approx(expected)


def test_invalid_stairs_are_rejected() -> None:
    with pytest.raises(ValueError, match="positif"):
        stair_steps(make_two_floor_building(["S"], ["S"], [(0, 0, 0, 0)], cost_ticks=0))
    asymmetric = make_two_floor_building(["S"], ["S"], [(0, 0, 0, 0)])
    asymmetric.floors["f2"].stairs_links[0].cost_ticks = 8
    with pytest.raises(ValueError, match="simetris"):
        stair_steps(asymmetric)
    one_way = make_two_floor_building(["S"], ["S"], [(0, 0, 0, 0)])
    one_way.floors["f2"].stairs_links[0].direction = "down"
    with pytest.raises(ValueError, match="dua arah"):
        stair_steps(one_way)


@pytest.mark.parametrize("seed", range(40))
def test_searches_agree_across_floors(seed: int) -> None:
    """A* = Dijkstra dan D* Lite = A* walau rute turun atau naik lewat dua tangga berbeda posisi."""
    rng = random.Random(seed)
    size = 8
    upper, lower = (
        [["#" if rng.random() < 0.2 else "." for _ in range(size)] for _ in range(size)]
        for _ in range(2)
    )
    lower[0][7] = lower[7][3] = "E"
    links = [(1, 1, 3, 4), (6, 6, 5, 2)]
    for up_row, up_col, down_row, down_col in links:
        upper[up_row][up_col] = lower[down_row][down_col] = "S"
    building = make_two_floor_building(
        ["".join(row) for row in upper], ["".join(row) for row in lower], links
    )
    stairs = stair_steps(building)
    graph = add_stairs(build_neighbors(building), stairs)
    exits, cells = building.get_exits(), sorted(graph)
    cost = RiskCost(SimConfig(), stairs)
    planner = DStarLitePlanner(add_super_goal(graph, exits), cells[0], SUPER_GOAL, cost)
    for _ in range(8):
        planner.update_changed_cells(randomize_risk(cost, cells, rng))
        for start in rng.sample(cells, 6):
            expected = dijkstra_cost(graph, start, exits, cost)
            assert astar_search(graph, start, exits, cost)[1] == pytest.approx(expected)
            assert planner.cost_from(start) == pytest.approx(expected)


@pytest.mark.parametrize("building_id, fire", [
    ("main_building", ("gl_lt04", 6, 30)),
    ("uc_tower", ("gb_lt14", 20, 20)),
])  # fmt: skip
@pytest.mark.parametrize("name", list(STRATEGIES))
def test_real_building_is_evacuated_by_stairs(
    name: str, building_id: str, fire: tuple[str, int, int]
) -> None:
    """Denah asli: gerak sah tiap tick, tidak ada yang hilang, dan orang lantai atas sampai keluar."""
    building = load_building_floors(building_id)
    neighbors, stairs = build_neighbors(building), stair_steps(building)
    config = SimConfig(occupants=15, seed=3)
    before: dict = {}
    entered: dict = {}
    upstairs: set[int] = set()
    left: set[int] = set()

    def check_tick(snapshot) -> None:
        positions = snapshot.positions
        assert len(set(positions.values())) == len(positions)
        assert not positions.keys() & snapshot.on_stairs.keys()
        for person, cell in positions.items():
            if snapshot.tick == 1 and cell[0] == fire[0]:
                upstairs.add(person)
            if person in entered:
                origin, tick = entered.pop(person)
                assert snapshot.tick - tick >= stairs[origin, cell] - 1
            elif cell != before.get(person, cell):
                assert cell in neighbors[before[person]]
                assert cell not in snapshot.fire
            if building.floors[cell[0]].cells[cell[1]][cell[2]] == "EXIT":
                left.add(person)
        for person in snapshot.on_stairs:
            if person not in entered:
                entered[person] = (before[person], snapshot.tick)
        assert len(positions.keys() | snapshot.on_stairs.keys() | left) == config.occupants
        before.clear()
        before.update(positions)

    result = run_simulation(building, name, config, fire, on_tick=check_tick)
    # B3 bergerak acak sampai melihat tangga, jadi tidak dijamin semua keluar dalam 600 tick.
    assert result.evacuated > 0 if name == "B3" else result.evacuated == config.occupants
    assert upstairs and (name == "B3" or upstairs <= left)
    again = run_simulation(building, name, config, fire)
    assert replace(result, planning_cpu_seconds=0) == replace(again, planning_cpu_seconds=0)


@pytest.mark.parametrize("building_id", ["main_building", "uc_tower"])
def test_multifloor_heuristic_is_consistent_on_real_maps(building_id: str) -> None:
    building = load_building_floors(building_id)
    exits = building.get_exits()
    stairs = stair_steps(building)
    graph = add_stairs(build_neighbors(building), stairs)
    cost = RiskCost(SimConfig(), stairs)
    h = multifloor_octile(graph, exits, stairs)
    assert all(h[goal] == 0.0 for goal in exits)
    for u, neighbors in graph.items():
        assert 0 <= h[u] < float("inf")
        for v in neighbors:
            assert h[u] <= cost(u, v) + h[v] + 1e-9
