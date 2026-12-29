# SafeExit

Simulator evakuasi kebakaran dinamis berbasis AI untuk gedung kampus Universitas Ciputra (Main Building hingga UC Tower).

Kelima strategi (B1, B2, B3, P1, P2) dapat dijalankan di Streamlit dan CLI. Tersedia 31 denah dari berkas lokal, 8 di Main Building dan 23 di UC Tower. Satu simulasi mencakup semua lantai gedung yang dipilih.

**Batas penggunaan** — Simulasi akademik. Grid, pintu, tangga, dan penyebaran api adalah perkiraan yang belum diverifikasi di lapangan. Jangan gunakan hasil untuk evakuasi nyata.

## Prasyarat
- Python 3.11+ (direkomendasikan menggunakan virtual environment `.venv`)

## Instalasi

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# Dibutuhkan untuk perangkat denah dan pengujian lengkap
python -m pip install -r requirements-tools.txt
```

## Menjalankan Pengujian

Untuk salinan baru, buat gambar pemeriksaan dari denah asli satu kali. Gambar ini tidak disimpan di Git. Aplikasi hanya memerlukan JSON.

```bash
python tools/render_overlay.py
python -m pytest -q
```

## Menjalankan Aplikasi Web

```bash
python -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

Buka [SafeExit lokal](http://127.0.0.1:8501). Pilih gedung dan lantai di panel kiri. Klik sel yang bisa dilalui untuk menaruh titik api, lalu tekan **Jalankan simulasi**. Setelah perhitungan selesai, tekan **Jeda** untuk menggeser waktu atau ganti lantai dengan tombol di atas denah. Angka kecil menunjukkan penghuni di lantai itu. Titik merah menandai lantai awal kebakaran. Penghuni yang sedang berpindah lantai dihitung terpisah. Hentikan server dengan `Control+C` di Terminal.

**Contoh untuk melihat pola api** — Pilih UC Tower, Lantai 7, baris 35, kolom 23, P1, 100 penghuni, seed 1, peluang 0,10 dan lama bakar dasar 120 detik. Bandingkan detik 20, 45, 65 dan 120. Titik-titik api menyala, menyebar, dan padam pada waktu berbeda. Warna cokelat menunjukkan bekas terbakar. Dinding menghalangi api, pintu mengurangi peluang nyala, dan api serta asap tetap di lantai asal.

Tab **Perbandingan strategi** memakai titik api, parameter, dan seed yang sama untuk kelima strategi. Waktu hitung bertambah sesuai ukuran gedung dan jumlah penghuni. Perintah lama `python run.py` hanya menampilkan halaman sementara FastAPI.

## Menjalankan Simulasi (CLI)

macOS/Linux:

```bash
PYTHONPATH=src python -m safeexit.cli --fire 15 3 --occupants 100 --seed 1
```

Windows (PowerShell):

```powershell
$env:PYTHONPATH = "src"; python -m safeexit.cli --fire 15 3 --occupants 100 --seed 1
```

`--fire` adalah baris dan kolom sel titik api pada grid (mulai dari 0). Contoh di atas menyalakan api di ujung barat koridor. Parameter lain: `--strategy`, `--p-fire`, `--burn-ticks`, `--alpha`, `--beta`, `--floor`. Seed yang sama selalu memberi hasil yang sama, kecuali waktu CPU.

Untuk menyimulasikan satu gedung penuh beserta tangganya, tambahkan `--building main_building` atau `--building uc_tower`. `--floor` lalu berarti lantai tempat api mulai:

```bash
PYTHONPATH=src python -m safeexit.cli --building main_building --floor gl_lt01 --fire 15 60 --strategy P2 --occupants 250 --seed 1
PYTHONPATH=src python -m safeexit.cli --building uc_tower --floor gb_lt07 --fire 35 23 --strategy P1 --occupants 100 --seed 1
```

## Evaluasi Lima Strategi

**Perubahan model** — Denah tambahan, waktu tempuh antarlantai, sebaran penghuni, dan perilaku api mengubah hasil. Sepuluh titik evaluasi lama tetap tersedia pada empat lantai asal. Simpan hasil empat lantai secara terpisah. Untuk melaporkan kinerja model 31 lantai, jalankan evaluasi baru pada versi yang sama. Gunakan `--output` untuk memilih berkas CSV baru.

```bash
PYTHONPATH=src python -m safeexit.experiment main          # 4.500 run: 10 titik api x 3 jumlah penghuni x 30 seed x 5 strategi
PYTHONPATH=src python -m safeexit.experiment sensitivity   # p, alpha, beta, pintu tertutup
PYTHONPATH=src python -m safeexit.analysis.stats           # ringkasan, interval kepercayaan 95%, Wilcoxon, target
```

Hasil tiap run langsung ditulis ke `results/evaluation_runs.csv`. Jika terhenti, jalankan perintah yang sama lagi untuk melanjutkan. Tambahkan `--seeds 1 --output coba/evaluation_runs.csv` untuk uji coba kecil. Hasil dari versi simulator yang berbeda ditolak agar tidak tercampur.

## Denah Lantai

| Gedung | Lantai yang dipetakan | Jumlah |
| --- | --- | ---: |
| Main Building (GL) | 1, 2, 2A, 3, 4, 5, 6, 7 | 8 |
| UC Tower (GB) | 1, 2, 2A, 2B, 3, 4, 5, 5A, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 17, 18, 19, 20, 21 | 23 |

- Tiap PDF menjadi satu grid 1 m. Lantai 19–21 memakai PNG. Corepreneur dan Mezanin melengkapi GB 1 dan GB 2. Tiap pasangan dek parkir P1–P16 pada satu lembar dimodelkan sebagai satu tingkat.
- GB 13 dan 22–24 tidak memiliki denah di `data/raw/`. GB 12 langsung terhubung ke 14. Setiap perpindahan tangga antardenah berurutan memerlukan 2 detik. Di GB 2B dua bordes tangga barat dihubungkan oleh selasar.
- Kedua gedung memiliki jaringan tangga dan pintu keluar terpisah. Jalur penghubung antargedung belum diverifikasi. Rincian model ada di [daftar asumsi](docs/ASSUMPTIONS.md).

Tabel ruang, pintu, tangga, dan pintu keluar ada di `tools/floor_plans/`. Urutan lantai mengikuti `LEVELS` di `tools/digitize_floors.py`. Untuk memperbaiki denah, ubah tabel lalu jalankan kedua perintah berikut.

```bash
python tools/digitize_floors.py
python tools/render_overlay.py
```

`tools/render_overlay.py` membuat gambar latar yang belum ada dan menggambar grid di atas denah asli untuk pemeriksaan. Hindari menjalankan `tools/convert_floorplan.py` hanya untuk membuat gambar karena perintah itu menimpa empat JSON awal dengan draf. Jalankan ulang `tools/digitize_floors.py` setelah konversi.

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
