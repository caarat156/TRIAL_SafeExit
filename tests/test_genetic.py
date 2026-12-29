"""Unit test model aliran pintu dan algoritma genetika."""

import itertools
import math
import random

import pytest

from safeexit.algorithms.flow_model import estimate_evacuation
from safeexit.algorithms.genetic import crossover, mutate, optimize_exit_assignment, tournament


def test_flow_model_queues_at_the_door() -> None:
    """Kapasitas 0,5 orang/detik: tiga orang tiba di detik 4 keluar di detik 4, 6, dan 8."""
    result = estimate_evacuation([[[4.0, 4.0, 4.0]]], [0], [0.5], 600)
    assert result.mean_time == pytest.approx(6)
    assert result.group_times == [8]


def test_flow_model_merges_groups_that_share_a_door() -> None:
    arrivals = [[[1.0], [5.0]], [[1.0], [2.0]]]
    shared = estimate_evacuation(arrivals, [0, 0], [0.5, 0.5], 600)
    split = estimate_evacuation(arrivals, [0, 1], [0.5, 0.5], 600)
    assert sorted(shared.group_times) == [1, 3]
    assert split.group_times == [1, 2]


def test_flow_model_penalizes_unreachable_door() -> None:
    """Orang tanpa jalur dihitung selama batas waktu dan tidak ikut mengantre."""
    result = estimate_evacuation([[[math.inf, 3.0]]], [0], [0.5], 600)
    assert result.mean_time == pytest.approx((600 + 3) / 2)
    assert result.group_times == [600]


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
    arrivals = [
        [[rng.uniform(1, 30) for _ in range(6)] for _ in range(3)] for _ in range(5)
    ]
    capacities = [0.5, 0.5, 1.0]
    best = min(
        estimate_evacuation(arrivals, list(choice), capacities, 600).mean_time
        for choice in itertools.product(range(3), repeat=5)
    )
    assignment, estimate = optimize_exit_assignment(arrivals, capacities, 600, random.Random(seed))
    assert estimate.mean_time == pytest.approx(best)
    assert estimate == estimate_evacuation(arrivals, assignment, capacities, 600)


def test_ga_is_reproducible() -> None:
    arrivals = [[[float(g + d)] * 4 for d in range(4)] for g in range(8)]
    runs = [optimize_exit_assignment(arrivals, [0.5] * 4, 600, random.Random(7)) for _ in range(2)]
    assert runs[0] == runs[1]
