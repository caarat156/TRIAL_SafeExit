"""Tampilan web SafeExit. Jalankan dengan: streamlit run streamlit_app.py"""

from __future__ import annotations

import csv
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
from safeexit.experiment import load_fire_points  # noqa: E402
from safeexit.map_io import load_building_floors  # noqa: E402
from safeexit.models import Building, FloorGrid, RunMetrics, SimConfig  # noqa: E402
from safeexit.simulation import STRATEGIES, run_simulation, spawn_occupants  # noqa: E402

DEFAULTS = SimConfig()
BUILDING_NAMES = {"main_building": "Main Building", "uc_tower": "UC Tower"}
STRATEGY_NAMES = {
    "B1": "B1, pintu terdekat tetap",
    "B2": "B2, A* diulang tiap detik",
    "B3": "B3, agen reaktif",
    "P1": "P1, A* + D* Lite",
    "P2": "P2, P1 + algoritma genetika",
}
# Contoh GL di ujung koridor barat dan contoh GB di ruang terbuka lantai 7.
DEFAULT_FIRE = {"gl_lt01": (15, 3), "gb_lt07": (35, 23)}
# Streamlit menyisakan ruang kosong besar di atas dan samping; denah butuh lebar itu.
PAGE_CSS = "<style>.stMainBlockContainer { padding: 2.5rem 2.5rem 4rem; }</style>"

SUMMARY_PATH = PROJECT_ROOT / "results" / "evaluation_summary.csv"
WEB_DIR = PROJECT_ROOT / "web"
map_player = st.components.v2.component(
    "safeexit_player",
    html=(WEB_DIR / "player.html").read_text(encoding="utf-8"),
    css=(WEB_DIR / "player.css").read_text(encoding="utf-8"),
    js=(WEB_DIR / "player.js").read_text(encoding="utf-8"),
)


@st.cache_resource
def load_building(building_id: str) -> Building:
    """Semua lantai satu gedung beserta tangganya."""
    return load_building_floors(building_id)


def floor_name(floor: FloorGrid) -> str:
    """Nama lantai tanpa nama gedung, misalnya "Lantai 4"."""
    return floor.label.split(" - ", 1)[-1]


@st.cache_data
def map_data(building_id: str) -> list[dict[str, Any]]:
    """Denah tiap lantai yang tidak berubah selama run."""
    building = load_building(building_id)
    return [floor_data(building, floor) for floor in building.floors.values()]


def floor_data(building: Building, floor: FloorGrid) -> dict[str, Any]:
    """Sel, nama ruangan, dan label nomor ruang satu lantai."""
    rooms: dict[str, str] = {}
    room_cells: dict[str, list[tuple[int, int]]] = {}
    for r in range(floor.rows):
        for c in range(floor.cols):
            room = floor.room_id[r][c]
            if room is None:
                continue
            if room not in rooms:
                rooms[room] = room_label(building, (floor.floor_id, r, c))
            if floor.cells[r][c] == "OPEN":
                room_cells.setdefault(room, []).append((r, c))
    labels = []
    for room, cells in room_cells.items():
        if not (room[0].isdigit() or floor.rooms[room]["type"] == "parking"):
            continue
        # Letakkan label di dalam ruang, termasuk ruang berbentuk L atau berkolom.
        center_r = sum(r for r, _ in cells) / len(cells)
        center_c = sum(c for _, c in cells) / len(cells)
        row, col = min(cells, key=lambda rc: (rc[0] - center_r) ** 2 + (rc[1] - center_c) ** 2)
        left = right = col
        while left > 0 and floor.room_id[row][left - 1] == room:
            left -= 1
        while right + 1 < floor.cols and floor.room_id[row][right + 1] == room:
            right += 1
        labels.append([room, row, (left + right) / 2, right - left + 1])
    return {
        "floor_id": floor.floor_id,
        "name": floor_name(floor),
        "cells": floor.cells,
        "room_id": floor.room_id,
        "rooms": rooms,
        "labels": labels,
    }


def reset_fire_floor() -> None:
    """Saat gedung diganti, titik api pindah ke lantai dasar gedung itu."""
    building = load_building(st.session_state.building_id)
    st.session_state.fire_floor = next(
        floor.floor_id for floor in building.floors.values() if floor.is_ground_floor
    )
    reset_fire_cell()


def reset_fire_cell() -> None:
    """Posisi awal titik api di lantai yang dipilih."""
    floor = load_building(st.session_state.building_id).floors[st.session_state.fire_floor]

    def priority(cell: tuple[int, int]) -> tuple[bool, float]:
        r, c = cell
        room = floor.rooms.get(floor.room_id[r][c] or "", {})
        distance = (r - floor.rows / 2) ** 2 + (c - floor.cols / 2) ** 2
        return room.get("type") not in {"corridor", "lobby", "hall", "parking"}, distance

    open_cells = ((r, c) for r, row in enumerate(floor.cells) for c, kind in enumerate(row) if kind == "OPEN")
    point = DEFAULT_FIRE.get(floor.floor_id) or min(open_cells, key=priority)
    set_fire_cell(floor.floor_id, *point)


def set_fire_cell(floor_id: str, row: int, col: int) -> None:
    """Mengisi panel titik api; pilihan titik evaluasi dikosongkan karena posisinya berubah."""
    st.session_state.fire_floor = floor_id
    st.session_state.fire_row, st.session_state.fire_col = row, col
    clear_preset()


def clear_preset() -> None:
    """Posisi yang diisi sendiri bukan lagi titik evaluasi."""
    st.session_state.fire_preset = None


def use_preset() -> None:
    """Memindahkan api ke titik evaluasi yang dipilih, tanpa mengosongkan pilihannya."""
    point = st.session_state.fire_preset
    if point is not None:
        set_fire_cell(point["floor"], point["row"], point["col"])
        st.session_state.fire_preset = point


def pick_fire_from_map() -> None:
    """Klik di denah mengisi lantai, baris, dan kolom titik api di panel."""
    cell = st.session_state.player.fire
    if cell:
        set_fire_cell(cell["floor_id"], cell["row"], cell["col"])


def show_parameters() -> dict[str, Any]:
    """Panel parameter; mengembalikan pilihan pengguna."""
    with st.sidebar:
        st.header("Parameter")
        building_id = st.selectbox(
            "Gedung",
            list(BUILDING_NAMES),
            format_func=BUILDING_NAMES.get,
            key="building_id",
            on_change=reset_fire_floor,
        )
        building = load_building(building_id)
        st.caption(f"Semua {len(building.floors)} lantai yang dipetakan ikut simulasi.")
        if building_id == "uc_tower":
            st.caption("Denah 13 dan 22–24 belum tersedia. Tangga menghubungkan 12 langsung ke 14.")
        strategy = st.selectbox(
            "Strategi",
            list(STRATEGIES),
            index=list(STRATEGIES).index("P1"),
            format_func=lambda key: STRATEGY_NAMES.get(key, key),
        )
        open_cells = sum(row.count("OPEN") for floor in building.floors.values() for row in floor.cells)
        occupants = st.number_input("Jumlah penghuni", 1, open_cells - 1, DEFAULTS.occupants, step=50)

        if "fire_row" not in st.session_state:
            reset_fire_floor()
        st.markdown("**Titik api**  \nPilih lantai lalu klik sel terbuka, atau gunakan titik evaluasi.")
        st.selectbox(
            "Titik api evaluasi",
            [point for point in load_fire_points() if point["building"] == building_id],
            format_func=lambda point: f"{point['id']} {point['name']}",
            key="fire_preset",
            placeholder="Pilih titik",
            on_change=use_preset,
        )
        fire_floor = st.selectbox(
            "Lantai",
            list(building.floors),
            format_func=lambda key: floor_name(building.floors[key]),
            key="fire_floor",
            on_change=reset_fire_cell,
        )
        floor = building.floors[fire_floor]
        left, right = st.columns(2)
        fire_row = left.number_input("Baris", 0, floor.rows - 1, key="fire_row", on_change=clear_preset)
        fire_col = right.number_input("Kolom", 0, floor.cols - 1, key="fire_col", on_change=clear_preset)

        p_fire = st.slider(
            "Probabilitas api menyebar", 0.0, 1.0, DEFAULTS.p_fire, 0.01,
            help="Peluang dasar per detik. Kecepatan menyala dan lama terbakar bervariasi per sel. "
                 "Dinding menahan api dan pintu lebih sulit terbakar.",
        )
        burn_ticks = st.slider(
            "Lama bakar dasar (detik)", 10, 300, DEFAULTS.burn_ticks, 10,
            help="Titik awal terbakar selama waktu ini. Sel berikutnya bertahan 25–175% dari durasi dasar.",
        )
        alpha = st.number_input("Alpha, bobot asap", 0.0, 100.0, DEFAULTS.alpha, 0.5)
        beta = st.number_input("Beta, bobot kepadatan", 0.0, 100.0, DEFAULTS.beta, 0.5)
        seed = st.number_input("Seed", 0, None, 1, help="Seed yang sama memberi hasil yang sama.")
    return {
        "building_id": building_id,
        "strategy": strategy,
        "fire": (fire_floor, fire_row, fire_col),
        "config": SimConfig(
            occupants=occupants, seed=seed, p_fire=p_fire, burn_ticks=burn_ticks, alpha=alpha, beta=beta
        ),
    }


def run(params: dict[str, Any]) -> dict[str, Any]:
    """Menjalankan satu simulasi sampai selesai dan menyimpan rekamannya."""
    building, config = load_building(params["building_id"]), params["config"]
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


def show_plan(building: Building, rows: list[EvacuationPlanRow]) -> None:
    """Tabel rencana evakuasi: rencana awal di samping hasil sebenarnya."""
    st.subheader("Rencana evakuasi per ruangan")
    elevation = {floor.label: floor.elevation for floor in building.floors.values()}
    table = [
        {
            "Lantai": row.floor.split(" - ", 1)[-1],
            "Ruangan": row.room,
            "Penghuni": row.occupants,
            "Pintu keluar awal": row.first_exit or "Belum ada rute",
            "Perkiraan (dtk)": row.estimated_time,
            "Pintu terpakai": ", ".join(name for name, _ in row.used_exits.most_common()) or "-",
            "Kosong pada (dtk)": row.finished_at,
        }
        for row in sorted(rows, key=lambda row: (elevation[row.floor], row.room))
    ]
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Perkiraan dihitung dari rute penghuni terjauh pada detik pertama, termasuk waktu di tangga, tanpa antrean.")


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


def comparison_chart(
    rows: list[dict[str, Any]], column: str, number_format: str, interval: tuple[str, str] | None = None
) -> alt.LayerChart:
    """Batang mendatar satu metrik; strategi usulan hijau, pembanding abu-abu.

    `interval` = nama kolom batas bawah dan atas, digambar sebagai garis di ujung batang.
    """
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
    chart = bars + labels
    if interval is not None:
        low, high = interval
        # Angka ditaruh setelah garis interval agar tidak tertimpa.
        labels = labels.encode(x=alt.X(f"{high}:Q", axis=None))
        lines = base.mark_rule(color="#17292b", strokeWidth=2).encode(
            x=alt.X(f"{low}:Q", axis=None), x2=f"{high}:Q"
        )
        chart = bars + lines + labels
    return chart.properties(height=170).configure_view(stroke=None)


def show_comparison(params: dict[str, Any]) -> None:
    """Menjalankan semua strategi pada skenario di panel lalu menampilkan grafik dan tabel."""
    st.write(
        "Semua strategi dijalankan dengan api, penghuni, dan seed yang sama dari panel kiri. "
        "Satu run membandingkan kelima strategi untuk semua lantai. Waktu hitung bergantung pada gedung dan jumlah penghuni."
    )
    left, right = st.columns([1, 3], vertical_alignment="bottom")
    runs = left.number_input(
        "Jumlah run", 1, 30, 1, help="Tiap run memakai seed berikutnya, lalu hasilnya dirata-rata."
    )
    clicked = right.button("Bandingkan strategi", type="primary")
    if params["config"].occupants > 100:
        st.warning("Di atas 100 orang, perbandingan bisa memakan waktu beberapa menit.")

    if clicked:
        building = load_building(params["building_id"])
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


def show_evaluation() -> None:
    """Hasil evaluasi 10 titik api yang sudah dihitung: rata-rata dan interval kepercayaan 95%."""
    st.info("Ringkasan ini berasal dari CSV evaluasi tersimpan. Pastikan versi denah dan model api sama sebelum membandingkan hasil.")
    with SUMMARY_PATH.open(newline="", encoding="utf-8") as file:
        summary = list(csv.DictReader(file))
    choices = list(dict.fromkeys(row["occupants"] for row in summary))
    occupants = st.segmented_control(
        "Jumlah penghuni",
        choices,
        default=choices[-1],
        required=True,
        format_func=lambda choice: "Semua" if choice == "all" else choice,
    )
    chosen = [row for row in summary if row["occupants"] == occupants]
    st.caption(
        f"Rata-rata {chosen[0]['runs']} run per strategi. Garis hitam: interval kepercayaan 95%. "
        "Hijau: strategi usulan. Abu-abu: pembanding."
    )
    late = "Orang yang tidak keluar dihitung 600 detik"
    charts = [
        ("evacuated_percent", "Orang keluar (%)", ",.1f", "Lebih tinggi lebih baik"),
        ("total_time", "Waktu evakuasi total (dtk)", ",.0f", late),
        ("mean_time", "Waktu evakuasi rata-rata (dtk)", ",.1f", late),
        ("exposure_steps", "Paparan api/asap", ",.0f", "Lebih rendah lebih baik"),
        ("peak_density", "Kepadatan puncak (0-1)", ",.2f", "Lebih rendah lebih baik"),
        ("planning_cpu_seconds", "Waktu perencanaan (dtk CPU)", ",.2f", "Lebih rendah lebih baik"),
    ]
    columns = st.columns(3) + st.columns(3)
    for column, (metric, name, number_format, note) in zip(columns, charts):
        rows = [
            {
                "Strategi": row["strategy"],
                "Rata-rata": float(row["mean"]),
                "Batas bawah": float(row["ci_low"]),
                "Batas atas": float(row["ci_high"]),
            }
            for row in chosen
            if row["metric"] == metric
        ]
        with column:
            st.markdown(f"**{name}**  \n{note}")
            st.altair_chart(
                comparison_chart(rows, "Rata-rata", number_format, ("Batas bawah", "Batas atas")),
                width="stretch",
            )
            with st.expander("Angka"):
                st.dataframe(rows, hide_index=True, width="stretch")

    report_path = SUMMARY_PATH.with_name("evaluation_report.md")
    if report_path.exists():
        with st.expander("Laporan statistik: target proposal, uji Wilcoxon, dan sensitivitas"):
            st.markdown(report_path.read_text(encoding="utf-8"))


def main() -> None:
    """Menyusun halaman."""
    st.set_page_config(page_title="SafeExit", page_icon=":material/exit_to_app:", layout="wide")
    st.html(PAGE_CSS)
    st.title("SafeExit")
    st.caption("Simulasi akademik • Denah disederhanakan dan belum diverifikasi di lapangan.")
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
    # Jangan gabungkan rekaman lama dan penanda titik api baru.
    if result and (
        result["params"]["building_id"] != params["building_id"]
        or result["params"]["fire"] != params["fire"]
    ):
        result = None
    if result is None:
        message.caption("Atur parameter, klik denah untuk menaruh titik api, lalu jalankan.")
    elif result["params"] != params:
        message.warning("Parameter berubah. Hasil di layar masih dari run sebelumnya.")
    else:
        message.caption("Hasil di layar sesuai parameter ini.")

    # Tab evaluasi baru muncul setelah ringkasannya ada di results/.
    has_evaluation = SUMMARY_PATH.exists()
    names = ["Simulasi", "Perbandingan strategi"] + ["Hasil evaluasi"] * has_evaluation
    simulation_tab, comparison_tab, *evaluation_tab = st.tabs(names)
    with simulation_tab:
        map_player(
            key="player",
            data={
                "building_id": params["building_id"],
                "floors": map_data(params["building_id"]),
                "fire_point": params["fire"],
                "run_id": result["run_id"] if result else 0,
                "occupants": result["metrics"].occupants if result else 0,
                "frames": result["frames"] if result else [],
            },
            on_fire_change=pick_fire_from_map,
        )
        if result:
            show_metrics(result["metrics"])
            show_plan(result["building"], result["plan"])
            show_exit_usage(result["building"], result["metrics"])
    with comparison_tab:
        show_comparison(params)
    if has_evaluation:
        with evaluation_tab[0]:
            show_evaluation()


if __name__ == "__main__":
    main()
