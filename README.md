# SafeExit

Simulator evakuasi kebakaran dinamis berbasis AI untuk gedung kampus Universitas Ciputra (Main Building hingga UC Tower).

**Status saat ini:** Fase 0 selesai (kerangka proyek, FastAPI kosong, dan `pytest` siap). Belum ada logika simulasi, editor denah, maupun algoritma pathfinding/GA.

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

## Menjalankan Aplikasi Web Lokal

```bash
python run.py
```

Perintah di atas menjalankan server FastAPI di `http://127.0.0.1:8000` dan membuka browser secara otomatis.  
Untuk menjalankan tanpa membuka browser:

```bash
python run.py --no-browser
```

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
- `web/` — frontend HTML + CSS + JavaScript biasa + Canvas (tanpa build step)
- `tools/` — utilitas offline konversi denah (terpisah dari inti simulasi)
- `tests/` — unit test (`pytest`)
