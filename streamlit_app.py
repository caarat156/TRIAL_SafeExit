"""Tampilan web SafeExit. Jalankan dengan: streamlit run streamlit_app.py"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from typing import Any

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from safeexit.algorithms.cost import build_neighbors  # noqa: E402
from safeexit.evacuation_plan import EvacuationPlanRow, RunRecorder, room_label  # noqa: E402
from safeexit.map_io import MAPS_DIR, load_floor  # noqa: E402
from safeexit.models import Building, FloorGrid, RunMetrics, SimConfig  # noqa: E402
from safeexit.simulation import STRATEGIES, run_simulation, spawn_occupants  # noqa: E402

DEFAULTS = SimConfig()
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
        strategy = st.selectbox("Strategi", list(STRATEGIES))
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


main()
