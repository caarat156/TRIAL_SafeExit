# Rencana Implementasi SafeExit

Dokumen ini disusun berdasarkan [BRIEF.md](docs/BRIEF.md), [PROPOSAL.md](docs/PROPOSAL.md), inspeksi awal isi `data/raw/`, serta **pembaruan jawaban pertanyaan terbuka (25 Des 2026)**.  
**Status (29 Des 2026):** Fase 0 sampai 6 selesai di `main`. Fase 7 berjalan: program evaluasi dan statistik sudah ada, 4.500 run sedang dihitung. Rincian dan perbedaan dari rencana awal ada di Bab 6.

> [!NOTE]
> Rencana awal (25 Des 2026) memakai FastAPI, WebSocket, dan editor denah web. Sejak 29 Des 2026 antarmukanya **Streamlit**. Dokumen ini sudah disesuaikan dengan kode di `main`.

> [!IMPORTANT]
> **Aturan prioritas spesifikasi:** Jika ada perbedaan antara `BRIEF.md` dan `PROPOSAL.md`, `PROPOSAL.md` menjadi acuan utama — kecuali pada dua klarifikasi eksplisit di `BRIEF.md`:
> 1. **Detektor api dan asap** ada di **setiap ruangan dan koridor**, satu di sel paling tengah dengan jangkauan 5 langkah (A9, menunggu persetujuan tim).
> 2. **Rumus biaya langkah** yang benar adalah `c(u, v) = d(u, v) + alpha * F(v) + beta * rho(v)` dengan heuristik A* berupa jarak oktil (memperbaiki simbol yang hilang saat penyalinan di `PROPOSAL.md`).

---

## 1. Keputusan Arsitektur & Model yang Sudah Dikunci

| Komponen | Keputusan | Catatan |
| --- | --- | --- |
| Inti simulasi | Python 3.11+ (`python3` 3.13.17 terdeteksi), hanya `stdlib` + `numpy` | `numpy` sebatas operasi array grid; **dilarang** memakai `networkx`, `pathfinding`, `DEAP`, `scikit-learn`, dll. |
| Algoritma AI | Ditulis sendiri dari nol | Automata seluler api, A*, D* Lite, algoritma genetika, dan BFS validator. |
| Web | Streamlit (`streamlit_app.py`) | Simulasi dihitung sampai selesai dulu, lalu rekamannya dikirim ke browser. Tidak ada streaming per tick. |
| Animasi grid | HTML + CSS + JavaScript biasa + Canvas (`web/player.*`) | Dipasang sebagai komponen Streamlit, tanpa build step. |
| Analisis statistik | `scipy` diperbolehkan | Untuk rata-rata, interval kepercayaan 95%, dan uji Wilcoxon signed-rank berpasangan (didokumentasikan). |
| Tool konversi denah | `pymupdf` (`fitz`) + `Pillow` **HANYA** di `tools/convert_floorplan.py` | Dipisahkan di `requirements-tools.txt`; inti simulasi tidak mengimpornya. |
| Format denah | JSON per lantai di `data/maps/` | Dibuat dari tabel di `tools/floor_plans/` oleh `tools/digitize_floors.py`. |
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
| Eksekusi | `streamlit run streamlit_app.py` (web), `python -m safeexit.cli` (satu run), `python -m safeexit.experiment` (evaluasi) | `run.py` dan `server/app.py` adalah sisa kerangka FastAPI Fase 0 dan hanya menampilkan halaman sementara. |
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

## 3. Struktur Folder

```text
TRIAL_SafeExit/
├── implementation_plan.md        # Dokumen rencana ini
├── README.md                     # Cara instalasi, jalankan web/CLI/evaluasi, dan tes
├── requirements.txt              # Dependensi inti, web, statistik, dan tes
├── requirements-tools.txt        # PyMuPDF & Pillow, hanya untuk tools/
├── streamlit_app.py              # Halaman web: parameter, metrik, rencana, perbandingan, hasil evaluasi
├── run.py                        # Sisa kerangka FastAPI Fase 0
│
├── docs/
│   ├── BRIEF.md, PROPOSAL.md     # Spesifikasi
│   ├── ASSUMPTIONS.md            # Kumpulan semua # ASUMSI:
│   ├── DEMO.md                   # Skenario demo dari proposal dan hasilnya
│   ├── explain/                  # Penjelasan algoritma + contoh grid 5x5 + 5 tanya jawab
│   │   ├── README.md             # Alur satu detik simulasi dan modul pendukung
│   │   ├── fire_ca.md, astar.md, dstar_lite.md, baselines.md, genetic_algorithm.md
│   └── screenshots/
│
├── data/
│   ├── raw/                      # Denah asli PDF & PNG (jangan diubah)
│   ├── backgrounds/              # Hasil rasterisasi (tidak ikut Git)
│   ├── maps/                     # gl_lt01, gl_lt04, gb_lt01, gb_lt14 (.json)
│   └── scenarios/fire_points.json  # 10 titik api evaluasi
│
├── tools/                        # Utilitas offline denah
│   ├── floor_plans/              # Tabel ruang, pintu, tangga, dan EXIT tiap lantai
│   ├── digitize_floors.py        # Tabel -> JSON denah
│   ├── convert_floorplan.py      # Rasterisasi PDF/PNG + draft grid
│   └── render_overlay.py         # Gambar grid di atas denah asli
│
├── src/safeexit/
│   ├── models.py, map_io.py, validator.py
│   ├── fire.py, perception.py, metrics.py, simulation.py
│   ├── evacuation_plan.py        # Tabel rencana per ruangan dan rekaman animasi
│   ├── cli.py                    # Satu run tanpa tampilan
│   ├── experiment.py             # Evaluasi massal paralel ke CSV, bisa dilanjutkan
│   ├── algorithms/               # cost, dijkstra (hanya tes), astar, dstar_lite, flow_model, genetic
│   ├── strategies/               # b1, b2, b3, p1, p2
│   ├── analysis/                 # comparison (tab perbandingan), stats (CI 95%, Wilcoxon, target)
│   └── server/app.py             # Sisa kerangka FastAPI Fase 0
│
├── web/player.html, .css, .js    # Pemutar animasi grid di Canvas
├── static/                       # Font Barlow
├── tests/                        # pytest
└── results/                      # CSV evaluasi & ringkasan statistik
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

### Gedung
Tidak ada berkas manifes gedung. `load_building_floors("main_building")` atau `load_building_floors("uc_tower")` memuat semua JSON yang isian `building`-nya cocok.

---

## 5. Antarmuka Antarmodul & Alur Dependensi

```mermaid
flowchart TD
    RAW["data/raw (PDF/PNG)"] --> TABLES["tools/floor_plans (tabel, dibaca manual)"]
    TABLES --> DIG["tools/digitize_floors.py"]
    DIG --> MAPS["data/maps (JSON)"]
    MAPS --> IO["map_io.py"]
    IO --> VAL["validator.py"]

    IO --> SIM["simulation.py"]
    FIRE["fire.py"] --> SIM
    PERC["perception.py"] --> SIM
    SIM --> MET["metrics.py"]

    COST["algorithms/cost.py"] --> ASTAR["astar.py"]
    COST --> DSTAR["dstar_lite.py"]
    FLOW["flow_model.py"] --> GA["genetic.py"]
    ASTAR --> B["B1, B2, B3"]
    DSTAR --> P1["P1"]
    P1 --> P2["P2"]
    GA --> P2
    B --> SIM
    P1 --> SIM
    P2 --> SIM

    SIM --> CLI["cli.py"]
    SIM --> EXP["experiment.py"]
    EXP --> CSV["results/evaluation_runs.csv"]
    CSV --> STATS["analysis/stats.py"]
    SIM --> REC["evacuation_plan.py"]
    REC --> WEB["streamlit_app.py + web/player.*"]
    STATS --> WEB
```

### Kontrak Fungsi & Kelas Utama

| Modul | Antarmuka publik | Tanggung jawab |
| --- | --- | --- |
| `models.py` | `CellType`, `Coord`, `SUPER_GOAL`, `StairLink`, `FloorGrid`, `Building`, `SimConfig`, `TickSnapshot`, `RunMetrics` | Tipe data bersama. |
| `map_io.py` | `load_floor(path)`, `load_building_floors(building_id)` | Membaca JSON denah dan merakit satu gedung. |
| `validator.py` | `validate_building(building)`, `walkable_neighbors(...)` | Memeriksa denah dengan BFS; satu-satunya tempat aturan gerak 8 arah tanpa memotong sudut. |
| `fire.py` | `FireModel`: `ignite`, `step`, `burning`, `smoke` | Automata seluler api dan asap. |
| `perception.py` | `Perception.observe(...)` | Menentukan api dan asap yang diketahui sistem. |
| `algorithms/cost.py` | `build_neighbors`, `stair_steps`, `add_stairs`, `add_super_goal`, `octile_distance`, `RiskCost` | Graf, heuristik, dan `c(u,v) = d + alpha*F + beta*rho`. |
| `algorithms/dijkstra.py` | `dijkstra_cost(graph, start, goals, cost)` | Pembanding A*, hanya untuk tes. |
| `algorithms/astar.py` | `astar_search(graph, start, goals, cost, known_h)` | Jalur termurah dan biayanya. |
| `algorithms/dstar_lite.py` | `DStarLitePlanner`: `update_changed_cells`, `cost_from`, `next_step`, `planned_steps` | Perencanaan ulang inkremental. |
| `algorithms/flow_model.py` | `Trip`, `estimate_evacuation(...)` | Fitness GA dari antrean di titik sempit. |
| `algorithms/genetic.py` | `optimize_exit_assignment(...)` | Pembagian pintu dengan GA. |
| `strategies/*.py` | `choose_moves(positions, fire, smoke, density)`, `planned_routes(positions)` | Lima strategi dengan antarmuka yang sama, tanpa kelas induk abstrak. |
| `simulation.py` | `run_simulation(building, strategy_name, config, fire_start, starts, on_tick)` | Loop 1 tick = 1 detik; mengembalikan `RunMetrics`. |
| `metrics.py` | `density_map`, `MetricsRecorder` | Metrik Bab 2.2 proposal. |
| `evacuation_plan.py` | `RunRecorder`, `EvacuationPlanRow` | Tabel rencana per ruangan dan frame animasi. |
| `experiment.py` | `python -m safeexit.experiment main` atau `sensitivity` | Evaluasi massal; menolak mencampur hasil dari versi simulator berbeda. |
| `analysis/stats.py` | `python -m safeexit.analysis.stats` | Ringkasan, CI 95%, Wilcoxon, dan target proposal. |

---

## 6. Urutan Fase (Fase 0 sampai 7)

*(Pemetaan ke Bab 2.3 `PROPOSAL.md`: Fase 0–2 ≈ 19–25 Des; Fase 3–5 ≈ 26 Des–1 Jan; Fase 6–7 ≈ 2–8 Jan; perbaikan bersama 9–12 Jan.)*

| Fase | Fokus | Status 29 Des 2026 | Berbeda dari rencana awal |
| --- | --- | --- | --- |
| **0** | Fondasi repo & asumsi | Selesai | - |
| **1** | Denah & validator | Selesai: 4 lantai lolos validator | **Editor denah web tidak dibuat.** Denah diedit lewat tabel di `tools/floor_plans/`. Bagian denah yang tidak jelas (A18, A30–A33) menunggu pengecekan tim di kampus. |
| **2** | Api, gerak, metrik | Selesai | Detektor tidak "selalu tahu", tetapi punya jangkauan (A9). |
| **3** | A*, D* Lite, P1 | Selesai | Satu perencana untuk semua penghuni P1, bukan satu per ruangan (A21). |
| **4** | B1–B3 & tangga | Selesai di kedua gedung | - |
| **5** | GA & P2 | Selesai | Ruangan dengan pintu terdekat berbeda dibagi lagi (A41), dan pengalihan bisa dibatalkan (A44). A41 menunggu persetujuan tim. |
| **6** | Web | Selesai | Streamlit menggantikan FastAPI, WebSocket, `compare.html`, dan `editor.html`. |
| **7** | Evaluasi & demo | Berjalan: 4.500 run sedang dihitung | Program evaluasi ada di `experiment.py`, bukan `cli.py`. Penjelasan algoritma dan skenario demo sudah ditulis (`docs/explain/`, `docs/DEMO.md`). |

**Yang tersisa di Fase 7:** hasil 4.500 run dan uji sensitivitas, pengecekan target proposal, lalu latihan demo.

---

## 7. Analisis Risiko (Fokus Utama: Konversi Denah ke Grid)

| # | Risiko | Dampak | Prob. | Mitigasi |
| --- | --- | :---: | :---: | --- |
| R1 | **Skala berbeda antar file denah & tidak semua punya rasio `1:xxx`** (`GB Lt 1` `1:110`, `GB Lt 14` `1:200`, `GL Lt 1/4` hanya *scale bar*). | Tinggi | Tinggi | Kalibrasi `px_per_m` per file secara manual di `convert_floorplan.py` dengan verifikasi dua titik referensi dari *scale bar* atau bentang struktur nyata. |
| R2 | **Jarak grid kolom tidak seragam & tidak selalu ada** (`GB Lt 1`: `357.5-800-1000-800-357.5` cm; `GB Lt 14` tanpa label grid/dimensi). | Tinggi | Tinggi | Jangan asumsikan semua bay = 800 cm; ukur dari bentang total / *scale bar* atau bandingkan dimensi fisik inti lift/tangga antara `GB Lt 1` dan `GB Lt 14`. |
| R3 | **Furnitur, teks, kendaraan, lansekap, *hatching*, dan watermark terbaca sebagai dinding** pada auto-draft grid. | Tinggi | Tinggi | Output otomatis `convert_floorplan.py` hanya draft; keempat lantai akhirnya didigitalkan manual lewat tabel di `tools/floor_plans/`. |
| R4 | **Dinding tipis hilang / pintu tertutup saat kuantisasi `1.0 m`** (partisi ~10–15 cm & pintu ~0,9–1,0 m). | Tinggi | Tinggi | Pintu ditulis eksplisit di tabel denah; validator BFS dan `tests/test_floor_grids.py` memastikan 0 ruangan terisolasi. |
| R5 | **Efek samping penyederhanaan *stair core bridge* (`GB Lt 2–12` & `GL Lt 2–3`)**: api/asap di lantai perantara tidak dimodelkan, tidak ada penghuni parkir, dan selisih jumlah lantai nominal vs sub-lantai (`2A/2B/5A` & absennya `Lt 13`). | Sedang | Pasti | Dokumentasikan jelas di `docs/ASSUMPTIONS.md` dan batasan laporan. Simpan `floor_span` dan `cost_ticks` eksplisit di JSON agar mudah diubah bila lantai perantara ditambahkan. |
| R6 | **Efek samping perataan split-level `GB Lt 1` (`-2.10` vs `±0.00`)**: mengabaikan ramp/tangga internal di area `GEN-SET`/`PUMP ROOM`. | Rendah–Sedang | Pasti | Catat eksplisit di `assumptions` `gb_lt01.json` dan `docs/ASSUMPTIONS.md`. |
| R7 | **Ukuran besar PDF `GB Lt 14` (3,71 MB) & ketidakakuratan OCR bawaan**. | Sedang | Sedang | Rasterisasi background pada DPI secukupnya (mis. 150–200 DPI) agar ringan di Canvas; jangan mengandalkan OCR untuk `room_id`, `STAIR`, atau `EXIT`. |
| R8 | **Bug halus pada D* Lite & *virtual super-goal*** (kesalahan `km`, urutan key 2-tuple, atau perubahan sisi `EXIT → SUPER_GOAL` saat `EXIT` terbakar). | Tinggi | Sedang | Tulis unit test lebih dulu yang membandingkan biaya D* Lite vs A* baru di banyak seed, termasuk kasus salah satu `EXIT` terbakar menjadi `∞`. |
| R9 | **Hilangnya keunggulan kecepatan D* Lite karena kepadatan berubah di banyak sel tiap tick**. | Sedang | Sedang | Satu perencana dipakai bersama semua penghuni P1. Waktu CPU P1 vs B2 diukur di evaluasi dan dilaporkan apa adanya, termasuk jika target 50% tidak tercapai. |
| R10 | **Waktu eksekusi 4.500 run eksperimen penuh** (500 penghuni × 5 strategi × 900 run). | Sedang | Sedang | `experiment.py` berjalan paralel dengan `ProcessPoolExecutor` dan menulis CSV per run, sehingga bisa dilanjutkan. |

---

## 8. Nilai Default Model yang Disetujui

Seluruh nilai default di bawah telah disetujui dan dicatat di [ASSUMPTIONS.md](docs/ASSUMPTIONS.md) (seluruh parameter dapat diubah lewat `config` dan panel UI):

1. **`floor_span` *stair core bridge* (`# ASUMSI:`):** `GB Lt 14 <-> Lt 1 = 13` (`cost_ticks = 26`), `GL Lt 4 <-> Lt 1 = 3` (`cost_ticks = 6`) — berdasarkan selisih nomor lantai.
2. **Perilaku `FIRE`:** sel yang sedang terbakar tidak bisa dilewati saat perencanaan (*obstacle* bagi A* dan D* Lite). Penghuni yang berada di sel yang baru terbakar tetap dihitung paparan api dan harus bergerak keluar dari sel tersebut.
3. **Perilaku `SMOKE`:** sel dalam radius `k = 2` dari sel api, bisa dilewati, `F(v) = 5.0`, dan dihitung paparan.
4. **Parameter api & biaya:** `p_fire = 0.10` per tetangga per langkah (sel pintu `× 0.5`), durasi terbakar `30` langkah, `alpha = 1.0`, `beta = 2.0`, `rho(v)` = fraksi sel terisi penghuni pada jendela `3×3` di sekitar `v`.
5. **Spawn penghuni:** acak per `seed`, di sel ruangan/koridor terbuka (`OPEN`), proporsional luas ruangan, tanpa dua penghuni di satu sel. Tidak ada penghuni di area parkir.
6. **10 titik api evaluasi:** tetap dan sama untuk semua `seed`, lima per gedung, di `data/scenarios/fire_points.json` (A15). Bisa dipilih di panel web.

---

## 9. Pembagian Tugas Referensi (Selaras Proposal)

- **Jose:** Digitalisasi denah (Fase 1), D* Lite (Fase 3), uji sensitivitas & statistik (Fase 7).
- **Angel:** Model api & unit test (Fase 2), A* & B2 (Fase 3–4), algoritma genetika P2 & eksperimen penuh (Fase 5 & 7).
- **Anastasia:** Pergerakan penghuni, metrik, B1 & B3 (Fase 2 & 4), kelompok penghuni & flow model (Fase 4–5), visualisasi web & skenario demo (Fase 6–7).
- *(Semua anggota wajib memahami tiap modul dan membaca `docs/explain/<nama>.md` sebelum demo.)*

---

**Langkah berikutnya:** menunggu hasil 4.500 run, lalu memeriksa target proposal.
