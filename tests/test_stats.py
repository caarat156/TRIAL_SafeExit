"""Tes statistik evaluasi dengan angka yang bisa dihitung tangan."""

import math

import pytest
from scipy.stats import wilcoxon

from safeexit.analysis.stats import check_targets, compare_pairs, load_runs, summarize


def row(strategy: str, seed: int, **values: float) -> dict:
    base = {
        "experiment": "main", "fire_id": "F01", "occupants": 100, "seed": seed,
        "strategy": strategy, "evacuated_percent": 100.0, "total_time": 100.0, "mean_time": 50.0,
        "exposure_steps": 10.0, "peak_density": 0.5, "planning_cpu_seconds": 1.0,
    }
    return base | values


def test_people_still_inside_count_until_the_time_limit(tmp_path) -> None:
    path = tmp_path / "runs.csv"
    path.write_text(
        "experiment,fire_id,occupants,seed,strategy,evacuated,ticks,mean_evacuation_time,"
        "exposure_steps,peak_density,planning_cpu_seconds\n"
        "main,F01,100,0,B3,50,600,100.0,7,0.5,1.0\n"
        "main,F01,100,1,B3,0,600,,7,0.5,1.0\n"
    )
    first, second = load_runs(path)
    assert first["mean_time"] == 350  # (50 x 100 + 50 x 600) / 100
    assert first["total_time"] == 600 and first["evacuated_percent"] == 50
    assert second["mean_time"] == 600


def test_confidence_interval_uses_student_t() -> None:
    result = summarize([row("B1", s, mean_time=t) for s, t in enumerate([10, 12, 14])], "mean_time")
    assert result["mean"] == 12
    assert result["ci_high"] - 12 == pytest.approx(4.3027 * 2 / math.sqrt(3), abs=1e-3)


def test_pairs_are_matched_by_scenario_not_by_row_order() -> None:
    old = [row("B1", s, mean_time=100 + s) for s in range(8)]
    new = [row("P2", s, mean_time=80 + s * 1.5) for s in reversed(range(8))]
    result = compare_pairs(old + new, "P2", "B1", "mean_time")
    expected = wilcoxon([80 + s * 1.5 - 100 - s for s in range(8)]).pvalue
    assert result["pairs"] == 8 and result["p_value"] == pytest.approx(expected)
    assert result["change_percent"] == pytest.approx(100 * (85.25 / 103.5 - 1))


def test_identical_results_are_not_significant() -> None:
    rows = [row(name, s) for name in ("B2", "P1") for s in range(5)]
    assert compare_pairs(rows, "P1", "B2", "mean_time")["p_value"] == 1


def test_incomplete_pairs_are_rejected() -> None:
    with pytest.raises(ValueError, match="pasangan"):
        compare_pairs([row("B1", 0), row("P2", 1)], "P2", "B1", "mean_time")


def test_targets_report_failure_as_well_as_success() -> None:
    rows = []
    for s in range(10):
        rows += [
            row("B1", s, mean_time=100 + s, total_time=200 + s, exposure_steps=100 + s),
            row("B2", s, planning_cpu_seconds=10 + s),
            row("P1", s, planning_cpu_seconds=2 + s / 10),
            row("P2", s, mean_time=95 + s, total_time=160 + s, exposure_steps=50 + s),
        ]
    met = {t["target"]: t["met"] for t in check_targets(rows)}
    assert list(met.values()) == [False, True, True, True]
