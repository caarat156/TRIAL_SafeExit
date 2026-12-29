# Strategi pembanding: B1, B2, dan B3

Kode: `src/safeexit/strategies/b1.py`, `b2.py`, `b3.py`

## Apa itu

| | B1: pintu terdekat statis | B2: A* diulang | B3: agen reaktif |
| --- | --- | --- | --- |
| Meniru | Peta evakuasi cetak | Perencana ideal tanpa penghematan | Orang tanpa peta |
| Kapan mencari rute | Sekali di awal | Tiap detik, tiap orang, dari nol | Tiap detik, hanya jika pintu terlihat |
| Biaya yang dipakai | Jarak saja | Jarak, api, asap, kepadatan | Jarak, api |
| Jika api menutup jalan | Menunggu di depannya | Mencari jalan lain | Mencari pintu lain yang terlihat, atau bergerak acak |
| Tipe agen | Rencana tetap | Goal-based dengan biaya risiko | Simple reflex |

## Kenapa dipakai di SafeExit

Tanpa pembanding, angka P1 dan P2 tidak bisa dinilai. Tiap pembanding menjawab satu pertanyaan:

- **B1:** apakah rute yang bisa berubah lebih baik daripada peta di dinding?
- **B2:** apakah D* Lite menghemat waktu hitung dibanding mencari ulang? Fungsi biayanya sama dengan P1, jadi yang dibandingkan adalah cara mencarinya.
- **B3:** seberapa penting mengetahui denah bangunan?

## Cara kerja di kode

**B1.** Saat pertama kali melihat seseorang, `choose_moves` menjalankan A* dengan `RiskCost.distance`, yaitu jarak tanpa penalti. Jalurnya disimpan sebagai kamus "sel sekarang ke sel berikutnya". Selanjutnya B1 hanya membaca kamus itu. Jika sel berikutnya terbakar, orang itu menunggu (A40). Asap tidak menghentikannya.

**B2.** `cost.update` memasukkan api, asap, dan kepadatan terbaru, lalu A* dijalankan dari posisi tiap orang. Orang mengambil sel kedua pada jalurnya (`path[1]`). Yang disimpan antar detik hanya nilai heuristik, yaitu jarak ke pintu yang memang tidak pernah berubah.

**B3.** Graf B3 dipotong per lantai, karena orang hanya melihat lantainya sendiri. Lalu ada tiga kemungkinan:

1. Orang berada di sel tangga di lantai tanpa `EXIT`: turun.
2. Ada `EXIT`, atau tangga di lantai tanpa `EXIT`, dalam radius 5 langkah: menuju yang terdekat.
3. Selain itu: melangkah ke tetangga acak yang tidak terbakar.

B3 tidak punya ingatan, sehingga bisa mondar-mandir di tempat yang sama.

## Contoh 5x5

Lorong cincin yang sama dengan contoh D* Lite. Orang mulai di (0,1), pintu keluar di (4,2), dan api sudah menyala di (2,0). Supaya mudah diikuti, api tidak menyebar (`p_fire = 0`) dan padam setelah 30 detik.

```text
. P . . .
. # # # .
F # # # .
. # # # .
. . E . .
```

| Detik | B1 | B2 | B3 (seed 0) |
| ---: | --- | --- | --- |
| 1 | (0,0) | (0,2) | (0,2) |
| 2 | (1,0) | (0,3) | (0,1) |
| 3 | menunggu di (1,0) | (0,4) | (0,0) |
| 4 | menunggu di (1,0) | (1,4) | (0,1) |
| 5 | menunggu di (1,0) | (2,4) | (0,2) |
| 9 | menunggu di (1,0) | (4,2), **keluar** | (0,2) |
| 30 | (2,0), api baru padam | | (0,3) |
| 34 | (4,2), **keluar** | | (3,4) |
| 37 | | | (4,2), **keluar** |
| **Paparan** | **29** | **0** | **9** |

- **B1** memilih sisi kiri karena jaraknya 7, sedangkan sisi kanan 9. Ia tidak pernah mempertimbangkan sisi kanan lagi, dan menunggu di sel berasap sampai api padam.
- **B2** tahu (2,0) terbakar sejak detik pertama dan langsung mengambil sisi kanan. P1 memberi jalur yang sama di contoh ini.
- **B3** baru bergerak terarah setelah pintu masuk radius pandangnya. Hasilnya bergantung pada seed.

## Lima pertanyaan yang mungkin ditanyakan dosen

**1. Apakah B1 sengaja dibuat lemah?**
Tidak. B1 memakai A* yang optimal menurut jarak, dan orangnya tidak pernah berjalan menembus api. Yang hilang hanya kemampuan mengubah rute, sesuai definisi di proposal. Jika api jauh dari rutenya, B1 bisa sama cepat atau lebih cepat daripada P1, karena ia tidak memutar untuk menghindari asap dan kerumunan.

**2. Kenapa B1 menunggu, bukan berbalik?**
Berbalik berarti memilih rute baru, dan itu sudah perencanaan ulang. Proposal mendefinisikan B1 "tanpa perencanaan ulang". Menunggu adalah asumsi kami (A40) dan membuat paparannya naik.

**3. B2 dan P1 memakai biaya yang sama. Kenapa hasil evakuasinya bisa sedikit berbeda?**
Sering ada beberapa jalur dengan biaya persis sama. B2 mencari maju dan P1 mencari mundur, jadi pilihan di antara jalur seri itu bisa berbeda. Perbedaan kecil di awal lalu mengubah antrean dan kepadatan. Biaya jalurnya sendiri sama, dan itu yang diuji.

**4. Kenapa B3 boleh turun tangga? Bukankah ia hanya mencari pintu?**
Di lantai atas tidak ada `EXIT`, jadi tanpa aturan ini B3 hanya berputar acak dan tidak bisa dibandingkan. Di lantai yang punya `EXIT`, B3 tidak pernah naik tangga (A35).

**5. Kenapa tidak membandingkan dengan Dijkstra atau BFS?**
Dijkstra memberi biaya jalur yang sama dengan A*, jadi hasil evakuasinya setara dan yang berbeda hanya waktu hitung. BFS mengabaikan biaya diagonal, asap, dan kepadatan. Lima strategi ini dipilih karena masing-masing menguji satu ide yang berbeda.
