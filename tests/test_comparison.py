"""Tes rata-rata perbandingan strategi."""

from safeexit.analysis.comparison import compare_strategies, summarize_runs
from safeexit.models import RunMetrics, SimConfig
from grid_helper import make_building


def make_metrics(evacuated: int, time: int | None) -> RunMetrics:
    """Metrik buatan untuk 10 penghuni."""
    return RunMetrics("X", 10, evacuated, 50, time, 5.0, 4, 0.5, 1.0, {})


def test_time_is_empty_when_any_run_is_unfinished() -> None:
    """Strategi yang gagal mengeluarkan semua orang tidak boleh tampak cepat."""
    row = summarize_runs("X", [make_metrics(10, 20), make_metrics(5, None)])
    assert row.evacuation_time is None
    assert (row.completed_runs, row.runs, row.evacuated_percent) == (1, 2, 75.0)


def test_time_is_mean_of_finished_runs() -> None:
    """Semua run tuntas: waktu evakuasi adalah rata-ratanya."""
    row = summarize_runs("X", [make_metrics(10, 20), make_metrics(10, 40)])
    assert row.evacuation_time == 30


def test_every_strategy_runs_on_the_same_scenario() -> None:
    """Kelima strategi muncul berurutan dan kemajuan dilaporkan sebelum tiap run."""
    building = make_building(["E.....E"])
    progress: list[float] = []
    config = SimConfig(occupants=2, p_fire=0, max_ticks=30)
    rows = compare_strategies(
        building, config, ("f1", 0, 3), 2, lambda strategy, share: progress.append(share)
    )
    assert [row.strategy for row in rows] == ["B1", "B2", "B3", "P1", "P2"]
    assert progress == [i / 10 for i in range(10)]
