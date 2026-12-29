"""Statistik evaluasi: rata-rata, interval kepercayaan 95%, Wilcoxon berpasangan, dan target."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

Row = dict[str, Any]

METRICS = (
    "evacuated_percent",
    "total_time",
    "mean_time",
    "exposure_steps",
    "peak_density",
    "planning_cpu_seconds",
)
STRATEGY_ORDER = ("B1", "B2", "B3", "P1", "P2")
COMPARISONS = (("P1", "B1"), ("P1", "B2"), ("P1", "B3"), ("P2", "B1"), ("P2", "B2"), ("P2", "B3"), ("P2", "P1"))
FACTORS = ("p_fire", "alpha", "beta", "closed_exits")
# "Rata-rata waktu evakuasi" bisa dibaca dua cara, jadi keduanya dilaporkan.
# (target, strategi, pembanding, metrik, perubahan maksimum dalam persen) dari Bab 2.2 proposal.
TARGETS = (
    ("P2 menurunkan rata-rata waktu keluar per orang minimal 15% dibanding B1", "P2", "B1", "mean_time", -15),
    ("P2 menurunkan waktu sampai orang terakhir keluar minimal 15% dibanding B1", "P2", "B1", "total_time", -15),
    ("P2 menurunkan paparan api minimal 30% dibanding B1", "P2", "B1", "exposure_steps", -30),
    ("P1 memangkas waktu perencanaan minimal 50% dibanding B2", "P1", "B2", "planning_cpu_seconds", -50),
)


def load_runs(path: Path) -> list[Row]:
    """Membaca CSV dan menghitung waktu yang adil untuk run yang tidak tuntas.

    # ASUMSI: orang yang tidak keluar dihitung selama batas waktu. Merata-rata yang keluar saja
    membuat strategi yang meninggalkan orang tampak cepat.
    """
    with path.open(newline="", encoding="utf-8") as file:
        rows: list[Row] = list(csv.DictReader(file))
    for row in rows:
        people, evacuated, ticks = int(row["occupants"]), int(row["evacuated"]), int(row["ticks"])
        mean_of_evacuated = float(row["mean_evacuation_time"] or 0)
        row["occupants"] = people
        row["evacuated_percent"] = 100 * evacuated / people
        row["total_time"] = float(ticks)
        row["mean_time"] = (mean_of_evacuated * evacuated + ticks * (people - evacuated)) / people
        for metric in ("exposure_steps", "peak_density", "planning_cpu_seconds"):
            row[metric] = float(row[metric])
    return rows


def summarize(rows: list[Row], metric: str) -> dict[str, float]:
    """Rata-rata dan interval kepercayaan 95% (distribusi t)."""
    values = np.array([row[metric] for row in rows])
    mean = float(values.mean())
    margin = 0.0
    if len(values) > 1:
        margin = float(stats.t.ppf(0.975, len(values) - 1) * stats.sem(values))
    return {"runs": len(values), "mean": mean, "ci_low": mean - margin, "ci_high": mean + margin}


def compare_pairs(rows: list[Row], strategy: str, baseline: str, metric: str) -> dict[str, float]:
    """Membandingkan dua strategi pada titik api, jumlah penghuni, dan seed yang sama."""

    def by_scenario(name: str) -> dict[tuple, float]:
        return {
            (row["fire_id"], row["occupants"], row["seed"]): row[metric]
            for row in rows
            if row["strategy"] == name
        }

    new, old = by_scenario(strategy), by_scenario(baseline)
    if new.keys() != old.keys():
        raise ValueError(f"{strategy} dan {baseline} belum punya pasangan run yang lengkap.")
    new_values = np.array([new[key] for key in old])
    old_values = np.array(list(old.values()))
    difference = new_values - old_values
    old_mean = old_values.mean()
    return {
        "pairs": len(difference),
        "change_percent": float(100 * difference.mean() / old_mean) if old_mean else 0.0,
        # Uji tidak terdefinisi jika semua pasangan sama persis.
        "p_value": float(stats.wilcoxon(difference).pvalue) if difference.any() else 1.0,
    }


def check_targets(rows: list[Row]) -> list[dict[str, Any]]:
    """Memeriksa target proposal; perubahan harus cukup besar dan signifikan."""
    results = []
    for target, strategy, baseline, metric, limit in TARGETS:
        result = compare_pairs(rows, strategy, baseline, metric)
        met = result["change_percent"] <= limit and result["p_value"] < 0.05
        results.append({"target": target, **result, "met": met})
    return results


def summary_rows(rows: list[Row]) -> list[dict[str, Any]]:
    """Isi evaluation_summary.csv: tiap jumlah penghuni dan gabungannya, per strategi dan metrik."""
    result = []
    for occupants in [*sorted({row["occupants"] for row in rows}), "all"]:
        for strategy in STRATEGY_ORDER:
            chosen = [
                row
                for row in rows
                if row["strategy"] == strategy and occupants in ("all", row["occupants"])
            ]
            for metric in METRICS:
                result.append(
                    {"occupants": occupants, "strategy": strategy, "metric": metric}
                    | summarize(chosen, metric)
                )
    return result


def sensitivity_groups(rows: list[Row]) -> dict[tuple[str, str], list[Row]]:
    """Baris per (faktor, nilai), termasuk nilai default dari eksperimen utama.

    Untuk alpha dan beta, B1 dan B3 diambil dari eksperimen utama karena tidak memakainya.
    """
    changed = [row for row in rows if row["experiment"] == "sensitivity"]
    if not changed:
        return {}
    scenarios = {(row["fire_id"], row["occupants"], row["seed"]) for row in changed}
    default = [
        row
        for row in rows
        if row["experiment"] == "main"
        and (row["fire_id"], row["occupants"], row["seed"]) in scenarios
    ]
    groups: dict[tuple[str, str], list[Row]] = {}
    for factor in FACTORS:
        normal = default[0][factor]
        groups[factor, normal] = default
        for value in sorted({row[factor] for row in changed} - {normal}, key=float):
            found = [row for row in changed if row[factor] == value]
            present = {row["strategy"] for row in found}
            groups[factor, value] = found + [r for r in default if r["strategy"] not in present]
    return groups


def report(rows: list[Row]) -> str:
    """Laporan Markdown: target, rata-rata dengan interval, Wilcoxon, dan sensitivitas."""
    main_rows = [row for row in rows if row["experiment"] == "main"]
    lines = ["# Hasil evaluasi SafeExit", "", f"{len(main_rows)} run utama.", "", "## Target proposal", ""]
    lines += ["| Target | Hasil | p Wilcoxon | Tercapai |", "| --- | --- | --- | --- |"]
    for t in check_targets(main_rows):
        verdict = "ya" if t["met"] else "tidak"
        lines.append(f"| {t['target']} | {t['change_percent']:+.1f}% | {t['p_value']:.2g} | {verdict} |")

    lines += ["", "## Rata-rata dan interval kepercayaan 95%", ""]
    lines += ["| Penghuni | Strategi | " + " | ".join(METRICS) + " |", "| --- " * (len(METRICS) + 2) + "|"]
    summary = summary_rows(main_rows)
    for start in range(0, len(summary), len(METRICS)):
        cells = summary[start : start + len(METRICS)]
        text = [f"{c['mean']:.2f} ({c['ci_low']:.2f} - {c['ci_high']:.2f})" for c in cells]
        lines.append(f"| {cells[0]['occupants']} | {cells[0]['strategy']} | " + " | ".join(text) + " |")

    lines += ["", "## Wilcoxon signed-rank berpasangan", ""]
    lines += ["Perubahan rata-rata terhadap pembanding, lalu nilai p. Taraf 5%.", ""]
    lines += ["| Penghuni | Perbandingan | " + " | ".join(METRICS) + " |", "| --- " * (len(METRICS) + 2) + "|"]
    for occupants in [*sorted({row["occupants"] for row in main_rows}), "all"]:
        chosen = [row for row in main_rows if occupants in ("all", row["occupants"])]
        for strategy, baseline in COMPARISONS:
            pairs = [compare_pairs(chosen, strategy, baseline, metric) for metric in METRICS]
            text = [f"{p['change_percent']:+.1f}% (p={p['p_value']:.2g})" for p in pairs]
            lines.append(f"| {occupants} | {strategy} vs {baseline} | " + " | ".join(text) + " |")

    groups = sensitivity_groups(rows)
    if groups:
        lines += ["", "## Uji sensitivitas", ""]
        lines += ["| Faktor | Nilai | " + " | ".join(t[0] for t in TARGETS) + " |"]
        lines += ["| --- " * (len(TARGETS) + 2) + "|"]
        for (factor, value), chosen in groups.items():
            text = [f"{t['change_percent']:+.1f}% (p={t['p_value']:.2g})" for t in check_targets(chosen)]
            lines.append(f"| {factor} | {value} | " + " | ".join(text) + " |")
    return "\n".join(lines) + "\n"


def main() -> None:
    """Menulis evaluation_summary.csv dan evaluation_report.md di samping CSV hasil run."""
    parser = argparse.ArgumentParser(description="Hitung statistik dari CSV hasil evaluasi.")
    parser.add_argument("runs", type=Path, nargs="?", default=Path("results/evaluation_runs.csv"))
    path = parser.parse_args().runs
    rows = load_runs(path)
    summary = summary_rows([row for row in rows if row["experiment"] == "main"])
    with path.with_name("evaluation_summary.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    path.with_name("evaluation_report.md").write_text(report(rows), encoding="utf-8")


if __name__ == "__main__":
    main()
