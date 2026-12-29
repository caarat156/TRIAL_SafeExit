"""Algoritma genetika untuk membagi kelompok penghuni ke pintu keluar.

Kromosom = daftar nomor pintu, satu gen per kelompok. Fitness = perkiraan rata-rata waktu
evakuasi dari model aliran (makin kecil makin baik).
"""

from __future__ import annotations

import random

from safeexit.algorithms.flow_model import FlowEstimate, estimate_evacuation

Chromosome = list[int]

POPULATION_SIZE = 60
GENERATIONS = 100
CROSSOVER_RATE = 0.8
MUTATION_RATE = 0.05
TOURNAMENT_SIZE = 3  # ASUMSI: proposal tidak menyebut ukuran turnamen.


def tournament(
    population: list[Chromosome], fitness: list[float], rng: random.Random
) -> Chromosome:
    """Mengambil beberapa kromosom acak lalu memilih yang waktunya paling kecil."""
    contestants = [rng.randrange(len(population)) for _ in range(TOURNAMENT_SIZE)]
    return population[min(contestants, key=lambda index: fitness[index])]


def crossover(
    first: Chromosome, second: Chromosome, rng: random.Random
) -> tuple[Chromosome, Chromosome]:
    """One-point crossover: menukar semua gen setelah satu titik potong."""
    if len(first) < 2:
        return first, second
    cut = rng.randrange(1, len(first))
    return first[:cut] + second[cut:], second[:cut] + first[cut:]


def mutate(
    chromosome: Chromosome, door_count: int, rate: float, rng: random.Random
) -> Chromosome:
    """Mengganti tiap gen dengan pintu acak dengan peluang `rate`."""
    return [rng.randrange(door_count) if rng.random() < rate else gene for gene in chromosome]


def optimize_exit_assignment(
    arrivals: list[list[list[float]]],
    capacities: list[float],
    unreachable_time: float,
    rng: random.Random,
) -> tuple[Chromosome, FlowEstimate]:
    """Menjalankan GA dan mengembalikan pembagian pintu terbaik beserta perkiraannya."""
    door_count = len(capacities)
    known_fitness: dict[tuple[int, ...], float] = {}

    def fitness_of(chromosome: Chromosome) -> float:
        # Kromosom yang sama sering muncul lagi, jadi nilainya disimpan.
        key = tuple(chromosome)
        if key not in known_fitness:
            estimate = estimate_evacuation(arrivals, chromosome, capacities, unreachable_time)
            known_fitness[key] = estimate.mean_time
        return known_fitness[key]

    # Satu kromosom awal berisi pintu tercepat tiap kelompok, sisanya acak.
    nearest = [
        min(range(door_count), key=lambda door: sum(group_arrivals[door]))
        for group_arrivals in arrivals
    ]
    population = [nearest]
    while len(population) < POPULATION_SIZE:
        population.append([rng.randrange(door_count) for _ in arrivals])
    best = min(population, key=fitness_of)

    for _ in range(GENERATIONS):
        fitness = [fitness_of(chromosome) for chromosome in population]
        children = [best]  # Kromosom terbaik selalu dipertahankan (elitisme).
        while len(children) < POPULATION_SIZE:
            first = tournament(population, fitness, rng)
            second = tournament(population, fitness, rng)
            if rng.random() < CROSSOVER_RATE:
                first, second = crossover(first, second, rng)
            children.append(mutate(first, door_count, MUTATION_RATE, rng))
            children.append(mutate(second, door_count, MUTATION_RATE, rng))
        population = children[:POPULATION_SIZE]
        best = min(population, key=fitness_of)
    return best, estimate_evacuation(arrivals, best, capacities, unreachable_time)
