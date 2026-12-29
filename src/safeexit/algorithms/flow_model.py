"""Model kapasitas aliran: perkiraan waktu evakuasi jika tiap kelompok diberi satu pintu keluar.

Setiap pintu, tangga, dan EXIT adalah titik sempit yang melayani orang satu per satu.
"""

from __future__ import annotations

import heapq
from collections.abc import Hashable
from typing import NamedTuple


class Trip(NamedTuple):
    """Perjalanan satu orang ke satu pintu keluar, sebelum memperhitungkan antrean."""

    travel_time: int
    fire_penalty: float
    # (waktu tiba, titik sempit) berurutan sepanjang rute; yang terakhir selalu EXIT.
    bottlenecks: tuple[tuple[int, Hashable], ...]


def estimate_evacuation(
    trips: list[list[list[Trip | None]]],
    assignment: list[int],
    service_time: dict[Hashable, float],
    unreachable_time: float,
) -> float:
    """Rata-rata waktu keluar ditambah penalti api, untuk satu pembagian pintu.

    trips[kelompok][pintu] = perjalanan tiap anggota ke pintu itu (None = tidak ada jalur).
    assignment[kelompok] = nomor pintu. service_time[titik] = detik per orang.
    """
    total = 0.0
    people: list[Trip] = []
    trapped = 0
    for group, door in enumerate(assignment):
        for trip in trips[group][door]:
            if trip is None:
                trapped += 1
            else:
                people.append(trip)
                total += trip.travel_time + trip.fire_penalty
    total += trapped * unreachable_time

    # Peristiwa (waktu tiba, orang, titik ke berapa) selalu diproses dari yang paling awal,
    # sehingga di tiap titik sempit yang tiba lebih dulu dilayani lebih dulu.
    events = [(trip.bottlenecks[0][0], person, 0) for person, trip in enumerate(people)]
    heapq.heapify(events)
    free_at: dict[Hashable, float] = {}
    while events:
        arrival, person, index = events[0]
        bottlenecks = people[person].bottlenecks
        planned_time, place = bottlenecks[index]
        start = max(arrival, free_at.get(place, 0.0))
        free_at[place] = start + service_time[place]
        if index + 1 < len(bottlenecks):
            walk = bottlenecks[index + 1][0] - planned_time
            heapq.heapreplace(events, (start + walk, person, index + 1))
        else:
            total += start - planned_time  # Total lama menunggu orang ini.
            heapq.heappop(events)
    return total / (len(people) + trapped)
