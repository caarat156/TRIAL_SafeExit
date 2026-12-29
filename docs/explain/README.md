# Penjelasan kode SafeExit untuk demo

Baca halaman ini dulu, lalu satu halaman per algoritma. Semua contoh 5x5 dihitung dengan kode di `src/safeexit/`, dan angkanya dijaga oleh `tests/test_explain_examples.py`: jika kode berubah sehingga contohnya tidak cocok lagi, tes itu gagal.

| Halaman | Isi | Kode |
| --- | --- | --- |
| [fire_ca.md](fire_ca.md) | Api dan asap | `fire.py` |
| [astar.md](astar.md) | Biaya langkah, heuristik, A* | `algorithms/cost.py`, `algorithms/astar.py` |
| [dstar_lite.md](dstar_lite.md) | D* Lite dan strategi P1 | `algorithms/dstar_lite.py`, `strategies/p1.py` |
| [baselines.md](baselines.md) | Strategi B1, B2, B3 | `strategies/b1.py`, `b2.py`, `b3.py` |
| [genetic_algorithm.md](genetic_algorithm.md) | Model aliran, GA, dan strategi P2 | `algorithms/flow_model.py`, `algorithms/genetic.py`, `strategies/p2.py` |

Skenario untuk demo ada di [../DEMO.md](../DEMO.md). Alasan tiap angka default ada di [../ASSUMPTIONS.md](../ASSUMPTIONS.md) (kode A1, A2, dan seterusnya).

## Satu detik di dalam simulasi

`run_simulation` di `simulation.py` mengulang urutan ini sampai semua orang keluar atau 600 detik habis. Satu tick sama dengan satu detik.

1. **Api menyebar** (`fire_model.step`), lalu daerah asap dihitung dari api yang baru.
2. **Sistem mengamati** (`perception.observe`). Strategi hanya menerima api dan asap yang diketahui, bukan keadaan sebenarnya.
3. **Kepadatan dihitung** (`density_map`).
4. **Strategi memilih langkah** (`strategy.choose_moves`). Hanya bagian ini, ditambah pembuatan strategi di awal, yang masuk waktu perencanaan CPU.
5. **Semua orang bergerak serentak** (`resolve_moves`). Yang masuk tangga dipindah ke `on_stairs`.
6. **Metrik dicatat** (`recorder.record_tick`), lalu orang yang berada di sel `EXIT` dikeluarkan.

Kelima strategi memakai loop yang sama. Yang berbeda hanya isi `choose_moves`.

## Bagian pendukung yang juga perlu dikuasai

**Dua graf.** `build_neighbors` membuat daftar tetangga 8 arah per lantai, tanpa tangga. Graf ini dipakai api, asap, pandangan, dan kepadatan, sehingga keempatnya tidak menembus lantai. `add_stairs` menyalin graf itu dan menyambung tangga, khusus untuk mencari rute.

**Pengamatan** (`perception.py`). Ada satu detektor di sel paling tengah tiap ruangan dan koridor, dengan jangkauan 5 langkah. Setiap orang juga melihat 5 langkah di sekitarnya. Keduanya digabung menjadi satu pengetahuan bersama. Sel yang terlihat selalu mengikuti kenyataan. Sel yang tidak lagi terlihat tetap diingat selama 30 detik, yaitu selama api bisa bertahan di satu sel.

**Gerak** (`resolve_moves`). Sel tujuan harus sudah kosong di awal tick. Jika beberapa orang memilih sel yang sama, satu pemenang diundi dan yang lain diam. Akibatnya, pintu selebar satu sel hanya mengalirkan sekitar satu orang per dua detik.

**Tangga.** Orang yang masuk tangga hilang dari grid selama 2 detik per lantai: 6 detik untuk Main Building Lantai 4 ke 1, dan 26 detik untuk UC Tower Lantai 14 ke 1. Di dalam tangga tidak ada api, asap, atau antrean. Jika sel di ujung tangga terisi atau terbakar, orang itu menunggu di dalam.

**Seed.** Api, posisi awal, dan undian rebutan memakai aliran acak terpisah (`"{seed}-fire"`, `"{seed}-spawn"`, `"{seed}-conflict"`). Karena itu seed yang sama memberi api dan posisi awal yang sama untuk semua strategi, dan perbandingannya berpasangan.

**Metrik** (`metrics.py`).

| Metrik | Cara menghitung |
| --- | --- |
| Waktu evakuasi total | Detik saat orang terakhir keluar; kosong jika ada yang tertinggal |
| Waktu rata-rata | Rata-rata detik keluar dari orang yang berhasil keluar |
| Paparan api | Tiap detik, jumlah orang yang berada di sel api atau asap, lalu dijumlahkan |
| Kepadatan puncak | Nilai kepadatan tertinggi yang pernah terjadi di sel pintu, tangga, atau `EXIT` |
| Waktu perencanaan | Detik CPU untuk memilih langkah selama satu run |

**Statistik** (`analysis/stats.py`). Interval kepercayaan 95% memakai distribusi t. Uji Wilcoxon signed-rank membandingkan dua strategi pada titik api, jumlah penghuni, dan seed yang sama. Uji ini dipilih karena datanya berpasangan dan selisihnya tidak harus berdistribusi normal. Di tahap ini orang yang tidak keluar dihitung selama 600 detik, supaya strategi yang meninggalkan orang tidak tampak cepat.
