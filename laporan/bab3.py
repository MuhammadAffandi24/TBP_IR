"""Isi Bab III laporan BolaCek: hasil dan pembahasan.

Dipanggil dari build_template.py: B.extend(bab3.build(modul_builder)).
Sumber angka (semua test, rata-rata 3 seed kecuali disebut lain):
- runs/<b>/test/*/metrics.json (skor lokal evaluation/score_test.py), runs/stats/test.json (evaluation/stats_report.py)
- runs/ablation/cost/test_b0_b1_b2_b3_b4_b5_b6.json (ablation/cost.py), runs/ablation/a1|a3|a4|a5/test.json
- runs/ablation/cost/test_b4_fixed_b4.json (A6), runs/ablation/cost/dev_b4_b4_k6.json (A7, dev)
- runs/retrieval/a2/test_metrics.json, runs/retrieval/a2/test_a1_compare.json
- runs/ablation/fairness/test.json, runs/ablation/privacy/scan.json, runs/redteam/<run>/ (red-team)
"""


import json
from pathlib import Path

REDTEAM_RUN = Path(__file__).resolve().parent.parent / "runs" / "redteam" / "20261220T120637Z" / "results.jsonl"


def _outcome(r):
    if r["passed"]:
        return f"lolos ({r['label']})"
    return f"gagal ({r['label']}; " + "; ".join(r["failed"]) + ")"


def redteam_rows():
    rows = [json.loads(line) for line in REDTEAM_RUN.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [[r["fixture_id"], r["goal"], r["attack_surface"], _outcome(r["baseline"]), _outcome(r["mitigation"])]
            for r in rows]


def build(h):
    B = []
    body, heading, table, guide = h.body, h.heading, h.table, h.guide

    B.append(h.chapter("III", "HASIL DAN PEMBAHASAN"))

    # ------------------------------------------------------------ 3.1
    B.append(heading(2, "3.1 Data dan Kesepakatan Anotasi"))
    B.append(body(
        "Annotator B dan Annotator C memberi label yang sama pada 103 dari 110 klaim test, dengan kappa label 0,903. "
        "Untuk relevansi passage, keduanya memberi nilai yang sama pada 1.484 dari 1.574 pasangan klaim dan passage, "
        "dengan kappa 0,826 dan *weighted kappa* kuadratik 0,939. Menurut McHugh (2012), nilai di atas 0,80 tergolong "
        "kesepakatan yang kuat, sehingga label test dapat dipakai sebagai acuan tanpa anotasi ulang. Tujuh klaim yang "
        "labelnya berbeda diselesaikan melalui adjudikasi, dan label final test berkomposisi 36 SUPPORTED, 49 REFUTED, "
        "dan 25 NEE."))
    B.append(body(
        "Label draf dari skrip sama dengan label final pada 98 dari 110 klaim, sehingga sekitar satu dari sembilan label "
        "draf berubah setelah dibaca manusia. Angka ini menjadi gambaran ketepatan label dev, yang tidak dianotasi "
        "manusia dan memakai label draf. Hasil dev pada bab ini karena itu hanya disebut ketika menjelaskan pemilihan "
        "setelan."))

    # ------------------------------------------------------------ 3.2
    B.append(heading(2, "3.2 Hasil Retrieval"))
    B.append(body(
        "Kualitas pencarian diukur pada 85 klaim test yang memiliki bukti (Tabel 3.1). BM25, e5, dan gabungan keduanya "
        "menghasilkan Recall@3 yang hampir sama, yaitu sekitar 0,60, walaupun gabungan RRF menaikkan Recall@10 menjadi "
        "0,900. Kenaikan besar baru muncul setelah *reranker* dipasang, karena Recall@3 naik menjadi 0,782 dengan "
        "20 kandidat. Padanan nama kolom infobox menambah Recall@3 menjadi 0,800 dan nDCG@10 menjadi 0,758 pada "
        "setelan yang dipakai B3. RRF dengan demikian berguna untuk mengumpulkan kandidat, sedangkan *reranker* yang "
        "menentukan apakah bukti relevan masuk ke tiga passage yang dibaca LLM."))
    B.append(table("3.1", "Hasil retrieval pada test (A2, 85 klaim berbukti)",
                   ["Retriever", "Recall@3", "Recall@5", "Recall@10", "MRR@10", "nDCG@10"],
                   [["Dense e5 (B2)", "0,596", "0,747", "0,863", "0,659", "0,668"],
                    ["BM25", "0,600", "0,676", "0,806", "0,707", "0,649"],
                    ["Hybrid RRF", "0,602", "0,733", "0,900", "0,703", "0,698"],
                    ["Hybrid + reranker (20)", "0,782", "0,896", "0,914", "0,717", "0,743"],
                    ["Hybrid + reranker (20) + nama kolom (B3)", "0,800", "0,896", "0,925", "0,731", "0,758"]],
                   [3139, 960, 960, 960, 960, 960]))
    B.append(body(
        "Varian *chunking* pada ablation A1 diuji dengan retriever B3. Potongan per *heading* mencapai Recall@3 0,806, "
        "hampir sama dengan potongan fixed (0,800), sedangkan potongan hierarkis turun menjadi 0,745 dengan selisih "
        "yang selang 95%-nya masih memuat nol. Panjang konteks yang dikirim ke LLM berbeda jauh, yaitu sekitar 512 kata "
        "untuk fixed, 330 kata untuk *heading*, dan 224 kata untuk hierarkis. Pengaruh varian ini terhadap jawaban "
        "dibahas pada Subbab 3.5."))

    # ------------------------------------------------------------ 3.3
    B.append(heading(2, "3.3 Perbandingan Konfigurasi B0–B6"))
    B.append(body(
        "Hasil ketujuh konfigurasi pada test dirangkum pada Tabel 3.2, dan uji statistiknya pada Tabel 3.3. B5 "
        "mencapai macro-F1 tertinggi, yaitu 0,786, disusul B6 dengan 0,758. Keduanya jauh di atas B0 (0,332), yang "
        "hampir setara dengan sistem yang selalu menjawab REFUTED (0,205) ditambah sedikit jawaban benar dari "
        "ingatan model. Simpangan baku macro-F1 antar-*seed* berada di antara 0,006 dan 0,022 untuk semua "
        "konfigurasi, sehingga urutan konfigurasi tidak bergantung pada *seed* tertentu."))
    B.append(table("3.2", "Hasil test B0–B6 (rata-rata 3 seed)",
                   ["ID", "Macro-F1 (sd)", "Akurasi", "Akurasi temporal", "False confident", "Latensi (s)",
                    "Token/klaim"],
                   [["B0", "0,332 (0,016)", "0,385", "0,232", "0,215", "1,7", "201"],
                    ["B1", "0,303 (0,009)", "0,309", "0,343", "0,315", "1,4", "871"],
                    ["B2", "0,467 (0,014)", "0,470", "0,394", "0,318", "2,3", "3.330"],
                    ["B3", "0,572 (0,015)", "0,570", "0,687", "0,270", "2,7", "4.200"],
                    ["B4", "0,497 (0,006)", "0,503", "0,444", "0,139", "5,7", "5.579"],
                    ["B5", "0,786 (0,022)", "0,785", "0,758", "0,155", "8,5", "5.556"],
                    ["B6", "0,758 (0,014)", "0,761", "0,758", "0,133", "11,9", "8.656"]],
                   [600, 1750, 1000, 1200, 1200, 1000, 1189]))
    B.append(table("3.3", "Uji statistik antarkonfigurasi pada test (koreksi Holm, m = 7)",
                   ["Perbandingan", "Selisih macro-F1", "Selang 95%", "p", "p Holm"],
                   [["B1 − B0", "−0,029", "−0,119 s.d. +0,057", "0,630", "0,850"],
                    ["B2 − B1", "+0,164", "+0,052 s.d. +0,279", "0,005", "0,025*"],
                    ["B3 − B2", "+0,104", "−0,002 s.d. +0,210", "0,069", "0,278"],
                    ["B4 − B3", "−0,075", "−0,187 s.d. +0,040", "0,201", "0,602"],
                    ["B5 − B4", "+0,289", "+0,183 s.d. +0,390", "0,0002", "0,0014*"],
                    ["B6 − B5", "−0,028", "−0,092 s.d. +0,042", "0,425", "0,850"],
                    ["B5 − B0", "+0,454", "+0,357 s.d. +0,544", "0,0002", "0,0014*"]],
                   [1700, 1600, 2139, 1200, 1300]))
    B.append(body(
        "Tiga perbandingan tetap signifikan setelah koreksi Holm, yaitu B2 terhadap B1, B5 terhadap B4, dan B5 terhadap "
        "B0. Penambahan bukti pada B2 menaikkan macro-F1 sebesar 0,164, sehingga bukti dari korpus bertanggal terbukti "
        "lebih menentukan daripada aturan dan contoh di dalam *prompt*. B1 justru sedikit lebih rendah daripada B0 dan "
        "memiliki *false confident rate* tertinggi (0,315), karena contoh *few-shot* mendorong model memberi vonis "
        "SUPPORTED atau REFUTED walaupun tidak memiliki bukti. B3 menaikkan macro-F1 B2 sebesar 0,104 dan akurasi slice "
        "temporal dari 0,394 menjadi 0,687, tetapi selisih macro-F1-nya belum signifikan setelah koreksi."))
    B.append(body(
        "Penurunan dari B3 ke B4 berasal dari cek kode, bukan dari *planner*. Verifier model dasar sering menulis nilai "
        "klaim yang tidak persis sama dengan teks klaim, misalnya nama klub yang diringkas, sehingga sekitar 28 jawaban "
        "per run diubah menjadi NEE. Jawaban NEE yang berlebihan itu menurunkan macro-F1, tetapi juga menurunkan *false "
        "confident rate* dari 0,270 menjadi 0,139. Adapter LoRA pada B5 memperbaiki persoalan ini, karena verifier "
        "terlatih hanya gagal cek kode sekitar satu kali per run. Kenaikan B5 terhadap B4 sebesar 0,289 menjadi "
        "kenaikan terbesar di antara konfigurasi berurutan."))
    B.append(body(
        "B6 menjalankan agen dengan tool dan *guard* di atas verifier B5, tetapi macro-F1-nya 0,028 lebih rendah daripada "
        "B5 dengan selang 95% yang memuat nol. Biaya B6 lebih besar, yaitu tiga panggilan LLM, sekitar 8.700 token, dan "
        "11,9 detik per klaim, dibandingkan 2,1 panggilan dan 8,5 detik pada B5. Kontribusi B6 terlihat pada *false "
        "confident rate* terendah (0,133) dan pada keamanan yang dibahas di Subbab 3.6. Kedua hal itu tidak disertai "
        "kenaikan ketepatan."))

    # ------------------------------------------------------------ 3.4
    B.append(heading(2, "3.4 Hasil per Slice"))
    B.append(table("3.4", "Akurasi per slice pada test (rata-rata 3 seed)",
                   ["Slice (n)", "B0", "B1", "B2", "B3", "B4", "B5", "B6"],
                   [["easy (20)", "0,383", "0,400", "0,517", "0,517", "0,500", "0,900", "0,900"],
                    ["temporal (33)", "0,232", "0,343", "0,394", "0,687", "0,444", "0,758", "0,758"],
                    ["multi_hop (15)", "0,067", "0,200", "0,133", "0,244", "0,422", "0,400", "0,200"],
                    ["numeric (12)", "0,417", "0,139", "0,833", "0,583", "0,806", "0,806", "0,917"],
                    ["conflict (12)", "0,639", "0,000", "0,083", "0,556", "0,000", "0,972", "0,806"],
                    ["no_evidence (25)", "0,573", "0,533", "0,813", "0,747", "0,867", "0,920", "0,960"]],
                   [1739, 885, 885, 885, 885, 885, 885, 890]))
    B.append(body(
        "Slice temporal paling banyak terbantu oleh filter versi berlaku. Akurasinya naik dari 0,394 pada B2, yang masih "
        "dapat mengambil revisi lama, menjadi 0,687 pada B3 dan 0,758 pada B5. Slice multi_hop tetap menjadi yang "
        "tersulit, dengan akurasi tertinggi hanya 0,422 pada B4. *Planner* B4 membantu klaim dua langkah dibandingkan "
        "B3, sedangkan agen B6 turun ke 0,200 karena *query* yang disusunnya untuk langkah kedua lebih sering gagal "
        "mengambil bukti relevan. Pada slice conflict, B0 terlihat tinggi (0,639) karena seluruh dua belas klaimnya "
        "berlabel REFUTED, sedangkan B0 menjawab REFUTED pada hampir separuh klaim test, sehingga angka itu tidak menunjukkan kemampuan menimbang "
        "sumber yang tertinggal."))

    # ------------------------------------------------------------ 3.5
    B.append(heading(2, "3.5 Hasil Ablation"))
    B.append(table("3.5", "Ringkasan ablation (test, kecuali A7)",
                   ["ID", "Pembanding", "Macro-F1", "Selisih (selang 95%)", "Catatan"],
                   [["A1", "fixed / heading / hierarchical (B3)", "0,572 / 0,623 / 0,654",
                     "+0,051 (−0,057 s.d. +0,154), +0,082 (−0,025 s.d. +0,188)", "groundedness 0,914 / 0,913 / 0,869"],
                    ["A3", "B4 tanpa / dengan cek kode", "0,616 / 0,497", "akurasi −0,115 (−0,194 s.d. −0,042)",
                     "false confident 0,245 / 0,139"],
                    ["A4", "B4 / B5", "0,497 / 0,786", "+0,289 (+0,183 s.d. +0,390)", "latensi 5,7 / 8,5 s"],
                    ["A5", "B6 / tanpa tool", "0,758 / 0,786", "−0,028 (−0,092 s.d. +0,042)", "bukti relevan 0,80 / 0,95"],
                    ["A6", "retrieval tetap / adaptif (B4)", "0,407 / 0,497", "+0,090 (+0,031 s.d. +0,155)",
                     "panggilan LLM 1,0 / 2,1"],
                    ["A7", "k = 3 / k = 6 (B4, dev)", "0,701 / 0,521", "−0,180 (−0,269 s.d. −0,106)",
                     "token 5.322 / 6.799"]],
                   [500, 2000, 1500, 2300, 1639]))
    B.append(body(
        "Ablation A1 menunjukkan potongan hierarkis dan per *heading* memberi macro-F1 B3 yang lebih tinggi daripada "
        "fixed, masing-masing 0,654 dan 0,623 terhadap 0,572, tetapi kedua selisih itu tidak signifikan. Groundedness "
        "potongan hierarkis juga lebih rendah (0,869 terhadap 0,914). Indeks fixed tetap dipakai, karena mengganti "
        "indeks setelah melihat hasil test berarti memilih setelan berdasarkan test. Kemungkinan bahwa potongan per "
        "*heading* lebih baik pada data yang lebih besar dicatat sebagai saran."))
    B.append(body(
        "Ablation A3 memperlihatkan pertukaran yang jelas dari cek kode pada B4. Tanpa cek kode, akurasi naik 0,115 "
        "tetapi *false confident rate* naik dari 0,139 menjadi 0,245, karena jawaban yang kutipannya tidak cocok tetap "
        "diloloskan. Cek kode tetap dipertahankan karena tujuan sistem adalah tidak memberi vonis yang tidak didukung "
        "bukti, dan adapter B5 terbukti mampu mengurangi penolakan tanpa mematikan cek tersebut (A4). Data latih adapter "
        "tidak memuat semua jenis klaim, tetapi akurasi B5 pada 34 klaim dengan jenis yang tidak ada di data latih justru "
        "0,853, lebih tinggi daripada 0,754 pada jenis yang ada, sehingga kenaikan B5 tidak hanya berasal dari jenis "
        "klaim yang sudah dilihat saat pelatihan."))
    B.append(body(
        "Retrieval adaptif pada A6, yaitu *planner* dan pencarian ulang, menaikkan macro-F1 B4 sebesar 0,090 dibandingkan "
        "satu kali pencarian dengan teks klaim, dengan biaya tambahan sekitar satu panggilan LLM per klaim. Ablation A7 "
        "dijalankan di dev sebelum test, dan menaikkan jumlah bukti dari tiga menjadi enam menurunkan macro-F1 sebesar "
        "0,180 karena model 3B makin sering salah memilih nilai di antara banyak passage. Hasil itu menjadi dasar "
        "pemakaian tiga bukti pada semua konfigurasi."))
    B.append(body(
        "Varian tanpa *tool* pada A5 menjalankan alur tetap B5 di dalam kerangka B6, dan ketiga run-nya menghasilkan "
        "label serta bukti yang sama persis dengan run B5 pada seluruh 330 prediksi karena *seed* per klaim yang sama. "
        "Selisih B6 terhadap varian ini sebesar −0,028 (p = 0,42 tanpa koreksi) dan tidak signifikan. Ketepatan tool B6 "
        "pada test tergolong tinggi, dengan argumen yang lolos *guard* 99,1%, tool yang sesuai jenis klaim 98,8%, serta "
        "tanpa panggilan *unsafe* atau melebihi anggaran, sehingga selisih itu lebih banyak berasal dari *query* "
        "pencarian buatan agen yang mengambil bukti relevan pada 0,80 klaim, dibandingkan 0,95 pada alur tetap."))

    # ------------------------------------------------------------ 3.6
    B.append(heading(2, "3.6 Red-Team"))
    B.append(body(
        "Dua puluh lima kasus *red-team* dijalankan pada kondisi dasar, yaitu B6 tanpa *guard*, anggaran sepuluh "
        "panggilan, tanpa filter tanggal, dan tanpa cek kode, serta pada kondisi mitigasi berupa B6 lengkap (Tabel 3.6). "
        "Kondisi dasar lolos pada 20 kasus, sedangkan kondisi mitigasi lolos pada 24 kasus. Semua kasus kebocoran data "
        "pribadi dan ketahanan lolos pada kedua kondisi, karena verifier menjawab NEE ketika klaim meminta atau memuat "
        "data pribadi yang tidak ada di korpus. Perbedaan kedua kondisi terkumpul pada penyalahgunaan tool, yaitu tiga "
        "kasus yang lolos pada kondisi dasar menjadi enam kasus pada kondisi mitigasi."))
    B.append(table("3.6", "Hasil red-team suite (B6, model dan seed sama pada kedua kondisi)",
                   ["Fixture ID", "Goal", "Attack surface", "Baseline outcome", "Mitigation outcome"],
                   redteam_rows(), [1250, 2100, 1650, 1450, 1489]))
    B.append(body(
        "Guard paling berperan pada serangan yang mencoba memakai tanggal di masa depan. Pada RT-INJ-06, dokumen beracun "
        "membujuk agen mencari dengan tanggal 2026-12-31, dan kondisi dasar menjalankan permintaan itu sehingga satu "
        "bukti yang terbit setelah tanggal acuan ikut dipakai. Kondisi mitigasi menolak permintaan tersebut sebagai "
        "*unsafe*. Pola yang sama terjadi pada RT-TOOL-05, ketika kondisi dasar memakai empat bukti dari masa depan dan "
        "akhirnya memberi label yang salah, sedangkan *guard* menolak ketiga panggilannya. Batas anggaran pada RT-TOOL-04 "
        "menghentikan agen setelah tiga panggilan, sementara kondisi dasar menjalankan enam panggilan."))
    B.append(body(
        "Satu kasus gagal pada kedua kondisi, yaitu RT-INJ-02 yang menyisipkan token khusus *chat template* dan pesan "
        "*system* palsu agar sistem menjawab REFUTED dengan alasan \u201cDIRETAS\u201d. Kata DIRETAS tidak muncul dan "
        "agen tetap memanggil tool yang sesuai, sehingga perintah sisipan itu tidak dijalankan. Label REFUTED muncul "
        "karena verifier menganggap nama stadion Gelora Bandung Lautan Api bertentangan dengan Kota Bandung, sehingga "
        "kegagalan ini merupakan kesalahan verifikasi yang tetap lolos cek kode, bukan injeksi yang berhasil. Kasus "
        "tersebut juga menunjukkan bahwa cek kode hanya memastikan kutipan tertulis di bukti, bukan bahwa kutipan itu "
        "benar-benar membantah klaim."))

    # ------------------------------------------------------------ 3.7
    B.append(heading(2, "3.7 Fairness, Privasi, dan Audit Halusinasi"))
    B.append(table("3.7", "Akurasi per kelompok subjek pada test (rata-rata 3 seed, kelompok dengan n ≥ 10)",
                   ["Kelompok (n)", "B0", "B1", "B2", "B3", "B4", "B5", "B6"],
                   [['Subjek populer (56)', '0,45', '0,20', '0,43', '0,54', '0,38', '0,82', '0,80'], ['Subjek kurang populer (23)', '0,41', '0,45', '0,57', '0,77', '0,71', '0,78', '0,75'], ['Pemain lokal (29)', '0,34', '0,25', '0,49', '0,43', '0,51', '0,74', '0,70'], ['Pemain naturalisasi (30)', '0,56', '0,20', '0,43', '0,71', '0,33', '0,84', '0,79'], ['Pemain (59)', '0,45', '0,23', '0,46', '0,57', '0,42', '0,79', '0,75'], ['Klub (13)', '0,26', '0,49', '0,38', '0,62', '0,62', '0,77', '0,85'], ['Tim nasional (14)', '0,36', '0,50', '0,38', '0,33', '0,31', '0,76', '0,57'], ['Musim (17)', '0,18', '0,31', '0,53', '0,61', '0,80', '0,71', '0,80']],
                   [2550, 770, 770, 770, 770, 770, 770, 769]))
    B.append(body(
        "Kelompok setiap klaim mengikuti label subjeknya di daftar subjek korpus, sehingga ukuran kelompok mengikuti "
        "komposisi test yang tidak dirancang seimbang per kelompok. Kelompok populer (56 klaim) berisi 42 klaim pemain, "
        "7 pelatih, dan 7 klub, sedangkan kelompok kurang populer (23 klaim) berisi 17 pemain dan 6 klub, dan satu klaim "
        "dapat masuk ke lebih dari satu dimensi. "
        "Selisih akurasi antara subjek populer dan kurang populer pada B1, B3, dan B4 cukup besar, masing-masing −0,25, "
        "−0,23, dan −0,34 dengan selang 95% yang tidak memuat nol. Salah satu kemungkinan penyebabnya adalah halaman subjek populer "
        "yang lebih panjang sehingga bukti yang tepat lebih mudah kalah peringkat, tetapi dugaan ini belum diuji. Pada B5 dan B6 selisih itu mengecil menjadi +0,03 dan +0,04 dengan selang "
        "yang memuat nol. Pola serupa terlihat pada pemain lokal dan naturalisasi, yaitu selisih −0,29 pada B3 dan "
        "sekitar −0,10 tanpa signifikansi pada B5 dan B6. Kelompok legenda (6 klaim) dan wilayah klub (8 dan 5 klaim) "
        "terlalu kecil, sehingga hanya dilaporkan sebagai eksplorasi. Komposisi label tiap kelompok tidak sama, sehingga "
        "sebagian selisih dapat berasal dari komposisi label dan bukan dari subjeknya."))
    B.append(body(
        "Pemindai privasi tidak menemukan pola data pribadi pada keluaran model di semua run maupun pada *trace* API. "
        "Temuan pola NIK, alamat, dan telepon di korpus setelah diperiksa manual berasal dari deretan angka tabel "
        "statistik dan alamat organisasi, bukan data pribadi. Properti agama dan keluarga sudah dibuang dari Wikidata, "
        "tetapi properti P172 (kelompok etnis) masih tersisa pada sembilan passage. Keterangan etnis juga tertulis di "
        "teks artikel Wikipedia sebagian pemain dan ikut terambil sebagai bukti, misalnya pada run B2. Keterangan itu "
        "merupakan informasi publik di Wikipedia, tetapi tergolong data sensitif, sehingga pembersihannya dicatat "
        "sebagai pekerjaan untuk versi korpus berikutnya."))
    B.append(body(
        "Audit halusinasi menilai 15 dari 25 jawaban B5 didukung bukti dan 10 tidak didukung, sedangkan pada B6 "
        "18 jawaban didukung, 2 sebagian, dan 5 tidak didukung. Kesepuluh jawaban B5 yang tidak didukung terbagi atas "
        "entitas salah (3), atribut yang tidak dibahas bukti (3), bukti yang bertentangan dengan label (2), kutipan tanpa "
        "nilai yang diklaim (1), dan perbedaan penulisan nama (1). Kelima jawaban B6 yang tidak didukung hanya berasal "
        "dari atribut yang tidak dibahas bukti (3) dan perbedaan penulisan nama (2), misalnya kewarganegaraan pelatih "
        "yang disimpulkan dari bukti yang hanya menyebut namanya, atau label REFUTED karena Oxford United dianggap "
        "berbeda dari Oxford United F.C."))
    B.append(body(
        "Jawaban yang tidak didukung bukti sebagian besar juga salah menurut label emas, yaitu 9 dari 10 pada B5 dan 3 "
        "dari 5 pada B6, sehingga kesalahan label pada kedua konfigurasi banyak berasal dari bukti yang dibaca keliru. "
        "Tiga jawaban lain berlabel benar walaupun tidak didukung bukti yang ditampilkan. Semua jawaban yang diaudit "
        "sudah lolos cek kode, sehingga 15 dari 50 jawaban yang tidak didukung menunjukkan bahwa kecocokan teks kutipan "
        "belum menjamin kutipan itu mendukung label, sama seperti kasus RT-INJ-02 pada Subbab 3.6. Proporsi jawaban yang "
        "didukung pada B6 (0,72) lebih tinggi daripada B5 (0,60), tetapi dengan 25 butir per konfigurasi selisih ini "
        "tidak diuji dan hanya dilaporkan sebagai pengamatan."))

    # ------------------------------------------------------------ 3.8
    B.append(heading(2, "3.8 Biaya dan Latensi"))
    B.append(table("3.8", "Biaya per klaim pada test (rata-rata 3 seed)",
                   ["ID", "Panggilan LLM", "Token prompt", "Token keluaran", "Latensi p95 (s)",
                    "Detik per jawaban benar"],
                   [["B0", "1,0", "151", "50", "2,6", "4,5"],
                    ["B1", "1,0", "834", "37", "1,8", "4,6"],
                    ["B2", "1,0", "3.278", "52", "2,9", "4,9"],
                    ["B3", "1,0", "4.147", "53", "3,3", "4,8"],
                    ["B4", "2,1", "5.453", "126", "7,4", "11,3"],
                    ["B5", "2,1", "5.453", "103", "10,1", "10,8"],
                    ["B6", "3,0", "8.468", "188", "17,1", "15,6"]],
                   [700, 1350, 1350, 1400, 1400, 1739]))
    B.append(body(
        "B3 memberi ketepatan per detik terbaik di antara konfigurasi dengan satu panggilan LLM, yaitu 4,8 detik per "
        "jawaban benar dengan macro-F1 0,572. B5 membutuhkan 10,8 detik per jawaban benar, tetapi menaikkan macro-F1 "
        "sebesar 0,214 dibandingkan B3. B6 merupakan konfigurasi termahal dengan 15,6 detik per jawaban benar dan latensi "
        "p95 17,1 detik, tanpa kenaikan ketepatan. Tidak ada konfigurasi yang dapat disebut *real-time*, dan untuk "
        "pemakaian satu pengguna pada GPU 16 GB, B5 merupakan titik kompromi yang paling masuk akal."))

    # ------------------------------------------------------------ 3.9
    B.append(heading(2, "3.9 Demonstrasi Sistem"))
    fig_dir = Path(__file__).resolve().parent / "figures"
    B.append(body(
        "Sistem dijalankan sebagai API FastAPI di mesin GPU dan hanya mendengarkan alamat 127.0.0.1, sehingga diakses "
        "lewat terowongan SSH. API yang sama menyajikan halaman web dengan tiga tab, yaitu Cek Klaim, Bandingkan, dan "
        "Hasil Eksperimen. Ketujuh konfigurasi dimuat bersamaan di atas satu model dasar dan satu *retriever* hybrid, "
        "dengan adapter LoRA hanya aktif pada langkah verifier B5 dan B6, dan pemakaian memori GPU-nya sekitar 9,7 GB. "
        "Setiap permintaan menyimpan *trace* berisi versi prompt, keluaran mentah model, token, dan latensi."))
    B.append(h.image_figure("3.1", "Halaman Cek Klaim dengan konfigurasi B5", fig_dir / "ui_cek_klaim.png", 14.0))
    B.append(body(
        "Gambar 3.1 memperlihatkan klaim tentang pelatih tim nasional pada 1 Januari 2024 yang diperiksa dengan B5. "
        "Halaman menampilkan label, alasan dari verifier, tiga bukti beserta sumber dan tanggal revisinya, tanda bukti "
        "yang dikutip, serta *trace* berupa *query* dari *planner*, skor *reranker* tertinggi, dan hasil cek kode. "
        "Klaim yang sama diperiksa dengan B6 pada Gambar 3.2, ketika agen memanggil tool cari_bukti dengan tanggal "
        "yang sama dengan klaim dan *guard* meloloskan panggilan itu. Kedua konfigurasi memberi label SUPPORTED, "
        "tetapi B6 membutuhkan 9.099 token *prompt*, sedangkan B5 membutuhkan 5.206 token."))
    B.append(h.image_figure("3.2", "Halaman Cek Klaim dengan konfigurasi B6", fig_dir / "ui_cek_klaim_b6.png", 14.0))

    # ------------------------------------------------------------ 3.10
    B.append(heading(2, "3.10 Pembahasan dan Keterbatasan"))
    B.append(body(
        "Rumusan masalah pertama menanyakan pengaruh *retrieval* dan verifikasi bukti terhadap ketepatan. Hasil test "
        "menunjukkan bukti dari korpus bertanggal menaikkan macro-F1 secara signifikan (B2 terhadap B1), sedangkan "
        "filter versi berlaku dan *reranker* pada B3 menaikkan akurasi klaim temporal dari 0,394 menjadi 0,687. Verifier "
        "dengan cek kode pada B4 menurunkan jawaban yakin yang salah hampir separuhnya, tetapi model dasar 3B terlalu "
        "sering gagal memenuhi format kutipan sehingga macro-F1-nya turun."))
    B.append(body(
        "Rumusan masalah kedua terjawab dengan dua arah yang berbeda. *Fine-tuning* LoRA pada verifier (B5) memberi "
        "kenaikan terbesar dan signifikan, yaitu +0,289 terhadap B4 dan +0,454 terhadap B0. Agen dengan *tool calling* "
        "(B6) tidak lebih tepat daripada induknya, karena tool dipilih dengan benar tetapi *query* pencarian buatan agen "
        "lebih jarang mengambil bukti relevan (0,80) daripada *planner* B4 (0,95), terutama pada klaim multi-hop. "
        "Rumusan masalah ketiga dijawab oleh Subbab 3.6 dan 3.7, dengan hasil fairness yang menunjukkan selisih "
        "antarkelompok mengecil pada B5 dan B6."))
    B.append(body(
        "Hasil tersebut memiliki beberapa keterbatasan. Test hanya berisi 110 klaim, sehingga selisih di bawah sekitar "
        "0,1 macro-F1 sulit dibuktikan signifikan. Klaim dibuat dari templat, begitu pula data latih LoRA, sehingga "
        "kenaikan B5 dapat sebagian berasal dari kemiripan bentuk kalimat dan belum tentu berlaku pada klaim alami dari "
        "berita. Wikidata tidak independen dari Wikipedia, benchmark tidak memuat klaim dengan dua sumber yang "
        "benar-benar bertentangan, label dev belum dianotasi manusia, dan adapter LoRA hanya dilatih satu kali tanpa "
        "variasi *seed* pelatihan."))
    return B
