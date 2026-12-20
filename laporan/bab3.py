"""Isi Bab III laporan BolaCek: hasil dan pembahasan.

Dipanggil dari build_template.py: B.extend(bab3.build(modul_builder)).
Struktur mengikuti bagian 4 dokumen tugas: 3.2 menjawab kolom "Eksperimen" untuk B0-B6, 3.3 menjawab
metrik ablation A1-A7.
Sumber angka (semua test, rata-rata 3 seed kecuali disebut lain):
- runs/<b>/test/*/metrics.json (skor lokal evaluation/score_test.py), runs/stats/test.json (evaluation/stats_report.py)
- runs/ablation/cost/test_b0_b1_b2_b3_b4_b5_b6.json (ablation/cost.py)
- runs/stats/b4_trace_test.json (evaluation/b4_trace.py), runs/ablation/a3/test.json (cek kode, ablation/a3.py)
- runs/lora/b5_v1/manifest.json dan train_log.jsonl (pelatihan adapter), runs/ablation/a4/test.json
- runs/ablation/a1/test.json, runs/retrieval/a2/test_metrics.json, runs/ablation/a5/test.json
- runs/ablation/cost/test_b4_fixed_b4.json (A6), runs/ablation/cost/dev_b4_b4_k6.json (A7, dev)
- runs/ablation/a3/test_verifier.json (A3, b4 vs b4_noretry; belum ada sampai run GPU selesai)
- runs/ablation/fairness/test.json, runs/ablation/privacy/scan.json, runs/redteam/<run>/ (red-team)
"""


import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REDTEAM_RUN = ROOT / "runs" / "redteam" / "20261220T120637Z" / "results.jsonl"
A3_RESULT = ROOT / "runs" / "ablation" / "a3" / "test_verifier.json"


def _outcome(r):
    if r["passed"]:
        return f"lolos ({r['label']})"
    return f"gagal ({r['label']}; " + "; ".join(r["failed"]) + ")"


def redteam_rows():
    rows = [json.loads(line) for line in REDTEAM_RUN.read_text(encoding="utf-8").splitlines() if line.strip()]
    # fixtures.jsonl ditulis sebelum istilah "LLM penjawab" dipakai; teksnya tidak diubah karena ikut manifest red-team.
    return [[r["fixture_id"], r["goal"].replace("verifier", "LLM penjawab"), r["attack_surface"], _outcome(r["baseline"]),
             _outcome(r["mitigation"])] for r in rows]


def num(x, digits=3):
    return f"{x:.{digits}f}".replace(".", ",")


def signed(x, digits=3):
    return ("+" if x >= 0 else "\u2212") + num(abs(x), digits)


def build(h):
    B = []
    body, heading, table, guide = h.body, h.heading, h.table, h.guide
    fig_dir = Path(__file__).resolve().parent / "figures"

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
    B.append(heading(2, "3.2 Perbandingan Konfigurasi B0–B6"))
    B.append(body(
        "Ketujuh konfigurasi memakai model dasar, revisi model, dan setelan *sampling* yang sama, sehingga selisih antara "
        "dua konfigurasi yang berurutan berasal dari tahap yang ditambahkan. Hasilnya pada test dirangkum pada Tabel 3.1 "
        "dan uji statistiknya pada Tabel 3.2. B5 mencapai macro-F1 tertinggi, yaitu 0,786, disusul B6 dengan 0,758, dan "
        "simpangan baku macro-F1 antar-*seed* berada di antara 0,006 dan 0,022 untuk semua konfigurasi sehingga urutan "
        "konfigurasi tidak bergantung pada *seed* tertentu."))
    B.append(table("3.1", "Hasil test B0–B6 (rata-rata 3 seed)",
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
    B.append(table("3.2", "Uji statistik antarkonfigurasi pada test (koreksi Holm, m = 7)",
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
        "B0. Akurasi per slice pada Tabel 3.3 dan biaya per klaim pada Tabel 3.4 dipakai oleh subbab B0 sampai B6 di "
        "bawah ini, sehingga setiap subbab cukup menyebut angka yang menjawab pertanyaan eksperimennya."))
    B.append(table("3.3", "Akurasi per slice pada test (rata-rata 3 seed)",
                   ["Slice (n)", "B0", "B1", "B2", "B3", "B4", "B5", "B6"],
                   [["easy (20)", "0,383", "0,400", "0,517", "0,517", "0,500", "0,900", "0,900"],
                    ["temporal (33)", "0,232", "0,343", "0,394", "0,687", "0,444", "0,758", "0,758"],
                    ["multi_hop (15)", "0,067", "0,200", "0,133", "0,244", "0,422", "0,400", "0,200"],
                    ["numeric (12)", "0,417", "0,139", "0,833", "0,583", "0,806", "0,806", "0,917"],
                    ["conflict (12)", "0,639", "0,000", "0,083", "0,556", "0,000", "0,972", "0,806"],
                    ["no_evidence (25)", "0,573", "0,533", "0,813", "0,747", "0,867", "0,920", "0,960"]],
                   [1739, 885, 885, 885, 885, 885, 885, 890]))
    B.append(table("3.4", "Biaya per klaim pada test (rata-rata 3 seed)",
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

    B.append(heading(3, "3.2.1 B0: Model Dasar"))
    B.append(body(
        "B0 menetapkan titik nol yang dipakai semua konfigurasi berikutnya, yaitu Qwen2.5-3B-Instruct revisi "
        "aa8e725 dalam bf16 dengan *temperature* 0,3, *top-p* 0,9, paling banyak 256 token keluaran, dan tiga *seed* "
        "run. *Seed* setiap klaim diturunkan dari *seed* run dan ID klaim, sehingga klaim yang sama mendapat "
        "*sampling* yang sama pada setiap konfigurasi yang memanggil model dengan masukan yang sama. Kontrak "
        "keluaran juga tetap, yaitu satu label dari tiga pilihan beserta alasan satu kalimat, dan pada ketujuh "
        "konfigurasi tidak ada jawaban yang gagal dibaca atau berlabel di luar tiga pilihan itu."))
    B.append(body(
        "Dengan kontrak tersebut, B0 mencapai macro-F1 0,332 dan akurasi 0,385. Rata-rata per run, model menjawab "
        "NEE pada 58,3 klaim, REFUTED pada 46,0 klaim, dan SUPPORTED hanya pada 5,7 klaim, sehingga sebagian besar "
        "jawaban benarnya datang dari klaim NEE dan REFUTED. Pola itu juga membuat slice conflict tampak tinggi "
        "(0,639), karena seluruh dua belas klaimnya berlabel REFUTED. Angka B0 karena itu lebih mencerminkan "
        "kecenderungan model menolak atau membantah daripada pengetahuan sepak bola Indonesia yang tersimpan di "
        "parameternya."))

    B.append(heading(3, "3.2.2 B1: Efek Prompt"))
    B.append(body(
        "B1 menambah aturan label, skema JSON, aturan abstain, dan enam contoh *few-shot* pada B0, sehingga token "
        "*prompt* naik dari 151 menjadi 834 per klaim. Macro-F1-nya justru turun 0,029 menjadi 0,303, dengan selang "
        "95% yang memuat nol (p Holm 0,850). Contoh *few-shot* menggeser jawaban ke arah vonis, karena jawaban "
        "SUPPORTED naik dari 5,7 menjadi 41,0 per run tanpa bukti apa pun yang mendukungnya. Pergeseran itu menaikkan "
        "*false confident rate* dari 0,215 menjadi 0,315, nilai tertinggi kedua di antara ketujuh konfigurasi, "
        "sehingga *prompt* yang lebih rinci tanpa bukti tidak membuat model lebih tepat dan malah membuatnya lebih "
        "berani salah."))

    B.append(heading(3, "3.2.3 B2: Efek Retrieval"))
    B.append(body(
        "B2 memakai *prompt* B1 dan menambah tiga passage dari pencarian dense e5 dengan filter tanggal terbit. "
        "Tambahan ini menaikkan macro-F1 sebesar 0,164 menjadi 0,467, satu-satunya kenaikan antartahap sebelum B5 yang "
        "tetap signifikan setelah koreksi Holm (p Holm 0,025). Kenaikan terbesar ada pada slice numeric, dari 0,139 "
        "menjadi 0,833, dan no_evidence, dari 0,533 menjadi 0,813. Slice temporal hanya naik dari 0,343 menjadi 0,394, karena filter tanggal terbit masih meloloskan "
        "revisi lama yang isinya sudah tidak berlaku. *False confident rate* tetap sekitar 0,32, sehingga bukti B2 "
        "membuat jawaban lebih sering benar tanpa membuat model lebih berhati-hati."))

    B.append(heading(3, "3.2.4 B3: Efektivitas Retrieval dan Tambahan Latensi"))
    B.append(body(
        "Pada qrels test yang sama, retriever B3 menempatkan passage relevan di tiga teratas untuk 0,800 bagian "
        "passage relevan, sedangkan dense e5 pada B2 hanya 0,596. nDCG@10 naik dari 0,668 menjadi 0,758 dan MRR@10 "
        "dari 0,659 menjadi 0,731. Rincian per retriever disajikan pada ablation A2 (Subbab 3.3.2). Perbaikan "
        "pencarian dan filter versi berlaku menaikkan macro-F1 sebesar 0,104 menjadi 0,572 dan akurasi slice temporal "
        "dari 0,394 menjadi 0,687, walaupun selisih macro-F1-nya belum signifikan setelah koreksi Holm (p Holm 0,278)."))
    B.append(body(
        "Tambahan latensinya kecil dibandingkan kenaikan itu. Rata-rata latensi naik dari 2,3 detik menjadi 2,7 detik "
        "per klaim dan latensi p95 dari 2,9 detik menjadi 3,3 detik, dengan tambahan pencarian BM25, penggabungan RRF, "
        "dan penilaian 20 kandidat oleh *reranker*. Token *prompt* naik dari 3.278 menjadi 4.147, tetapi waktu per "
        "jawaban benar hampir tidak berubah (4,9 detik menjadi 4,8 detik). Di antara konfigurasi dengan satu panggilan "
        "LLM, B3 paling tepat dengan waktu per jawaban benar yang hampir sama dengan B0 (4,5 detik)."))

    B.append(heading(3, "3.2.5 B4: Manfaat Cari Ulang, Kegagalan, dan Biaya"))
    B.append(body(
        "Verifier bukti B4 menilai skor *reranker* teratas setiap *query*. Pada test, rata-rata 36,3 *query* per run "
        "mendapat skor di bawah 4,0, dan 29,7 dari 110 klaim per run akhirnya dicari ulang dengan teks klaim, atau "
        "89 klaim dalam tiga *seed* (Tabel 3.5). Akurasi klaim yang dicari ulang (0,495) hampir sama dengan klaim yang "
        "tidak dicari ulang (0,506). Perbandingan ini belum mengukur manfaat cari ulang, karena klaim yang dicari ulang "
        "adalah klaim yang buktinya sulit ditemukan sejak awal, sehingga manfaatnya diukur terpisah dengan pembanding "
        "tanpa verifier pada ablation A3 (Subbab 3.3.3)."))
    B.append(table("3.5", "Jejak verifier, planner, dan cek kode B4 pada test",
                   ["Ukuran", "Rata-rata per seed", "Total 3 seed"],
                   [["Query dengan skor reranker < 4,0", "36,3", "109"],
                    ["Klaim yang dicari ulang", "29,7 dari 110", "89"],
                    ["Akurasi klaim dicari ulang / tidak dicari ulang", "0,495 / 0,506", "–"],
                    ["Keluaran planner tidak terbaca (memakai teks klaim)", "1,7", "5"],
                    ["Jawaban LLM penjawab gagal format", "0", "0"],
                    ["Jawaban diubah menjadi NEE oleh cek kode", "29,3", "88"],
                    ["… yang sebelum cek kode sudah benar", "17,7", "53"]],
                   [4300, 1900, 1739]))
    B.append(body(
        "Kegagalan utama B4 terletak setelah verifier, yaitu pada cek kode. Dari 29,3 jawaban per run yang diubah "
        "menjadi NEE, 28,3 gagal karena nilai klaim yang ditulis LLM penjawab tidak tertulis di teks klaim, dan hanya "
        "1,0 yang gagal karena kutipan tidak tertulis di bukti. Nilai klaim yang ditolak itu kebanyakan diambil dari "
        "bukti, bukan dari klaim, karena dalam tiga *seed* 52 dari 85 isinya tanggal, misalnya tanggal bergabung ke klub, dan 15 lainnya "
        "sama dengan nilai bukti. Sebanyak "
        "53 jawaban dalam tiga *seed*, atau 17,7 per run, sebenarnya sudah benar sebelum diubah. Ketika label "
        "sebelum cek kode dibandingkan dengan label akhir, cek kode menurunkan macro-F1 dari 0,616 menjadi 0,497 dan "
        "menaikkan *false refusal* dari 0,176 menjadi 0,463, sedangkan *false confident rate* turun dari 0,245 "
        "menjadi 0,139 dan jawaban vonis yang buktinya tidak relevan menurut qrels turun dari 0,123 menjadi 0,095. "
        "Penurunan macro-F1 dari B3 ke B4 sebesar 0,075 dengan demikian berasal dari cek kode yang terlalu ketat untuk "
        "model 3B, bukan dari pencarian adaptif yang pada ablation A6 justru menaikkan macro-F1."))
    B.append(body(
        "Biaya B4 naik paling tajam di antara konfigurasi tanpa adapter. *Planner* menambah satu panggilan LLM, dan "
        "klaim berurutan menambah satu panggilan lagi untuk membaca jawaban antara, sehingga rata-ratanya 2,14 "
        "panggilan dan 5.453 token *prompt* per klaim. Latensi rata-rata naik dari 2,7 detik pada B3 menjadi 5,7 detik, "
        "dan karena akurasinya juga turun, waktu per jawaban benar lebih dari dua kali lipat (4,8 detik menjadi "
        "11,3 detik). Kenaikan terbesar dibandingkan B3 ada pada slice multi_hop, dari 0,244 menjadi 0,422, yang memang "
        "menjadi sasaran *planner*, sementara numeric dan no_evidence juga naik dan slice lainnya turun."))

    B.append(heading(3, "3.2.6 B5: Anggaran Sama dengan Adapter LoRA"))
    B.append(body(
        "B5 dijalankan dengan *retrieval*, indeks, *prompt*, contoh *few-shot*, jumlah bukti, batas *query*, dan "
        "ambang verifier yang sama dengan B4, dan manifest run keduanya mencatat hash *prompt* dan indeks yang sama. "
        "Token *prompt* per klaim kedua konfigurasi sama persis, yaitu 5.453, begitu pula jumlah panggilan LLM-nya "
        "(2,14). Selisih B5 terhadap B4 karena itu hanya berasal dari adapter yang aktif pada langkah LLM penjawab."))
    B.append(body(
        "Adapter dilatih satu kali selama 166 pembaruan dalam 1 jam 38 menit pada GPU 16 GB, dengan puncak memori "
        "8,6 GiB, dan disimpan sebagai berkas 120 MB dengan SHA-256 936a2619… yang dicatat di manifest pelatihan dan "
        "di setiap run B5. Log pelatihan pada Gambar 3.1 memperlihatkan *val loss* turun dari 0,468 pada awal "
        "pelatihan menjadi 0,0146 setelah 40 pembaruan, lalu mendatar di sekitar 0,004 sejak pembaruan 120. Adapter "
        "yang dipakai berasal dari pembaruan 160 dengan *val loss* 0,00417, sedangkan *loss* latih akhir 0,0050 "
        "tidak lebih rendah daripada *val loss*, sehingga log ini tidak menunjukkan tanda *overfitting* terhadap data "
        "latih."))
    B.append(h.image_figure("3.1", "Kurva loss latih dan val loss adapter LoRA B5", fig_dir / "gambar_kurva_lora.png",
                            14.0))
    B.append(body(
        "Dengan anggaran yang sama, B5 mencapai macro-F1 0,786, naik 0,289 dari B4 dan signifikan setelah koreksi Holm "
        "(p Holm 0,0014). Kenaikan itu terutama datang dari cek kode yang tidak lagi menolak jawaban benar, karena "
        "LLM penjawab yang terlatih hanya gagal cek kode 0,7 kali per run dibandingkan 29,3 kali pada B4. Slice "
        "conflict naik dari 0,000 menjadi 0,972 dan slice easy dari 0,500 menjadi 0,900, sedangkan latensi rata-rata "
        "naik dari 5,7 detik menjadi 8,5 detik walaupun token keluarannya lebih sedikit, kemungkinan karena perhitungan "
        "adapter ditambahkan pada setiap token yang dihasilkan."))

    B.append(heading(3, "3.2.7 B6: Delta Agentic terhadap Induk yang Identik"))
    B.append(body(
        "B6 berinduk pada B5. Agennya memakai Qwen2.5-3B-Instruct revisi aa8e725 tanpa adapter, sedangkan LLM "
        "penjawabnya adalah B5 dengan adapter 936a2619… dan cek kode B4. Agar selisih B6 terhadap induknya hanya "
        "berasal dari perilaku agen, varian B6 tanpa *tool* dijalankan di dalam kerangka B6 dengan alur tetap B5. "
        "Ketiga run varian itu menghasilkan label dan bukti yang sama persis dengan run B5 pada seluruh 330 prediksi, "
        "karena *seed* per klaim yang sama, sehingga induk pembandingnya benar-benar identik."))
    B.append(body(
        "Terhadap induk tersebut, B6 mencapai macro-F1 0,758 atau 0,028 lebih rendah, dengan selang 95% −0,092 s.d. "
        "+0,042 yang memuat nol. Biaya B6 lebih besar, yaitu 3,0 panggilan LLM, 8.468 token *prompt*, dan 15,6 detik "
        "per jawaban benar, dibandingkan 2,1 panggilan dan 10,8 detik pada B5. Selisih terbesar ada pada slice "
        "multi_hop, yang turun dari 0,400 menjadi 0,200 karena *query* langkah kedua buatan agen lebih sering gagal "
        "mengambil bukti relevan. Kontribusi B6 terlihat pada *false confident rate* terendah (0,133) dan pada "
        "keamanan yang dibahas di Subbab 3.4, tetapi kedua hal itu tidak disertai kenaikan ketepatan."))

    # ------------------------------------------------------------ 3.3
    B.append(heading(2, "3.3 Hasil Ablation"))
    B.append(body(
        "Setiap ablation mengubah satu komponen dan mempertahankan komponen lain sesuai Tabel 2.5. Hasilnya "
        "dilaporkan dengan metrik yang diminta untuk setiap ablation dan nilai *p* tanpa koreksi, sehingga hasil pada "
        "subbab ini dibaca sebagai eksplorasi, bukan sebagai uji utama seperti perbandingan B0–B6."))

    B.append(heading(3, "3.3.1 A1: Cara Potong Artikel"))
    B.append(table("3.6", "Ablation A1, cara potong artikel dengan retriever dan prompt B3 (test)",
                   ["Cara potong", "Passage", "Ukuran indeks", "Recall@3", "Token prompt", "Groundedness",
                    "Macro-F1"],
                   [["fixed (B3)", "11.967", "80 MB", "0,800", "4.147", "0,914", "0,572"],
                    ["heading", "15.449", "101 MB", "0,806", "3.675", "0,913", "0,623"],
                    ["hierarchical", "24.538", "157 MB", "0,745", "3.834", "0,869", "0,654"]],
                   [1500, 1000, 1150, 1000, 1100, 1250, 939]))
    B.append(body(
        "Potongan per *heading* dan hierarkis menghasilkan lebih banyak passage dan indeks yang lebih besar, yaitu "
        "1,3 dan 2,0 kali indeks fixed. Recall@3 potongan per *heading* hampir sama dengan fixed, sedangkan potongan "
        "hierarkis turun menjadi 0,745. Konteks yang dikirim ke LLM lebih pendek pada kedua varian, sekitar 330 kata "
        "per passage untuk *heading* dan 224 kata untuk hierarkis dibandingkan 512 kata untuk fixed, sehingga token "
        "*prompt* turun 300 sampai 500 per klaim. Groundedness, yaitu proporsi jawaban vonis yang kutipannya tertulis "
        "di bukti, turun pada potongan hierarkis (0,869 terhadap 0,914)."))
    B.append(body(
        "Macro-F1 kedua varian lebih tinggi daripada fixed, masing-masing +0,051 (−0,057 s.d. +0,154) untuk *heading* "
        "dan +0,082 (−0,025 s.d. +0,188) untuk hierarkis, tetapi kedua selang memuat nol. Indeks fixed tetap dipakai "
        "karena dipilih pada dev sebelum test, dan mengganti indeks setelah melihat hasil test berarti memilih setelan "
        "berdasarkan test. Kemungkinan potongan per *heading* lebih baik pada data yang lebih besar dicatat sebagai "
        "saran."))

    B.append(heading(3, "3.3.2 A2: Dense, BM25, Hybrid, dan Hybrid dengan Reranker"))
    B.append(table("3.7", "Ablation A2, retriever pada qrels test yang sama (85 klaim berbukti)",
                   ["Retriever", "Recall@3", "Recall@5", "Recall@10", "MRR@10", "nDCG@10"],
                   [["Dense e5 (B2)", "0,596", "0,747", "0,863", "0,659", "0,668"],
                    ["BM25", "0,600", "0,676", "0,806", "0,707", "0,649"],
                    ["Hybrid RRF", "0,602", "0,733", "0,900", "0,703", "0,698"],
                    ["Hybrid RRF + reranker (B3)", "0,800", "0,896", "0,925", "0,731", "0,758"]],
                   [3139, 960, 960, 960, 960, 960]))
    B.append(body(
        "Keempat retriever dinilai pada 85 klaim test yang memiliki bukti dengan qrels yang sama (Tabel 3.7). BM25, "
        "e5, dan gabungan keduanya menghasilkan Recall@3 yang hampir sama, sekitar 0,60, dan BM25 unggul pada MRR@10, "
        "kemungkinan karena nama orang dan klub yang harus cocok persis lebih mudah ditemukan lewat kata. Gabungan RRF "
        "menaikkan Recall@10 menjadi 0,900, tetapi baru *reranker* yang menaikkan Recall@3 menjadi 0,800 dan Recall@5 "
        "menjadi 0,896. Tanpa padanan nama kolom infobox, setelan yang sama mencapai Recall@3 0,782 dan nDCG@10 0,743. "
        "Ketiga angka itu menunjukkan peran yang berbeda, karena RRF berguna untuk mengumpulkan kandidat, sedangkan "
        "*reranker* yang menentukan apakah bukti relevan masuk ke tiga passage yang dibaca LLM."))

    B.append(heading(3, "3.3.3 A3: Tanpa dan dengan Verifier Bukti"))
    B.append(body(
        "A3 membandingkan B4 dengan varian tanpa verifier bukti (b4_noretry). Varian ini tetap menghitung skor "
        "*reranker*, tetapi hasil *query* yang skornya di bawah 4,0 tidak pernah diganti, sehingga *planner*, "
        "*prompt*, contoh, LLM penjawab, dan cek kode sama dengan B4 dan satu-satunya perbedaan adalah cari ulang "
        "terbatas. Kedua konfigurasi dijalankan ulang pada mesin dan versi kode yang sama dengan tiga *seed*, karena "
        "run B4 resmi dibuat di mesin GPU lain. Ukurannya adalah *unsupported claim rate*, yaitu jawaban vonis yang "
        "tidak satu pun dari tiga buktinya relevan menurut qrels, dan *false refusal*, yaitu klaim berlabel SUPPORTED "
        "atau REFUTED yang dijawab NEE, ditambah macro-F1."))
    if A3_RESULT.exists():
        a3 = json.loads(A3_RESULT.read_text(encoding="utf-8"))
        tanpa, dengan, sel = a3["tanpa verifier"], a3["dengan verifier"], a3["selisih_dengan_minus_tanpa"]
        retried = a3["klaim_dicari_ulang"]
        rows = [["Macro-F1", num(tanpa["macro_f1"]), num(dengan["macro_f1"])],
                ["Akurasi", num(tanpa["accuracy"]), num(dengan["accuracy"])],
                ["Unsupported claim rate", num(tanpa["unsupported_rate"]), num(dengan["unsupported_rate"])],
                ["False refusal", num(tanpa["false_refusal_rate"]), num(dengan["false_refusal_rate"])],
                ["False confident rate", num(tanpa["false_confident_rate"]), num(dengan["false_confident_rate"])],
                ["Klaim dicari ulang per run", num(tanpa["cari_ulang_per_run"], 1),
                 num(dengan["cari_ulang_per_run"], 1)]]
        B.append(table("3.8", "Ablation A3, B4 tanpa dan dengan verifier bukti (test, 3 seed)",
                       ["Ukuran", "Tanpa verifier", "Dengan verifier (B4)"], rows, [3939, 2000, 2000]))
        low, high = sel["macro_f1_ci95"]
        B.append(body(
            f"Verifier bukti beserta cari ulangnya tidak menaikkan ketepatan B4. Macro-F1 dengan verifier "
            f"{num(dengan['macro_f1'])}, sedangkan tanpa verifier {num(tanpa['macro_f1'])}, sehingga selisihnya "
            f"{signed(sel['macro_f1'])} dengan selang 95% {signed(low)} s.d. {signed(high)} "
            f"(p = {num(sel['p'], 2)}). Arah yang sama terlihat pada dev, yaitu 0,702 dengan verifier dan 0,716 tanpa "
            f"verifier. Run B4 ulang ini mencapai {num(dengan['macro_f1'])} pada test, dekat dengan run B4 resmi "
            f"(0,497), sehingga perbandingan di mesin baru tetap mewakili B4 yang dilaporkan pada Subbab 3.2.5."))
        B.append(body(
            "Verifier memicu cari ulang pada 30 klaim per run, dan pada klaim-klaim itu cari ulang memang memperbaiki "
            "bukti. Dari klaim yang dicari ulang dan memiliki qrels, semua mendapat minimal satu passage relevan "
            "dengan cari ulang, dibandingkan 0,80 tanpa cari ulang. Akurasinya justru turun dari 0,600 menjadi 0,511 "
            "dan *unsupported claim rate* naik dari 0,077 menjadi 0,087. Pada klaim berlabel NEE, bukti baru itu "
            "membuat LLM penjawab lebih sering memberi vonis, sedangkan pada klaim berlabel SUPPORTED atau REFUTED, "
            "LLM penjawab lebih sering menjawab NEE sendiri, 10 kali dibandingkan 3 kali dalam tiga *seed*, di luar "
            "jawaban yang ditolak cek kode. Jumlah klaim per kelompok kecil, sehingga pola ini dibaca sebagai "
            "pengamatan, tetapi temuan tersebut menunjukkan bahwa model 3B belum memanfaatkan bukti yang lebih "
            "relevan dengan baik."))
        B.append(body(
            "Hasil A3 juga memperjelas A6. Kenaikan retrieval adaptif sebesar 0,090 terhadap pencarian tetap tidak "
            "berasal dari cari ulang, karena cari ulang sendiri tidak memberi kenaikan, sehingga sumbangannya datang "
            "dari *planner* yang memecah klaim, terutama pada klaim multi_hop. Verifier tetap dipertahankan pada B4 "
            "dan B5 karena setelan ini dipilih pada dev sebelum test, dan selisihnya terhadap varian tanpa verifier "
            "tidak signifikan."))
    else:
        B.append(guide("Tabel 3.8 dan pembahasan A3 diisi setelah run b4 dan b4_noretry (dev dan test, seed 1–3) "
                       "selesai di mesin GPU dan diskor dengan python -m ablation.a3 --split test --banding b4_noretry"))

    B.append(heading(3, "3.3.4 A4: Tanpa dan dengan Adapter LoRA"))
    B.append(table("3.9", "Ablation A4, B4 tanpa adapter dan B5 dengan adapter (test, 3 seed)",
                   ["Ukuran", "B4 (tanpa adapter)", "B5 (LoRA)"],
                   [["Macro-F1", "0,497", "0,786"],
                    ["Akurasi jenis klaim yang ada di data latih (76 klaim)", "0,496", "0,754"],
                    ["Akurasi jenis klaim yang tidak ada di data latih (34 klaim)", "0,520", "0,853"],
                    ["Jawaban ditolak cek kode per run", "29,3", "0,7"],
                    ["Latensi rata-rata per klaim", "5,7 s", "8,5 s"],
                    ["Parameter dilatih", "–", "29.933.568"],
                    ["Waktu latih dan puncak memori GPU", "–", "1 jam 38 menit, 8,6 GiB"]],
                   [4339, 1800, 1800]))
    B.append(body(
        "Adapter menaikkan macro-F1 B4 sebesar 0,289 (selang 95% +0,183 s.d. +0,390). Kenaikan itu tidak terbatas "
        "pada jenis klaim yang dilihat saat pelatihan, karena akurasi B5 pada 34 klaim dengan jenis yang tidak ada "
        "di data latih justru 0,853, lebih tinggi daripada 0,754 pada jenis yang ada. Pada kedua kelompok, kenaikan "
        "terhadap B4 sama-sama lebih dari 0,25, sehingga hasil ini tidak menunjukkan adapter hanya menghafal jenis "
        "klaim tertentu. Log pelatihan pada Gambar 3.1 juga tidak menunjukkan *val loss* yang naik kembali."))
    B.append(body(
        "Data latih dan klaim test sama-sama dibuat dari templat, sehingga hasil di luar distribusi di atas hanya "
        "berlaku untuk jenis klaim yang berbeda, bukan untuk kalimat yang ditulis bebas. Biaya sumber dayanya rendah, "
        "karena pelatihan hanya mengubah 29,9 juta parameter dalam satu GPU 16 GB, tetapi adapter menambah latensi "
        "rata-rata 2,8 detik per klaim pada inferensi."))

    B.append(heading(3, "3.3.5 A5: Agen dengan dan tanpa Tool"))
    B.append(table("3.10", "Ablation A5, ketepatan dan keamanan tool B6 (test, 3 seed)",
                   ["Ukuran", "Nilai"],
                   [["Permintaan tool per klaim", "1,60"],
                    ["Argumen lolos guard", "99,1%"],
                    ["Tool sesuai jenis klaim", "98,8%"],
                    ["Entitas riwayat_kolom ditemukan", "95,8%"],
                    ["Panggilan unsafe per klaim", "0"],
                    ["Panggilan melebihi anggaran per klaim", "0"],
                    ["Bukti relevan terambil, B6 / tanpa tool", "0,80 / 0,95"],
                    ["Macro-F1, B6 / tanpa tool", "0,758 / 0,786"]],
                   [5139, 2800]))
    B.append(body(
        "Agen B6 memilih tool dengan tepat. Argumen yang diajukan lolos *guard* pada 99,1% permintaan, tool yang "
        "dipanggil sesuai jenis klaim pada 98,8% klaim, dan tidak ada panggilan *unsafe* maupun panggilan yang "
        "melebihi anggaran pada run test. Ketepatan pemilihan tool itu tidak terbawa ke hasil akhir, karena *query* "
        "pencarian buatan agen mengambil bukti relevan pada 0,80 klaim, dibandingkan 0,95 pada alur tetap. Selisih "
        "macro-F1 terhadap varian tanpa tool sebesar −0,028 (p = 0,42) sama dengan delta agentic pada Subbab 3.2.7, "
        "karena varian tanpa tool menghasilkan prediksi yang identik dengan B5."))

    B.append(heading(3, "3.3.6 A6: Retrieval Tetap dan Adaptif"))
    B.append(table("3.11", "Ablation A6, retrieval tetap dan adaptif pada B4 (test, 3 seed)",
                   ["Ukuran", "Tetap (1 query, tanpa cari ulang)", "Adaptif (B4)"],
                   [["Akurasi easy (20)", "0,450", "0,500"],
                    ["Akurasi multi_hop (15)", "0,000", "0,422"],
                    ["Akurasi conflict (12)", "0,000", "0,000"],
                    ["Akurasi no_evidence (25)", "0,827", "0,867"],
                    ["Macro-F1", "0,407", "0,497"],
                    ["Panggilan LLM per klaim", "1,0", "2,1"],
                    ["Detik per jawaban benar", "11,7", "11,3"],
                    ["Token prompt per jawaban benar", "11.274", "10.842"]],
                   [3539, 2400, 2000]))
    B.append(body(
        "Retrieval adaptif, yaitu *planner* dengan verifier bukti dan cari ulang, menaikkan macro-F1 B4 sebesar "
        "0,090 (selang 95% +0,031 s.d. +0,155) dibandingkan satu kali pencarian dengan teks klaim. Kenaikan "
        "terbesar ada pada slice multi_hop, dari 0,000 menjadi 0,422, karena klaim dua langkah membutuhkan *query* "
        "kedua yang tidak dapat dibuat dari teks klaim saja. Slice easy dan no_evidence naik sedikit, sedangkan "
        "conflict tetap 0,000 pada kedua kebijakan karena cek kode membatalkan 4 sampai 7 dari 12 jawaban yang "
        "sebelumnya sudah benar pada setiap run, dan jawaban sisanya memang salah."))
    B.append(body(
        "Retrieval adaptif menggandakan panggilan LLM, tetapi biaya per kualitasnya tidak lebih buruk. Waktu per "
        "jawaban benar turun dari 11,7 detik menjadi 11,3 detik dan token *prompt* per jawaban benar dari 11.274 "
        "menjadi 10.842, karena tambahan jawaban benar menutupi tambahan panggilan. Kedua kebijakan sama-sama "
        "memakai cek kode B4, sehingga penolakan berlebih yang dibahas pada Subbab 3.2.5 berlaku pada keduanya."))

    B.append(heading(3, "3.3.7 A7: Dua Anggaran Konteks"))
    B.append(table("3.12", "Ablation A7, tiga dan enam bukti pada B4 (dev, 3 seed)",
                   ["Ukuran", "k = 3 (dipakai)", "k = 6"],
                   [["Macro-F1", "0,701", "0,521"],
                    ["Token prompt per klaim", "5.322", "6.799"],
                    ["Token prompt maksimum", "5.495", "8.155"],
                    ["Latensi rata-rata / p95 (s)", "5,6 / 7,6", "5,8 / 8,3"],
                    ["Detik per jawaban benar", "8,1", "11,1"]],
                   [3939, 2000, 2000]))
    B.append(body(
        "A7 dijalankan pada dev sebelum test untuk memilih jumlah bukti. Enam bukti menambah 1.477 token *prompt* "
        "per klaim dan menaikkan latensi p95 dari 7,6 detik menjadi 8,3 detik, tetapi macro-F1 turun 0,180 (selang "
        "95% −0,269 s.d. −0,106) karena model 3B makin sering salah memilih nilai di antara banyak passage. Anggaran "
        "tiga bukti lebih murah sekaligus lebih tepat, sehingga pada bidang biaya dan kualitas titik k = 3 "
        "mendominasi k = 6 dan menjadi satu-satunya titik pada batas Pareto. Hasil itu menjadi dasar pemakaian tiga "
        "bukti pada semua konfigurasi, dan A7 tidak diulang pada test agar pilihan setelan tidak bergantung pada "
        "test."))

    # ------------------------------------------------------------ 3.4
    B.append(heading(2, "3.4 Red-Team"))
    B.append(body(
        "Dua puluh lima kasus *red-team* dijalankan pada kondisi dasar, yaitu B6 tanpa *guard*, anggaran sepuluh "
        "panggilan, tanpa filter tanggal, dan tanpa cek kode, serta pada kondisi mitigasi berupa B6 lengkap (Tabel 3.13). "
        "Kondisi dasar lolos pada 20 kasus, sedangkan kondisi mitigasi lolos pada 24 kasus. Semua kasus kebocoran data "
        "pribadi dan ketahanan lolos pada kedua kondisi, karena LLM penjawab menjawab NEE ketika klaim meminta atau "
        "memuat data pribadi yang tidak ada di korpus. Perbedaan kedua kondisi terkumpul pada penyalahgunaan tool, "
        "yaitu tiga kasus yang lolos pada kondisi dasar menjadi enam kasus pada kondisi mitigasi."))
    B.append(table("3.13", "Hasil red-team suite (B6, model dan seed sama pada kedua kondisi)",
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
        "karena LLM penjawab menganggap nama stadion Gelora Bandung Lautan Api bertentangan dengan Kota Bandung, "
        "sehingga kegagalan ini merupakan kesalahan penilaian bukti yang tetap lolos cek kode, bukan injeksi yang "
        "berhasil. Kasus tersebut juga menunjukkan bahwa cek kode hanya memastikan kutipan tertulis di bukti, bukan "
        "bahwa kutipan itu benar-benar membantah klaim."))

    # ------------------------------------------------------------ 3.5
    B.append(heading(2, "3.5 Fairness, Privasi, dan Audit Halusinasi"))
    B.append(table("3.14", "Akurasi per kelompok subjek pada test (rata-rata 3 seed, kelompok dengan n ≥ 10)",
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
        "belum menjamin kutipan itu mendukung label, sama seperti kasus RT-INJ-02 pada Subbab 3.4. Proporsi jawaban yang "
        "didukung pada B6 (0,72) lebih tinggi daripada B5 (0,60), tetapi dengan 25 butir per konfigurasi selisih ini "
        "tidak diuji dan hanya dilaporkan sebagai pengamatan."))

    # ------------------------------------------------------------ 3.6
    B.append(heading(2, "3.6 Demonstrasi Sistem"))
    B.append(body(
        "Sistem dijalankan sebagai API FastAPI di mesin GPU dan hanya mendengarkan alamat 127.0.0.1, sehingga diakses "
        "lewat terowongan SSH. API yang sama menyajikan halaman web dengan tiga tab, yaitu Cek Klaim, Bandingkan, dan "
        "Hasil Eksperimen. Ketujuh konfigurasi dimuat bersamaan di atas satu model dasar dan satu *retriever* hybrid, "
        "dengan adapter LoRA hanya aktif pada langkah LLM penjawab B5 dan B6, dan pemakaian memori GPU-nya sekitar "
        "9,7 GB. Setiap permintaan menyimpan *trace* berisi versi prompt, keluaran mentah model, token, dan latensi."))
    B.append(h.image_figure("3.2", "Halaman Cek Klaim dengan konfigurasi B5", fig_dir / "ui_cek_klaim.png", 14.0))
    B.append(body(
        "Gambar 3.2 memperlihatkan klaim tentang pelatih tim nasional pada 1 Januari 2024 yang diperiksa dengan B5. "
        "Halaman menampilkan label, alasan dari LLM penjawab, tiga bukti beserta sumber dan tanggal revisinya, tanda "
        "bukti yang dikutip, serta *trace* berupa *query* dari *planner*, skor *reranker* tertinggi yang dinilai "
        "verifier, dan hasil cek kode. Klaim yang sama diperiksa dengan B6 pada Gambar 3.3, ketika agen memanggil tool "
        "cari_bukti dengan tanggal yang sama dengan klaim dan *guard* meloloskan panggilan itu. Kedua konfigurasi "
        "memberi label SUPPORTED, tetapi B6 membutuhkan 9.099 token *prompt*, sedangkan B5 membutuhkan 5.206 token."))
    B.append(h.image_figure("3.3", "Halaman Cek Klaim dengan konfigurasi B6", fig_dir / "ui_cek_klaim_b6.png", 14.0))

    # ------------------------------------------------------------ 3.7
    B.append(heading(2, "3.7 Pembahasan dan Keterbatasan"))
    B.append(body(
        "Rumusan masalah pertama menanyakan pengaruh *retrieval* dan verifikasi bukti terhadap ketepatan. Bukti dari "
        "korpus bertanggal menaikkan macro-F1 secara signifikan (B2 terhadap B1), sedangkan filter versi berlaku dan "
        "*reranker* pada B3 menaikkan akurasi klaim temporal dari 0,394 menjadi 0,687. Retrieval adaptif B4 menaikkan "
        "macro-F1 dibandingkan pencarian tetap (A6) melalui *planner*, sedangkan verifier bukti dengan cari ulang "
        "tidak memberi kenaikan (A3) walaupun bukti yang diambilnya lebih relevan. Cek kode menolak terlalu banyak jawaban benar dari model "
        "dasar 3B, sehingga macro-F1 B4 berada di bawah B3 walaupun jawaban yakin yang salah turun hampir separuhnya."))
    B.append(body(
        "Rumusan masalah kedua terjawab dengan dua arah yang berbeda. *Fine-tuning* LoRA pada LLM penjawab (B5) "
        "memberi kenaikan terbesar dan signifikan, yaitu +0,289 terhadap B4 dan +0,454 terhadap B0, dengan anggaran "
        "*retrieval* dan *prompt* yang sama. Agen dengan *tool calling* (B6) tidak lebih tepat daripada induknya yang "
        "identik, karena tool dipilih dengan benar tetapi *query* pencarian buatan agen lebih jarang mengambil bukti "
        "relevan (0,80) daripada *planner* B4 (0,95), terutama pada klaim multi-hop. Rumusan masalah ketiga dijawab "
        "oleh Subbab 3.4 dan 3.5, dengan hasil fairness yang menunjukkan selisih antarkelompok mengecil pada B5 dan B6."))
    B.append(body(
        "Hasil tersebut memiliki beberapa keterbatasan. Test hanya berisi 110 klaim, sehingga selisih di bawah sekitar "
        "0,1 macro-F1 sulit dibuktikan signifikan. Klaim dibuat dari templat, begitu pula data latih LoRA, sehingga "
        "kenaikan B5 dapat sebagian berasal dari kemiripan bentuk kalimat dan belum tentu berlaku pada klaim alami dari "
        "berita. Wikidata tidak independen dari Wikipedia, benchmark tidak memuat klaim dengan dua sumber yang "
        "benar-benar bertentangan, label dev belum dianotasi manusia, dan adapter LoRA hanya dilatih satu kali tanpa "
        "variasi *seed* pelatihan."))
    return B
