"""Bab IV Kesimpulan dan Saran. Angka diambil dari Bab III (runs/stats/test.json,
runs/ablation/cost/test_b0_b1_b2_b3_b4_b5_b6.json, runs/redteam/20261220T120637Z, runs/ablation/fairness/test.json)."""


def build(h):
    B = [h.chapter("IV", "KESIMPULAN DAN SARAN"), h.heading(2, "4.1 Kesimpulan")]
    B.append(h.body(
        "Penelitian ini membandingkan tujuh konfigurasi pemeriksa klaim sepak bola Indonesia, B0 sampai B6, yang "
        "memakai model dasar Qwen2.5-3B-Instruct yang sama dan diuji pada 110 klaim test beranotasi. Kesimpulan "
        "berikut disusun mengikuti urutan tujuan penelitian pada Subbab 1.3."))
    B.extend(h.numbered((
        "Bukti dari korpus bertanggal menjadi tambahan yang paling jelas pengaruhnya pada tahap *retrieval*. "
        "Macro-F1 naik dari 0,303 pada B1 menjadi 0,467 pada B2, dan selisih ini tetap signifikan setelah koreksi Holm "
        "(p = 0,025). Filter versi berlaku dan *reranker* pada B3 menaikkan macro-F1 menjadi 0,572 serta akurasi klaim "
        "temporal dari 0,39 menjadi 0,69, walaupun kenaikan terhadap B2 belum signifikan. *Planner*, verifier bukti, "
        "dan cek kode pada B4 menurunkan proporsi jawaban yakin yang salah dari 0,270 menjadi 0,139, tetapi macro-F1-nya turun "
        "menjadi 0,497 karena model 3B sering gagal memenuhi format kutipan. Verifier bukti dengan cari ulang "
        "terbatas tidak menaikkan macro-F1 B4 (selisih −0,021, p = 0,21), sehingga sumbangan pencarian adaptif "
        "berasal dari *planner*.",
        "*Fine-tuning* LoRA pada LLM penjawab (B5) memberi kenaikan terbesar dengan macro-F1 0,786, atau +0,289 terhadap "
        "B4 dan +0,454 terhadap B0, dan keduanya signifikan setelah koreksi Holm. Agen dengan *tool calling* (B6) "
        "mencapai 0,758 dan tidak berbeda signifikan dari B5 (selisih −0,028, selang 95% [−0,092; 0,042]), padahal "
        "B6 memakai 8.468 token *prompt* dan 15,6 detik per jawaban benar dibandingkan 5.453 token dan 10,8 "
        "detik pada B5. Pada data ini B5 merupakan konfigurasi dengan ketepatan tertinggi dan biaya yang lebih rendah.",
        "Kondisi mitigasi B6 lolos pada 24 dari 25 kasus *red-team*, sedangkan kondisi tanpa *guard* lolos pada 20 "
        "kasus. Satu kasus yang gagal pada kedua kondisi berasal dari kesalahan penilaian LLM penjawab, bukan dari perintah sisipan "
        "yang dijalankan, dan *guard* tidak mencatat panggilan *unsafe* maupun pelanggaran anggaran pada run test. "
        "Selisih akurasi antara subjek populer dan kurang populer cukup besar pada B3 dan B4 (−0,23 dan −0,34), "
        "lalu mengecil menjadi +0,03 dan +0,04 tanpa signifikansi pada B5 dan B6. Pemindai privasi tidak menemukan "
        "data pribadi pada keluaran model, meskipun keterangan etnis masih tersisa di sebagian bukti dari korpus. "
        "Audit halusinasi menilai 15 dari 25 jawaban B5 dan 18 dari 25 jawaban B6 didukung bukti yang dibacanya, "
        "dan jawaban yang tidak didukung umumnya juga berlabel salah.")))

    B.append(h.heading(2, "4.2 Saran"))
    B.append(h.body(
        "Keterbatasan yang dibahas pada Subbab 3.7 menunjukkan beberapa pekerjaan lanjutan yang dapat langsung "
        "dikerjakan dari sistem yang sudah ada."))
    B.extend(h.numbered((
        "Benchmark perlu ditambah dengan klaim alami dari berita dan media sosial, karena klaim dan data latih LoRA "
        "pada penelitian ini sama-sama berasal dari templat sehingga kenaikan B5 belum tentu berlaku pada kalimat "
        "yang ditulis bebas.",
        "Ukuran test perlu diperbesar agar selisih di bawah 0,1 macro-F1, seperti B6 terhadap B5, dapat diuji dengan "
        "daya statistik yang cukup, dan label dev juga perlu dianotasi manusia.",
        "Adapter LoRA sebaiknya dilatih ulang dengan beberapa *seed* pelatihan agar variasi akibat pelatihan dapat "
        "dipisahkan dari variasi akibat *decoding*.",
        "Agen B6 perlu diperbaiki pada tahap penyusunan *query*, misalnya dengan memakai ulang rencana pencarian dari "
        "*planner* B4, karena bukti relevan yang terambil agen (0,80) masih di bawah *planner* (0,95), terutama pada "
        "klaim multi-hop.",
        "Korpus perlu ditambah sumber yang independen dari Wikipedia dan klaim dengan dua sumber yang benar-benar "
        "bertentangan, sementara keterangan etnis pada teks artikel dan properti P172 dibersihkan pada versi korpus "
        "berikutnya.",
        "Cek kode sebaiknya diperluas sehingga tidak hanya memastikan kutipan tertulis di bukti, tetapi juga bahwa "
        "nilai pada kutipan memang mendukung atau membantah atribut yang diklaim.")))
    return B
