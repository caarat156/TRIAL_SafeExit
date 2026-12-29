# Algoritma genetika dan strategi P2

Kode: `src/safeexit/algorithms/flow_model.py`, `src/safeexit/algorithms/genetic.py`, `src/safeexit/strategies/p2.py`

## Apa itu

Algoritma genetika (GA) mencari solusi yang baik dengan meniru seleksi alam. Banyak calon solusi dibuat, yang lebih baik lebih sering dipilih menjadi induk, lalu digabung dan diubah sedikit secara acak.

| Istilah | Di SafeExit |
| --- | --- |
| Gen | Nomor pintu keluar untuk satu kelompok orang |
| Kromosom | Daftar pintu untuk semua kelompok, misalnya `[0, 0, 3, 1]` |
| Fitness | Perkiraan rata-rata waktu evakuasi ditambah penalti asap. **Makin kecil makin baik** |
| Populasi | 60 kromosom |
| Generasi | 100 kali |

## Kenapa dipakai di SafeExit

P1 memilih pintu terbaik untuk tiap orang sendiri-sendiri. Jika semua orang memilih pintu yang sama, terjadi antrean. P2 membagi orang ke beberapa pintu dengan melihat antrean seluruh gedung.

Mencoba semua kemungkinan tidak mungkin. Pada [skenario demo](../DEMO.md) di Main Building ada 61 kelompok dan 13 pintu, jadi ada 13^61 pembagian. GA menghitung paling banyak sekitar 6.000 di antaranya.

## Model aliran: menghitung fitness

`estimate_evacuation` memperkirakan waktu evakuasi tanpa menjalankan simulasi penuh.

1. Tiap orang punya `Trip`: waktu tempuh tanpa antrean, penalti asap di rutenya, dan daftar titik sempit (pintu, tangga, `EXIT`) beserta waktu tibanya.
2. Titik sempit melayani orang satu per satu. Lebar satu sel berarti 2 detik per orang, lebar dua sel berarti 1 detik per orang.
3. Kejadian diproses dari waktu tiba paling awal memakai `heapq`. Orang yang datang saat titik itu masih sibuk harus menunggu, dan keterlambatannya terbawa ke titik berikutnya.
4. Fitness = jumlah (waktu tempuh + waktu tunggu + penalti asap) dibagi jumlah orang. Orang tanpa jalur dihitung 600 detik.

## Contoh 5x5

Dua pintu keluar masing-masing selebar satu sel: pintu 0 di (4,0) dan pintu 1 di (4,4). Kelompok A berisi 3 orang di kolom 0, kelompok B berisi 3 orang di kolom 1.

```text
.  .  .  .  .
A  B  .  .  .
A  B  .  .  .
A  B  .  .  .
E  .  .  .  E
```

Waktu tempuh tanpa antrean:

| Kelompok | Ke pintu 0 | Ke pintu 1 |
| --- | --- | --- |
| A | 1, 2, 3 | 4, 4, 4 |
| B | 1, 2, 3 | 3, 3, 3 |

Semua orang lebih dekat ke pintu 0, jadi P1 mengirim semuanya ke sana.

**Kromosom `[0, 0]`, sama dengan rencana P1.** Enam orang tiba di pintu 0 pada detik 1, 1, 2, 2, 3, 3. Pintu melayani satu orang per 2 detik, jadi mereka dilayani pada detik 1, 3, 5, 7, 9, 11. Rata-rata: 36 / 6 = **6,0**.

**Kromosom `[0, 1]`.** Kelompok A dilayani di pintu 0 pada detik 1, 3, 5. Kelompok B dilayani di pintu 1 pada detik 3, 5, 7. Rata-rata: 24 / 6 = **4,0**.

| Kromosom | Fitness |
| --- | ---: |
| `[0, 0]` | 6,0 |
| `[0, 1]` | **4,0** |
| `[1, 0]` | 4,5 |
| `[1, 1]` | 8,0 |

GA mengembalikan `[0, 1]`: kelompok B dialihkan ke pintu yang lebih jauh, dan rata-rata semua orang membaik.

## Satu generasi GA

1. **Elitisme.** Kromosom terbaik disalin langsung ke generasi berikutnya.
2. **Tournament selection.** Ambil 3 kromosom acak, pilih yang fitness-nya terkecil. Ulangi untuk induk kedua.
3. **One-point crossover**, peluang 0,8. Contoh dengan titik potong 2: `[0,0,|1,1]` dan `[2,3,|0,2]` menjadi `[0,0,0,2]` dan `[2,3,1,1]`.
4. **Mutasi**, peluang 0,05 per gen. Gen diganti nomor pintu acak.
5. Ulangi sampai ada 60 anak.

Populasi awal berisi rencana pintu terdekat dan 59 variasinya. Karena ada elitisme, hasil GA tidak pernah lebih buruk daripada pembagian pintu terdekat **menurut model aliran**. Di simulasi sebenarnya, jaminan itu tidak berlaku.

## Strategi P2

P2 adalah P1 ditambah daftar pengalihan (`diversions`).

1. **Mengelompokkan orang.** Satu kelompok adalah orang seruangan yang pintu terdekatnya sama. Proposal menyebut kelompok per ruangan; pembagian tambahan ini kami buat karena ruangan besar seperti lobi menjadi lebih lambat jika dipaksa ke satu pintu (A41).
2. **Menghitung `Trip`** untuk tiap orang ke tiap pintu, dengan satu perencana D* Lite per pintu.
3. **Menjalankan GA.** Kelompok yang mendapat pintu selain yang terdekat dicatat sebagai pengalihan. Yang lain tetap memakai rute P1.
4. **Tiap detik**, orang yang dialihkan memakai perencana pintunya selama biayanya tidak melebihi yang disetujui GA. Jika api, asap, atau kerumunan membuatnya lebih mahal, ia kembali ke rute P1 (A44).
5. **GA diulang** hanya saat sebuah pintu keluar tertutup api seluruhnya.
6. Dua orang yang berhadapan di lorong sempit **bertukar tujuan**, supaya tidak saling menghalangi selamanya.

## Lima pertanyaan yang mungkin ditanyakan dosen

**1. Kenapa GA, bukan mencoba semua kemungkinan atau greedy?**
Jumlah kemungkinannya terlalu besar untuk dicoba semua. Greedy memilih pintu terbaik per kelompok, padahal waktu tunggu bergantung pada pilihan kelompok lain. GA menilai pembagian secara utuh. Konsekuensinya, GA tidak menjamin hasil optimal.

**2. Apakah P2 selalu lebih baik daripada P1?**
Tidak. P2 menolong jika pintu keluar terdekat terlalu sempit untuk jumlah orangnya, seperti di `test_p2_is_faster_than_p1_when_the_nearest_exit_is_too_narrow`. Jika hambatannya ada di pintu ruangan atau tangga, memilih pintu keluar lain tidak banyak membantu. Pada skenario demo, P1 dan P2 hampir sama.

**3. Kenapa fitness tidak memakai simulasi penuh?**
Satu simulasi butuh hitungan detik sampai puluhan detik, sedangkan GA perlu menilai ribuan kromosom. Model aliran jauh lebih cepat. Kelemahannya, arus berlawanan arah dan tabrakan di koridor tidak dihitung, sehingga manfaat pengalihan bisa ditaksir terlalu tinggi (A42).

**4. Bagaimana kalian tahu GA bekerja, bukan kebetulan?**
`test_ga_finds_the_best_assignment_on_small_problem` membandingkan hasil GA dengan pembagian terbaik pada masalah kecil yang jawabannya bisa dipastikan. Tes lain memeriksa crossover, mutasi, tournament, dan bahwa seed yang sama memberi hasil sama.

**5. Apa guna mutasi, dan kenapa hanya 0,05?**
Crossover hanya mencampur gen yang sudah ada. Mutasi memunculkan pintu yang belum pernah dicoba, sehingga pencarian tidak terjebak. Jika terlalu besar, kombinasi yang sudah baik ikut rusak dan GA mendekati pencarian acak. Angka 0,05 berasal dari proposal.
