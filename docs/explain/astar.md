# A* dengan biaya risiko

Kode: `src/safeexit/algorithms/cost.py` dan `src/safeexit/algorithms/astar.py`

## Apa itu

A* mencari jalur termurah dari satu titik ke tujuan. Setiap sel yang ditemukan diberi nilai

`f(n) = g(n) + h(n)`

- `g(n)`: biaya jalur terbaik yang sudah ditemukan dari titik awal ke `n`.
- `h(n)`: perkiraan sisa biaya dari `n` ke tujuan.

Sel dengan `f` terkecil selalu diperiksa lebih dulu. Karena `h` mengarah ke tujuan, A* memeriksa lebih sedikit sel daripada Dijkstra, yang hanya memakai `g`.

## Kenapa dipakai di SafeExit

- Bangunan adalah graf grid dengan biaya tidak negatif, dan A* menjamin jalur termurah di sana.
- Biaya bisa memuat risiko, sehingga jalur "terbaik" bukan sekadar jalur terpendek.
- A* menjadi dasar B1 (sekali di awal) dan B2 (diulang tiap detik), sekaligus pembanding kebenaran D* Lite di P1.

## Fungsi biaya

`c(u, v) = d(u, v) + alpha * F(v) + beta * rho(v)` (`RiskCost`)

| Bagian | Arti | Nilai default |
| --- | --- | --- |
| `d(u, v)` | Jarak: 1 lurus, 1,41 diagonal, 2 per lantai di tangga | tetap |
| `F(v)` | Penalti bahaya di sel tujuan | asap 5, api tak hingga |
| `rho(v)` | Orang di `v` dan tetangganya, dibagi 9 | 0 sampai 1 |
| `alpha`, `beta` | Bobot bahaya dan kepadatan | 1 dan 2 |

Dengan nilai default, satu sel berasap setara dengan berjalan 5 meter lebih jauh. `RiskCost.update` dipanggil tiap detik dan mengembalikan daftar sel yang biayanya berubah. Daftar itulah yang dibutuhkan D* Lite.

## Heuristik oktil

Di grid 8 arah tanpa rintangan, jarak terpendek antara dua sel adalah langkah diagonal sebanyak mungkin, sisanya lurus:

`h = (panjang - pendek) + 1,41 * pendek`

dengan `pendek` dan `panjang` adalah selisih baris dan kolom yang lebih kecil dan lebih besar. Jika ada beberapa `EXIT`, diambil jarak ke yang terdekat.

Heuristik ini **admissible**, artinya tidak pernah melebihi biaya sebenarnya, karena dinding hanya bisa memperpanjang jalur dan semua penalti tidak negatif. Heuristik ini juga **konsisten**: satu langkah tidak pernah menurunkan `h` lebih besar daripada biaya langkah itu. Karena konsisten, sel yang sudah masuk `closed` tidak perlu diperiksa lagi.

Tangga butuh perhatian khusus. `octile_distance` mengabaikan nomor lantai, jadi biaya tangga harus setidaknya sama dengan jarak oktil kedua ujungnya di denah. `stair_steps` menolak denah yang melanggar syarat ini.

## Contoh 5x5

Orang mulai di `S` (2,0), pintu keluar `E` (2,4), dinding di (2,2).

```text
. . . . .
. . . . .
S . # . E
. . . . .
. . . . .
```

### Tanpa api

| Urutan | Sel diperiksa | g | h | f |
| ---: | --- | ---: | ---: | ---: |
| 1 | (2,0) | 0 | 4,00 | 4,00 |
| 2 | (2,1) | 1,00 | 3,00 | 4,00 |
| 3 | (1,1) | 1,41 | 3,41 | 4,83 |
| 4 | (1,2) | 2,41 | 2,41 | 4,83 |
| 5 | (1,3) | 3,41 | 1,41 | 4,83 |

Sel berikutnya yang diambil adalah `E` dengan `f = 4,83`, jadi pencarian selesai.

- Langkah 2 mencoba jalan lurus dulu, tetapi (2,2) adalah dinding.
- Dari (2,1) tidak boleh langsung melangkah diagonal ke (1,2), karena langkah itu memotong sudut dinding (2,2). Karena itu jalurnya lewat (1,1).
- Jalur: (2,0), (1,1), (1,2), (1,3), (2,4). Biayanya dua diagonal dan dua lurus: 2 x 1,41 + 2 = 4,83.
- A* memeriksa 5 sel. Dijkstra dengan kode kami memeriksa semua 24 sel yang bisa dilalui dan mendapat biaya yang sama. Dijkstra kami memang tidak berhenti di tujuan, karena hanya dipakai sebagai pembanding di tes.

### Dengan asap di (1,2)

Lewat atas sekarang berbiaya 4,83 + 5 = 9,83. A* memilih lewat bawah: (2,0), (3,1), (3,2), (3,3), (2,4), tetap 4,83, setelah memeriksa 6 sel.

### Asap di (1,2) dan api di (3,2)

Jalur bawah lewat (3,2) tidak bisa dipakai. Jalur atas lewat asap berbiaya 9,83. A* memutar lewat (0,2): (2,0), (1,1), (0,2), (1,3), (2,4), dengan biaya 4 x 1,41 = 5,66. Memutar lebih murah daripada menembus asap.

## Bagian kode yang perlu bisa dijelaskan

- **`heapq`** menyimpan pasangan `(f, sel)`. Jika `f` sama, sel dengan baris lalu kolom lebih kecil diambil lebih dulu, sehingga hasilnya selalu sama. Itulah sebabnya jalur atas dipilih pada contoh pertama.
- **`if cell in closed: continue`**. Saat menemukan jalur lebih murah ke sebuah sel, kami menambah entri baru dan membiarkan yang lama. Entri lama dibuang di baris ini.
- **`parent`** mencatat dari mana tiap sel dicapai. `_build_path` berjalan mundur dari tujuan lalu membalik urutannya.
- **`known_h`** menyimpan nilai heuristik antarpencarian. Isinya jarak ke pintu yang tidak berubah oleh api, jadi hasil pencarian tetap sama.

## Lima pertanyaan yang mungkin ditanyakan dosen

**1. Kenapa jarak oktil, bukan Manhattan atau Euclid?**
Manhattan menganggap langkah diagonal berbiaya 2, padahal 1,41, sehingga bisa melebihi biaya sebenarnya dan A* tidak lagi dijamin optimal. Euclid tetap admissible, tetapi nilainya lebih kecil atau sama dengan oktil, sehingga lebih banyak sel yang diperiksa. Oktil tepat sama dengan jarak sebenarnya di grid 8 arah yang kosong.

**2. Apakah A* tetap optimal setelah ada biaya api dan kepadatan?**
Ya, terhadap fungsi biaya kami. Penalti hanya menambah biaya, sehingga `h` tetap tidak melebihi biaya sebenarnya. Optimal di sini berarti biaya `c` terkecil saat itu untuk satu orang, bukan waktu evakuasi terkecil untuk semua orang.

**3. Apa yang terjadi jika `alpha` negatif?**
Biaya bisa lebih kecil dari jarak, `h` tidak lagi admissible, dan jaminan A* hilang. CLI menolak `alpha` dan `beta` negatif.

**4. Kenapa ada Dijkstra kalau tidak dipakai di simulasi?**
Sebagai pembanding yang lebih sederhana. `test_astar_equals_dijkstra` membandingkan biaya keduanya pada banyak grid acak. Jika heuristik atau penanganan `closed` salah, biayanya akan berbeda.

**5. Kenapa kepadatan masuk biaya, bukan dianggap penghalang?**
Kerumunan bergerak, jadi sel yang penuh sekarang bisa kosong saat orang tiba. Biaya tambahan membuat rute ramai kurang menarik tanpa menutupnya. Larangan menempati sel yang sama ditegakkan terpisah di `resolve_moves`.
