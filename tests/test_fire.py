"""Unit test automata seluler api dan asap."""

import random

import pytest

from grid_helper import make_building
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
