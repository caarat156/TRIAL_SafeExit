"""Tes rute yang ditampilkan, tabel rencana evakuasi, dan halaman Streamlit."""

import math
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from grid_helper import make_building, make_two_floor_building
from safeexit.algorithms.cost import build_neighbors
from safeexit.evacuation_plan import RunRecorder
from safeexit.map_io import floor_json_path, load_floor
from safeexit.models import Building, SimConfig
from safeexit.simulation import run_simulation, spawn_occupants
from safeexit.strategies.p1 import P1Strategy

APP_PATH = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def test_displayed_route_costs_the_same_as_planner() -> None:
    """Rute di layar harus sama murahnya dengan jalur D* Lite, juga setelah api muncul."""
    building = Building("gl", {"gl_lt01": load_floor(floor_json_path("gl_lt01"))})
    graph = build_neighbors(building)
    strategy = P1Strategy(building, graph, SimConfig())
    cells = sorted(graph)[::25]
    fires = [set(), {("gl_lt01", 15, c) for c in range(3, 9)}]
    for fire in fires:
        positions = {i: cell for i, cell in enumerate(cells) if cell not in fire}
        strategy.choose_moves(positions, fire, set(), {})
        routes = strategy.planned_routes(positions)
        for occupant_id, cell in positions.items():
            route = routes[occupant_id]
            expected = strategy.planner.cost_from(cell)
            if not route:
                assert expected == math.inf
                continue
            assert sum(strategy.cost(u, v) for u, v in zip(route, route[1:])) == pytest.approx(expected)


def test_plan_row_records_exit_estimate_and_finish() -> None:
    """Satu orang di lorong lurus: perkiraan sama dengan waktu sebenarnya."""
    building = make_building(["E....#."])
    recorder = RunRecorder(building, [("f1", 0, 3)])
    config = SimConfig(occupants=1, p_fire=0)
    run_simulation(building, "P1", config, ("f1", 0, 6), [("f1", 0, 3)], recorder.record)
    row = recorder.rows["f1", "Ruang tes"]
    assert row.first_exit == "Ruang tes"
    assert row.estimated_time == row.finished_at == 3
    assert recorder.frames[0]["floors"]["f1"]["routes"] == [[0, 2, 0, 1, 1], [0, 1, 0, 0, 1]]


def test_person_without_route_is_reported() -> None:
    """Penghuni yang terkurung tidak diberi pintu keluar maupun perkiraan waktu."""
    building = make_building(["E.#.."])
    recorder = RunRecorder(building, [("f1", 0, 3)])
    config = SimConfig(occupants=1, p_fire=0, max_ticks=3)
    run_simulation(building, "P1", config, ("f1", 0, 1), [("f1", 0, 3)], recorder.record)
    row = recorder.rows["f1", "Ruang tes"]
    assert (row.first_exit, row.estimated_time, row.finished_at) == (None, None, None)


def test_recording_does_not_change_the_run() -> None:
    """Hasil run dengan dan tanpa rekaman harus sama."""
    building = Building("gl", {"gl_lt01": load_floor(floor_json_path("gl_lt01"))})
    config, fire = SimConfig(occupants=60, seed=2), ("gl_lt01", 15, 3)
    starts = spawn_occupants(building, build_neighbors(building), fire, config)
    recorder = RunRecorder(building, starts)
    recorded = run_simulation(building, "P1", config, fire, starts, recorder.record)
    plain = run_simulation(building, "P1", config, fire)
    assert recorded.exit_usage == plain.exit_usage
    assert recorded.total_evacuation_time == plain.total_evacuation_time
    assert sum(sum(row.used_exits.values()) for row in recorder.rows.values()) == plain.evacuated


def click(app: AppTest, label: str) -> None:
    """Menekan tombol berdasarkan tulisannya."""
    next(button for button in app.button if button.label == label).click().run()


def test_streamlit_page_runs_a_simulation() -> None:
    """Halaman terbuka, simulasi berjalan, dan titik api di dinding memberi pesan jelas."""
    app = AppTest.from_file(str(APP_PATH), default_timeout=60).run()
    assert not app.exception
    click(app, "Jalankan simulasi")
    assert not app.exception
    assert app.metric[0].value == "100/100"

    app.number_input(key="fire_row").set_value(0)
    click(app, "Jalankan simulasi")
    assert not app.exception
    assert "Titik api" in app.error[0].value


def test_comparison_tab_shows_all_strategies() -> None:
    """Tombol perbandingan menjalankan kelima strategi dan menampilkan tabelnya."""
    app = AppTest.from_file(str(APP_PATH), default_timeout=60).run()
    app.number_input[0].set_value(20)
    next(box for box in app.number_input if box.label == "Jumlah run").set_value(1)
    click(app, "Bandingkan strategi")
    assert not app.exception
    assert list(app.dataframe[0].value["Strategi"]) == ["B1", "B2", "B3", "P1", "P2"]


def test_two_floors_count_stair_time() -> None:
    """Perkiraan memuat waktu tangga, dan orang di dalam tangga tetap terhitung di dalam gedung."""
    building = make_two_floor_building(["..S"], ["S.E", "###", "..."], [(0, 2, 0, 0)])
    start = ("f2", 0, 0)
    recorder = RunRecorder(building, [start])
    config = SimConfig(occupants=1, p_fire=0, smoke_radius=0)
    run_simulation(building, "P1", config, ("f1", 2, 2), [start], recorder.record)
    row = recorder.rows["f2", "Ruang tes"]
    assert row.estimated_time == row.finished_at == 10
    # Langkah di dalam tangga tidak digambar; sisanya terbagi per lantai.
    routes = {floor_id: view["routes"] for floor_id, view in recorder.frames[0]["floors"].items()}
    assert routes == {"f2": [[0, 1, 0, 2, 1]], "f1": [[0, 0, 0, 1, 1], [0, 1, 0, 2, 1]]}
    on_stairs = [frame for frame in recorder.frames if frame["on_stairs"]]
    assert on_stairs and all(frame["inside"] == 1 for frame in on_stairs)
    assert recorder.frames[-1]["inside"] == 0
    for frame in recorder.frames:
        on_floors = sum(len(view["people"]) for view in frame["floors"].values())
        assert on_floors + frame["on_stairs"] == frame["inside"]


def test_evaluation_fire_point_fills_the_panel() -> None:
    """Memilih titik evaluasi mengisi posisi api; mengubah posisi mengosongkan pilihannya."""
    app = AppTest.from_file(str(APP_PATH), default_timeout=60).run()
    app.selectbox(key="fire_preset").select_index(3).run()
    assert not app.exception
    point = app.selectbox(key="fire_preset").value
    cell = (app.selectbox(key="fire_floor").value, app.number_input(key="fire_row").value)
    assert cell == (point["floor"], point["row"]) == ("gl_lt04", 13)

    app.number_input(key="fire_row").set_value(14).run()
    assert not app.exception
    assert app.selectbox(key="fire_preset").value is None


def test_tower_open_floor_has_the_documented_demo_settings() -> None:
    app = AppTest.from_file(str(APP_PATH), default_timeout=60).run()
    app.selectbox(key="building_id").select("uc_tower").run()
    assert len(app.selectbox(key="fire_floor").options) == 23
    app.selectbox(key="fire_floor").select("gb_lt07").run()
    assert not app.exception
    assert app.number_input(key="fire_row").value == 35
    assert app.number_input(key="fire_col").value == 23
    assert next(s for s in app.slider if "Lama bakar" in s.label).value == 120
