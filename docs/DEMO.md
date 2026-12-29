# Skenario demo

Skenario ini mengikuti "Contoh skenario" di Bab 3 proposal: 250 penghuni, api di koridor lantai dasar dekat tangga utama, strategi P2, lalu dibandingkan dengan B1.

Semua angka di sini berasal dari kode di `main` per 29 Desember 2026 (commit `d2561b0`). Ini **hasil satu skenario untuk demo, bukan hasil evaluasi 4.500 run**. Jangan dipakai untuk menyimpulkan apakah target proposal tercapai.

## Yang disesuaikan dari proposal

| Proposal | Yang dijalankan | Alasan |
| --- | --- | --- |
| Main Building hingga UC Tower sebagai satu rangkaian | Main Building sebagai skenario utama, UC Tower dijalankan terpisah | Kedua gedung adalah dua graf terpisah di kode (A4). Orang tidak bisa berpindah gedung. |
| Semua lantai | Lantai 1 dan 4 di Main Building, Lantai 1 dan 14 di UC Tower | Hanya empat lantai ini yang sudah didigitalkan (A1). |
| 250 penghuni di seluruh rangkaian | 250 penghuni di gedung yang terbakar | Tiap run hanya mencakup satu gedung. |
| "Tangga utama" | Tangga tengah, titik api `F01` di Lantai 1 baris 15 kolom 60 | Tangga ini turun ke lobi. Tiga tangga lain langsung ke luar gedung. |

## Cara menjalankan

1. `streamlit run streamlit_app.py`
2. Di panel kiri: Gedung **Main Building**, Strategi **B1**, Jumlah penghuni **250**, Titik api evaluasi **F01**. Biarkan seed di **1** dan parameter lain di nilai awal.
3. Tekan **Jalankan simulasi**, lalu pilih **Lantai 4** di atas denah. Animasi langsung berputar. Tekan **Jeda** dan geser ke detik 6.
4. Ganti strategi ke **P2** dan ulangi.

B1 selesai dihitung sekitar 2 detik. P2 butuh sekitar 45 detik di komputer uji kami, jadi hitung sebelum giliran presentasi atau pakai waktu itu untuk menjelaskan GA. Hindari tab **Perbandingan strategi** dengan 250 orang saat tampil langsung, karena kelima strategi dihitung berurutan.

Lewat CLI (macOS/Linux; untuk Windows lihat README):

```bash
PYTHONPATH=src python -m safeexit.cli --building main_building --floor gl_lt01 --fire 15 60 --occupants 250 --seed 1 --strategy B1
PYTHONPATH=src python -m safeexit.cli --building main_building --floor gl_lt01 --fire 15 60 --occupants 250 --seed 1 --strategy P2
```

## Yang terjadi di Main Building

| | B1 | P2 |
| --- | ---: | ---: |
| Penghuni keluar | 250 dari 250 | 250 dari 250 |
| Paparan api dan asap (langkah-penghuni) | 196 | **27** |
| Waktu sampai semua keluar | 129 detik | **120 detik** |
| Waktu keluar rata-rata | **45,7 detik** | 46,2 detik |
| Kepadatan puncak | **0,56** | 0,67 |
| Waktu perencanaan | **0,4 detik CPU** | sekitar 40 detik CPU |

**Penghuni lantai atas memang dialihkan, seperti cerita di proposal.** Ada 145 orang di Lantai 4:

| Tangga yang dipakai | B1 | P2 |
| --- | ---: | ---: |
| Tengah (dekat api) | 34 | **0** |
| Barat | 49 | 52 |
| Timur | 32 | 51 |
| Selatan | 30 | 42 |

![Rute Lantai 4 pada detik 6, B1 di atas dan P2 di bawah. Lingkaran menandai tangga tengah.](screenshots/demo_tangga_b1_p2.png)

Pada P2, 30 orang berencana lewat tangga tengah di detik 1, tinggal 9 di detik 2, dan tidak ada lagi sejak detik 6. Api mencapai kaki tangga tengah pada detik 26.

Pengalihan ini memang disebabkan api. Saat orang yang sama disimulasikan dengan api kecil yang tidak menyebar di ruang kelas ujung barat (baris 22, kolom 8), P2 mengirim 38 orang lewat tangga tengah.

## Yang harus dikatakan dengan jujur

- **Jumlah orang yang keluar sama.** Proposal membandingkan jumlah itu, tetapi di skenario ini keduanya 100%. Perbedaannya ada di paparan.
- **P2 tidak lebih cepat secara rata-rata.** Lantai 4 kehilangan satu dari empat tangga, sehingga antrean di tiga tangga lain bertambah. P2 menukar sedikit waktu dengan paparan yang jauh lebih kecil.
- **Pengalihan ini sudah dilakukan P1.** P1 mendapat 120 detik, rata-rata 46,2 detik, dan paparan 25. GA hampir tidak menambah apa-apa di sini.
- **B1 di model kami tidak mencederai siapa pun.** Orang hanya menunggu di dekat api, dan itu tercatat sebagai paparan (A22, A40).

### Apakah seed 1 kebetulan?

Kami mengulang dengan 10 seed lain (101 sampai 110), yang tidak dipakai evaluasi utama.

| | Rata-rata B1 | Rata-rata P2 | P2 lebih rendah di |
| --- | ---: | ---: | ---: |
| Paparan | 238,6 | 13,0 | 10 dari 10 seed |
| Waktu sampai semua keluar | 148,5 detik | 123,6 detik | 9 dari 10 seed |
| Waktu keluar rata-rata | 48,5 detik | 47,0 detik | 6 dari 10 seed |

Pada P2, orang yang lewat tangga tengah berkisar 0 sampai 4 per seed, sedangkan pada B1 24 sampai 47. Jadi pengalihannya konsisten, tetapi tidak selalu tepat nol seperti pada seed 1.

## UC Tower

Di UC Tower cerita proposal **tidak bisa ditunjukkan**. Kaki kedua tangga kebakaran di Lantai 1 berada di ruang tertutup yang pintunya langsung ke luar gedung. Api di koridor Lantai 1 tidak bisa masuk ke sana, jadi tidak ada alasan menghindari salah satu tangga karena api.

Kami tetap menjalankannya dengan 250 orang dan api di koridor toilet, sel koridor di dekat tangga timur (Lantai 1, baris 32, kolom 41, seed 1):

| | B1 | P2 |
| --- | ---: | ---: |
| Penghuni keluar | 250 dari 250 | 250 dari 250 |
| Paparan | 204 | 17 |
| Waktu sampai semua keluar | 151 detik | 145 detik |
| Waktu keluar rata-rata | 49,1 detik | 44,6 detik |
| Orang Lantai 14 lewat tangga timur / barat | 59 / 40 | 43 / 56 |

Perpindahan tangga di sini membagi antrean, bukan menghindari api.

## Pertanyaan yang mungkin muncul saat demo

**Bagaimana orang di Lantai 4 tahu ada api di Lantai 1?**
Sistem menggabungkan detektor dan pandangan semua penghuni, lalu memberi arahan ke setiap orang (`perception.py`). Asumsinya, arahan itu sampai ke semua orang seketika.

**Kenapa P2 sudah menghindari tangga tengah sebelum tangganya terbakar?**
Orang yang turun lewat sana harus melewati lobi yang berasap atau terbakar. Biaya itu sudah masuk ke jalur dari Lantai 4, karena rute dihitung sampai pintu keluar, bukan hanya sampai tangga.
