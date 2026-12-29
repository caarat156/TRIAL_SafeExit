"""Model kapasitas aliran: perkiraan waktu keluar jika tiap kelompok diberi satu pintu."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class FlowEstimate:
    """Perkiraan rata-rata waktu keluar, dan waktu orang terakhir keluar di tiap kelompok."""

    mean_time: float
    group_times: list[float]


def estimate_evacuation(
    arrivals: list[list[list[float]]],
    assignment: list[int],
    capacities: list[float],
    unreachable_time: float,
) -> FlowEstimate:
    """Mengantrekan orang di pintunya masing-masing, yang datang lebih dulu keluar lebih dulu.

    arrivals[kelompok][pintu] = waktu tiba tiap anggota kelompok di pintu itu.
    assignment[kelompok] = pintu yang dipilih. capacities[pintu] = orang per detik.
    Orang tanpa jalur (waktu tiba tak hingga) dihitung selama `unreachable_time`.
    """
    queues: dict[int, list[tuple[float, int]]] = {}
    group_times = [0.0] * len(assignment)
    total_time, people = 0.0, 0
    for group, door in enumerate(assignment):
        for arrival in arrivals[group][door]:
            people += 1
            if arrival == math.inf:
                total_time += unreachable_time
                group_times[group] = unreachable_time
            else:
                queues.setdefault(door, []).append((arrival, group))

    for door, queue in queues.items():
        service_time = 1 / capacities[door]
        door_free_at = 0.0
        for arrival, group in sorted(queue):
            exit_time = max(arrival, door_free_at)
            door_free_at = exit_time + service_time
            total_time += exit_time
            group_times[group] = max(group_times[group], exit_time)
    return FlowEstimate(total_time / people, group_times)
