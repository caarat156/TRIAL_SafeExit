# D* Lite dan strategi P1

Kode: `src/safeexit/algorithms/dstar_lite.py` dan `src/safeexit/strategies/p1.py`

## Apa itu

D* Lite (Koenig & Likhachev, 2002) adalah pencarian jalur yang bisa **diperbaiki**. Saat biaya beberapa sel berubah, ia memakai lagi hasil pencarian sebelumnya dan hanya menghitung ulang bagian yang terdampak.

Pencariannya berjalan **mundur**, dari tujuan ke orang. Karena itu nilai tiap sel berarti "sisa biaya dari sel ini ke pintu keluar", dan nilai itu tetap berguna saat orangnya bergerak.

Setiap sel menyimpan dua nilai:

- `g(s)`: sisa biaya menurut pencarian terakhir.
- `rhs(s)`: sisa biaya yang dihitung ulang dari tetangganya, yaitu nilai terkecil dari `c(s, tetangga) + g(tetangga)`. Untuk tujuan, `rhs = 0`.

| Keadaan | Arti | Tindakan |
| --- | --- | --- |
| `g = rhs` | Konsisten | Tidak perlu dikerjakan |
| `g > rhs` | Ada jalur yang lebih murah | `g` diisi `rhs` |
| `g < rhs` | Jalur lama menjadi lebih mahal atau tertutup | `g` diisi tak hingga, lalu sel diperiksa lagi |

Hanya sel yang tidak konsisten masuk antrean.

## Kenapa dipakai di SafeExit

- Api, asap, dan kepadatan berubah setiap detik, tetapi biasanya hanya di sebagian kecil bangunan.
- Karena pencarian mundur dari pintu keluar, satu perencana bisa melayani semua orang yang tujuannya sama.
- Hasilnya punya biaya yang sama dengan A* baru. Ini diperiksa oleh `test_dstar_lite_equals_fresh_astar_after_every_change`.

## Kunci antrean dan `km`

Antrean diurutkan menurut kunci dua angka (`_key`):

1. `min(g, rhs) + h(orang, sel) + km`
2. `min(g, rhs)`

`h` adalah jarak oktil dari orang ke sel. Saat orang berpindah, semua `h` berubah. Menghitung ulang seluruh antrean mahal, jadi `_move_start` cukup menambah `km` dengan jarak perpindahan. Kunci lama lalu tetap menjadi batas bawah yang aman. Jika sel yang diambil ternyata punya kunci terbaru yang lebih besar, ia dimasukkan lagi dengan kunci baru.

## Contoh 5x5

Lorong berbentuk cincin. Orang mulai di (0,1), pintu keluar `E` di (4,2). Tiap langkah berbiaya 1. Tabel menampilkan `g/rhs`, dan `-` berarti tak hingga.

```text
. P . . .
. # # # .
. # # # .
. # # # .
. . E . .
```

### 1. Pencarian pertama

Awalnya hanya `E` yang tidak konsisten (`g = -`, `rhs = 0`). Pencarian menyebar dari `E` dan berhenti begitu sel orang pasti termurah, setelah memeriksa 9 sel.

| | k0 | k1 | k2 | k3 | k4 |
| --- | :---: | :---: | :---: | :---: | :---: |
| b0 | 6/6 | **7/7** | -/8 | -/- | -/- |
| b1 | 5/5 | # | # | # | -/- |
| b2 | 4/4 | # | # | # | -/- |
| b3 | 3/3 | # | # | # | -/- |
| b4 | 2/2 | 1/1 | **0/0** | 1/1 | -/2 |

Sisa biaya orang di (0,1) adalah 7. Tetangga termurahnya (0,0) karena 1 + 6 = 7. Sisi kanan cincin belum dihitung karena tidak dibutuhkan.

### 2. Orang melangkah ke (0,0), lalu api menutup (2,0)

`km` naik 1. Biaya masuk ke (2,0) menjadi tak hingga. `update_changed_cells` memeriksa ulang tetangga (2,0), dan hanya satu yang menjadi tidak konsisten:

| Sel | g | rhs lama | rhs baru | Sebab |
| --- | :---: | :---: | :---: | --- |
| (1,0) | 5 | 5 | 7 | Lewat (2,0) tak hingga, jadi yang tersisa lewat (0,0): 1 + 6 |

Nilai 7 itu keliru, karena `g(0,0) = 6` sendiri berasal dari jalur lewat (1,0). Inilah alasan `g` diisi tak hingga dulu saat `g < rhs`: nilai lama yang saling menopang harus dihapus sebelum jalur baru dibangun.

### 3. Setelah diperbaiki

| | k0 | k1 | k2 | k3 | k4 |
| --- | :---: | :---: | :---: | :---: | :---: |
| b0 | **10/10** | 9/9 | 8/8 | 7/7 | 6/6 |
| b1 | -/11 | # | # | # | 5/5 |
| b2 | 4/4 (api) | # | # | # | 4/4 |
| b3 | 3/3 | # | # | # | 3/3 |
| b4 | 2/2 | 1/1 | **0/0** | 1/1 | 2/2 |

Orang di (0,0) berbalik ke (0,1), dengan sisa biaya 10 lewat sisi kanan.

- Perbaikan memeriksa 12 sel, sedangkan D* Lite baru dari nol memeriksa 15 sel. Penghematannya kecil karena api menutup satu-satunya jalur pendek, jadi hampir seluruh cincin berubah.
- Bagian (3,0), (4,0), dan (4,1) tidak dihitung ulang.
- (1,0) dibiarkan tidak konsisten (`-/11`) karena tidak bisa memengaruhi jalur orang itu.
- (2,0) masih bernilai 4. Yang mahal adalah **masuk** ke sel api. Orang yang terlanjur berada di sana tetap punya jalur untuk keluar.

### Perubahan yang tidak berpengaruh

Jika pada langkah 1 yang muncul hanya asap di (0,3), yaitu di sisi kanan yang tidak dilewati, D* Lite memeriksa **0 sel**. A* yang diulang akan mencari lagi dari awal. Di sinilah keuntungan D* Lite.

## Strategi P1

`P1Strategy` memakai **satu** perencana untuk semua orang.

1. `add_super_goal` menambah satu simpul buatan `SUPER_GOAL` yang terhubung ke semua `EXIT` dengan biaya 0. Mencari jalur ke simpul itu otomatis memilih pintu termurah.
2. Tiap detik, `RiskCost.update` memberi daftar sel yang biayanya berubah, lalu `update_changed_cells` memperbaiki perencana.
3. Untuk tiap orang, `next_step` memindahkan titik awal ke sel orang itu, menyelesaikan perbaikan yang masih dibutuhkan, lalu memilih tetangga dengan `biaya + g` terkecil.

Pencarian pertama D* Lite sama dengan A* mundur dari tujuan. Itulah arti "A* dengan perencanaan ulang D* Lite" di proposal: P1 tidak memanggil `astar_search`.

## Lima pertanyaan yang mungkin ditanyakan dosen

**1. Kenapa mencari mundur dari tujuan?**
Pintu keluar tidak bergerak, sedangkan orang bergerak tiap detik. Pada pencarian maju, `g` berarti jarak dari orang, sehingga semuanya basi begitu orang melangkah. Pada pencarian mundur, `g` tetap benar dan bisa dipakai bersama oleh semua orang.

**2. Kenapa perlu dua nilai, `g` dan `rhs`?**
Selisih keduanya menunjukkan sel mana yang perlu dikerjakan. Dengan satu nilai saja, kita tidak tahu apakah nilai itu masih cocok dengan tetangganya setelah biaya berubah.

**3. Apakah P1 pasti lebih cepat merencanakan daripada B2?**
Tidak pasti. Keuntungannya besar jika perubahan sedikit dan jauh dari rute. Di simulasi kami, kepadatan berubah di sekitar setiap orang tiap detik, jadi banyak sel harus diperiksa ulang. Titik awal juga berpindah dari orang ke orang, sehingga `km` terus naik dan kunci lama makin longgar. Karena itu target 50% di proposal diuji lewat evaluasi, bukan dianggap pasti tercapai.

**4. Apa yang terjadi jika semua pintu tertutup api?**
Biaya masuk ke semua `EXIT` menjadi tak hingga, sehingga `cost_from` mengembalikan tak hingga dan `next_step` mengembalikan `None`. Orang itu diam. Begitu api di salah satu pintu padam, nilainya diperbaiki dan ia bergerak lagi.

**5. Untuk apa `KEY_TOLERANCE` dan `queued_key`?**
Kunci berisi penjumlahan akar 2, sehingga dua kunci yang seharusnya sama bisa berbeda sangat tipis karena pembulatan. Toleransi 1e-9 mencegah pencarian berhenti terlalu cepat karena selisih itu. `queued_key` mencatat kunci terbaru tiap sel, karena `heapq` tidak bisa menghapus entri di tengah. Entri yang kuncinya tidak cocok lagi dibuang saat sampai di puncak antrean.
