# SafeExit

Simulator evakuasi kebakaran dinamis berbasis AI untuk gedung kampus Universitas Ciputra (Main Building hingga UC Tower).

**Status saat ini:** strategi B1, B2, B3, P1, dan P2 berjalan di Main Building Lantai 1 lewat halaman web Streamlit dan CLI, termasuk grafik perbandingannya. Belum ada simulasi multi-lantai dan editor denah.

## Prasyarat
- Python 3.11+ (direkomendasikan menggunakan virtual environment `.venv`)

## Instalasi

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# Opsional, KHUSUS untuk utilitas konversi denah di tools/ (Fase 1):
pip install -r requirements-tools.txt
```

## Menjalankan Pengujian

```bash
pytest
```

## Menjalankan Aplikasi Web

```bash
streamlit run streamlit_app.py
```

Browser terbuka di `http://localhost:8501`. Atur parameter di panel kiri, klik denah untuk menaruh titik api, lalu tekan **Jalankan simulasi**. Simulasi dihitung sampai selesai dulu, baru diputar di browser, sehingga animasi bisa dijeda dan digeser. Tab **Perbandingan strategi** menjalankan kelima strategi pada skenario yang sama; dengan 100 orang butuh sekitar 13 detik per run, dan B2 jauh lebih lambat di atas itu.

Halaman ini memakai Streamlit, bukan FastAPI + WebSocket seperti yang tertulis di `docs/BRIEF.md` dan `implementation_plan.md`. Kerangka FastAPI dari Fase 0 (`python run.py`) masih ada, tetapi hanya menampilkan halaman sementara.

## Menjalankan Simulasi (CLI)

macOS/Linux:

```bash
PYTHONPATH=src python -m safeexit.cli --fire 15 3 --occupants 100 --seed 1
```

Windows (PowerShell):

```powershell
$env:PYTHONPATH = "src"; python -m safeexit.cli --fire 15 3 --occupants 100 --seed 1
```

`--fire` adalah baris dan kolom sel titik api pada grid (mulai dari 0). Contoh di atas menyalakan api di ujung barat koridor. Parameter lain: `--p-fire`, `--alpha`, `--beta`, `--floor`. Seed yang sama selalu memberi hasil yang sama, kecuali waktu CPU.

## Denah Main Building Lantai 1

`data/maps/gl_lt01.json` didigitalkan manual lewat tabel ruang, pintu, tangga, dan EXIT di `tools/digitize_gl_lt01.py`. Untuk memperbaiki denah, ubah tabelnya lalu jalankan:

```bash
python tools/digitize_gl_lt01.py
python tools/render_overlay.py --floors gl_lt01   # butuh requirements-tools.txt dan data/backgrounds/gl_lt01.png
```

`tools/convert_floorplan.py --floors gl_lt01` menimpa file yang sama dengan draft kosong, jadi jalankan ulang `digitize_gl_lt01.py` sesudahnya.

## Struktur Utama
- `docs/BRIEF.md`, `docs/PROPOSAL.md` — spesifikasi proyek
- `docs/ASSUMPTIONS.md` — daftar lengkap seluruh asumsi model (`# ASUMSI:`)
- `docs/explain/` — penjelasan algoritma untuk demo (diisi pada Fase 2–5)
- `data/raw/` — denah asli PDF/PNG (jangan diubah)
- `data/maps/` — JSON denah per lantai (diisi pada Fase 1)
- `data/scenarios/fire_points.json` — skenario 10 titik api tetap (koordinat diisi pada Fase 1)
- `src/safeexit/` — inti simulasi, algoritma AI dari nol, strategi, statistik, dan server FastAPI
- `streamlit_app.py` — halaman web: panel parameter, laporan metrik, tabel rencana evakuasi
- `web/player.*` — pemutar animasi grid (HTML + CSS + JavaScript biasa + Canvas, tanpa build step)
- `static/` — font Barlow (lisensi OFL)
- `tools/` — utilitas offline konversi denah (terpisah dari inti simulasi)
- `tests/` — unit test (`pytest`)
