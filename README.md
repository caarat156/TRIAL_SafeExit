# SafeExit

Simulator evakuasi kebakaran dinamis berbasis AI untuk gedung kampus Universitas Ciputra (Main Building hingga UC Tower).

**Status saat ini:** strategi B1, B2, B3, P1, dan P2 berjalan di Main Building (Lantai 4 ke 1) dan UC Tower (Lantai 14 ke 1), termasuk turun lewat tangga, lewat halaman web Streamlit dan CLI. Halaman web juga membandingkan kelima strategi. Belum ada editor denah.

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

Browser terbuka di `http://localhost:8501`. Atur parameter di panel kiri, klik denah untuk menaruh titik api, lalu tekan **Jalankan simulasi**. Simulasi dihitung sampai selesai dulu, baru diputar di browser, sehingga animasi bisa dijeda dan digeser. Tab **Perbandingan strategi** menjalankan kelima strategi pada skenario yang sama; dengan 100 orang butuh sekitar setengah menit per run, dan B2 jauh lebih lambat di atas itu. **Posisi awal penghuni** bisa acak di seluruh gedung (bawaan) atau diatur per ruangan: pilih ruangan yang terisi, lalu isi jumlah orangnya. Semua lantai gedung yang dipilih disimulasikan sekaligus; tombol di atas denah mengganti lantai yang ditampilkan.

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

`--fire` adalah baris dan kolom sel titik api pada grid (mulai dari 0). Contoh di atas menyalakan api di ujung barat koridor. Parameter lain: `--strategy`, `--p-fire`, `--alpha`, `--beta`, `--floor`. Seed yang sama selalu memberi hasil yang sama, kecuali waktu CPU.

Untuk menyimulasikan satu gedung penuh beserta tangganya, tambahkan `--building main_building` atau `--building uc_tower`. `--floor` lalu berarti lantai tempat api mulai:

```bash
PYTHONPATH=src python -m safeexit.cli --building main_building --floor gl_lt04 --fire 6 30 --strategy P2
PYTHONPATH=src python -m safeexit.cli --building uc_tower --floor gb_lt14 --fire 20 20 --strategy P2
```

## Evaluasi Lima Strategi

```bash
PYTHONPATH=src python -m safeexit.experiment main          # 4.500 run: 10 titik api x 3 jumlah penghuni x 30 seed x 5 strategi
PYTHONPATH=src python -m safeexit.experiment sensitivity   # p, alpha, beta, pintu tertutup
PYTHONPATH=src python -m safeexit.analysis.stats           # ringkasan, interval kepercayaan 95%, Wilcoxon, target
```

Hasil tiap run langsung ditulis ke `results/evaluation_runs.csv`. Jika terhenti, jalankan perintah yang sama lagi untuk melanjutkan. Tambahkan `--seeds 1 --output coba/evaluation_runs.csv` untuk uji coba kecil. Hasil dari versi simulator yang berbeda ditolak agar tidak tercampur.

## Denah Lantai

Keempat lantai (`gl_lt01`, `gl_lt04`, `gb_lt01`, `gb_lt14`) didigitalkan manual. Tabel ruang, pintu, tangga, dan EXIT tiap lantai ada di `tools/floor_plans/`. Tangga bernama sama di dua lantai satu gedung otomatis terhubung lewat `stairs_links`. Untuk memperbaiki denah, ubah tabelnya lalu jalankan:

```bash
python tools/digitize_floors.py
python tools/render_overlay.py   # butuh requirements-tools.txt dan data/backgrounds/*.png
```

`tools/convert_floorplan.py` membuat `data/backgrounds/*.png`, tetapi menimpa JSON dengan draft kosong, jadi jalankan ulang `digitize_floors.py` sesudahnya.

## Struktur Utama
- `docs/BRIEF.md`, `docs/PROPOSAL.md` — spesifikasi proyek
- `docs/ASSUMPTIONS.md` — daftar lengkap seluruh asumsi model (`# ASUMSI:`)
- `docs/explain/` — penjelasan algoritma untuk demo (diisi pada Fase 2–5)
- `data/raw/` — denah asli PDF/PNG (jangan diubah)
- `data/maps/` — JSON denah per lantai (diisi pada Fase 1)
- `data/scenarios/fire_points.json` — 10 titik api evaluasi, lima per gedung
- `src/safeexit/` — inti simulasi, algoritma AI dari nol, strategi, statistik, dan server FastAPI
- `streamlit_app.py` — halaman web: panel parameter, laporan metrik, tabel rencana evakuasi
- `web/player.*` — pemutar animasi grid (HTML + CSS + JavaScript biasa + Canvas, tanpa build step)
- `static/` — font Barlow (lisensi OFL)
- `tools/` — utilitas offline konversi denah (terpisah dari inti simulasi)
- `tests/` — unit test (`pytest`)
