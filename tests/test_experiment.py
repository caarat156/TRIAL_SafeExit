"""Tes program eksperimen: titik api, jumlah run, melanjutkan CSV, dan penutupan pintu."""

import csv

import pytest

from grid_helper import make_building
from safeexit import experiment
from safeexit.algorithms.cost import build_neighbors
from safeexit.experiment import RunSpec, close_exits, main_specs, run_all, sensitivity_specs
from safeexit.map_io import load_building_floors
from safeexit.models import CellType


def test_ten_fire_points_are_open_cells_and_cover_all_four_floors() -> None:
    points = experiment.load_fire_points()
    assert len(points) == 10 and len({p["id"] for p in points}) == 10
    for point in points:
        floor = load_building_floors(point["building"]).floors[point["floor"]]
        assert floor.cells[point["row"]][point["col"]] == CellType.OPEN.value, point["id"]
    assert {p["floor"] for p in points} == {"gl_lt01", "gl_lt04", "gb_lt01", "gb_lt14"}


def test_main_experiment_has_900_paired_runs_per_strategy() -> None:
    specs = main_specs(range(30))
    assert len(specs) == len(set(specs)) == 4500
    scenarios: dict[str, set[tuple]] = {}
    for s in specs:
        scenarios.setdefault(s.strategy, set()).add((s.fire_id, s.occupants, s.seed))
    assert len(scenarios) == 5
    assert all(len(found) == 900 for found in scenarios.values())
    assert len({frozenset(found) for found in scenarios.values()}) == 1


def test_sensitivity_changes_one_factor_at_a_time() -> None:
    base = main_specs(range(1))[0]
    names = ("p_fire", "alpha", "beta", "closed_exits")
    changed = set()
    for spec in sensitivity_specs(range(1)):
        diff = [name for name in names if getattr(spec, name) != getattr(base, name)]
        assert len(diff) == 1
        changed.add(diff[0])
    assert changed == set(names)


SPECS = [RunSpec("F01", 5, seed, strategy) for seed in range(2) for strategy in ("B1", "P1")]


def read(path) -> list[dict[str, str]]:
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def test_interrupted_run_continues_without_repeating_or_losing_rows(tmp_path) -> None:
    path = tmp_path / "runs.csv"
    run_all(SPECS[:3], path, workers=1)
    with path.open("a") as file:
        file.write("main,F01,ter")  # Proses mati saat menulis baris.
    assert run_all(SPECS, path, workers=1) == 1
    rows = read(path)
    assert len(rows) == 4
    assert {(r["seed"], r["strategy"]) for r in rows} == {(str(s.seed), s.strategy) for s in SPECS}
    assert run_all(SPECS, path, workers=1) == 0


def test_results_from_different_simulator_code_are_not_mixed(tmp_path, monkeypatch) -> None:
    path = tmp_path / "runs.csv"
    run_all(SPECS[:1], path, workers=1)
    monkeypatch.setattr(experiment, "code_version", lambda: "lain")
    with pytest.raises(ValueError, match="versi"):
        run_all(SPECS, path, workers=1)


def test_close_exits_closes_whole_doors_and_is_repeatable() -> None:
    building = make_building(["#EE##", "#...E", "#...#", "##E##"])
    closed = close_exits(building, 2, seed=1)
    assert len(closed.get_exits()) < len(building.get_exits()) == 4
    assert (("f1", 0, 1) in closed.get_exits()) == (("f1", 0, 2) in closed.get_exits())
    assert closed.get_exits() == close_exits(building, 2, seed=1).get_exits()


def test_close_exits_never_traps_anyone() -> None:
    building = make_building(["E.#.E", "..#..", "..#.E"])
    for seed in range(5):
        closed = close_exits(building, 1, seed)
        assert ("f1", 0, 0) in closed.get_exits()
    with pytest.raises(ValueError):
        close_exits(building, 2, seed=0)


def test_close_exits_leaves_original_building_alone() -> None:
    building = make_building(["E.E"])
    close_exits(building, 1, seed=0)
    assert len(building.get_exits()) == 2 and len(build_neighbors(building)) == 3


def test_one_failing_run_does_not_lose_the_other_results(tmp_path) -> None:
    path = tmp_path / "runs.csv"
    broken = RunSpec("F01", 10**6, 0, "B1")  # Penghuni lebih banyak daripada sel kosong.
    with pytest.raises(ValueError, match="1000000"):
        run_all([broken, *SPECS], path, workers=1)
    assert len(read(path)) == len(SPECS)
