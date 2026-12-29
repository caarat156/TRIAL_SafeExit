"""Unit test automata seluler api dan asap."""

import random

import pytest

from grid_helper import make_building, make_two_floor_building
from safeexit.algorithms.cost import build_neighbors
from safeexit.fire import FireModel
from safeexit.models import SimConfig


def make_fire(lines: list[str], config: SimConfig, seed: int = 0) -> FireModel:
    building = make_building(lines)
    return FireModel(building, build_neighbors(building), config, random.Random(seed))


def test_wall_stops_fire_even_when_spread_is_certain() -> None:
    """Dengan p = 1, api memenuhi ruang kiri tetapi tidak menembus dinding."""
    fire = make_fire(["..#..", "..#..", "..#.."], SimConfig(p_fire=1.0))
    fire.ignite(("f1", 0, 0))
    for _ in range(10):
        fire.step()
    assert fire.burning == {("f1", r, c) for r in range(3) for c in range(2)}


def test_fire_does_not_slip_diagonally_between_walls() -> None:
    fire = make_fire([".#", "#."], SimConfig(p_fire=1.0))
    fire.ignite(("f1", 0, 0))
    fire.step()
    assert fire.burning == {("f1", 0, 0)}


def test_fire_burns_out_and_does_not_reignite() -> None:
    fire = make_fire([".."], SimConfig(p_fire=1.0, burn_ticks=2))
    fire.ignite(("f1", 0, 0))
    fire.step()
    assert fire.burning == {("f1", 0, 0), ("f1", 0, 1)}
    fire.step()
    assert fire.burning == {("f1", 0, 1)}
    fire.step()
    assert fire.burning == set()


def test_door_ignites_less_often_than_open_cell() -> None:
    def count_ignitions(target: str) -> int:
        total = 0
        for seed in range(1000):
            fire = make_fire(["." + target], SimConfig(p_fire=0.4), seed)
            fire.ignite(("f1", 0, 0))
            fire.step()
            total += ("f1", 0, 1) in fire.burning
        return total

    assert 340 < count_ignitions(".") < 460
    assert 150 < count_ignitions("+") < 250


def test_smoke_reaches_radius_but_not_through_wall() -> None:
    fire = make_fire([".....#."], SimConfig(smoke_radius=2))
    fire.ignite(("f1", 0, 0))
    assert fire.smoke() == {("f1", 0, 1), ("f1", 0, 2)}
    fire = make_fire([".#."], SimConfig(smoke_radius=2))
    fire.ignite(("f1", 0, 0))
    assert fire.smoke() == set()


def test_ignite_rejects_wall() -> None:
    fire = make_fire([".#"], SimConfig())
    with pytest.raises(ValueError):
        fire.ignite(("f1", 0, 1))


def test_no_fire_or_smoke_leaks_between_landings() -> None:
    building = make_two_floor_building(["S.."], ["S.E"], [(0, 0, 0, 0)])
    fire = FireModel(building, build_neighbors(building), SimConfig(p_fire=1.0), random.Random(4))
    fire.ignite(("f2", 0, 0))
    for _ in range(9):
        fire.step()
        assert {cell[0] for cell in fire.burning | fire.smoke()} == {"f2"}
    assert len(fire.burning) == 3


def test_zero_probability_and_exact_origin_lifetime() -> None:
    fire = make_fire(["...", "...", "..."], SimConfig(p_fire=0.0, burn_ticks=12))
    origin = ("f1", 1, 1)
    fire.ignite(origin)
    for _ in range(11):
        fire.step()
        assert fire.burning == {origin}
    fire.step()
    assert not fire.burning and not fire.smoke()
    assert fire.burned_out == {origin}


def test_fire_patterns_are_repeatable_and_irregular_in_open_space() -> None:
    """Seed yang sama memberi pola yang sama, termasuk percabangan dan bekas api."""

    def replay(seed: int) -> list[set[tuple[str, int, int]]]:
        fire = make_fire(["." * 27] * 27, SimConfig(p_fire=0.10), seed)
        fire.ignite(("f1", 13, 13))
        snapshots = []
        for _ in range(65):
            fire.step()
            snapshots.append(fire.burning)
        return snapshots

    frames = replay(33)
    assert frames == replay(33)
    assert frames != replay(34)
    # Titik awal tetap menyala ketika api sudah menyebar jauh.
    assert ("f1", 13, 13) in frames[-1]
    assert any(max(abs(r - 13), abs(c - 13)) >= 8 for _, r, c in frames[-1])
    # Sel yang sama jauhnya dari pusat tidak tersulut bersamaan.
    ring = {("f1", r, c) for r in range(27) for c in range(27) if max(abs(r - 13), abs(c - 13)) == 5}
    assert any(0 < len(frame & ring) < len(ring) for frame in frames)


def test_secondary_cells_heat_up_and_burn_out_at_different_times() -> None:
    """Walau p=1, sel baru butuh waktu berbeda untuk menularkan api."""
    fire = make_fire(["." * 15] * 15, SimConfig(p_fire=1.0, burn_ticks=120), seed=7)
    origin = ("f1", 7, 7)
    fire.ignite(origin)
    fire.step()
    first = fire.burning - {origin}
    assert len(first) == 8
    durations = {fire.remaining[cell] for cell in first}
    assert len(durations) > 1 and min(durations) >= 30 and max(durations) <= 210
    fire.step()
    assert 9 < len(fire.burning) < 25
    for _ in range(240):
        fire.step()
    assert not fire.burning and not fire.smoke()
    assert len(fire.burned_out) == 225


@pytest.mark.parametrize("config", [
    SimConfig(burn_ticks=0), SimConfig(p_fire=-0.1), SimConfig(p_fire=1.01),
    SimConfig(door_fire_factor=-0.5), SimConfig(door_fire_factor=1.1),
])
def test_invalid_fire_settings_are_rejected(config: SimConfig) -> None:
    with pytest.raises(ValueError):
        make_fire(["."], config)
