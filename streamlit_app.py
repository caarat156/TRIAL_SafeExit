"""Tampilan web SafeExit. Jalankan dengan: streamlit run streamlit_app.py"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from typing import Any

import altair as alt
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from safeexit.algorithms.cost import build_neighbors  # noqa: E402
from safeexit.analysis.comparison import ComparisonRow, compare_strategies  # noqa: E402
from safeexit.evacuation_plan import EvacuationPlanRow, RunRecorder, room_label  # noqa: E402
from safeexit.map_io import MAPS_DIR, load_floor  # noqa: E402
from safeexit.models import Building, FloorGrid, RunMetrics, SimConfig  # noqa: E402
from safeexit.simulation import STRATEGIES, run_simulation, spawn_occupants  # noqa: E402

DEFAULTS = SimConfig()
STRATEGY_NAMES = {
    "B1": "B1, pintu terdekat tetap",
    "B2": "B2, A* diulang tiap detik",
    "B3": "B3, agen reaktif",
    "P1": "P1, A* + D* Lite",
    "P2": "P2, P1 + algoritma genetika",
}
# Contoh awal: api di ujung barat koridor, menutup pintu barat.
DEFAULT_FIRE = {"gl_lt01": (15, 3)}
# Streamlit menyisakan ruang kosong besar di atas dan samping; denah butuh lebar itu.
PAGE_CSS = "<style>.stMainBlockContainer { padding: 2.5rem 2.5rem 4rem; }</style>"

WEB_DIR = PROJECT_ROOT / "web"
map_player = st.components.v2.component(
    "safeexit_player",
    html=(WEB_DIR / "player.html").read_text(encoding="utf-8"),
    css=(WEB_DIR / "player.css").read_text(encoding="utf-8"),
    js=(WEB_DIR / "player.js").read_text(encoding="utf-8"),
)


@st.cache_resource
def load_ready_floors() -> tuple[dict[str, FloorGrid], list[str]]:
    """Memisahkan lantai yang sudah punya EXIT dari draf yang belum bisa disimulasikan."""
    ready: dict[str, FloorGrid] = {}
    drafts: list[str] = []
    # Urutan terbalik agar Main Building (gl) muncul sebelum UC Tower (gb).
    for path in sorted(MAPS_DIR.glob("*.json"), reverse=True):
        floor = load_floor(path)
        if any("EXIT" in row for row in floor.cells):
            ready[floor.floor_id] = floor
        else:
            drafts.append(floor.label)
    return ready, drafts


@st.cache_data
def map_data(floor_id: str) -> dict[str, Any]:
    """Data denah yang tidak berubah selama run: sel, nama ruangan, dan label nomor ruang."""
    floor = load_ready_floors()[0][floor_id]
    building = Building(floor_id, {floor_id: floor})
    room_cells: dict[str, list[tuple[int, int]]] = {}
    for r in range(floor.rows):
        for c in range(floor.cols):
            room = floor.room_id[r][c]
            if room is not None and floor.cells[r][c] == "OPEN":
                room_cells.setdefault(room, []).append((r, c))
    labels = [
        [room, sum(r for r, _ in cells) / len(cells), sum(c for _, c in cells) / len(cells)]
        for room, cells in room_cells.items()
        if room[0].isdigit()
    ]
    rooms = {
        floor.room_id[r][c]: room_label(building, (floor_id, r, c))
        for r in range(floor.rows)
        for c in range(floor.cols)
        if floor.room_id[r][c] is not None
    }
    return {
        "floor_id": floor_id,
        "cells": floor.cells,
        "room_id": floor.room_id,
        "rooms": rooms,
        "labels": labels,
    }


def reset_fire_point() -> None:
    """Mengembalikan titik api ke posisi awal lantai, juga saat lantai diganti."""
    floor = load_ready_floors()[0][st.session_state.floor_id]
    first_open = next(
        (r, row.index("OPEN")) for r, row in enumerate(floor.cells) if "OPEN" in row
    )
    row, col = DEFAULT_FIRE.get(floor.floor_id, first_open)
    st.session_state.fire_row, st.session_state.fire_col = row, col


def pick_fire_from_map() -> None:
    """Klik di denah mengisi baris dan kolom titik api di panel."""
    cell = st.session_state.player.fire
    if cell:
        st.session_state.fire_row = cell["row"]
        st.session_state.fire_col = cell["col"]


def show_parameters() -> dict[str, Any]:
    """Panel parameter; mengembalikan pilihan pengguna."""
    ready, drafts = load_ready_floors()
    with st.sidebar:
        st.header("Parameter")
        floor_id = st.selectbox(
            "Lantai",
            list(ready),
            format_func=lambda key: ready[key].label,
            key="floor_id",
            on_change=reset_fire_point,
        )
        if drafts:
            st.caption(f"Belum bisa dipilih karena denahnya belum punya pintu keluar: {', '.join(drafts)}.")
        strategy = st.selectbox(
            "Strategi",
            list(STRATEGIES),
            index=list(STRATEGIES).index("P1"),
            format_func=lambda key: STRATEGY_NAMES.get(key, key),
        )
        floor = ready[floor_id]
        open_cells = sum(row.count("OPEN") for row in floor.cells)
        occupants = st.number_input("Jumlah penghuni", 1, open_cells - 1, DEFAULTS.occupants, step=50)

        if "fire_row" not in st.session_state:
            reset_fire_point()
        st.markdown("**Titik api**  \nKlik denah, atau isi posisinya.")
        left, right = st.columns(2)
        fire_row = left.number_input("Baris", 0, floor.rows - 1, key="fire_row")
        fire_col = right.number_input("Kolom", 0, floor.cols - 1, key="fire_col")

        p_fire = st.slider("Probabilitas api menyebar", 0.0, 1.0, DEFAULTS.p_fire, 0.01)
        alpha = st.number_input("Alpha, bobot asap", 0.0, 100.0, DEFAULTS.alpha, 0.5)
        beta = st.number_input("Beta, bobot kepadatan", 0.0, 100.0, DEFAULTS.beta, 0.5)
        seed = st.number_input("Seed", 0, None, 1, help="Seed yang sama memberi hasil yang sama.")
    return {
        "floor_id": floor_id,
        "strategy": strategy,
        "fire": (floor_id, fire_row, fire_col),
        "config": SimConfig(occupants=occupants, seed=seed, p_fire=p_fire, alpha=alpha, beta=beta),
    }


def run(params: dict[str, Any]) -> dict[str, Any]:
    """Menjalankan satu simulasi sampai selesai dan menyimpan rekamannya."""
    floor_id, config = params["floor_id"], params["config"]
    building = Building(floor_id, {floor_id: load_ready_floors()[0][floor_id]})
    starts = spawn_occupants(building, build_neighbors(building), params["fire"], config)
    recorder = RunRecorder(building, starts)
    metrics = run_simulation(
        building, params["strategy"], config, params["fire"], starts, recorder.record
    )
    return {
        "run_id": st.session_state.get("run_id", 0) + 1,
        "params": params,
        "building": building,
        "metrics": metrics,
        "frames": recorder.frames,
        "plan": list(recorder.rows.values()),
    }


def show_metrics(metrics: RunMetrics) -> None:
    """Laporan metrik satu run."""
    total, mean = metrics.total_evacuation_time, metrics.mean_evacuation_time
    columns = st.columns(6)
    columns[0].metric("Orang keluar", f"{metrics.evacuated}/{metrics.occupants}")
    columns[1].metric("Waktu evakuasi", "Belum tuntas" if total is None else f"{total} dtk")
    columns[2].metric("Rata-rata keluar", "-" if mean is None else f"{mean:.1f} dtk")
    columns[3].metric(
        "Paparan api/asap",
        metrics.exposure_steps,
        help="Jumlah detik yang dihabiskan semua penghuni di sel berapi atau berasap.",
    )
    columns[4].metric(
        "Kepadatan puncak", f"{metrics.peak_density:.0%}", help="Di sekitar pintu dan tangga tersibuk."
    )
    columns[5].metric("Waktu perencanaan", f"{metrics.planning_cpu_seconds:.2f} dtk", help="Waktu CPU.")
    st.caption(
        "Simulasi tidak memodelkan korban. Baca jumlah orang keluar bersama angka paparan api dan asap."
    )


def show_plan(rows: list[EvacuationPlanRow]) -> None:
    """Tabel rencana evakuasi: rencana awal di samping hasil sebenarnya."""
    st.subheader("Rencana evakuasi per ruangan")
    table = [
        {
            "Ruangan": row.room,
            "Penghuni": row.occupants,
            "Pintu keluar awal": row.first_exit or "Tidak ada jalur",
            "Perkiraan (dtk)": row.estimated_time,
            "Pintu terpakai": ", ".join(name for name, _ in row.used_exits.most_common()) or "-",
            "Kosong pada (dtk)": row.finished_at,
        }
        for row in sorted(rows, key=lambda row: row.room)
    ]
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Perkiraan dihitung dari rute penghuni terjauh pada detik pertama, tanpa antrean.")


def show_exit_usage(building: Building, metrics: RunMetrics) -> None:
    """Jumlah orang per pintu keluar."""
    st.subheader("Orang per pintu keluar")
    people: Counter[str] = Counter()
    for cell, count in metrics.exit_usage.items():
        people[room_label(building, cell)] += count
    table = [{"Pintu keluar": name, "Orang": count} for name, count in people.most_common()]
    progress = st.column_config.ProgressColumn(
        "Orang", format="%d", min_value=0, max_value=metrics.occupants
    )
    st.dataframe(table, hide_index=True, width="stretch", column_config={"Orang": progress})


def comparison_chart(rows: list[dict[str, Any]], column: str, number_format: str) -> alt.LayerChart:
    """Batang mendatar satu metrik; strategi usulan hijau, pembanding abu-abu."""
    data = alt.Data(values=[row for row in rows if row[column] is not None])
    base = alt.Chart(data).encode(
        x=alt.X(f"{column}:Q", axis=None, scale=alt.Scale(zero=True, padding=36)),
        y=alt.Y("Strategi:N", title=None, sort=list(STRATEGIES), scale=alt.Scale(domain=list(STRATEGIES)),
                axis=alt.Axis(ticks=False, domain=False, labelFontSize=15, labelColor="#17292b")),
        tooltip=["Strategi:N", alt.Tooltip(f"{column}:Q", format=number_format)],
    )
    bars = base.mark_bar(size=18, cornerRadiusEnd=4).encode(
        color=alt.condition("datum.Strategi[0] == 'P'", alt.value("#00754a"), alt.value("#7b8a8c"))
    )
    labels = base.mark_text(align="left", dx=6, fontSize=15, color="#17292b").encode(
        text=alt.Text(f"{column}:Q", format=number_format)
    )
    return (bars + labels).properties(height=170).configure_view(stroke=None)


def show_comparison(params: dict[str, Any]) -> None:
    """Menjalankan semua strategi pada skenario di panel lalu menampilkan grafik dan tabel."""
    st.write(
        "Semua strategi dijalankan dengan api, penghuni, dan seed yang sama dari panel kiri. "
        "Pilihan strategi di panel tidak dipakai di sini."
    )
    left, right = st.columns([1, 3], vertical_alignment="bottom")
    runs = left.number_input(
        "Jumlah run", 1, 30, 3, help="Tiap run memakai seed berikutnya, lalu hasilnya dirata-rata."
    )
    clicked = right.button("Bandingkan strategi", type="primary")
    if params["config"].occupants > 100:
        st.warning("Di atas 100 orang, perbandingan bisa makan waktu beberapa menit. B2 paling lama.")

    if clicked:
        floor_id = params["floor_id"]
        building = Building(floor_id, {floor_id: load_ready_floors()[0][floor_id]})
        progress = st.progress(0.0, "Menyiapkan perbandingan")
        try:
            rows = compare_strategies(
                building, params["config"], params["fire"], runs,
                lambda strategy, share: progress.progress(share, f"Menjalankan {STRATEGY_NAMES[strategy]}"),
            )
            st.session_state.comparison = {"scenario": scenario_of(params), "rows": rows}
        except ValueError as error:
            st.error(f"Perbandingan tidak bisa dijalankan. {error}")
        progress.empty()

    comparison = st.session_state.get("comparison")
    if comparison is None:
        return
    if comparison["scenario"] != scenario_of(params):
        st.warning("Parameter berubah. Hasil di bawah masih dari skenario sebelumnya.")
    show_comparison_result(comparison["rows"])


def scenario_of(params: dict[str, Any]) -> dict[str, Any]:
    """Parameter yang memengaruhi perbandingan, yaitu semuanya kecuali strategi."""
    return {key: value for key, value in params.items() if key != "strategy"}


def show_comparison_result(rows: list[ComparisonRow]) -> None:
    """Lima grafik kecil sesuai metrik proposal, lalu tabel angkanya."""
    table = [
        {
            "Strategi": row.strategy,
            "Orang keluar (%)": row.evacuated_percent,
            "Waktu evakuasi (dtk)": row.evacuation_time,
            "Paparan api/asap": row.exposure_steps,
            "Kepadatan puncak (%)": 100 * row.peak_density,
            "Waktu perencanaan (dtk CPU)": row.planning_cpu_seconds,
            "Run tuntas": f"{row.completed_runs}/{row.runs}",
        }
        for row in rows
    ]
    charts = [
        ("Orang keluar (%)", ",.0f", "Lebih tinggi lebih baik"),
        ("Waktu evakuasi (dtk)", ",.0f", "Lebih rendah lebih baik"),
        ("Paparan api/asap", ",.0f", "Lebih rendah lebih baik"),
        ("Kepadatan puncak (%)", ",.0f", "Lebih rendah lebih baik"),
        ("Waktu perencanaan (dtk CPU)", ",.2f", "Lebih rendah lebih baik"),
    ]
    st.caption(f"Rata-rata {rows[0].runs} run. Hijau: strategi usulan. Abu-abu: pembanding.")
    columns = st.columns(3) + st.columns(3)
    for column, (name, number_format, direction) in zip(columns, charts):
        with column:
            st.markdown(f"**{name}**  \n{direction}")
            st.altair_chart(comparison_chart(table, name, number_format), width="stretch")
            unfinished = [row.strategy for row in rows if row.evacuation_time is None]
            if name.startswith("Waktu evakuasi") and unfinished:
                st.caption(f"{', '.join(unfinished)} tidak punya batang karena tidak semua orang keluar.")
    number_columns = {
        name: st.column_config.NumberColumn(format="%.2f" if "CPU" in name else "%.1f")
        for name, _, _ in charts
    }
    st.dataframe(table, hide_index=True, width="stretch", column_config=number_columns)


def main() -> None:
    """Menyusun halaman."""
    st.set_page_config(page_title="SafeExit", page_icon=":material/exit_to_app:", layout="wide")
    st.html(PAGE_CSS)
    st.title("SafeExit")
    # Tombol dan pesannya di atas panel agar selalu terlihat tanpa menggulir.
    run_clicked = st.sidebar.button("Jalankan simulasi", type="primary", width="stretch")
    message = st.sidebar.empty()
    params = show_parameters()

    if run_clicked:
        try:
            with st.spinner("Menghitung simulasi..."):
                st.session_state.result = run(params)
                st.session_state.run_id = st.session_state.result["run_id"]
        except ValueError as error:
            st.error(f"Simulasi tidak bisa dijalankan. {error}")

    result = st.session_state.get("result")
    if result and result["params"]["floor_id"] != params["floor_id"]:
        result = None
    if result is None:
        message.caption("Atur parameter, klik denah untuk menaruh titik api, lalu jalankan.")
    elif result["params"] != params:
        message.warning("Parameter berubah. Hasil di layar masih dari run sebelumnya.")
    else:
        message.caption("Hasil di layar sesuai parameter ini.")

    simulation_tab, comparison_tab = st.tabs(["Simulasi", "Perbandingan strategi"])
    with simulation_tab:
        map_player(
            key="player",
            data={
                **map_data(params["floor_id"]),
                "fire_point": params["fire"][1:],
                "run_id": result["run_id"] if result else 0,
                "occupants": result["metrics"].occupants if result else 0,
                "frames": result["frames"] if result else [],
            },
            on_fire_change=pick_fire_from_map,
        )
        if result:
            show_metrics(result["metrics"])
            show_plan(result["plan"])
            show_exit_usage(result["building"], result["metrics"])
    with comparison_tab:
        show_comparison(params)


main()
