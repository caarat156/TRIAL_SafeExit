SafeExit - Perencana Evakuasi Kebakaran Dinamis Berbasis AI

Team:
Anastasia Eugene Maylinda
amaylinda@student.ciputra.ac.id
Membuat game Gobak Sodor dengan Python dan agen penjaga berbasis Minimax / Alpha-Beta
Angelique Kyra Wahyudi
awahyudi02@student.ciputra.ac.id
Membuat game Gobak Sodor dengan Python dan agen penjaga berbasis Minimax / Alpha-Beta
Filemon Jose Hagen
fjosehagen@student.ciputra.ac.id
Membuat game Connect 4 dengan python dan agen berbasis Minimax / Alpha-Beta


  
Artificial Intelligence
Informatics
2026/2027
Table of Contents
SafeExit - Perencana Evakuasi Kebakaran Dinamis Berbasis AI	1
Table of Contents	2
Bab 1 Introduction	3
1.1 Background	3
1.2 Problem	3
Bab 2 Proposed Approach	4
2.1 Proposed Method	4
2.2 Evaluation Method	5
2.3 Timeline	6
Bab 3 Expected Findings	7
Glossary	8
References	9


Bab 1 Introduction
1.1 Background
Kebakaran di lingkungan universitas pernah terjadi di Surabaya. Pada 22 Oktober 2026, ruang data centre lama di lantai 2 Graha Wiyata, Universitas 17 Agustus 1945 (Untag) Surabaya, terbakar. Tidak ada korban jiwa dan kebakaran terdeteksi oleh sistem peringatan dini yang mengaktifkan alarm gedung (JawaPos.com, 2026). Pada 19 Desember 2021, satu ruang kelas Universitas PGRI Adi Buana Surabaya habis terbakar dan pemadaman terkendala karena gapura kampus terlalu rendah bagi kendaraan pemadam (Suara Surabaya, 2021a). Secara umum, Surabaya mencatat 150 kebakaran pada Januari sampai Agustus 2025, dan 76 di antaranya terjadi pada bangunan (Detik Jatim, 2025). Gedung kampus punya karakter yang menyulitkan evakuasi: penghuninya beragam, setiap tahun ada banyak mahasiswa baru, dan material mudah terbakar seperti kertas banyak tersimpan (Sufianto et al., 2017). UC Tower dibangun setinggi 24 lantai, sehingga jalur turun melalui tangga menjadi bagian penting dari evakuasi. Penelitian evakuasi gedung menghasilkan beberapa pendekatan pemodelan yang masing-masing punya kelebihan dan kekurangan, dan penggabungannya disarankan (Zheng et al., 2009). Automata seluler memodelkan pergerakan kerumunan secara murah pada grid (Burstedde et al., 2001), model berbasis gaya mereproduksi kepanikan dan penyumbatan di pintu (Helbing et al., 2000), dan model optimisasi menghitung rencana evakuasi, meskipun kalibrasi dan implementasinya masih perlu perhatian (Vermuyten et al., 2016). Peta evakuasi cetak, sebaliknya, menunjukkan satu rute tetap per ruangan dan tidak bisa bereaksi pada koridor yang tertutup atau pintu keluar yang padat. Motivasi kami praktis: kami berkuliah di bangunan ini setiap hari, sehingga domainnya kami kenal dan data denahnya tersedia bagi tim.
1.2 Problem
Proyek ini menangani SDG 11: Kota dan Permukiman yang Berkelanjutan, terutama target 11.5 tentang pengurangan jumlah korban jiwa dan orang terdampak akibat bencana (United Nations, 2015). Kebakaran gedung adalah bahaya buatan manusia yang termasuk dalam tujuan keselamatan ini, dan keputusan yang menentukan keselamatan (pintu keluar mana, rute mana, kapan berganti rute) dapat diperbaiki oleh perencana AI. Secara formal, bangunan direpresentasikan sebagai graf grid dengan sejumlah pintu keluar. N penghuni mulai dari sel yang diketahui, dan api muncul di satu sel lalu menyebar secara acak. Di setiap langkah waktu, sistem memilih gerakan berikutnya setiap penghuni agar semuanya keluar secepat mungkin, dengan paparan api atau asap dan kepadatan sekecil mungkin. Tugas sistem adalah mensimulasikan api dan kerumunan, merencanakan dan merencanakan ulang rute, membagi penghuni ke pintu keluar, dan mengukur hasilnya terhadap strategi pembanding. Proyek ini adalah studi simulasi, sistem tidak mengendalikan alarm atau sensor sungguhan dan tidak memodelkan toksisitas asap maupun psikologi manusia secara rinci.

Bab 2 Proposed Approach
2.1 Proposed Method
SafeExit dibangun dari nol dengan Python sebagai simulator grid dengan lima bagian: model bangunan, model api stokastik, agen penghuni dengan perencanaan rute, pengoptimal pembagian pintu keluar, dan pencatat eksperimen. Tidak ada model AI eksternal atau API yang dipakai. SafeExit adalah sistem agen AI berbasis simulasi yang merencanakan rute evakuasi kebakaran untuk bangunan kampus Universitas Ciputra (UC), dari Main Building hingga UC Tower, dan menyusun ulang rute itu ketika api menyebar dan koridor menjadi padat. Dari denah, jumlah dan posisi penghuni, serta titik api, sistem menghitung kemana setiap penghuni harus bergerak, lalu membandingkan hasilnya dengan rencana statis "pintu keluar terdekat".

PEAS
Elemen
Spesifikasi
Performance measure
Waktu evakuasi total, rata-rata waktu evakuasi, persentase penghuni yang keluar, paparan api (langkah-penghuni di sel api atau asap), kepadatan puncak di pintu dan tangga
Environment
Grid berlantai banyak dari data bangunan UC, Main Building hingga UC Tower (dinding, ruangan, koridor, pintu, tangga, pintu keluar), api yang menyebar secara acak, 100 sampai 500 penghuni
Actuators
Bergerak ke salah satu dari 8 sel tetangga atau diam penentuan pintu keluar tiap penghuni, penandaan sel yang tertutup
Sensors
Detektor api dan asap pada sel tertentu, pandangan lokal tiap penghuni (radius r sel), posisi dan kepadatan penghuni yang dilihat pengendali

Properti lingkungan tugas (Russell & Norvig, 2021): partially observable (api diketahui lewat detektor dan pandangan terbatas), multi-agent kooperatif (penghuni berbagi pintu dan koridor), stochastic (api menyebar dengan probabilitas), sequential, dynamic (api dan kerumunan berubah saat agen merencanakan), discrete (sel grid dan langkah waktu), dan known (aturannya simulator kami sendiri). Tipe agennya goal-based agent dengan fungsi biaya bergaya utility: tujuannya pintu keluar, dan biaya jalurnya memuat risiko api dan kepadatan.
Algoritma
Penyebaran api (automata seluler probabilistik). Tiap langkah, sel terbakar menyulut tetangga terbuka dengan probabilitas p, terbakar beberapa langkah lalu padam, dinding menahan api dan sel dekat api dianggap berasap (Alexandridis et al., 2008).
Pergerakan penghuni. Satu sel maksimal satu penghuni, rebutan sel diselesaikan acak (Burstedde et al., 2001). Tangga butuh dua langkah.
A* dengan biaya risiko. Memperluas simpul dengan f(n) = g(n) + h(n) terendah (Hart et al., 1968), h adalah jarak oktil ke pintu keluar terdekat, admissible karena penalti tidak negatif.
D* Lite. Saat sel terbakar atau koridor padat, hanya state terdampak yang diperbarui, tanpa mencari ulang dari awal (Koenig & Likhachev, 2002).
Algoritma genetika untuk pembagian pintu. Penghuni dikelompokkan per ruangan, kromosom berisi pintu keluar tiap kelompok, fitness berupa estimasi waktu evakuasi dari model kapasitas aliran ditambah penalti api. Tournament selection, one-point crossover, mutasi,populasi 60, 100 generasi, crossover 0,8, mutasi 0,05 (disetel minggu ke-3). Optimisasi adalah pendekatan mapan untuk evakuasi (Vermuyten et al., 2016).
Biaya langkah dari sel u ke tetangga v:
c(u,v) = d(u,v) +  F(v) +  (v)
d(u,v) bernilai 1 (lurus) atau √2 (diagonal), F(v) penalti api dan asap, ρ(v) kepadatan di sekitar v, α dan β bobot yang disetel.
Skala data. Denah UC dari Main Building sampai UC Tower didigitalkan menjadi grid, lantai tipikal UC Tower didigitalkan sekali lalu dipakai ulang. Skala dinaikkan bertahap (Main Building satu lantai dengan 100 penghuni, Main Building penuh dengan 250, seluruh rangkaian hingga UC Tower dengan 500) sambil mengukur waktu dan memori. Satu perencana D* Lite dipakai per kelompok penghuni, dan eksperimen berjalan tanpa grafis secara paralel antar seed. Parameter api adalah asumsi, sehingga diuji sensitivitasnya.
2.2 Evaluation Method
	Lima strategi dibandingkan pada skenario dan seed acak yang sama, sehingga perbandingannya berpasangan.
ID
Strategi
Peran
B1
Pintu terdekat statis: A* sekali di awal, tanpa perencanaan ulang
Baseline yang meniru peta evakuasi cetak
B2
A* diulang dari awal tiap langkah dengan biaya api dan kepadatan
Baseline waktu perencanaan
B3
Agen reaktif: menuju pintu terdekat yang terlihat, jika tidak ada bergerak acak
Baseline reflex sederhana
P1
A* dengan perencanaan ulang D* Lite, biaya api dan kepadatan, pintu terdekat
Metode usulan
P2
P1 ditambah pembagian pintu dengan algoritma genetika
Metode usulan lengkap

Skenario. 10 titik api, 3 jumlah penghuni (100, 250, 500), dan 30 seed acak per kombinasi, sehingga ada 900 run per strategi. Tiap run berhenti saat semua penghuni keluar atau batas waktu tercapai.
Metrik. Waktu evakuasi total dan rata-rata, persentase penghuni yang keluar, paparan api (langkah-penghuni di sel api atau asap), kepadatan puncak di pintu atau tangga, dan waktu perencanaan (detik CPU per run). Hasil dianalisis dengan rata-rata, interval kepercayaan 95%, dan uji Wilcoxon signed-rank berpasangan (taraf 5%).
Target yang diuji (bukan hasil). P2 menurunkan rata-rata waktu evakuasi minimal 15% dan paparan api minimal 30% dibanding B1, P1 memangkas waktu perencanaan minimal 50% dibanding B2 dengan biaya jalur setara.
Verifikasi. Unit test memastikan dinding menahan api, A* sama dengan Dijkstra pada grid kecil, dan D* Lite sama dengan A* baru setelah perubahan yang sama. Uji sensitivitas memvariasikan p, α, β, dan jumlah pintu tertutup.
2.3 Timeline
Waktu
Tugas
PIC
16 Des 2026
Pengumpulan Proposal ALP
Semua anggota
19-25 Des 2026
Digitalisasi denah ke grid, repository
Jose
Model api dan unit test
Angel
Pergerakan penghuni, baseline B1 dan B3, pencatat metrik
Anastasia
26 Des 2026 - 1 Jan 2027
D* Lite
Jose
A* dan baseline B2, mulai algoritma genetika (P2)
Angel
Kelompok penghuni, kapasitas aliran, mulai visualisasi
Anastasia
2-8 Jan 2027
Uji sensitivitas, mulai analisis statistik dan grafik
Jose
Menyelesaikan algoritma genetika, penyetelan α, β, dan parameter api, eksperimen penuh
Angel
Menyelesaikan visualisasi, skenario demo
Anastasia
9-12 Jan 2027
Perbaikan kode bersama
Semua anggota


Bab 3 Expected Findings
Pada akhir semester, SafeExit berupa aplikasi Python yang dapat dijalankan: menerima bangunan dan skenario kebakaran, lalu mengeluarkan rencana evakuasi beserta perbandingan lima strategi, dengan antarmuka berupa panel parameter dan animasi grid.
Masukan
Denah grid (CSV atau JSON) tiap lantai berisi dinding, ruangan, koridor, pintu, tangga, dan pintu keluar, dibuat dari data bangunan UC (Main Building hingga UC Tower).
Jumlah dan posisi awal penghuni, sel titik api, strategi (B1, B2, B3, P1, atau P2), parameter (probabilitas api, α, β), serta seed dan jumlah run.
Keluaran
Animasi grid yang menampilkan api, asap, penghuni, dan rute saat ini.
Tabel rencana evakuasi: pintu keluar tiap ruangan dan estimasi waktu evakuasinya.
Laporan metrik dan grafik perbandingan B1, B2, B3, P1, dan P2 (waktu evakuasi, penghuni yang keluar, paparan api, kepadatan puncak, waktu perencanaan).
Contoh skenario. Pengguna memuat data Main Building hingga UC Tower, menaruh 250 penghuni, menyalakan api di koridor lantai dasar dekat tangga utama, dan memilih P2. Animasi menunjukkan penghuni lantai atas dialihkan ke tangga yang jauh dari api, dan laporan membandingkan jumlah penghuni yang keluar serta paparan apinya dengan B1.
Yang kami harapkan. Hipotesis yang akan diuji:
P1 dan P2 mengeluarkan lebih banyak penghuni dengan paparan api lebih sedikit daripada B1, terutama saat api menutup pintu terdekat, keuntungannya kecil jika api jauh dari pintu keluar.
D* Lite merencanakan lebih cepat daripada A* yang diulang tiap langkah, dan selisihnya membesar seiring ukuran bangunan.
Algoritma genetika mengurangi kepadatan di pintu tersibuk, terutama pada 500 penghuni.
Batasan dan di luar cakupan. SafeExit adalah studi simulasi pada Main Building hingga UC Tower (evakuasi lewat tangga, tanpa lift). AI kami tidak:
mengendalikan alarm, sensor, atau pintu nyata, dan tidak menggantikan prosedur evakuasi resmi,
memodelkan fisika kebakaran rinci (suhu, aliran asap, toksisitas) atau perilaku manusia (panik, mobilitas berbeda), api dan penghuni mengikuti aturan sederhana dengan parameter asumsi,
belajar dari data (tanpa machine learning) atau langsung berlaku untuk bangunan lain tanpa denah baru,
diuji pada evakuasi nyata atau pengguna sungguhan.
Hasilnya berlaku untuk skenario simulasi, bukan jaminan keselamatan bangunan sebenarnya.
Glossary
Istilah
Arti
SDG
Sustainable Development Goals, tujuan pembangunan berkelanjutan PBB
PEAS
Performance, Environment, Actuators, Sensors: kerangka spesifikasi agen
Agen
Entitas yang mempersepsi lingkungan lewat sensor dan bertindak lewat aktuator
Grid
Peta bangunan berupa kotak-kotak sel, tiap sel berstatus terbuka, dinding, pintu, tangga, atau pintu keluar
Automata seluler
Model yang memperbarui tiap sel berdasarkan status tetangganya menurut aturan sederhana
A*
Algoritma pencarian jalur dengan f(n) = g(n) + h(n)
Heuristik admissible
Heuristik yang tidak pernah melebihi biaya sebenarnya, sehingga A* optimal
Jarak oktil
Jarak pada grid dengan gerak 8 arah: lurus berbiaya 1 dan diagonal √2
D* Lite
Algoritma perencanaan ulang inkremental yang hanya memperbarui state yang terdampak perubahan
Algoritma genetika
Optimisasi berbasis populasi dengan seleksi, crossover, dan mutasi
Fitness
Nilai mutu sebuah solusi (kromosom) pada algoritma genetika
Baseline
Strategi pembanding untuk menilai metode usulan
Seed
Nilai awal pembangkit bilangan acak agar eksperimen dapat diulang
Uji Wilcoxon signed-rank
Uji statistik nonparametrik untuk data berpasangan
Paparan api
Jumlah langkah-penghuni di sel api atau asap



References
Alexandridis, A., Vakalis, D., Siettos, C. I., & Bafas, G. V. (2008). A cellular automata model for forest fire spread prediction: The case of the wildfire that swept through Spetses Island in 1990. Applied Mathematics and Computation, 204(1), 191-201. https://doi.org/10.1016/j.amc.2008.06.046
Burstedde, C., Klauck, K., Schadschneider, A., & Zittartz, J. (2001). Simulation of pedestrian dynamics using a two-dimensional cellular automaton. Physica A: Statistical Mechanics and its Applications, 295(3-4), 507-525. https://doi.org/10.1016/S0378-4371(01)00141-8
Detik Jatim. (2025, 14 September). 150 kebakaran terjadi di Surabaya sepanjang Januari-Agustus 2025. https://www.detik.com/jatim/berita/d-8111052/150-kebakaran-terjadi-di-surabaya-sepanjang-januari-agustus-2025
Hart, P. E., Nilsson, N. J., & Raphael, B. (1968). A formal basis for the heuristic determination of minimum cost paths. IEEE Transactions on Systems Science and Cybernetics, 4(2), 100-107. https://doi.org/10.1109/TSSC.1968.300136
Helbing, D., Farkas, I., & Vicsek, T. (2000). Simulating dynamical features of escape panic. Nature, 407(6803), 487-490. https://doi.org/10.1038/35035023
JawaPos.com. (2026, 22 Oktober). Ruang data centre Untag Surabaya kebakaran, data penting dipastikan aman. https://jawapos.com/surabaya-raya/2610220252/ruang-data-centre-untag-surabaya-kebakaran-data-penting-dipastikan-aman
Koenig, S., & Likhachev, M. (2002). D* Lite. Proceedings of the Eighteenth National Conference on Artificial Intelligence (AAAI-02), 476-483.
Russell, S., & Norvig, P. (2021). Artificial intelligence: A modern approach (4th ed.). Pearson.
Suara Surabaya. (2021a, 19 Desember). Pemadam kesulitan mengakses lokasi Unipa Surabaya yang terbakar karena gapura terlalu rendah. https://www.suarasurabaya.net/kelanakota/2021/pemadam-kesulitan-mengakses-lokasi-unipa-surabaya-yang-terbakar-karena-gapura-terlalu-rendah/
Sufianto, H., Nugroho, A. M., & Aditama, S. (2017). Perilaku tanggap kebakaran pada bangunan kampus: Studi kasus Kampus Universitas Brawijaya, Malang. Jurnal Koridor, 8(1). https://garuda.kemdiktisaintek.go.id/documents/detail/1799711
United Nations. (2015). Transforming our world: The 2030 Agenda for Sustainable Development (A/RES/70/1). https://sdgs.un.org/2030agenda
Vermuyten, H., Beliën, J., De Boeck, L., Reniers, G., & Wauters, T. (2016). A review of optimisation models for pedestrian evacuation and design problems. Safety Science, 87, 167-178. https://doi.org/10.1016/j.ssci.2016.04.001
Zheng, X., Zhong, T., & Liu, M. (2009). Modeling crowd evacuation of a building based on seven methodological approaches. Building and Environment, 44(3), 437-445. https://doi.org/10.1016/j.buildenv.2008.04.002

