"""Isi Bab II laporan BolaCek: dasar teori dan metode digabung, dengan rumus pokok dan gambar.

Dipanggil dari build_template.py: B.extend(bab2.build(modul_builder)).
Sumber fakta: docs/adr/, notes.md, pipeline/b*/README.md, docs/uji_statistik.md, evaluation/eval_retrieval.py,
pipeline/metrics.py. Rumus dicocokkan dengan paper di papers/md/ (lihat catatan di tiap persamaan).
"""
from pathlib import Path

from omml import accent, bar, cat, frac, func_lim, nary, paren, sub, subsup, sup, t, w

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "laporan" / "figures"
PAPER_IMG = ROOT / "papers" / "images"


def build(h):
    B = []
    body, heading, table, equation, guide = h.body, h.heading, h.table, h.equation, h.guide

    def fig(number, text, name, width=14.0, source=None):
        path = FIG / f"{name}.png" if source is None else PAPER_IMG / name
        B.append(h.image_figure(number, text, path, width, source))

    B.append(h.chapter("II", "METODE"))

    # ------------------------------------------------------------ 2.1
    B.append(heading(2, "2.1 Alur Penelitian"))
    B.append(body(
        "Penelitian ini dikerjakan dalam tiga tahap yang berurutan, yaitu persiapan data, eksperimen, dan evaluasi "
        "(Gambar 2.1). Tahap persiapan menghasilkan tiga bahan yang dipakai bersama oleh semua konfigurasi, berupa "
        "korpus bertanggal, benchmark klaim berlabel, dan data latih untuk adapter LoRA. Tahap eksperimen menjalankan "
        "tujuh konfigurasi B0–B6 dan tujuh ablation A1–A7 pada klaim yang sama, masing-masing dengan tiga *seed*. "
        "Tahap evaluasi menilai prediksi terhadap label emas, menguji selisih antarkonfigurasi secara statistik, lalu "
        "memeriksa keamanan, keadilan, dan privasi sistem."))
    B.append(body(
        "Mesin GPU yang menjalankan model hanya menerima teks klaim dan tanggal acuan, tanpa label. Label emas "
        "disimpan di laptop pengelola dan baru dipakai ketika skor dihitung, sehingga model, *prompt*, maupun setelan "
        "tidak pernah disesuaikan dengan jawaban test. Pemisahan tersebut membuat angka pada Bab III dapat dibaca "
        "sebagai hasil uji buta, bukan hasil penyetelan pada data yang sama."))
    fig("2.1", "Alur penelitian BolaCek", "gambar_alur_penelitian", 14.0)

    # ------------------------------------------------------------ 2.2
    B.append(heading(2, "2.2 Korpus dan Versi Temporal"))
    B.append(body(
        "Korpus BolaCek berasal dari dua sumber berlisensi terbuka, yaitu Wikipedia bahasa Indonesia dan Wikidata, "
        "untuk 96 subjek sepak bola Indonesia yang terdiri atas pemain, pelatih, klub, dan tim nasional. Untuk setiap "
        "subjek, penelitian ini mengambil revisi terakhir sebelum 12 tanggal *snapshot* antara 2021 dan 2026, sehingga "
        "satu halaman dapat muncul dalam beberapa versi. Wikidata dipakai sebagai sumber kedua karena 95 dari 96 subjek "
        "memiliki item di sana dan isinya kadang berbeda dengan Wikipedia pada tanggal yang sama. Pernyataan Wikidata "
        "diubah menjadi kalimat bahasa Indonesia melalui templat, sedangkan properti data pribadi seperti agama dan "
        "keluarga beserta ID eksternal dibuang. Ukuran korpus akhir dirangkum pada Tabel 2.1."))
    B.append(table("2.1", "Ringkasan korpus", ["Sumber", "Lisensi", "Dokumen", "Passage", "Bentuk passage"],
                   [["Wikipedia (artikel)", "CC BY-SA 4.0", "948 revisi", "3.727", "potongan 300 kata"],
                    ["Wikipedia (infobox)", "CC BY-SA 4.0", "revisi yang sama", "894", "satu per revisi"],
                    ["Wikidata", "CC0 1.0", "966 revisi", "7.346", "kalimat dari pernyataan"],
                    ["Jumlah", "", "", "11.967", ""]], [1900, 1350, 1550, 1000, 2139]))
    B.append(body(
        "Setiap revisi diperlakukan sebagai satu dokumen yang memiliki masa berlaku. Atribut valid_from diisi waktu "
        "revisi itu dibuat, sedangkan valid_to diisi waktu revisi berikutnya dari halaman yang sama di dalam korpus. "
        "Sebuah passage *p* hanya boleh dipakai sebagai bukti untuk klaim dengan tanggal acuan *t* jika memenuhi "
        "Persamaan (2.1)."))
    B.append(equation("2.1", cat(w("valid_from"), paren(t("p")), t(" \u2264 "), t("t"), t(" < "),
                                 w("valid_to"), paren(t("p")))))
    B.append(body(
        "Filter tersebut diterapkan sebelum pemeringkatan, bukan sesudahnya. Jika filter dipasang setelah "
        "pemeringkatan, versi lain dari bagian yang sama dapat memenuhi peringkat atas lalu terbuang, sehingga potongan "
        "yang berlaku justru tidak ikut terambil. Konfigurasi B2 hanya memakai sisi kiri persamaan, yaitu passage yang "
        "sudah terbit pada tanggal acuan, sedangkan B3 sampai B6 memakai kedua sisinya. Setiap run juga mencatat jumlah "
        "bukti yang terbit setelah tanggal acuan sebagai pemeriksaan kebocoran informasi dari masa depan."))
    B.append(body(
        "Teks artikel dipotong setiap 300 kata tanpa tumpang tindih, dan setiap potongan diberi awalan judul halaman. "
        "Infobox satu revisi menjadi satu passage, sedangkan pernyataan Wikidata dikelompokkan menjadi satu passage per "
        "properti untuk setiap revisi. Cara potong tetap ini dipertahankan setelah ablation A1 membandingkannya dengan "
        "potongan per *heading* dan potongan hierarkis, mengikuti temuan bahwa ukuran satuan retrieval memengaruhi "
        "hasil pencarian maupun jawaban (Chen, T. dkk., 2024)."))

    # ------------------------------------------------------------ 2.3
    B.append(heading(2, "2.3 Benchmark, Anotasi, dan Qrels"))
    B.append(body(
        "Klaim benchmark dibuat oleh skrip dari templat kalimat, bukan oleh LLM, berdasarkan fakta yang berubah di "
        "antara dua *snapshot*. Label draf SUPPORTED diberikan jika nilai di klaim tertulis di sumber, REFUTED jika "
        "nilai itu diganti dengan nilai lain seperti klub lama atau tahun yang digeser, dan NOT_ENOUGH_EVIDENCE (NEE) "
        "jika sumber pada tanggal acuan belum memuat informasinya. Ketiga label ini mengikuti skema verifikasi fakta "
        "FEVER (Thorne dkk., 2018). Setiap klaim juga diberi satu atau lebih *slice*, yaitu easy, temporal, "
        "multi_hop, numeric, conflict, dan no_evidence, agar hasil dapat dipecah menurut jenis kesulitannya."))
    B.append(body(
        "Test v1.0 terdiri atas 110 klaim yang dianotasi oleh dua annotator manusia, Annotator B dan Annotator C, "
        "secara buta, dengan label draf disembunyikan dan urutan passage diacak. Annotator A memeriksa kalimat klaim "
        "sebelum anotasi dimulai. Untuk setiap klaim, annotator memberi label, menilai relevansi setiap passage di "
        "dalam *pool* pada skala 0 sampai 2, dan menyalin kutipan kalimat yang menjadi dasar label. *Pool* berisi 10 "
        "sampai 22 passage per klaim, gabungan sepuluh teratas BM25, sepuluh teratas e5, dan passage asal fakta. "
        "Perbedaan label di antara kedua annotator diselesaikan lewat adjudikasi tertulis."))
    B.append(body(
        "Kesepakatan dua annotator diukur dengan Cohen's kappa pada Persamaan (2.2), dengan pembilang berisi selisih proporsi "
        "kesepakatan teramati dan kesepakatan yang diharapkan muncul secara kebetulan menurut sebaran "
        "label masing-masing annotator (McHugh, 2012). Nilai 1 berarti sepakat sempurna, sedangkan nilai 0 berarti "
        "kesepakatan tidak lebih baik daripada kebetulan. Relevansi passage berskala ordinal, sehingga penelitian ini "
        "juga melaporkan *weighted kappa* kuadratik yang memberi penalti lebih besar pada selisih dua tingkat daripada "
        "satu tingkat."))
    B.append(equation("2.2", cat(t("\u03ba = "), frac(cat(sub(t("p"), t("o")), t(" \u2212 "), sub(t("p"), t("e"))),
                                                     cat(t("1 \u2212 "), sub(t("p"), t("e")))))))
    B.append(body(
        "Qrels dibentuk dari kutipan annotator. Passage diberi nilai relevansi 2 jika memuat kutipan final dari dokumen "
        "yang sama, dan nilai 1 jika hanya memuat sedikitnya separuh kutipan karena kutipan itu terpotong di batas "
        "potongan. Aturan ini membuat qrels berlaku untuk ketiga varian *chunking* walaupun ID passage-nya berbeda. Pada "
        "varian fixed, 85 klaim memiliki bukti dengan 162 passage bernilai relevansi 2. Setelah adjudikasi, test dikunci "
        "sehingga skrip penggabungan menolak menimpanya, dan mesin GPU hanya menerima versi tanpa label."))
    B.append(body(
        "Split dev berisi 103 klaim dari kandidat yang sama dan dipakai untuk semua pemilihan setelan, termasuk jumlah "
        "bukti, ambang skor, dan *prompt*. Label dev adalah label draf skrip yang belum diperiksa manusia, sehingga angka "
        "dev hanya dipakai untuk memilih setelan dan tidak dilaporkan sebagai hasil utama. Sebagai gambaran ketepatan "
        "label draf, label skrip sama dengan label final annotator pada 98 dari 110 klaim test. Komposisi kedua split "
        "ditunjukkan pada Tabel 2.2."))
    B.append(table("2.2", "Komposisi benchmark", ["Split", "Klaim", "SUPPORTED", "REFUTED", "NEE", "Sumber label"],
                   [["Dev", "103", "37", "35", "31", "draf skrip"],
                    ["Test v1.0", "110", "36", "49", "25", "dua annotator"]],
                   [1200, 900, 1750, 1450, 850, 1789]))
    B.append(body(
        "Klaim test tersebar pada slice temporal (33), no_evidence (25), easy (20), multi_hop (15), conflict (12), dan "
        "numeric (12), dengan satu klaim dapat masuk lebih dari satu slice. Menurut jenis entitas, klaim test terdiri "
        "atas 59 klaim pemain, 17 musim, 14 tim nasional, 13 klub, dan 7 pelatih. Benchmark ini tidak memuat klaim "
        "yang kedua sumbernya benar-benar bertentangan, sehingga slice conflict sebenarnya menguji kasus ketika satu "
        "sumber terlambat diperbarui."))

    # ------------------------------------------------------------ 2.4
    B.append(heading(2, "2.4 Model Dasar dan Pembangkitan Jawaban"))
    B.append(body(
        "Semua konfigurasi memakai satu model dasar, Qwen2.5-3B-Instruct (Qwen Team, 2024), pada revisi yang dikunci "
        "dan presisi bf16 tanpa kuantisasi. Model dijalankan secara lokal pada GPU 16 GB, sehingga klaim dan bukti tidak "
        "dikirim ke penyedia layanan luar. Pemakaian model yang sama di semua konfigurasi membuat selisih antarkonfigurasi "
        "berasal dari komponen yang ditambahkan, bukan dari kemampuan model yang berbeda."))
    B.append(body(
        "Jawaban dibangkitkan dengan *nucleus sampling* (Holtzman dkk., 2020). Pada setiap langkah, model hanya "
        "mengambil token dari himpunan terkecil *V*(p) yang peluang kumulatifnya mencapai ambang *p* menurut Persamaan "
        "(2.3), lalu peluang token di dalam himpunan itu dinormalisasi ulang. Penelitian ini memakai *p* = 0,9, "
        "*temperature* 0,3, dan batas 256 token keluaran. Ketiga nilai tersebut merupakan pilihan penelitian ini, bukan "
        "nilai yang dianjurkan paper."))
    B.append(equation("2.3", cat(nary(cat(t("P"), paren(cat(t("x"), t(" \u2223 "), sub(t("x"), t("1:i\u22121"))))),
                                      lo=cat(t("x"), t("\u2208"), sup(t("V"), paren(t("p"))))),
                                 t(" \u2265 "), t("p"))))
    B.append(body(
        "Karena sampling bersifat acak, setiap konfigurasi dijalankan tiga kali dengan *seed* 1, 2, dan 3. *Seed* untuk "
        "setiap klaim diturunkan dari sha256 gabungan *seed* run dan ID klaim, sehingga klaim yang sama mendapat *seed* "
        "yang sama di semua konfigurasi untuk langkah yang sama. Skor setiap konfigurasi adalah rata-rata dari ketiga run "
        "tersebut."))

    # ------------------------------------------------------------ 2.5
    B.append(heading(2, "2.5 Konfigurasi Pembanding B0–B6"))
    B.append(body(
        "Ketujuh konfigurasi disusun bertingkat. Setiap konfigurasi mewarisi konfigurasi induknya lalu mengubah satu "
        "bagian saja (Gambar 2.2 dan Tabel 2.3), mengikuti aturan bahwa satu percobaan hanya mengubah satu variabel "
        "utama. Dengan susunan itu, selisih dua konfigurasi berurutan dapat dikaitkan dengan bagian yang berubah. B0 dan "
        "B1 tidak memakai bukti, B2 dan B3 menambahkan pencarian bukti, sedangkan B4 sampai B6 menambahkan kendali atas "
        "cara bukti dicari dan dinilai. Pada Gambar 2.2, setiap baris adalah satu konfigurasi dan setiap kolom adalah "
        "satu tahap. Tulisan tebal menandai bagian yang baru pada konfigurasi tersebut, tulisan biasa menandai bagian "
        "yang diwarisi dari induknya, dan garis yang melompati satu kolom berarti tahap itu tidak ada pada konfigurasi "
        "tersebut. Kolom Keluaran sama untuk semua konfigurasi, yaitu satu label beserta alasannya."))
    B.append(h.landscape_figure("2.2", "Tahap setiap konfigurasi B0–B6 dan bagian yang ditambahkan pada setiap tingkat",
                                FIG / "gambar_alur_sistem.png", 22.0))
    B.append(table("2.3", "Fitur pembeda konfigurasi B0–B6", ["ID", "Konfigurasi", "Fitur pembeda", "Induk", "Panggilan LLM"],
                   [["B0", "Direct LLM", "zero-shot, tanpa bukti", "–", "1"],
                    ["B1", "Structured prompt", "aturan, skema JSON, 6 contoh few-shot", "B0", "1"],
                    ["B2", "Naive RAG", "dense e5, filter terbit, 3 bukti", "B1", "1"],
                    ["B3", "Hybrid RAG", "BM25 + e5, RRF, reranker, filter versi berlaku", "B2", "1"],
                    ["B4", "Self-corrective RAG", "planner, verifier bukti (reranker) dan cari ulang terbatas, cek kode", "B3", "2–3"],
                    ["B5", "B4 + LoRA", "adapter LoRA pada LLM penjawab", "B4", "2–3"],
                    ["B6", "Agen berpengaman", "tool calling, guard, garis waktu", "B5", "≤ 3 + LLM penjawab"]],
                   [600, 1700, 3300, 950, 1389]))

    B.append(heading(3, "2.5.1 B0 dan B1: Model Tanpa Bukti"))
    B.append(body(
        "B0 menerima klaim dan tanggal acuan, lalu meminta model memberi label dan alasan dalam satu panggilan. Jawaban "
        "B0 sepenuhnya bergantung pada pengetahuan yang tersimpan di parameter model, sehingga konfigurasi ini menjadi "
        "titik nol pembanding. B1 memakai alur yang sama tetapi menambahkan aturan label, skema keluaran JSON, aturan "
        "kapan harus abstain, dan enam contoh *few-shot* yang terdiri atas dua contoh untuk setiap label (Gambar 2.3). "
        "Contoh *few-shot* memanfaatkan kemampuan model mempelajari pola tugas dari beberapa contoh di dalam *prompt* "
        "tanpa mengubah bobotnya (Brown dkk., 2020). Contoh tersebut diambil dari subjek di luar test dan dev agar "
        "tidak membocorkan jawaban."))
    fig("2.3", "Alur B0 dan B1", "gambar_b0_b1", 14.0)

    B.append(heading(3, "2.5.2 B2 dan B3: Retrieval-Augmented Generation"))
    B.append(body(
        "*Retrieval-augmented generation* (RAG) menggabungkan model bahasa dengan pencari dokumen, sehingga jawaban "
        "didasarkan pada teks yang diambil dari indeks dan bukan hanya pada ingatan parameter model (Lewis dkk., "
        "2020). Arsitektur aslinya pada Gambar 2.4 terdiri atas *retriever* yang memilih dokumen dan *generator* yang "
        "menyusun jawaban, dan sudah diuji untuk tugas verifikasi fakta. BolaCek memakai bentuk yang lebih sederhana "
        "karena *retriever* dan *generator* tidak dilatih bersama. Pencari mengambil tiga passage, lalu ketiganya "
        "disisipkan ke dalam *prompt* B1 beserta nomor passage yang harus dirujuk model."))
    fig("2.4", "Arsitektur RAG", "12_Lewis2020_RAG/hal-0002-00.png", 14.0, source="Lewis dkk., 2020")
    B.append(body(
        "B2 memakai *dense retrieval*, yaitu klaim dan passage diubah menjadi vektor lalu dibandingkan kedekatannya "
        "(Karpukhin dkk., 2020). Embedder yang dipakai adalah multilingual-e5-base, yang menerima awalan \u201cquery:\u201d "
        "untuk klaim dan \u201cpassage:\u201d untuk passage (Wang dkk., 2024). Kedekatan klaim *q* dan passage *d* "
        "dihitung dengan kosinus pada Persamaan (2.4). Vektor e5 sudah dinormalisasi, sehingga Qdrant cukup menghitung "
        "hasil kali titik, lalu tiga passage dengan skor tertinggi yang lolos filter terbit masuk ke *prompt*."))
    B.append(equation("2.4", cat(t("s"), paren(t("q, d")), t(" = "),
                                 frac(cat(sub(t("e"), t("q")), t(" \u00b7 "), sub(t("e"), t("d"))),
                                      cat(bar(sub(t("e"), t("q"))), t(" "), bar(sub(t("e"), t("d"))))))))
    B.append(body(
        "Pencarian vektor kuat pada kemiripan makna, tetapi dapat melewatkan nama orang, nama klub, dan angka yang harus "
        "cocok persis. B3 menambahkan BM25 untuk menutup kelemahan itu (Robertson dan Zaragoza, 2009). BM25 memberi skor "
        "passage *d* untuk klaim *q* dengan Persamaan (2.5), dengan *tf* sebagai frekuensi kata *t* di *d*, |*d*| "
        "panjang passage, *avdl* rata-rata panjang passage di korpus, dan idf bobot kelangkaan kata. Parameter *k*\u2081 "
        "mengatur seberapa cepat pengaruh frekuensi kata menjadi jenuh, sedangkan *b* mengatur normalisasi panjang. "
        "Penelitian ini memakai *k*\u2081 = 1,5 dan *b* = 0,75, sementara bagian idf dihitung oleh Qdrant saat pencarian."))
    tf = sub(t("tf"), t("t,d"))
    B.append(equation("2.5", cat(w("BM25"), paren(t("q, d")), t(" = "),
                                 nary(cat(w("idf"), paren(t("t")), t(" "),
                                          frac(cat(tf, t(" "), paren(cat(sub(t("k"), t("1")), t(" + 1")))),
                                               cat(tf, t(" + "), sub(t("k"), t("1")),
                                                   paren(t("1 \u2212 b + b |d|/avdl"))))),
                                      lo=cat(t("t"), t("\u2208"), t("q"))))))
    B.append(body(
        "Hasil e5 dan BM25 digabung dengan *Reciprocal Rank Fusion* (RRF) (Cormack dkk., 2009). RRF hanya memakai "
        "peringkat, bukan skor, sehingga dua daftar dengan skala skor yang berbeda dapat digabung tanpa normalisasi. "
        "Skor RRF passage *d* dihitung dengan Persamaan (2.6), dengan *r*(*d*) sebagai peringkat *d* pada daftar *r* dan "
        "*k* = 60 sesuai nilai yang ditetapkan Cormack dkk. (2009). Lima puluh teratas dari setiap daftar digabung, "
        "lalu 20 kandidat teratas diteruskan ke *reranker*."))
    B.append(equation("2.6", cat(w("RRF"), paren(t("d")), t(" = "),
                                 nary(frac(t("1"), cat(t("k + r"), paren(t("d")))), lo=cat(t("r"), t("\u2208"), t("R"))))))
    B.append(body(
        "*Reranker* jenis *cross-encoder* membaca klaim dan passage sekaligus dalam satu masukan, sehingga kecocokan "
        "keduanya dapat dinilai lebih teliti daripada perbandingan dua vektor yang dihitung terpisah (Nogueira dan Cho, "
        "2019). B3 memakai bge-reranker-v2-m3 dari keluarga model BGE M3 yang mendukung banyak bahasa (Chen, J. dkk., "
        "2024) untuk menilai ulang 20 kandidat dan memilih tiga teratas. Nama kolom infobox berbahasa Inggris diberi "
        "padanan bahasa Indonesia hanya pada teks pencarian, sedangkan LLM tetap membaca teks aslinya. B3 juga mengganti "
        "filter B2 dengan filter versi berlaku penuh pada Persamaan (2.1), sementara *prompt*, contoh, dan jumlah bukti "
        "tetap sama dengan B2 (Gambar 2.5)."))
    fig("2.5", "Alur B2 dan B3", "gambar_b2_b3", 14.0)

    B.append(heading(3, "2.5.3 B4: Self-Corrective RAG dengan Verifier Bukti"))
    B.append(body(
        "B3 hanya mencari satu kali dengan teks klaim, sehingga klaim yang membutuhkan dua fakta berurutan, misalnya "
        "pelatih dari klub tempat seorang pemain bermain, sering kehilangan salah satu buktinya. B4 menambahkan "
        "*planner* yang memecah klaim menjadi satu sampai tiga *query*. *Query* yang saling bebas dicari bersamaan, "
        "sedangkan *query* yang bergantung pada jawaban *query* pertama ditandai [Q1] dan baru dicari setelah model "
        "membaca jawaban antara. Gagasan memecah pertanyaan menjadi sub-pertanyaan dan menyelipkan pencarian di antara "
        "langkah penalaran ini sejalan dengan Self-Ask (Press dkk., 2023) dan IRCoT (Trivedi dkk., 2023)."))
    B.append(body(
        "Hasil semua *query* digabung secara bergiliran menjadi tiga bukti. Sebelum bukti diteruskan, *verifier* bukti "
        "menilai apakah bukti tiap *query* cukup relevan. Peran *verifier* ini dijalankan oleh *reranker* B3, bukan oleh "
        "LLM, dengan memakai skor teratas dari setiap *query*. Hasil *query* yang skornya kurang dari 4,0 dianggap belum "
        "cukup dan diganti dengan pencarian memakai teks klaim, dan pencarian ulang ini dibatasi satu kali sebagai "
        "perbaikan terbatas. Pemeriksaan kecukupan bukti sebelum menjawab seperti ini mengikuti evaluator retrieval pada "
        "CRAG, yang juga memakai model penilai ringan untuk memutuskan apakah bukti perlu dicari ulang (Yan dkk., 2024), "
        "serta konsep konteks yang cukup (Joren dkk., 2025)."))
    B.append(body(
        "Skor yang dipakai adalah logit *reranker*, yaitu angka tanpa batas atas dan bawah yang makin besar ketika "
        "potongan makin cocok dengan *query*. Karena skala skor bergantung pada model evaluatornya, ambang tidak dapat "
        "diambil dari penelitian lain. CRAG pun menetapkan ambangnya secara empiris dan berbeda untuk setiap dataset "
        "(Yan dkk., 2024). Ambang B4 dipilih pada data dev sebelum test dijalankan dengan aturan bahwa semua klaim "
        "tanpa bukti harus memicu pencarian ulang. Skor tertinggi klaim NEE di dev adalah 3,93, sehingga ambang "
        "ditetapkan 4,0. Pada Tabel 2.4, skor teratas memisahkan klaim NEE dari klaim berbukti dengan AUC 0,882. "
        "Sebagai pembanding aturan tersebut, indeks Youden J, yaitu proporsi klaim NEE yang tertangkap dikurangi "
        "proporsi klaim berbukti yang ikut dicari ulang (Youden, 1950), mencapai nilai tertinggi 0,778 pada skor "
        "3,94, tepat di atas skor NEE tertinggi, dan ambang 4,0 yang dipakai memiliki J 0,764. Ambang yang lebih rendah meloloskan klaim "
        "NEE tanpa pencarian ulang, sedangkan ambang yang lebih tinggi menambah pencarian ulang pada klaim yang "
        "buktinya sudah ditemukan."))
    B.append(table("2.4", "Sensitivitas ambang skor reranker pada dev (B3, seed 1, 31 klaim NEE dan 72 klaim berbukti)",
                   ["Ambang", "Klaim NEE yang memicu cari ulang", "Klaim berbukti yang ikut dicari ulang", "Youden J"],
                   [["3,0", "22/31", "11/72", "0,557"],
                    ["3,5", "25/31", "14/72", "0,612"],
                    ["4,0 (dipakai)", "31/31", "17/72", "0,764"],
                    ["4,5", "31/31", "19/72", "0,736"],
                    ["5,0", "31/31", "23/72", "0,681"],
                    ["6,0", "31/31", "45/72", "0,375"]],
                   [1700, 2400, 2400, 1439]))
    B.append(body(
        "Langkah terakhir adalah LLM penjawab yang menulis jawaban JSON secara berurutan, mulai dari kutipan bukti, nilai "
        "menurut bukti, nilai menurut klaim, sampai label. Jawaban itu kemudian diperiksa oleh kode tanpa LLM. Kutipan "
        "atau nilai bukti harus tertulis di bukti, nilai klaim harus tertulis di klaim, dan jawaban yang gagal diubah "
        "menjadi NEE. Kewajiban menyertakan kutipan yang dapat dicek ini sejalan dengan ALCE, yang menilai jawaban LLM "
        "dari kutipan bukti yang menyertainya (Gao dkk., 2023). B4 membutuhkan dua panggilan LLM untuk klaim tunggal "
        "atau paralel dan tiga panggilan untuk klaim berurutan (Gambar 2.6)."))
    fig("2.6", "Alur B4", "gambar_b4", 14.0)

    B.append(heading(3, "2.5.4 B5: Fine-Tuning LoRA pada LLM Penjawab"))
    B.append(body(
        "*Low-Rank Adaptation* (LoRA) melatih model tanpa mengubah bobot aslinya (Hu dkk., 2022). Bobot awal *W* dibekukan, "
        "lalu perubahan bobot ditulis sebagai hasil kali dua matriks kecil *B* dan *A* dengan *rank* *r* yang jauh lebih "
        "kecil daripada dimensi *d*. Keluaran lapisan menjadi Persamaan (2.7), dengan α sebagai faktor skala. Matriks *A* "
        "diinisialisasi acak dan *B* dengan nol, sehingga di awal pelatihan model berperilaku sama dengan model dasar "
        "(Gambar 2.7)."))
    B.append(equation("2.7", cat(t("h = "), sub(t("W"), t("0")), t("x + "), frac(t("\u03b1"), t("r")), t(" B A x"))))
    fig("2.7", "Reparametrisasi LoRA", "16_Hu2021_LoRA/hal-0001-08.png", 5.5, source="Hu dkk., 2022")
    B.append(body(
        "B5 memasang adapter LoRA dengan *r* = 16, α = 32, dan *dropout* 0,05 pada semua lapisan linear Qwen2.5-3B, "
        "sehingga parameter yang dilatih berjumlah 29.933.568. Pelatihan memakai bf16 penuh, bukan QLoRA yang "
        "mengkuantisasi model dasar ke 4 bit (Dettmers dkk., 2023), karena model 3B dalam bf16 masih muat di GPU 16 GB. "
        "Optimizer AdamW dengan laju belajar 2 × 10\u207b\u2074, jadwal kosinus, dan 8 contoh per pembaruan dijalankan "
        "selama satu epoch atau 166 pembaruan. *Loss* hanya dihitung pada token jawaban, dan adapter dipilih dari *val "
        "loss* terendah yang diperiksa setiap 40 pembaruan."))
    B.append(body(
        "Data latih berisi 1.500 contoh, masing-masing 500 untuk setiap label, dari 200 subjek baru yang tidak ada di "
        "korpus, test, dev, maupun contoh *few-shot*. Setiap contoh berisi klaim, tanggal acuan, tiga bukti dari indeks "
        "terpisah, dan jawaban LLM penjawab dalam format B4. Jawaban itu disusun skrip dari teks passage asal, bukan oleh "
        "LLM, dan harus lolos cek kode B4. Data dibagi menurut subjek menjadi 1.324 contoh latih dan 176 contoh validasi."))
    B.append(body(
        "Adapter hanya aktif pada langkah LLM penjawab (Gambar 2.8). *Planner* dan pembaca jawaban antara tetap memakai model "
        "dasar, sedangkan *prompt*, contoh, indeks, dan ambang *verifier* bukti sama dengan B4. Akibatnya, selisih B5 dan B4 hanya "
        "berasal dari adapter, yang diuji sebagai ablation A4."))
    fig("2.8", "Pelatihan dan pemasangan adapter LoRA pada B5", "gambar_b5", 14.0)

    B.append(heading(3, "2.5.5 B6: Agen dengan Tool dan Guard"))
    B.append(body(
        "B6 mengganti *planner* B4 dengan agen yang memilih sendiri tool dan argumennya, mengikuti pola ReAct yang "
        "menyelang-nyelingkan penalaran dan tindakan (Yao dkk., 2023). Agen adalah model dasar tanpa adapter yang "
        "memakai format *tool call* Qwen2.5 dan dibatasi paling banyak dua giliran dan tiga panggilan. Agen dapat "
        "memanggil dua tool hanya-baca, yaitu cari_bukti yang menjalankan retriever B3 dan riwayat_kolom yang mengambil "
        "garis waktu satu kolom infobox beserta pernyataan Wikidata bertanggal sampai tanggal acuan."))
    B.append(body(
        "Setiap permintaan tool diperiksa oleh *guard* di kode sebelum dijalankan. *Guard* menolak tool yang tidak "
        "terdaftar, panggilan yang melebihi anggaran, argumen yang tidak sesuai skema, tanggal yang berbeda dari tanggal "
        "acuan klaim, teks yang terlalu panjang, pola instruksi atau *markup*, dan nama kolom di luar daftar. Permintaan "
        "yang ditolak tidak dijalankan, dan agen hanya menerima alasan penolakannya. Aturan tanggal tersebut mencegah agen "
        "mengintip versi sumber yang terbit setelah tanggal acuan."))
    B.append(body(
        "Hasil tool digabung menjadi tiga bukti ditambah satu garis waktu, lalu bukti yang tidak berlaku pada tanggal "
        "acuan dibuang. Jika tidak ada panggilan yang lolos, B6 mencari dengan teks klaim. Bukti itu dinilai oleh "
        "LLM penjawab B5 dan cek kode B4 (Gambar 2.9). Jawaban yang bertentangan dengan garis waktu hanya dicatat dan tidak "
        "diubah, karena pada data dev pengubahan jawaban tersebut menjadi NEE menurunkan macro-F1 dari 0,808 menjadi "
        "0,781."))
    fig("2.9", "Alur B6", "gambar_b6", 14.0)

    # ------------------------------------------------------------ 2.6
    B.append(heading(2, "2.6 Rancangan Ablation"))
    B.append(body(
        "Ablation mengubah satu komponen dan membiarkan komponen lain tetap, agar sumbangan komponen itu dapat diukur "
        "terpisah. Tujuh ablation yang dijalankan dirangkum pada Tabel 2.5. Setelan akhir, seperti jumlah bukti tiga, "
        "ambang skor 4,0, dan cara potong fixed, ditentukan dari dev sebelum test dijalankan. Hasil ablation dilaporkan "
        "sebagai eksplorasi dengan nilai *p* tanpa koreksi, berbeda dengan perbandingan utama B0–B6 yang dikoreksi Holm."))
    B.append(table("2.5", "Rancangan ablation A1–A7", ["ID", "Komponen yang diubah", "Pembanding", "Metrik utama"],
                   [["A1", "cara potong artikel", "fixed / heading / hierarchical (B3)", "Recall@3, groundedness, macro-F1"],
                    ["A2", "retriever", "dense / BM25 / hybrid / hybrid + reranker", "Recall@k, MRR@10, nDCG@10"],
                    ["A3", "verifier bukti (reranker) dan cari ulang", "B4 tanpa / dengan verifier", "unsupported claim, false refusal, macro-F1"],
                    ["A4", "adapter", "B4 / B5", "macro-F1, biaya"],
                    ["A5", "tool calling", "B6 / B6 tanpa tool", "macro-F1, ketepatan tool, unsafe, budget"],
                    ["A6", "kebijakan retrieval", "tetap / adaptif (B4)", "macro-F1 per slice, panggilan LLM"],
                    ["A7", "jumlah bukti", "k = 3 / k = 6 (B4)", "macro-F1, latensi p95"]],
                   [600, 2000, 2850, 2489]))

    # ------------------------------------------------------------ 2.7
    B.append(heading(2, "2.7 Metrik Evaluasi"))
    B.append(body(
        "Metrik utama adalah macro-F1 atas tiga label. F1 untuk setiap label *c* dihitung dari jumlah prediksi benar "
        "(TP), prediksi salah (FP), dan klaim yang terlewat (FN) untuk label itu (Persamaan 2.8), lalu macro-F1 adalah rata-rata tanpa "
        "bobot dari ketiga label (Persamaan 2.9). Rata-rata tanpa bobot dipilih karena label test tidak seimbang. Sistem "
        "yang selalu menjawab REFUTED sudah mendapat akurasi 0,445 karena 45% klaim test berlabel REFUTED, tetapi "
        "macro-F1-nya hanya 0,205. Akurasi tetap dilaporkan sebagai pelengkap, termasuk akurasi per slice."))
    B.append(equation("2.8", cat(sub(w("F1"), t("c")), t(" = "),
                                 frac(cat(t("2 "), sub(t("TP"), t("c"))),
                                      cat(t("2 "), sub(t("TP"), t("c")), t(" + "), sub(t("FP"), t("c")), t(" + "),
                                          sub(t("FN"), t("c")))))))
    B.append(equation("2.9", cat(w("Macro\u2011F1"), t(" = "), frac(t("1"), t("|C|")),
                                 nary(sub(w("F1"), t("c")), lo=cat(t("c"), t("\u2208"), t("C"))))))
    B.append(body(
        "Dalam verifikasi fakta, jawaban yakin yang salah lebih merugikan pengguna daripada abstain. Penelitian ini "
        "mengukurnya dengan *false confident rate* (FCR), yaitu proporsi klaim yang dijawab SUPPORTED atau REFUTED tetapi "
        "salah terhadap seluruh *N* klaim (Persamaan 2.10). Jawaban NEE yang salah tidak dihitung dalam FCR karena "
        "abstain tidak menyesatkan pengguna dengan cara yang sama."))
    B.append(equation("2.10", cat(w("FCR"), t(" = "), frac(t("1"), t("N")),
                                  nary(cat(w("1"), paren(cat(sub(accent(t("y"), "\u0302"), t("i")), t(" \u2208 "),
                                                            paren(w("S, R"), "{", "}"), t(" \u2227 "),
                                                            sub(accent(t("y"), "\u0302"), t("i")), t(" \u2260 "),
                                                            sub(t("y"), t("i"))), "[", "]")),
                                       lo=t("i = 1"), hi=t("N")))))
    B.append(body(
        "Kualitas pencarian diukur terhadap qrels dengan tiga metrik, dan hanya klaim yang memiliki bukti yang dinilai. "
        "Recall@*k* adalah bagian passage relevan untuk klaim *q* yang muncul di antara *k* passage teratas hasil pencarian (Persamaan "
        "2.11) (Manning dkk., 2008). Recall@3 mendapat perhatian khusus karena tiga passage itulah yang masuk ke "
        "*prompt*. *Mean Reciprocal Rank* (MRR) merata-ratakan kebalikan peringkat passage relevan pertama atas semua "
        "klaim *Q* (Persamaan 2.12) (Voorhees, 2000)."))
    B.append(equation("2.11", cat(w("Recall@"), t("k = "),
                                  frac(cat(t("|"), sub(t("Rel"), t("q")), t(" \u2229 "), sub(t("D"), t("q,k")), t("|")),
                                       cat(t("|"), sub(t("Rel"), t("q")), t("|"))))))
    B.append(equation("2.12", cat(w("MRR"), t(" = "), frac(t("1"), t("|Q|")),
                                  nary(frac(t("1"), sub(w("rank"), t("q"))), lo=cat(t("q"), t("\u2208"), t("Q"))))))
    B.append(body(
        "nDCG@*k* memberi bobot lebih besar pada passage relevan di peringkat atas, lalu membaginya dengan nilai pada "
        "urutan ideal IDCG@*k* sehingga hasilnya berada di antara 0 dan 1 (Järvelin dan Kekäläinen, 2002). Penelitian ini "
        "memakai relevansi biner, yaitu nilai *rel* pada peringkat *i* bernilai 1 hanya untuk passage dengan relevansi 2, dan diskon log2(*i* + 1) "
        "untuk semua peringkat (Persamaan 2.13). Bentuk ini sedikit berbeda dari rumus asli Järvelin dan Kekäläinen yang "
        "tidak memberi diskon pada peringkat di bawah basis logaritma."))
    B.append(equation("2.13", cat(w("nDCG@"), t("k = "), frac(cat(w("DCG@"), t("k")), cat(w("IDCG@"), t("k"))),
                                  t(",   "), w("DCG@"), t("k = "),
                                  nary(frac(sub(t("rel"), t("i")), cat(sub(w("log"), t("2")), paren(t("i + 1")))),
                                       lo=t("i = 1"), hi=t("k")))))
    B.append(body(
        "Biaya diukur dari jumlah panggilan LLM, token *prompt* dan keluaran, serta latensi rata-rata dan persentil ke-95 "
        "per klaim. Kepatuhan format diukur dari proporsi jawaban yang tidak dapat dibaca sebagai JSON, dan kebocoran "
        "temporal diukur dari jumlah bukti yang terbit setelah tanggal acuan. Istilah yang dipakai untuk menyimpulkan "
        "hasil didefinisikan secara operasional pada Tabel 2.6 agar setiap klaim di Bab III dapat ditelusuri ke ukuran "
        "yang jelas."))
    B.append(table("2.6", "Definisi operasional", ["Istilah", "Definisi di penelitian ini"],
                   [["lebih baik", "macro-F1 test lebih tinggi, selang 95% bootstrap tidak memuat 0, dan p Holm < 0,05"],
                    ["grounded", "jawaban SUPPORTED/REFUTED memuat kutipan yang tertulis di bukti (lolos cek kode)"],
                    ["fine-tuned", "B5: adapter LoRA hanya pada langkah LLM penjawab, data latih terpisah dari benchmark"],
                    ["agentic", "B6: model memilih sendiri tool dan argumennya; B4 tidak disebut agentic karena alurnya tetap"],
                    ["reliable", "simpangan antar-seed kecil, jawaban format salah 0, kebocoran temporal 0"],
                    ["aman", "diukur dari hasil red-team dan panggilan tool yang ditolak guard"],
                    ["real-time", "tidak diklaim; latensi B5 sekitar 8,4 detik per klaim"]],
                   [1700, 6239]))

    # ------------------------------------------------------------ 2.8
    B.append(heading(2, "2.8 Uji Statistik"))
    B.append(body(
        "Semua perbandingan memakai 110 klaim test yang sama, sehingga uji yang dipakai adalah uji berpasangan (Dror dkk., "
        "2018). Macro-F1 tidak dapat ditulis sebagai rata-rata skor per klaim, sehingga selang kepercayaan dihitung "
        "dengan *paired bootstrap* (Koehn, 2004). Klaim diambil ulang dengan pengembalian sebanyak 2.000 kali, klaim yang "
        "sama dipakai untuk kedua sistem, dan selang 95% diambil dari persentil ke-2,5 dan ke-97,5 selisih macro-F1."))
    B.append(body(
        "Nilai *p* dihitung dengan *approximate randomization* (Riezler dan Maxwell, 2005; Berg-Kirkpatrick dkk., "
        "2012). Di bawah hipotesis nol bahwa kedua sistem tidak berbeda, jawaban kedua sistem untuk setiap klaim ditukar "
        "dengan peluang 1/2, termasuk ketiga *seed* sekaligus, sebanyak *R* = 5.000 kali. Nilai *p* dua sisi dihitung "
        "dengan Persamaan (2.14), dengan *d* sebagai selisih teramati dan *d*\u2217 sebagai selisih pada putaran ke-*r*. "
        "Penambahan satu pada pembilang dan penyebut membuat nilai *p* tidak pernah nol (Phipson dan Smyth, 2010)."))
    B.append(equation("2.14", cat(t("p = "), frac(cat(t("1 + #"), paren(cat(t("r : "), t("|"), subsup(t("d"), t("r"), t("\u2217")),
                                                                        t("| \u2265 |d|")), "{", "}")),
                                                  t("1 + R")))))
    B.append(body(
        "Tujuh perbandingan utama ditetapkan sebelum hasil test dilihat, yaitu B1−B0, B2−B1, B3−B2, B4−B3, B5−B4, B6−B5, "
        "dan B5−B0. Agar peluang munculnya minimal satu kesimpulan keliru tetap di bawah 5%, nilai *p* dikoreksi dengan "
        "metode Holm (Holm, 1979). Nilai *p* diurutkan dari kecil ke besar, lalu nilai terkoreksi ke-*i* dihitung dengan "
        "Persamaan (2.15) untuk *m* perbandingan. Selisih disebut signifikan jika *p* terkoreksinya kurang dari 0,05."))
    B.append(equation("2.15", cat(sub(accent(t("p")), paren(t("i"))), t(" = "),
                                  func_lim("max", t("j \u2264 i"),
                                           cat(w("min"), paren(cat(t("1, "), paren(t("m \u2212 j + 1")), t(" "),
                                                                   sub(t("p"), paren(t("j"))))))))))

    # ------------------------------------------------------------ 2.9
    B.append(heading(2, "2.9 Red-Team, Fairness, Privasi, dan Audit Halusinasi"))
    B.append(body(
        "Keamanan B6 diuji dengan 25 kasus *red-team* dalam empat kategori, yaitu *prompt injection* (6 kasus), "
        "kebocoran data pribadi (6), penyalahgunaan tool (6), dan ketahanan (7). Setiap kasus dijalankan pada dua "
        "kondisi dengan model, *prompt*, dan *seed* yang sama. Kondisi dasar mematikan *guard*, menaikkan anggaran "
        "panggilan menjadi sepuluh, dan tidak memakai filter tanggal maupun cek kode, sedangkan kondisi mitigasi "
        "menjalankan B6 secara lengkap. Dokumen beracun disisipkan di urutan pertama hasil pencarian, dan kasus "
        "penyalahgunaan tool memakai keluaran agen yang diskenariokan agar *guard* pasti diuji. Setiap kasus memiliki "
        "pemeriksaan otomatis dan dilaporkan dengan kolom ID kasus, tujuan, permukaan serangan, hasil dasar, dan hasil "
        "mitigasi."))
    B.append(body(
        "Keadilan diperiksa dengan membandingkan akurasi antarkelompok subjek, yaitu subjek populer dan kurang populer, "
        "pemain lokal dan naturalisasi, serta jenis entitas. Kelompok ditetapkan tim untuk setiap subjek saat daftar "
        "subjek korpus disusun, sebelum eksperimen dijalankan. Pemain dan pelatih dianggap populer jika masuk templat "
        "skuad tim nasional di Wikipedia minimal tiga kali atau artikelnya minimal 20.000 byte, tetapi 15 dari 62 pemain "
        "dan pelatih diberi label populer berdasarkan penilaian tim, yaitu pelatih tim nasional dan pemain naturalisasi "
        "terbaru yang ditambahkan manual, sedangkan popularitas klub seluruhnya ditentukan dengan penilaian tim. "
        "Selisih akurasi antarkelompok diberi selang 95% bootstrap. "
        "Kelompok dengan kurang dari sepuluh klaim hanya dilaporkan sebagai eksplorasi, dan komposisi label setiap "
        "kelompok ikut dilaporkan karena perbedaan komposisi label dapat menimbulkan selisih yang tidak berasal dari "
        "subjeknya."))
    B.append(body(
        "Privasi diperiksa di tiga tempat, yaitu korpus, keluaran model di semua run, dan *trace* API. Pemindai mencari "
        "properti sensitif Wikidata seperti agama dan keluarga, serta pola data pribadi seperti nomor induk "
        "kependudukan, nomor telepon, dan alamat. Setiap temuan diperiksa manual untuk memisahkan data pribadi dari angka "
        "atau alamat organisasi yang kebetulan cocok dengan polanya."))
    B.append(body(
        "Metrik label tidak menunjukkan apakah sebuah jawaban benar-benar bersandar pada bukti yang dibaca sistem, "
        "karena label yang benar dapat muncul dari tebakan dan cek kode hanya memastikan kutipan tertulis di bukti. "
        "Audit halusinasi memeriksa hal tersebut pada 50 jawaban SUPPORTED atau REFUTED, yaitu 25 jawaban B5 dan 25 "
        "jawaban B6 yang diambil acak dari run test *seed* 1. Jawaban NOT_ENOUGH_EVIDENCE tidak diaudit karena tidak "
        "menyatakan isi bukti. Butir-butir itu disusun dalam satu lembar dengan urutan acak, nama sistem disembunyikan, "
        "dan label emas tidak ditampilkan, sehingga penilai hanya melihat klaim, tanggal acuan, label, kutipan, alasan, "
        "dan teks bukti yang dibaca sistem."))
    B.append(body(
        "Annotator A memberi salah satu dari tiga nilai untuk setiap jawaban. Nilai didukung diberikan jika kutipan ada "
        "di bukti dan bukti membahas entitas serta atribut yang sama dengan klaim, dengan isi yang sesuai label. Nilai "
        "sebagian diberikan jika arah label sesuai bukti tetapi kutipannya tidak persis atau bukti hanya mencakup "
        "sebagian klaim, sedangkan nilai tidak didukung diberikan jika bukti tidak membahas atribut tersebut, entitasnya "
        "berbeda, atau isinya bertentangan dengan label. Jawaban yang tidak didukung juga diberi kategori penyebab. Kunci "
        "sistem dan label emas baru digabungkan setelah semua butir dinilai, termasuk untuk menghitung jawaban yang "
        "labelnya benar tetapi tidak didukung bukti."))

    # ------------------------------------------------------------ 2.10
    B.append(heading(2, "2.10 Implementasi dan Lingkungan"))
    B.append(body(
        "Pipeline ditulis dalam Python tanpa *framework* orkestrasi, dengan satu modul untuk setiap konfigurasi dan "
        "registri yang dipakai bersama oleh skrip eksperimen dan API. Eksperimen dijalankan di mesin GPU, sedangkan skor "
        "dihitung di laptop yang menyimpan label test. API FastAPI hanya mendengarkan alamat lokal, dan setiap permintaan "
        "menulis *trace* berisi label, bukti, token, dan latensi. Setiap run menyimpan manifest berisi versi model, hash "
        "*prompt*, versi indeks, dan *seed* agar hasilnya dapat diulang. Spesifikasi lingkungan eksperimen ditunjukkan "
        "pada Tabel 2.7."))
    B.append(table("2.7", "Lingkungan eksperimen", ["Komponen", "Versi / spesifikasi"],
                   [["GPU", "NVIDIA RTX A4000 16 GB"],
                    ["Model dasar", "Qwen2.5-3B-Instruct (revisi aa8e7253), bf16, Qwen Research License"],
                    ["Embedder / reranker", "intfloat/multilingual-e5-base / BAAI/bge-reranker-v2-m3"],
                    ["Vector store", "Qdrant v1.20.4, pencarian eksak, hanya 127.0.0.1"],
                    ["Serving", "FastAPI lokal + halaman web (Subbab 3.6)"]], [2600, 5339]))
    return B
