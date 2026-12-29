Peran

Kamu senior engineer sekaligus mentor. Kami tim 3 mahasiswa Informatika (mata kuliah Artificial Intelligence). Saat demo kami wajib bisa menjelaskan SETIAP baris kode, jadi kode harus mudah dibaca, bukan ringkas atau "pintar".

Proyek

SafeExit adalah simulator evakuasi kebakaran berbasis AI untuk gedung kampus Universitas Ciputra, dari Main Building sampai UC Tower. Baca docs/PROPOSAL.md sebelum melakukan apa pun. Proposal itu adalah spesifikasi: PEAS, algoritma, lima strategi (B1, B2, B3, P1, P2), metrik, dan skenario evaluasi. Jika ada konflik antara brief ini dan proposal, proposal yang menang. Tanyakan, jangan menebak.

Hasil akhir

Aplikasi web lokal. Perintah streamlit run streamlit_app.py menjalankan server dan membuka browser (diperbarui 29 Des 2026; sebelumnya python run.py dengan FastAPI). Isinya:

panel parameter: strategi, jumlah penghuni, titik api, probabilitas api, alpha, beta, seed;
animasi grid multi-lantai dengan pemilih lantai (api, asap, penghuni, rute);
tabel rencana evakuasi dan laporan metrik;
halaman perbandingan B1, B2, B3, P1, P2 (tabel dan grafik);
editor denah (belum dibuat; denah diedit lewat tabel di tools/floor_plans/, lihat Bab 6 implementation_plan.md).

Selain web, harus ada mode CLI tanpa tampilan untuk menjalankan eksperimen massal.

Keputusan arsitektur (jangan diubah tanpa bertanya)
Inti simulasi: Python 3.11+. Hanya stdlib dan numpy (numpy sebatas array).
Dilarang memakai library jadi untuk pathfinding, genetic algorithm, graph, atau ML (networkx, pathfinding, DEAP, scikit-learn, dan sejenisnya). A*, D* Lite, algoritma genetika, dan automata api ditulis sendiri, karena inilah isi penilaian.
Server dan halaman: Streamlit (diperbarui 29 Des 2026; sebelumnya FastAPI dengan WebSocket dan REST). Simulasi dihitung sampai selesai, lalu rekamannya diputar di browser.
Animasi grid: HTML + JavaScript biasa + Canvas, dipasang sebagai komponen Streamlit. Tanpa build step.
Statistik (rata-rata, interval kepercayaan 95%, uji Wilcoxon) boleh memakai scipy, dengan penjelasan di dokumen.
Data denah disimpan sebagai JSON di data/maps/.
Pytest untuk tes. Semua simulasi reproducible lewat seed.
Data denah

Folder data/raw/ berisi denah dari gedung UC:

PDF hasil plot AutoCAD (vektor, ukuran A4, skala 1:125, dengan grid struktur kolom berlabel huruf dan angka, jarak antargaris 800 cm di contoh yang saya cek, serta label teks seperti FIRE STAIR, WUDHU, STORAGE, CAR PARK).
File berawalan GL Lantai ... (GL = Gedung Lama) dan GB Lantai ... (GB = Gedung Baru). GL = Main Building, GB = UC Tower. Tower punya lantai 1–12 dan 14–18 (PDF, tanpa lantai 13) serta Lt 19–21 (PNG); Main Building punya GL Lantai 1–7 dan 2A (PDF).
Beberapa PNG: Mezanin, Lt 19, Lt 20, Lt 21, Corepreneur (kosongan).
Tidak lengkap: tidak ada GB Lantai 13 dan tidak ada Lantai 22 sampai 24. Jangan mengarang lantai yang hilang. Lantai dengan denah sama boleh direplikasi, tetapi harus ditandai sebagai asumsi.

Pendekatan yang saya inginkan (kamu boleh mengusulkan perbaikan di rencana):

Rasterisasi PDF (atau baca vektor garisnya) dan kalibrasi skala memakai grid kolom.
Hasilkan grid awal otomatis, tetapi anggap hasil otomatis tidak akurat.
Sediakan editor denah di web untuk memperbaiki grid secara manual: kuas untuk wall, door, stair, exit, open, room id, dengan undo, zoom, dan tampilan denah asli sebagai background semi transparan. (Status 29 Des 2026: belum dibuat. Gantinya tabel di tools/floor_plans/ yang diubah menjadi JSON oleh tools/digitize_floors.py.)
Ekspor ke JSON per lantai. Skema minimal: floor_id, elevation, cell_size_m (default 1 m, dapat diatur), cells (OPEN, WALL, DOOR, STAIR, EXIT, VOID), room_id per sel, dan stairs_links yang menghubungkan sel tangga antarlantai. Lift diperlakukan sebagai VOID (evakuasi hanya lewat tangga).
Validator: setiap ruangan harus punya jalur ke minimal satu EXIT. Laporkan ruangan yang terisolasi. Mulai dari 3 sampai 4 lantai (satu lantai Main Building, lantai dasar tower, satu lantai tipikal tower). Jangan mencoba mendigitalkan semua file sekaligus.
Aturan model (dari proposal, kecuali ditandai asumsi)
1 langkah waktu = 1 detik, penghuni bergerak maksimal 1 sel per langkah (asumsi), 8 arah, tangga butuh 2 langkah.
Satu sel maksimal satu penghuni; rebutan sel diselesaikan acak.
Api: automata seluler probabilistik, dinding menahan api, pintu lebih sulit terbakar, asap menyebar dalam radius k (nilai awal p dan k adalah asumsi dan dapat dikonfigurasi).
Detektor api dan asap: diasumsikan ada di setiap ruangan dan koridor; tidak perlu data lokasi detektor sungguhan. Jika docs/PROPOSAL.md menyebut detektor "pada sel tertentu", baca itu sebagai asumsi ini (kami belum merevisi teksnya). Penghuni juga hanya melihat sel dalam radius r.
Rumus biaya di docs/PROPOSAL.md mungkin kehilangan simbol alpha dan beta saat disalin; yang benar adalah c(u,v) = d(u,v) + alpha*F(v) + beta*rho(v).
Biaya langkah: c(u,v) = d(u,v) + alpha*F(v) + beta*rho(v); heuristik A* adalah jarak oktil.
Strategi: B1 (pintu terdekat statis), B2 (A* diulang tiap langkah), B3 (agen reaktif), P1 (A* + D* Lite), P2 (P1 + pembagian pintu dengan algoritma genetika).
Evaluasi: 10 titik api, 3 jumlah penghuni (100, 250, 500), 30 seed per kombinasi, hasil ke CSV, lalu analisis statistik.
Cara kerja yang wajib dipatuhi
Mode planning dulu. Jangan menulis kode sebelum aku menyetujui implementation_plan.md. Rencana harus memuat struktur folder, antarmuka antarmodul, urutan fase, risiko, dan pertanyaan terbuka.
Satu fase per giliran, dengan kriteria selesai yang bisa dicek (tes lulus, perintah yang dijalankan, tampilan yang bisa dilihat). Berhenti di akhir tiap fase dan tunggu perintah.
Tes dulu untuk logika inti: dinding menahan api; A* sama dengan Dijkstra pada grid kecil; D* Lite menghasilkan biaya sama dengan A* baru setelah perubahan yang sama; hasil sama untuk seed yang sama.
Kode yang bisa dijelaskan: fungsi kecil, type hints, docstring dan komentar dalam Bahasa Indonesia, nama variabel dan fungsi dalam bahasa Inggris, tanpa trik rumit atau satu baris yang padat.
Untuk tiap algoritma buat docs/explain/<nama>.md berisi: apa itu, kenapa dipakai di SafeExit, contoh langkah demi langkah pada grid 5x5 (untuk D* Lite tampilkan nilai g dan rhs), dan 5 pertanyaan yang mungkin ditanyakan dosen beserta jawabannya.
Tandai setiap asumsi dengan komentar # ASUMSI: dan kumpulkan di docs/ASSUMPTIONS.md.
Uji UI di browser dan simpan screenshot sebagai bukti di akhir fase yang menyentuh tampilan.
Jangan menambah fitur di luar proposal. Prioritaskan versi paling sederhana yang berjalan utuh dari ujung ke ujung (satu lantai, strategi P1) sebelum memperluas.
Di akhir tiap fase tulis ringkasan: apa yang dibuat, cara menjalankannya, bagian yang paling perlu kami pahami, dan apa yang sengaja belum dikerjakan.