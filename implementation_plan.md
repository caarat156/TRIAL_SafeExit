# Rencana Implementasi SafeExit

Dokumen ini disusun berdasarkan [BRIEF.md](file:///Users/anastasia/Documents/UC/SEMESTER%205/Artificial%20Intelligence/TRIAL_SafeExit/docs/BRIEF.md), [PROPOSAL.md](file:///Users/anastasia/Documents/UC/SEMESTER%205/Artificial%20Intelligence/TRIAL_SafeExit/docs/PROPOSAL.md), inspeksi awal isi `data/raw/`, serta **pembaruan jawaban pertanyaan terbuka (25 Des 2026)**.  
**Status:** Rencana **disetujui** (25 Des 2026) — **Fase 0 sedang dikerjakan.**

> [!IMPORTANT]
> **Aturan prioritas spesifikasi:** Jika ada perbedaan antara `BRIEF.md` dan `PROPOSAL.md`, `PROPOSAL.md` menjadi acuan utama — kecuali pada dua klarifikasi eksplisit di `BRIEF.md`:
> 1. **Detektor api dan asap** diasumsikan ada di **setiap ruangan dan koridor** (menggantikan frasa "pada sel tertentu" di `PROPOSAL.md`).
> 2. **Rumus biaya langkah** yang benar adalah `c(u, v) = d(u, v) + alpha * F(v) + beta * rho(v)` dengan heuristik A* berupa jarak oktil (memperbaiki simbol yang hilang saat penyalinan di `PROPOSAL.md`).

---

## 1. Keputusan Arsitektur & Model yang Sudah Dikunci

| Komponen | Keputusan | Catatan |
| --- | --- | --- |
| Inti simulasi | Python 3.11+ (`python3` 3.13.17 terdeteksi), hanya `stdlib` + `numpy` | `numpy` sebatas operasi array grid; **dilarang** memakai `networkx`, `pathfinding`, `DEAP`, `scikit-learn`, dll. |
| Algoritma AI | Ditulis sendiri dari nol | Automata seluler api, A*, D* Lite, algoritma genetika, dan BFS validator. |
| Backend | FastAPI + WebSocket + REST | WebSocket mengirim state per tick; REST untuk muat/simpan denah & eksperimen. |
| Frontend | HTML + CSS + JavaScript biasa + Canvas | Tanpa framework dan tanpa build step. |
| Analisis statistik | `scipy` diperbolehkan | Untuk rata-rata, interval kepercayaan 95%, dan uji Wilcoxon signed-rank berpasangan (didokumentasikan). |
| Tool konversi denah | `pymupdf` (`fitz`) + `Pillow` **HANYA** di `tools/convert_floorplan.py` | Dipisahkan di `requirements-tools.txt`; inti simulasi tidak mengimpornya. |
| Format denah | JSON per lantai di `data/maps/` | Diekspor/diedit melalui editor denah web. |
| Lantai awal (MVP) | `GL Lt 1`, `GL Lt 4`, `GB Lt 1`, `GB Lt 14` | `GB Lt 2–12` **tidak** didigitalkan dulu; dimodelkan hanya sebagai *stair core* penghubung tanpa penghuni parkir (`# ASUMSI:`). |
| Koneksi GL ↔ GB | **Dua graf terpisah** untuk MVP | Masing-masing gedung punya `EXIT` sendiri di lantai dasar. Penghubung antargedung opsional di fase lanjut. |
| Resolusi grid | `cell_size_m = 1.0` m | Diterapkan seragam pada lantai MVP. |
| Gerak 8 arah | **Corner-cutting dilarang** | Langkah diagonal tidak valid jika **salah satu** sel ortogonal tetangganya `WALL` atau `VOID`. |
| Tangga | **Dua arah**, biaya **2 langkah per lantai** | Replanning dapat memilih tangga lain; untuk lompatan lantai yang dilewati dipakai `cost_ticks = 2 * floor_span`. |
| Posisi `EXIT` | **Hanya di lantai dasar** (`gl_lt01`, `gb_lt01`) | Lantai atas wajib keluar melalui tangga menuju lantai dasar. |
| Split-level `GB Lt 1` | Disederhanakan jadi **satu lantai datar** (`elevation = 0.0`) | Dicatat sebagai `# ASUMSI:` di JSON & `docs/ASSUMPTIONS.md`. |
| Strategi **P1** | Memakai ***virtual super-goal*** | 1 simpul tujuan buatan terhubung ke semua `EXIT` gedung dengan biaya `0` (sisi ke `EXIT` jadi `∞` jika terblokir api). |
| Strategi **P2** | GA jalan **sekali di awal**, ulang **hanya jika sebuah `EXIT` tertutup api** | Menghindari biaya komputasi GA berulang di setiap tick. |
| Pengujian & reproduksibilitas | `pytest` + `seed` deterministik | Tes inti ditulis lebih dulu. |
| Eksekusi | `python run.py` (web) & `python -m safeexit.cli` (headless) | `run.py` menjalankan server lokal dan membuka browser. |
| Gaya kode | Mudah dijelaskan per baris | Fungsi kecil, *type hints*, nama variabel/fungsi Bahasa Inggris, docstring & komentar Bahasa Indonesia, `# ASUMSI:` untuk tiap asumsi. |

---

## 2. Temuan `data/raw/` & Catatan Pencarian Koneksi GL ↔ GB

### A. Inventaris `data/raw/` (33 file PDF/PNG, tanpa `.dwg`/`.dxf`)
- **20 file PDF `GB Lantai *.pdf`** (UC Tower): Lt `1, 2, 2A, 2B, 3, 4, 5, 5A, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 17, 18` (*tanpa Lt 13*). Lt 1–12: ~248 KB–1,06 MB; Lt 14–18: **3,71–4,21 MB**.
- **8 file PDF `GL Lantai *.pdf`** (Main Building): Lt `1, 2, 2A, 3, 4, 5, 6, 7` (~901 KB–2,05 MB).
- **5 file PNG**: `Corepreneur (kosongan)`, `Lt 19`, `Lt 20`, `Lt 21`, `Mezanin` (1280×1600 s.d. 1890×1417).
- **Lantai tidak tersedia:** `GB Lantai 13` dan `Lantai 22–24` (tidak boleh dikarang).
- **Temuan teknis pada sampel lantai MVP & referensi:**
  - `GB Lantai 1.pdf`: skala **`1:110`**, grid horizontal `A–F` tidak seragam (`357.5 | 800 | 1000 | 800 | 357.5` cm, total ~33,15 m), vertikal `1–9` (8 × `800` cm = 64 m), split elevasi (`±0.00` vs `-2.10`).
  - `GB Lantai 14.pdf`: `DENAH LT. 14 (FIKOM)`, skala **`1:200`**, lantai akademik/kantor, **tanpa label grid kolom (`A–F`/`1–9`) maupun garis dimensi**.
  - `GB Lantai 2.pdf` & `GB Lantai 6.pdf`: skala **`1:125`**, *car park split-level* dengan ramp (tidak didigitalkan pada MVP).
  - `GL Lantai 1.pdf` & `GL Lantai 4.pdf`: orientasi lanskap, **hanya *scale bar* (`0m–10m`)** tanpa rasio cetak `1:xxx`, lebar bangunan ~99–100 m × 20–40 m.
  - `PNG - Denah Lt 19.png`: skala `1:200`, watermark diagonal besar (`UNIVERSITAS CIPUTRA` / `PROPERTY MANAGEMENT`).
- **Lingkungan shell saat ini:** `python3` versi `3.13.17` tersedia (`python` belum ada di PATH → aman di dalam `venv`). Utilitas CLI PDF (`pdfinfo`, `pdftotext`, `pdftoppm`, `mutool`) tidak terpasang.

### B. Hasil Pencarian Internet: Koneksi Main Building (`GL`) ↔ UC Tower (`GB`)
- Dari sumber publik daring, kompleks Universitas Ciputra Surabaya (CitraLand CBD) memang dirancang terintegrasi antara gedung lama (`UC Main Building`) dan `UC Tower` (24 lantai, diresmikan Juni 2021) melalui area podium/lobby utama, plaza, dan area *drop-off*.
- Namun, **tidak ada denah arsitektur publik** yang merinci titik koridor/pintu penghubung *indoor* spesifik untuk jalur evakuasi kebakaran antara `GL` dan `GB`. Demikian pula, file `GL Lantai 1.pdf` dan `GB Lantai 1.pdf` menampilkan sisi luar masing-masing secara terpisah (`PLAZA`, `TERRACE -0.10`, `ROAD`).
- **Kesimpulan untuk MVP:** Memperlakukan `GL` dan `GB` sebagai **dua graf terpisah** (masing-masing dengan `EXIT` di lantai dasarnya) sudah akurat dan jujur secara data. Jika tim memverifikasi secara langsung di kampus bahwa ada selasar penghubung tertentu, penghubung tersebut dapat ditambahkan pada fase lanjutan.

---

## 3. Struktur Folder yang Diusulkan

```text
TRIAL_SafeExit/
├── implementation_plan.md        # Dokumen rencana ini
├── README.md                     # Cara instalasi, jalankan web/CLI, dan jalankan tes
├── requirements.txt              # Dependensi inti, web, statistik, dan tes
├── requirements-tools.txt        # PyMuPDF & Pillow HANYA untuk tools/convert_floorplan.py
├── run.py                        # Entry point: jalankan FastAPI lokal dan buka browser
│
├── docs/
│   ├── BRIEF.md
│   ├── PROPOSAL.md
│   ├── ASSUMPTIONS.md            # Kumpulan semua # ASUMSI: + batasan stair core & split-level
│   ├── explain/                  # Penjelasan kuliah + contoh grid 5x5 + 5 Q&A dosen
│   │   ├── fire_ca.md
│   │   ├── astar.md
│   │   ├── dstar_lite.md
│   │   ├── baselines.md
│   │   └── genetic_algorithm.md
│   └── screenshots/              # Bukti pengujian UI browser tiap fase frontend
│
├── data/
│   ├── raw/                      # Denah asli PDF & PNG (jangan diubah)
│   ├── backgrounds/              # Hasil rasterisasi PDF/PNG untuk overlay editor denah
│   └── maps/                     # JSON denah per lantai + manifes gedung/skenario
│       ├── gl_lt01.json          # Main Building Lt 1 (EXIT di sini)
│       ├── gl_lt04.json          # Main Building Lt 4
│       ├── gb_lt01.json          # UC Tower Lt 1 (EXIT di sini, diratakan jadi 0.0)
│       ├── gb_lt14.json          # UC Tower Lt 14 (FIKOM)
│       └── buildings/
│           ├── gl_mvp.json       # Graf Main Building (GL Lt 1 & GL Lt 4)
│           ├── gb_mvp.json       # Graf UC Tower (GB Lt 1 & GB Lt 14 via stair core)
│           └── all_mvp.json      # Paket 2 graf terpisah (untuk pemilih gedung/lantai di UI)
│
├── tools/                        # Utilitas offline konversi denah (terpisah dari inti)
│   └── convert_floorplan.py      # Rasterisasi PDF/PNG + generator draft grid awal
│
├── src/
│   └── safeexit/
│       ├── __init__.py
│       ├── models.py             # Enum & dataclass (CellType, SUPER_GOAL, FloorGrid, dll.)
│       ├── map_io.py             # Load/save JSON denah & manifes gedung
│       ├── validator.py          # BFS konektivitas ruangan->EXIT, cek EXIT lt dasar, stairs_links
│       ├── fire.py               # Automata seluler probabilistik api & asap
│       ├── metrics.py            # Pencatat metrik per tick & agregasi akhir run
│       ├── simulation.py         # Loop simulasi (tick=1 detik, gerak, konflik acak, stair ticks)
│       ├── cli.py                # Mode headless & eksperimen paralel (output CSV)
│       ├── algorithms/
│       │   ├── __init__.py
│       │   ├── cost.py           # Tetangga 8 arah (no corner-cutting), jarak oktil, c(u,v)
│       │   ├── dijkstra.py       # HANYA untuk oracle verifikasi unit test A*
│       │   ├── astar.py          # A* dengan biaya risiko
│       │   ├── dstar_lite.py     # D* Lite (g, rhs, km, U; dukung virtual super-goal)
│       │   ├── flow_model.py     # Model kapasitas aliran pintu/tangga untuk fitness GA
│       │   └── genetic.py        # Algoritma genetika pembagian pintu keluar
│       ├── strategies/
│       │   ├── __init__.py
│       │   ├── base.py           # Antarmuka abstrak Strategy
│       │   ├── b1.py             # A* statis sekali di awal
│       │   ├── b2.py             # A* ulang tiap langkah
│       │   ├── b3.py             # Agen reaktif (radius pandang r)
│       │   ├── p1.py             # A* + D* Lite dengan virtual super-goal
│       │   └── p2.py             # P1 + GA (jalan di awal; ulang jika EXIT tertutup api)
│       ├── analysis/
│       │   ├── __init__.py
│       │   └── stats.py          # Mean, CI 95%, uji Wilcoxon (scipy), evaluasi target
│       └── server/
│           ├── __init__.py
│           ├── app.py            # Inisialisasi FastAPI, static files, routing
│           ├── schemas.py        # Model Pydantic request/response REST & payload WS
│           ├── editor_routes.py  # Endpoint muat/simpan/validasi denah & background image
│           ├── sim_routes.py     # Endpoint konfigurasi, jalankan perbandingan, daftar hasil CSV
│           └── ws.py             # WebSocket streaming state per tick
│
├── web/                          # Plain HTML + CSS + JS + Canvas (tanpa build step)
│   ├── index.html                # Simulator utama + panel parameter + tabel rencana/metrik
│   ├── compare.html              # Halaman perbandingan B1, B2, B3, P1, P2 (tabel & grafik)
│   ├── editor.html               # Editor denah manual (overlay, kuas, undo, validator)
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── api.js                # Wrapper fetch() REST & helper WebSocket
│       ├── grid_renderer.js      # Render grid, api, asap, penghuni, rute di Canvas
│       ├── sim_app.js            # Logika halaman utama simulator
│       ├── compare_app.js        # Logika tabel & grafik perbandingan di Canvas
│       └── editor_app.js         # Logika kuas, undo stack, zoom/pan, overlay, validasi, export
│
├── tests/
│   ├── test_validator.py
│   ├── test_fire.py
│   ├── test_simulation.py
│   ├── test_astar_vs_dijkstra.py
│   ├── test_dstar_lite.py
│   ├── test_strategies.py
│   ├── test_genetic.py
│   └── test_api.py
│
└── results/                      # Hasil CSV eksperimen & ringkasan statistik
```

---

## 4. Skema JSON Denah (`data/maps/<floor_id>.json`)

```json
{
  "schema_version": "1.0",
  "floor_id": "gb_lt14",
  "building": "uc_tower",
  "label": "UC Tower - Lantai 14 (FIKOM)",
  "is_ground_floor": false,
  "elevation": 53.4,
  "cell_size_m": 1.0,
  "rows": 70,
  "cols": 45,
  "source": {
    "raw_file": "data/raw/GB Lantai 14.pdf",
    "background_image": "data/backgrounds/gb_lt14.png",
    "scale_calibration": {
      "method": "ratio_1_200",
      "px_per_m": 15.0
    },
    "replicated_from": null,
    "notes": "Tidak ada grid kolom A-F/1-9 pada PDF; skala dikalibrasi dari rasio 1:200 dan lebar inti bangunan."
  },
  "cells": [
    ["VOID", "WALL", "OPEN", "DOOR", "STAIR"]
  ],
  "room_id": [
    [null, null, "1431", "1431", "FIRE_STAIR_E"]
  ],
  "rooms": {
    "1431": {
      "name": "Ruang 1431",
      "type": "office"
    },
    "CORRIDOR_MAIN": {
      "name": "Koridor Utama",
      "type": "corridor"
    }
  },
  "stairs_links": [
    {
      "from_row": 24,
      "from_col": 39,
      "to_floor": "gb_lt01",
      "to_row": 32,
      "to_col": 33,
      "stair_group_id": "gb_fire_stair_east",
      "direction": "both",
      "floor_span": 13,
      "cost_ticks": 26,
      "is_stair_core_bridge": true
    }
  ],
  "assumptions": [
    "# ASUMSI: Lift diperlakukan sebagai VOID.",
    "# ASUMSI: Lantai parkir GB Lt 2-12 tidak didigitalkan; penghubung langsung melalui inti tangga (tanpa penghuni parkir).",
    "# ASUMSI: Tangga dua arah, biaya 2 langkah per lantai.",
    "# ASUMSI: Detektor api & asap aktif di semua ruangan dan koridor."
  ]
}
```

### Aturan Validasi Skema
- Nilai `cells[r][c]` wajib salah satu dari: `"OPEN"`, `"WALL"`, `"DOOR"`, `"STAIR"`, `"EXIT"`, `"VOID"`.
- Dimensi `cells` dan `room_id` wajib tepat `rows × cols`.
- **`EXIT` hanya boleh berada di lantai dengan `is_ground_floor: true`** (`gl_lt01` dan `gb_lt01`). Jika ada `EXIT` di lantai atas, validator menolaknya sebagai error.
- `stairs_links` wajib:
  - menunjuk sel bertipe `"STAIR"` di lantai asal dan tujuan,
  - bersifat **dua arah (`direction: "both"`)** dan punya pasangan simetris dari lantai tujuan kembali ke asal,
  - memiliki `floor_span >= 1` dan `cost_ticks = 2 * floor_span`.
  - Jika `is_stair_core_bridge: true`, artinya melewati lantai perantara yang tidak didigitalkan (`GB Lt 2–12` atau `GL Lt 2–3`) dan **tidak ada penghuni/api di lantai perantara tersebut** (harus tercantum di `docs/ASSUMPTIONS.md`).
- **Validator konektivitas (BFS):** memeriksa setiap `room_id` walkable (`OPEN`/`DOOR`) punya minimal satu jalur menuju `EXIT` di lantai dasar (melewati `stairs_links`). Melaporkan seluruh ruangan yang terisolasi.

### Skema Manifes Gedung (`data/maps/buildings/*.json`)
```json
{
  "building_id": "gb_mvp",
  "description": "UC Tower MVP: GB Lt 1 (flat) & GB Lt 14 via stair core (tanpa lantai parkir Lt 2-12)",
  "floors": ["gb_lt01", "gb_lt14"],
  "default_fire_spots": [
    { "id": "F1", "floor_id": "gb_lt01", "row": 32, "col": 30, "label": "Koridor dekat Fire Stair Timur" }
  ]
}
```

---

## 5. Antarmuka Antarmodul & Alur Dependensi

```mermaid
flowchart TD
    RAW["data/raw (PDF/PNG)"] --> TOOL["tools/convert_floorplan.py"]
    TOOL --> BG["data/backgrounds (PNG)"]
    TOOL --> MAPS["data/maps (JSON)"]
    WEB_ED["web/editor.html + editor_app.js"] <--> ED_API["server/editor_routes.py"]
    ED_API <--> MAPS
    ED_API --> BG
    ED_API --> VAL["safeexit/validator.py"]

    MAPS --> IO["safeexit/map_io.py"]
    IO --> MODELS["safeexit/models.py"]
    MODELS --> VAL
    MODELS --> FIRE["safeexit/fire.py"]
    MODELS --> COST["algorithms/cost.py"]

    COST --> ASTAR["algorithms/astar.py"]
    COST --> DSTAR["algorithms/dstar_lite.py"]
    COST --> DIJK["algorithms/dijkstra.py (test only)"]
    MODELS --> FLOW["algorithms/flow_model.py"]
    FLOW --> GA["algorithms/genetic.py"]

    ASTAR --> STRAT["strategies (B1, B2, B3, P1, P2)"]
    DSTAR --> STRAT
    GA --> STRAT

    FIRE --> SIM["safeexit/simulation.py"]
    STRAT --> SIM
    SIM --> MET["safeexit/metrics.py"]

    SIM --> CLI["safeexit/cli.py"]
    CLI --> CSV["results/*.csv"]
    CSV --> STATS["analysis/stats.py"]

    SIM --> WS["server/ws.py & sim_routes.py"]
    STATS --> WS
    WS <--> WEB_SIM["web/index.html & compare.html"]
```

### Kontrak Fungsi & Kelas Utama

| Modul | Antarmuka Publik (Ringkas) | Tanggung Jawab | Catatan Perubahan |
| --- | --- | --- | --- |
| `models.py` | `CellType`, `Coord = tuple[str, int, int]`, `SUPER_GOAL = ("__SUPER_GOAL__", -1, -1)`, `StairLink`, `FloorGrid`, `Building`, `SimConfig`, `Occupant`, `TickSnapshot`, `RunMetrics`, `EvacuationPlanRow` | Tipe data bersama seluruh sistem. | Menambahkan `SUPER_GOAL`, `is_ground_floor`, `floor_span`, `cost_ticks`, `is_stair_core_bridge`. |
| `map_io.py` | `load_floor(path) -> FloorGrid`, `save_floor(floor, path) -> None`, `load_building(manifest_path) -> Building` | Baca/tulis JSON denah & rakit graf satu gedung (GL atau GB). | Dua gedung dimuat sebagai objek `Building` terpisah. |
| `validator.py` | `validate_building(building) -> ValidationReport` | Validasi tipe sel, `EXIT` hanya di lantai dasar, simetri `stairs_links` dua arah, dan BFS keterjangkauan ruangan → `EXIT`. | Melaporkan `isolated_rooms` dan `invalid_exits`. |
| `fire.py` | `FireModel(building, config, rng)`: `ignite(coord)`, `step() -> set[Coord]`, `get_state(coord)`, `is_exit_blocked(coord) -> bool` | Automata seluler probabilistik api & asap radius `k`; dinding tahan api, pintu lebih sulit terbakar. | Menyediakan `is_exit_blocked()` untuk memutus sisi ke `SUPER_GOAL` (P1) & pemicu ulang GA (P2). |
| `algorithms/cost.py` | `get_neighbors(building, u, allow_super_goal=False) -> list[Coord]`, `step_distance(u, v) -> float`, `octile_heuristic(u, goals) -> float`, `step_cost(u, v, fire_model, density_map, config) -> float` | Satu sumber kebenaran: gerak 8 arah **tanpa corner-cutting**, transisi tangga `cost_ticks`, sisi `EXIT → SUPER_GOAL` biaya `0` (atau `∞` jika `EXIT` terbakar), rumus `c(u,v) = d + alpha*F + beta*rho`. | Menegakkan larangan corner-cutting secara konsisten di Dijkstra, A*, D* Lite, dan validasi gerak simulasi. |
| `algorithms/dijkstra.py` | `dijkstra_shortest_path(building, start, goals, cost_fn) -> PathResult` | Oracle verifikasi khusus unit test A*. | Tidak dipakai di produksi/simulasi. |
| `algorithms/astar.py` | `astar_search(building, start, goals, cost_fn, heuristic_fn) -> PathResult` | A* dengan `heapq` dan heuristik jarak oktil (`0` saat tujuan `SUPER_GOAL` dinilai dari `EXIT` terdekat). | Mendukung `SUPER_GOAL` maupun 1 `EXIT` spesifik. |
| `algorithms/dstar_lite.py` | `DStarLitePlanner(building, goal: Coord, config)`: `initialize(start, cost_fn)`, `update_changed_cells(changed, cost_fn)`, `compute_shortest_path()`, `next_step(current) -> Coord \| None`, `get_cost(coord) -> float` | D* Lite sesuai Koenig & Likhachev (2002) dengan `g`, `rhs`, `km`, `U`. | Untuk **P1**, `goal = SUPER_GOAL`; untuk **P2**, 1 planner per target `EXIT` hasil GA (per kelompok ruangan). |
| `algorithms/flow_model.py` | `estimate_group_evacuation_time(building, assignment, group_sizes, fire_model, config) -> FlowEstimate` | Estimasi waktu evakuasi per kelompok ruangan berdasarkan jarak + kapasitas aliran pintu/tangga + penalti api. | Memperhitungkan `cost_ticks` tangga penghubung lintas lantai. |
| `algorithms/genetic.py` | `optimize_exit_assignment(building, group_sizes, open_exits, fire_model, config, rng) -> GAResult` | GA: kromosom exit per kelompok, tournament selection, one-point crossover (`0.8`), mutasi (`0.05`), pop=`60`, gen=`100`. | Hanya memilih dari `open_exits` (exit yang tidak tertutup api). |
| `strategies/*.py` | `plan_initial(...)`, `choose_moves(...)`, `get_plan_table()`, `get_active_routes()` | B1, B2, B3, P1, P2; mencatat `planning_cpu_seconds` (dan `ga_rerun_count` di P2). | **P2** mengecek `any_exit_newly_blocked` tiap tick; jika ya, panggil ulang `optimize_exit_assignment(...)`. |
| `simulation.py` | `run_simulation(building, strategy_name, config, on_tick=None) -> RunResult` | Loop 1 tick = 1 detik, gerak maks 1 sel/tick, **penghuni di `stair_core_bridge` menunggu `cost_ticks` tick sebelum muncul di lantai tujuan**, 1 sel maks 1 penghuni, rebutan acak. | Mencatat status `evacuated`, `active`, `in_stair_transit`, `trapped`. |
| `metrics.py` | `MetricsRecorder` | Waktu evakuasi total/rata-rata, % keluar, paparan api, kepadatan puncak di pintu/tangga, waktu perencanaan CPU, `ga_rerun_count`. | — |
| `cli.py` | `python -m safeexit.cli --building ...` | Eksperimen headless paralel antar seed (`ProcessPoolExecutor`) ke `results/*.csv`. | — |
| `analysis/stats.py` | `summarize_results(csv_path) -> dict` | Rata-rata, CI 95%, Wilcoxon signed-rank berpasangan (`scipy.stats.wilcoxon`), evaluasi target proposal. | — |
| `server/*` | REST `/api/maps`, `/api/maps/{id}`, `/api/maps/{id}/validate`, `/api/backgrounds/{file}`, `/api/compare`, `/api/results`; WS `/ws/simulate` | Jembatan tipis tanpa logika AI. | Pemilih gedung (`gl_mvp` / `gb_mvp`) & lantai di UI. |
| `tools/convert_floorplan.py` | CLI `--input ... --output-bg ... --output-json ... --px-per-m ...` | Rasterisasi PDF/PNG + draft grid kasar (memakai `pymupdf` & `Pillow`). | Dependensi di `requirements-tools.txt`. |

---

## 6. Urutan Fase (Fase 0 sampai 7)

Sesuai `BRIEF.md`: **satu fase per giliran**, berhenti di akhir tiap fase untuk review dan perintah lanjut.  
*(Pemetaan ke Bab 2.3 `PROPOSAL.md`: Fase 0–2 ≈ 19–25 Des; Fase 3–5 ≈ 26 Des–1 Jan; Fase 6–7 ≈ 2–8 Jan; pemolesan bersama 9–12 Jan.)*

| Fase | Fokus Utama | Tugas Konkret | Kriteria Selesai (Dapat Dicek) |
| --- | --- | --- | --- |
| **Fase 0** | Fondasi Repo & Asumsi | Setup `venv` Python 3.11+, `requirements.txt`, `requirements-tools.txt` (`pymupdf`, `Pillow`), kerangka folder, `README.md`, `docs/ASSUMPTIONS.md` (termasuk asumsi `GB Lt 2–12` stair core, GL/GB terpisah, split-level `GB Lt 1` diratakan, tangga dua arah, `EXIT` lt dasar, no corner-cutting). | `pytest` berjalan (0 error), struktur folder sesuai rencana, semua dependensi terpasang & terdokumentasi. |
| **Fase 1** | Editor Denah, Konversi Awal & Validator | Buat `tools/convert_floorplan.py` (`pymupdf` + `Pillow`), `models.py` (denah + `StairLink`), `map_io.py`, `validator.py` (cek `EXIT` hanya lt dasar, simetri `stairs_links`, BFS konektivitas), REST editor (`editor_routes.py`), dan `web/editor.html` (kuas `OPEN/WALL/DOOR/STAIR/EXIT/VOID/room_id`, undo, zoom/pan, overlay semi-transparan, ekspor JSON, tombol validasi). Digitalkan **4 lantai MVP**: `gl_lt01`, `gl_lt04`, `gb_lt01`, `gb_lt14` (dengan `is_stair_core_bridge` untuk `GB Lt 14 ↔ Lt 1` dan `GL Lt 4 ↔ Lt 1`). | `pytest tests/test_validator.py` lulus; 4 file JSON + manifes `gl_mvp.json` & `gb_mvp.json` lolos validasi (0 ruangan terisolasi, 0 `EXIT` di lantai atas); **screenshot** editor denah tersimpan di `docs/screenshots/`. |
| **Fase 2** | Model Api, Pergerakan & Tes Inti | Implementasi `fire.py` (CA probabilistik api + asap radius `k`, detektor semua ruangan & koridor, `is_exit_blocked()`), dasar `simulation.py` (1 sel maks 1 penghuni, rebutan acak, **no corner-cutting**, **transit tangga `cost_ticks` = `2 * floor_span`**, seed deterministik), `metrics.py`. Tulis `docs/explain/fire_ca.md` dan perbarui `docs/ASSUMPTIONS.md`. | Tes dulu lalu lulus: dinding menahan api, pintu lebih sulit terbakar, asap radius `k`, tidak ada tabrakan sel, tidak ada corner-cutting diagonal, transit tangga tepat `cost_ticks`, hasil identik untuk `seed` sama. |
| **Fase 3** | A*, D* Lite & MVP P1 (1 Lantai End-to-End) | Implementasi `algorithms/cost.py`, `dijkstra.py` (khusus tes), `astar.py`, `dstar_lite.py` (mendukung **`SUPER_GOAL`**), dan `strategies/p1.py`. Jalankan **MVP utuh 1 lantai (`gl_lt01` atau `gb_lt01`) + strategi P1** lewat skrip/CLI ringkas yang mencetak metrik. Tulis `docs/explain/astar.md` dan `docs/explain/dstar_lite.md` (tabel `g` dan `rhs` pada grid 5×5 + 5 Q&A dosen). | `pytest` lulus: **A* == Dijkstra** pada grid kecil; **D* Lite == A* baru** setelah perubahan api/kepadatan & pemblokiran salah satu `EXIT` pada `SUPER_GOAL`; 1 run P1 pada 1 lantai berjalan end-to-end dengan seed reproducible. |
| **Fase 4** | Baseline B1–B3 & Multi-Lantai (GL & GB Terpisah) | Implementasi `strategies/b1.py`, `b2.py`, `b3.py`, pengelompokan penghuni per ruangan, dan perluasan ke **2 graf MVP (`gl_mvp` dan `gb_mvp`)** lewat `stairs_links` dua arah. Uji B1, B2, B3, P1 pada seed yang sama; catat benchmark awal waktu perencanaan P1 vs B2. Tulis `docs/explain/baselines.md`. | `pytest tests/test_strategies.py` lulus; semua 4 strategi berjalan tanpa deadlock di `gl_mvp` dan `gb_mvp`; bukti awal perbandingan CPU P1 vs B2 terekam. |
| **Fase 5** | Algoritma Genetika (P2) & Kapasitas Aliran | Implementasi `algorithms/flow_model.py`, `algorithms/genetic.py` (pop 60, gen 100, cx 0.8, mut 0.05, tournament selection, one-point crossover), dan `strategies/p2.py` (GA jalan sekali di awal; **jalan ulang hanya jika sebuah `EXIT` tertutup api** + D* Lite per target `EXIT`). Tulis `docs/explain/genetic_algorithm.md` (contoh 5×5 + 5 Q&A dosen). | `pytest tests/test_genetic.py` lulus (kromosom valid, reproducible per seed, fitness membagi beban saat 2 pintu tersedia, GA terpicu ulang **hanya** saat `EXIT` terblokir api); P2 berjalan utuh di `gl_mvp` dan `gb_mvp`. |
| **Fase 6** | Backend Web (FastAPI + WS) & Visualisasi Canvas | Implementasi `server/app.py`, `sim_routes.py`, `ws.py`, `run.py`, serta `web/index.html` (pemilih gedung GL/GB & lantai, panel parameter, animasi api/asap/penghuni/rute, tabel rencana evakuasi, laporan metrik) dan `web/compare.html` (tabel & grafik perbandingan B1–P2 di Canvas). Uji manual di browser. | `python run.py` membuka aplikasi dan simulasi berjalan mulus via WebSocket; `pytest tests/test_api.py` lulus; **screenshot** `index.html`, `compare.html`, dan pemilih lantai tersimpan di `docs/screenshots/`. |
| **Fase 7** | CLI Eksperimen Massal, Statistik & Pemolesan Demo | Implementasi `cli.py` (headless, paralel antar seed, output CSV untuk 10 titik api × [100, 250, 500] × 30 seed × 5 strategi = 4.500 run) dan `analysis/stats.py` (rata-rata, CI 95%, Wilcoxon berpasangan taraf 5%). Jalankan uji sensitivitas (`p`, `alpha`, `beta`, pintu tertutup) dan evaluasi target proposal. Rapikan `ASSUMPTIONS.md`, `README.md`, dan skenario demo. | File CSV lengkap + laporan statistik tergenerate tanpa error; seluruh `pytest` lulus; skenario demo proposal siap dipresentasikan. |

---

## 7. Analisis Risiko (Fokus Utama: Konversi Denah ke Grid)

| # | Risiko | Dampak | Prob. | Mitigasi |
| --- | --- | :---: | :---: | --- |
| R1 | **Skala berbeda antar file denah & tidak semua punya rasio `1:xxx`** (`GB Lt 1` `1:110`, `GB Lt 14` `1:200`, `GL Lt 1/4` hanya *scale bar*). | Tinggi | Tinggi | Kalibrasi `px_per_m` per file secara manual di `convert_floorplan.py` dengan verifikasi dua titik referensi dari *scale bar* atau bentang struktur nyata. |
| R2 | **Jarak grid kolom tidak seragam & tidak selalu ada** (`GB Lt 1`: `357.5-800-1000-800-357.5` cm; `GB Lt 14` tanpa label grid/dimensi). | Tinggi | Tinggi | Jangan asumsikan semua bay = 800 cm; ukur dari bentang total / *scale bar* atau bandingkan dimensi fisik inti lift/tangga antara `GB Lt 1` dan `GB Lt 14`. |
| R3 | **Furnitur, teks, kendaraan, lansekap, *hatching*, dan watermark terbaca sebagai dinding** pada auto-draft grid. | Tinggi | Tinggi | Anggap output otomatis `convert_floorplan.py` hanya draft kasar; bersihkan manual memakai editor web dengan overlay semi-transparan. |
| R4 | **Dinding tipis hilang / pintu tertutup saat kuantisasi `1.0 m`** (partisi ~10–15 cm & pintu ~0,9–1,0 m). | Tinggi | Tinggi | Gunakan kuas `DOOR`, `OPEN`, `WALL` di editor dan jalankan validator BFS otomatis untuk memastikan 0 ruangan terisolasi. |
| R5 | **Efek samping penyederhanaan *stair core bridge* (`GB Lt 2–12` & `GL Lt 2–3`)**: api/asap di lantai perantara tidak dimodelkan, tidak ada penghuni parkir, dan selisih jumlah lantai nominal vs sub-lantai (`2A/2B/5A` & absennya `Lt 13`). | Sedang | Pasti | Dokumentasikan jelas di `docs/ASSUMPTIONS.md` dan batasan laporan. Simpan `floor_span` dan `cost_ticks` eksplisit di JSON agar mudah diubah bila lantai perantara ditambahkan. |
| R6 | **Efek samping perataan split-level `GB Lt 1` (`-2.10` vs `±0.00`)**: mengabaikan ramp/tangga internal di area `GEN-SET`/`PUMP ROOM`. | Rendah–Sedang | Pasti | Catat eksplisit di `assumptions` `gb_lt01.json` dan `docs/ASSUMPTIONS.md`. |
| R7 | **Ukuran besar PDF `GB Lt 14` (3,71 MB) & ketidakakuratan OCR bawaan**. | Sedang | Sedang | Rasterisasi background pada DPI secukupnya (mis. 150–200 DPI) agar ringan di Canvas; jangan mengandalkan OCR untuk `room_id`, `STAIR`, atau `EXIT`. |
| R8 | **Bug halus pada D* Lite & *virtual super-goal*** (kesalahan `km`, urutan key 2-tuple, atau perubahan sisi `EXIT → SUPER_GOAL` saat `EXIT` terbakar). | Tinggi | Sedang | Tulis unit test lebih dulu yang membandingkan biaya D* Lite vs A* baru di banyak seed, termasuk kasus salah satu `EXIT` terbakar menjadi `∞`. |
| R9 | **Hilangnya keunggulan kecepatan D* Lite karena kepadatan berubah di banyak sel tiap tick**. | Sedang | Sedang | Gunakan 1 planner D* Lite per kelompok ruangan (bukan per individu), ukur waktu CPU P1 vs B2 sejak Fase 4, dan laporkan trade-off secara objektif bila terjadi. |
| R10 | **Waktu eksekusi 4.500 run eksperimen penuh** (500 penghuni × 5 strategi × 900 run). | Sedang | Sedang | Benchmark 1 run di Fase 4, jalankan paralel antar seed (`ProcessPoolExecutor`), dan simpan CSV bertahap (*append/resume*). |

---

## 8. Nilai Default Model yang Disetujui

Seluruh nilai default di bawah telah disetujui dan dicatat di [ASSUMPTIONS.md](file:///Users/anastasia/Documents/UC/SEMESTER%205/Artificial%20Intelligence/TRIAL_SafeExit/docs/ASSUMPTIONS.md) (seluruh parameter dapat diubah lewat `config` dan panel UI):

1. **`floor_span` *stair core bridge* (`# ASUMSI:`):** `GB Lt 14 <-> Lt 1 = 13` (`cost_ticks = 26`), `GL Lt 4 <-> Lt 1 = 3` (`cost_ticks = 6`) — berdasarkan selisih nomor lantai.
2. **Perilaku `FIRE`:** sel yang sedang terbakar tidak bisa dilewati saat perencanaan (*obstacle* bagi A* dan D* Lite). Penghuni yang berada di sel yang baru terbakar tetap dihitung paparan api dan harus bergerak keluar dari sel tersebut.
3. **Perilaku `SMOKE`:** sel dalam radius `k = 2` dari sel api, bisa dilewati, `F(v) = 5.0`, dan dihitung paparan.
4. **Parameter api & biaya:** `p_fire = 0.10` per tetangga per langkah (sel pintu `× 0.5`), durasi terbakar `30` langkah, `alpha = 1.0`, `beta = 2.0`, `rho(v)` = fraksi sel terisi penghuni pada jendela `3×3` di sekitar `v`.
5. **Spawn penghuni:** acak per `seed`, di sel ruangan/koridor terbuka (`OPEN`), proporsional luas ruangan, tanpa dua penghuni di satu sel. Tidak ada penghuni di area parkir.
6. **10 titik api evaluasi:** tetap dan sama untuk semua `seed` (campuran koridor dekat tangga, dalam ruangan, dekat pintu keluar utama, dan sudut jauh). Disimpan di `data/scenarios/fire_points.json` dan ditampilkan di UI untuk ditinjau (koordinat eksak diisi setelah grid Fase 1 tersedia).

---

## 9. Pembagian Tugas Referensi (Selaras Proposal)

- **Jose:** Digitalisasi denah & editor (Fase 1), D* Lite (Fase 3), uji sensitivitas & statistik (Fase 7).
- **Angel:** Model api & unit test (Fase 2), A* & B2 (Fase 3–4), algoritma genetika P2 & eksperimen penuh (Fase 5 & 7).
- **Anastasia:** Pergerakan penghuni, metrik, B1 & B3 (Fase 2 & 4), kelompok penghuni & flow model (Fase 4–5), visualisasi web & skenario demo (Fase 6–7).
- *(Semua anggota wajib memahami tiap modul dan membaca `docs/explain/<nama>.md` sebelum demo.)*

---

**Fase 0 sedang dijalankan sesuai persetujuan. Fase 1 belum dimulai.**
