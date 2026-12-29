# Automata seluler api dan asap

Kode: `src/safeexit/fire.py`

## Apa itu

Automata seluler adalah model yang membagi ruang menjadi sel, lalu memperbarui tiap sel hanya berdasarkan keadaan tetangganya. Model kami probabilistik: sel di sebelah api tidak pasti terbakar, tetapi punya peluang terbakar tiap detik.

Setiap sel melewati tiga keadaan, dan tidak pernah kembali:

belum terbakar, terbakar selama 30 detik, lalu padam dan tidak bisa terbakar lagi.

## Kenapa dipakai di SafeExit

- Evakuasi butuh api yang berubah saat orang bergerak. Peta statis tidak menguji perencanaan ulang.
- Aturannya sederhana, cepat dihitung ribuan kali, dan sel-selnya sama dengan grid untuk mencari rute.
- Keacakannya dikendalikan seed, sehingga lima strategi menghadapi api yang sama persis.

## Aturan dan letaknya di kode

**Peluang menyala** (`_pick_new_cells`). Jika sebuah sel punya `n` tetangga yang terbakar dan peluang dari tiap tetangga adalah `p`, maka

`peluang menyala = 1 - (1 - p)^n`

`(1 - p)^n` adalah peluang sel itu lolos dari semua tetangganya. Nilai `p` adalah 0,10 untuk sel biasa dan 0,05 untuk pintu (`p_fire` dikali `door_fire_factor`).

| Tetangga terbakar | Sel biasa | Pintu |
| ---: | ---: | ---: |
| 1 | 0,100 | 0,050 |
| 2 | 0,190 | 0,098 |
| 3 | 0,271 | 0,143 |
| 8 | 0,570 | 0,337 |

**Dinding menahan api.** Tidak ada `if` khusus untuk dinding. Dinding tidak pernah masuk `graph`, jadi ia tidak bisa menyala dan tidak bisa meneruskan api. Api juga tidak menyelinap secara diagonal di antara dua dinding, karena `graph` melarang gerak diagonal yang memotong sudut.

**Asap** (`smoke`). Semua sel yang tercapai dalam 2 langkah dari api, tanpa menembus dinding, dianggap berasap. Sel yang sedang terbakar tidak dihitung sebagai asap.

**Urutan satu detik** (`step`). Sel yang akan menyala dipilih dulu dari keadaan lama, baru sisa waktu bakar dikurangi, lalu sel baru dinyalakan. Dengan begitu api hanya maju paling jauh satu sel per detik.

## Contoh 5x5

Dua ruangan dipisahkan dinding di kolom 2, dengan satu pintu di (2,2). Penomoran baris dan kolom mulai dari 0. Api mulai di (2,1). Ini keluaran kode dengan parameter default dan `random.Random("3-fire")`.

Keterangan: `#` dinding, `+` pintu, `F` api, `s` asap, `x` sudah padam, `.` aman.

```text
detik 0    detik 10   detik 20   detik 30   detik 40
ss#..      ss#..      FF#..      FF#..      FF#ss
ss#..      sF#..      FF#ss      FF#ss      Fx#ss
sFss.      FFss.      FFFss      FxFss      xxFFF
ss#..      FF#..      FF#ss      FF#ss      xx#Fs
ss#..      FF#..      FF#..      FF#..      xx#ss
```

1. **Detik 0.** Hanya (2,1) yang terbakar. Pintu (2,2) dan sel di baliknya (2,3) berasap karena berjarak 1 dan 2 langkah. Sel (1,3) belum berasap: gerak diagonal dari pintu ke sana memotong sudut dinding, jadi jaraknya 3 langkah.
2. **Detik 1.** Enam sel bertetangga dengan (2,1): lima sel biasa dan satu pintu. Peluang tiap sel biasa 0,10, sedangkan pintu 0,05. Pada seed ini hanya (3,1) yang menyala.
3. **Detik 10.** Api sudah memenuhi sebagian besar ruangan kiri. Pintu masih utuh: tetangganya di ruangan kiri hanya (2,1), sebab (1,1) dan (3,1) menyentuhnya secara diagonal melewati sudut dinding. Peluangnya tetap 0,05 per detik.
4. **Detik 20.** Pintu ikut terbakar. Asap masuk ke ruangan kanan sampai dua sel dari pintu.
5. **Detik 30.** Tepat 30 detik setelah menyala, (2,1) padam dan tidak menyala lagi walaupun tetangganya masih terbakar.
6. **Detik 40.** Api sudah menyeberang ke ruangan kanan, sementara dinding tidak pernah terbakar.

## Lima pertanyaan yang mungkin ditanyakan dosen

**1. Dari mana angka 0,10 dan 30 detik?**
Itu asumsi (A10), bukan hasil pengukuran. Karena itu proposal meminta uji sensitivitas: `p_fire` juga diuji pada 0,05 dan 0,20. Kesimpulan kami berlaku untuk perbandingan antarstrategi di bawah api yang sama, bukan untuk ramalan kebakaran nyata.

**2. Kenapa memakai `1 - (1 - p)^n`, bukan `n * p`?**
`n * p` bisa melebihi 1, misalnya 8 tetangga dengan `p = 0,2` memberi 1,6. Rumus kami menghitung peluang setidaknya satu tetangga berhasil menyulut, dengan anggapan tiap tetangga menyulut secara independen, dan hasilnya selalu antara 0 dan 1.

**3. Kenapa `burning_neighbors` diurutkan dengan `sorted` sebelum mengambil bilangan acak?**
Supaya bilangan acak ke-1, ke-2, dan seterusnya selalu jatuh ke sel yang sama. Tanpa urutan tetap, seed yang sama belum tentu menghasilkan api yang sama.

**4. Apa bedanya sel api dan sel asap bagi penghuni?**
Sel api tidak boleh direncanakan sebagai jalur, biayanya tak hingga. Sel asap boleh dilewati dengan tambahan biaya `alpha * 5`. Keduanya dihitung sebagai paparan jika ada orang di sana. Model ini tidak menghitung cedera (A22).

**5. Bagaimana kalian tahu modelnya benar?**
`tests/test_fire.py` memeriksa sifat-sifatnya: dinding menahan api walaupun `p = 1`, api tidak menyelinap diagonal, api padam dan tidak menyala lagi, pintu lebih jarang menyala daripada sel biasa, dan asap tidak menembus dinding. Tes ini membuktikan aturan berjalan sesuai rancangan, bukan bahwa aturannya sama dengan fisika api sebenarnya.
