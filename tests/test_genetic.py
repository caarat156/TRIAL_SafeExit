"""Unit test model aliran pintu dan algoritma genetika."""

import itertools
import random

import pytest

from safeexit.algorithms.flow_model import Trip, estimate_evacuation
from safeexit.algorithms.genetic import crossover, mutate, optimize_exit_assignment, tournament

LIMIT = 600


def trip(door: str, time: int) -> Trip:
    """Perjalanan tanpa penalti api yang hanya melewati satu pintu."""
    return Trip(time, 0.0, ((time, door),))


def test_flow_model_queues_at_the_door() -> None:
    """Tiga orang tiba di detik 4, pintu melayani 1 orang per 2 detik: keluar di 4, 6, 8."""
    trips = [[[trip("a", 4)] * 3]]
    assert estimate_evacuation(trips, [0], {"a": 2.0}, LIMIT) == pytest.approx(6)


def test_flow_model_depends_on_the_assignment() -> None:
    trips = [[[trip("a", 1)], [trip("b", 5)]], [[trip("a", 1)], [trip("b", 2)]]]
    service = {"a": 2.0, "b": 2.0}
    assert estimate_evacuation(trips, [0, 0], service, LIMIT) == pytest.approx((1 + 3) / 2)
    assert estimate_evacuation(trips, [0, 1], service, LIMIT) == pytest.approx((1 + 2) / 2)


def test_flow_model_delay_at_a_room_door_carries_over_to_the_exit() -> None:
    """Orang kedua tertahan 2 detik di pintu ruangan, lalu tiba di EXIT saat EXIT sudah kosong."""
    person = Trip(5, 0.0, ((1, "room"), (5, "exit")))
    result = estimate_evacuation([[[person, person]]], [0], {"room": 2.0, "exit": 2.0}, LIMIT)
    assert result == pytest.approx((5 + 7) / 2)


def test_flow_model_serves_whoever_reaches_each_door_first() -> None:
    """Orang yang jauh dari EXIT tidak boleh menahan orang yang tiba di EXIT lebih dulu."""
    far = Trip(50, 0.0, ((1, "room"), (50, "exit")))
    near = Trip(3, 0.0, ((3, "exit"),))
    result = estimate_evacuation([[[far, near]]], [0], {"room": 2.0, "exit": 2.0}, LIMIT)
    assert result == pytest.approx((50 + 3) / 2)


def test_flow_model_adds_fire_penalty_and_counts_trapped_people() -> None:
    smoky = Trip(3, 10.0, ((3, "a"),))
    assert estimate_evacuation([[[smoky]]], [0], {"a": 2.0}, LIMIT) == pytest.approx(13)
    assert estimate_evacuation([[[smoky, None]]], [0], {"a": 2.0}, LIMIT) == pytest.approx(
        (13 + LIMIT) / 2
    )


def test_one_point_crossover_keeps_every_gene_position() -> None:
    first, second = crossover([0] * 6, [1] * 6, random.Random(3))
    cut = first.index(1)
    assert 1 <= cut <= 5
    assert first == [0] * cut + [1] * (6 - cut)
    assert second == [1] * cut + [0] * (6 - cut)


def test_crossover_with_one_group_returns_the_parents() -> None:
    assert crossover([0], [1], random.Random(0)) == ([0], [1])


def test_mutation_rate_and_valid_genes() -> None:
    rng = random.Random(0)
    assert mutate([0] * 50, 4, 0.0, rng) == [0] * 50
    mutated = mutate([0] * 10000, 4, 0.05, rng)
    assert set(mutated) == {0, 1, 2, 3}
    # Seperempat mutasi memilih pintu yang sama, jadi sekitar 0,05 x 3/4 gen berubah.
    assert 0.03 < sum(gene != 0 for gene in mutated) / 10000 < 0.045


def test_tournament_returns_the_fittest_contestant() -> None:
    population = [[0], [1], [2]]
    fitness = [9.0, 1.0, 5.0]
    winners = [tournament(population, fitness, random.Random(seed))[0] for seed in range(50)]
    assert winners.count(1) > winners.count(2) > winners.count(0)


@pytest.mark.parametrize("seed", range(5))
def test_ga_finds_the_best_assignment_on_small_problem(seed: int) -> None:
    """5 kelompok x 3 pintu = 243 kemungkinan, cukup kecil untuk dicek semuanya."""
    rng = random.Random(seed)
    trips = [
        [[trip(door, rng.randint(1, 30)) for _ in range(6)] for door in "abc"] for _ in range(5)
    ]
    service = {"a": 2.0, "b": 2.0, "c": 1.0}
    best = min(
        estimate_evacuation(trips, list(choice), service, LIMIT)
        for choice in itertools.product(range(3), repeat=5)
    )
    assignment = optimize_exit_assignment(trips, [0] * 5, service, LIMIT, random.Random(seed))
    assert estimate_evacuation(trips, assignment, service, LIMIT) == pytest.approx(best)


def test_ga_is_reproducible_and_never_worse_than_nearest_doors() -> None:
    trips = [[[trip(door, g + d)] * 4 for d, door in enumerate("abcd")] for g in range(8)]
    service = dict.fromkeys("abcd", 2.0)
    runs = [
        optimize_exit_assignment(trips, [0] * 8, service, LIMIT, random.Random(7)) for _ in range(2)
    ]
    assert runs[0] == runs[1]
    assert estimate_evacuation(trips, runs[0], service, LIMIT) < estimate_evacuation(
        trips, [0] * 8, service, LIMIT
    )
