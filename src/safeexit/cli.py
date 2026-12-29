"""Menjalankan satu simulasi tanpa tampilan dan mencetak metriknya."""

from __future__ import annotations

import argparse

from safeexit.map_io import floor_json_path, load_building_floors, load_floor
from safeexit.models import Building, RunMetrics, SimConfig
from safeexit.simulation import STRATEGIES, run_simulation


def parse_args() -> argparse.Namespace:
    """Membaca skenario dan parameter dari baris perintah."""
    defaults = SimConfig()
    parser = argparse.ArgumentParser(description="Jalankan satu simulasi evakuasi SafeExit.")
    parser.add_argument("--floor", default="gl_lt01", help="ID lantai titik api di data/maps/.")
    parser.add_argument(
        "--building",
        choices=["main_building", "uc_tower"],
        help="Simulasikan semua lantai gedung ini beserta tangganya, bukan satu lantai saja.",
    )
    parser.add_argument("--strategy", default="P1", choices=list(STRATEGIES))
    parser.add_argument("--fire", type=int, nargs=2, required=True, metavar=("BARIS", "KOLOM"))
    parser.add_argument("--occupants", type=int, default=defaults.occupants)
    parser.add_argument("--seed", type=int, default=defaults.seed)
    parser.add_argument("--p-fire", type=float, default=defaults.p_fire)
    parser.add_argument("--burn-ticks", type=int, default=defaults.burn_ticks, help="Lama bakar dasar dalam detik.")
    parser.add_argument("--alpha", type=float, default=defaults.alpha)
    parser.add_argument("--beta", type=float, default=defaults.beta)
    args = parser.parse_args()
    if args.occupants < 1:
        parser.error("--occupants minimal 1")
    if not 0 <= args.p_fire <= 1:
        parser.error("--p-fire harus antara 0 dan 1")
    if args.burn_ticks < 1:
        parser.error("--burn-ticks minimal 1")
    if args.alpha < 0 or args.beta < 0:
        parser.error("--alpha dan --beta tidak boleh negatif")
    return args


def print_metrics(metrics: RunMetrics, building: Building) -> None:
    """Mencetak metrik dan jumlah penghuni per pintu keluar."""
    total, mean = metrics.total_evacuation_time, metrics.mean_evacuation_time
    print(f"Strategi             : {metrics.strategy}")
    print(f"Penghuni keluar      : {metrics.evacuated}/{metrics.occupants} ({metrics.evacuated_percent:.1f}%)")
    print(f"Waktu evakuasi total : {'belum semua keluar' if total is None else f'{total} detik'}")
    print(f"Waktu evakuasi rata2 : {'-' if mean is None else f'{mean:.1f} detik'}")
    print(f"Paparan api/asap     : {metrics.exposure_steps} langkah-penghuni")
    print(f"Kepadatan puncak     : {metrics.peak_density:.2f} (pintu/tangga)")
    print(f"Waktu perencanaan    : {metrics.planning_cpu_seconds:.2f} detik CPU")

    people_per_exit: dict[str, int] = {}
    for (floor_id, r, c), count in metrics.exit_usage.items():
        floor = building.floors[floor_id]
        name = floor.rooms.get(floor.room_id[r][c], {}).get("name", f"EXIT ({r}, {c})")
        people_per_exit[name] = people_per_exit.get(name, 0) + count
    print("Pintu keluar terpakai:")
    for name, count in sorted(people_per_exit.items(), key=lambda item: -item[1]):
        print(f"  {count:4d}  {name}")


def main() -> None:
    """Memuat lantai, menjalankan simulasi, dan mencetak hasil."""
    args = parse_args()
    config = SimConfig(
        occupants=args.occupants, seed=args.seed, p_fire=args.p_fire,
        burn_ticks=args.burn_ticks, alpha=args.alpha, beta=args.beta,
    )
    try:
        if args.building:
            building = load_building_floors(args.building)
        else:
            building = Building(args.floor, {args.floor: load_floor(floor_json_path(args.floor))})
        metrics = run_simulation(building, args.strategy, config, (args.floor, *args.fire))
    except (FileNotFoundError, ValueError) as error:
        raise SystemExit(f"Gagal: {error}") from error
    print_metrics(metrics, building)


if __name__ == "__main__":
    main()
