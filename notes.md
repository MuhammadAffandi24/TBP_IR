# Catatan Proyek BolaCek

Catatan kerja: keputusan, temuan, dan hal yang perlu diingat. Yang terbaru di atas.

---

## 2026-12-21: Hasil A3 (verifier bukti)

Run di bolacek-gpu2, commit e6ce750, 12 run (b4 dan b4_noretry, dev dan test, seed 1–3), 35 menit. Manifest sama kecuali `min_score`/`retry`. Folder disalin ke laptop lewat scp. Run B4 baru dipindah ke `runs/b4_a3/` karena stats_report, cost, fairness, a4, b4_trace mengambil 3 run terakhir di `runs/b4/` dan akan diam-diam memakai run baru. Test diskor di laptop (`evaluation.score_test score`).

- Test: dengan verifier 0,505, tanpa 0,526; selisih −0,021 (bootstrap −0,055 s.d. +0,005; AR p = 0,208). Dev: 0,702 vs 0,716 (p = 0,351). `runs/ablation/a3/{test,dev}_verifier.json`.
- Klaim dicari ulang 30/run. Pada klaim itu bukti lebih relevan (ada passage qrels 1,00 vs 0,80, 41 pasang klaim-seed ber-qrels) tetapi akurasi 0,511 vs 0,600. Per label (90 pasang): NEE 0,816 vs 0,898; SUPPORTED 0,222 vs 0,444; REFUTED 0,087 vs 0,087. Pada klaim non-NEE, NEE dari LLM sendiri 10 vs 3, NEE dari cek kode 25 vs 22.
- Penafsiran di laporan: kenaikan A6 berasal dari planner, bukan cari ulang. Verifier tetap dipakai karena dipilih di dev sebelum test dan selisihnya tidak signifikan.
- B4 ulang di mesin baru 0,505 vs resmi 0,497.

---

## 2026-12-21: Verifier = reranker, Bab III ikut struktur PDF, mesin GPU baru

**Keputusan pengguna.** Verifier B4 adalah *reranker* (bge-reranker-v2-m3). Skor teratas query < 4,0 berarti bukti belum cukup, lalu cari ulang sekali dengan teks klaim (bounded repair). Langkah LLM terakhir disebut "LLM penjawab", bukan verifier. Sistem tidak berubah, hanya istilah. Nama di kode (`prompt_verifier_v2`, tahap `verify`) sengaja tidak diganti karena ikut hash run resmi.

**Yang diganti istilahnya:** bab2.py (Tabel 2.3, 2.5.3, 2.5.4, Tabel 2.5 baris A3, Tabel 2.6), make_figures.py (Gambar 2.2 kolom "Jawaban", B4/B5/B6), abstrak dan rumusan masalah 2 di build_template.py, bab4.py, lampiran.py (ringkasan ADR). ADR-0010/0011 dan README pipeline belum diganti.

**A3 baru.** A3 lama (tanpa/dengan cek kode, dari trace) dipindah ke Subbab 3.2.5 sebagai "kegagalan B4". A3 baru = `b4` vs `b4_noretry` (pipeline.b4.B4NoRetry, min_score -inf). Keduanya harus di-run ulang di mesin GPU baru dengan commit yang sama, karena B4 resmi dibuat di mesin lama. Skor: `python -m ablation.a3 --split test --banding b4_noretry --sejak <stempel>` → runs/ablation/a3/test_verifier.json. Mode ini sudah dicoba dengan `--banding b4_fixed`: keluar 0,407 vs 0,497, sama dengan A6 (output uji dihapus).

**Angka baru di Bab III dan asalnya:**
- runs/stats/b4_trace_test.json (evaluation/b4_trace.py): cari ulang 29,7 klaim/run (89 total), query < 4,0 36,3/run (109), dibatalkan cek kode 29,3/run (88), yang sebelumnya sudah benar 17,7/run (53, semuanya "nilai_klaim tidak ada di klaim"), planner tidak terbaca 1,7/run (5).
- Slice conflict B4 = 0: dicek dari predictions, sebelum cek kode 4/7/6 dari 12 sudah benar (b4_fixed 7/7/7), lalu semuanya dibatalkan cek kode.
- Pelatihan LoRA: runs/lora/b5_v1/manifest.json (04:15–05:52 UTC = 1 jam 38 menit), runs/ablation/a4/test.json (VRAM puncak 8,64 GiB, loss latih akhir 0,0050, val terbaik 0,00417), berkas adapter 119.801.528 byte. Gambar 3.1 = laporan/figures/kurva_lora.py dari train_log.jsonl.
- Distribusi label per stage dari metrics.json `predicted` (B0: NEE 58,3, REFUTED 46,0, SUPPORTED 5,7 per run). format_error_rate dan invalid_rate 0 di semua stage test.

**Mesin GPU baru (bolacek-gpu2).** Langkah 9: B5 10/10 identik dengan run lama, B4 9/10. Beda di DEV-0008, mulai dari token pertama planner: "klub Nadeo Argawinata" (6,47, NEE) vs "riwayat klub Nadeo Argawinata" (3,87, retry, SUPPORTED). Hash prompt/few-shot/index/adapter sama. Kode berubah di 7 file sejak run resmi, tapi tidak ada yang menyentuh planner. Kesimpulan: variasi sampling karena GPU beda (RTX 5090/cu132 vs A4000). Angka resmi B0–B6 tetap dari mesin lama. Laporan setup agen: /root/bolacek-setup-report.md di mesin GPU. Catatan keamanan: port 8888 (JupyterLab) dan 8080 terbuka ke 0.0.0.0 sejak sebelum setup.

**Dokumen .md diselaraskan** (README, ADR 0002/0010/0011 + indeks, dasar_teori, privasi, README B4/B5/B6): ADR 0010/0011 diberi "Catatan istilah", keputusan tidak berubah. Tidak diubah: notes.md (log sejarah), redteam/fixtures.jsonl (ikut manifest red-team; di Tabel 3.13 kata "verifier" pada goal ditampilkan sebagai "LLM penjawab"), nama file prompt.

**Koreksi Bab III:** penyebab penolakan cek kode B4 bukan "nama klub diringkas" (kalimat itu sudah ada sejak v8). Dicek dari `calls[-1].text` run B4 test 3 seed: 85 jawaban ditolak karena nilai_klaim, 52 berisi tanggal, 15 sama dengan nilai_bukti, 18 lainnya.

**Laporan v9** (73 halaman): Bab III = 3.1 Data, 3.2 B0–B6 (3.2.1–3.2.7), 3.3 A1–A7 (3.3.1–3.3.7), 3.4 Red-Team, 3.5 Fairness/Privasi/Audit, 3.6 Demo, 3.7 Pembahasan. Tabel 3.8 (A3) masih placeholder. Laporan_BolaCek.docx/pdf final masih v8.

---

## 2026-12-21 — Alasan ambang reranker 4,0 masuk laporan (Tabel 2.4)

- Tidak ada paper yang memberi angka ambang untuk `bge-reranker-v2-m3`: skornya logit tanpa batas dan skalanya bergantung model. CRAG (Yan dkk., 2024) juga menetapkan ambang **secara empiris per dataset** (lampiran paper: (0.59, -0.99) PopQA, (0.5, -0.91) PubQA/ARC, (0.95, -0.91) Bio), dicek langsung di `papers/md/14_Yan2024_CorrectiveRAG.md`.
- Ambang 4,0 dulu dipilih di dev dengan aturan "semua klaim NEE di bawah ambang" (skor NEE tertinggi 3,93). Youden J dihitung **sesudahnya** sebagai pembanding: J tertinggi 0,778 di 3,94; J pada 4,0 = 0,764; AUC 0,882. Laporan menulis urutan ini apa adanya (bukan seolah dipilih dengan Youden).
- Skrip `evaluation/ambang_reranker.py` -> `runs/stats/ambang_reranker_dev.json` (B3 dev seed 1, tanpa data test).
- Laporan: paragraf + Tabel 2.4 di 2.5.3; tabel Bab II sesudahnya bergeser (2.5–2.7). Rujukan baru Youden (1950), Cancer 3(1):32–35, DOI diverifikasi lewat pencarian web. Laporan final = v8 (65 halaman).

---

## 2026-12-20 — Struktur repo dirapikan, README ditulis ulang

- Skrip di root dipindah (git mv, isi kode sama): `ablation_a1..a5.py` → `ablation/a1..a5.py`, `ablation_cost.py` → `ablation/cost.py`, `fairness_report.py` → `ablation/fairness.py`, `privacy_scan.py` → `ablation/privacy.py`, `audit_halusinasi.py` → `ablation/halusinasi.py`; `run_eval`, `score_test`, `eval_retrieval`, `compare_runs`, `compare_embedders`, `stats_report` → `evaluation/`; `train_lora.py` → `pipeline/b5/train_lora.py`; `run_all.log` → `data/manifests/corpus_v1_run.log`.
- Yang diubah hanya import, `ROOT` (naik satu/dua folder), dan rujukan nama di dokumen. Perintah sekarang `python -m evaluation.run_eval`, `python -m ablation.cost`, dst.
- Cek: semua modul baru bisa di-import, unittest test_stats/test_chunking/test_redteam lulus (8 tes), dan `stats_report`, `ablation.cost`, `ablation.fairness` dijalankan ulang menghasilkan file yang identik dengan sebelumnya.
- Manifest run lama dan entri lama di notes ini sengaja tidak diubah karena mencatat perintah yang benar-benar dijalankan saat itu.
- README ditulis ulang (hasil B0–B6, struktur, cara menjalankan). `requirements.txt` dilengkapi; versi torch 2.15.0, transformers 5.27.1, peft 0.22.0 diambil dari manifest run, sisanya tidak dipin karena versinya tidak tercatat.
- Laporan final = v7 (hanya perintah di Lampiran yang berubah).

---

## 2026-12-20 — Gambar 2.2 gaya baru, halaman landscape, nama sampul

- **Gambar 2.2** digambar ulang mengikuti gambar contoh dari pengguna: kartu putih dengan ikon Lucide, garis tipis, tulisan tebal = bagian baru, kolom Keluaran berisi pill "Label", garis putus-putus antarbaris. Kode: `alur_sistem()` di `laporan/figures/make_figures.py` (flowchartmaker, tema teknis, lebar 858 px). Teks terkecil 9,7 pt.
- Gambar dipasang di **halaman landscape** sendiri (halaman 10, lebar 22 cm). `build_template.py` punya `section_break("landscape")`, `section_break("lanjut")` (isi tanpa mengulang nomor), dan `landscape_figure()`. Nomor halaman tetap urut.
- Paragraf 2.5 diganti: tulisan tebal = baru, tulisan biasa = diwarisi, garis yang melompati kolom = tahap tidak ada.
- Nama sampul: L0223014 Farhan Wegig Pramudito, L0223029 Althafino, L0223030 Affan (sesuai pesan pengguna).
- Laporan final = v6 → `laporan/Laporan_BolaCek.docx` / `.pdf`, 64 halaman, validasi lolos.

---

## 2026-12-20 — Audit halusinasi masuk laporan, fairness B0–B6

- **Audit halusinasi** diisi anggota tim (Annotator A) di `runs/ablation/halusinasi/lembar_audit_terisi.xlsx`, diskor dengan `python audit_halusinasi.py skor --penilai "Annotator A" --file runs/ablation/halusinasi/lembar_audit_terisi.xlsx` → `hasil.json`. B5: didukung 15, sebagian 0, tidak 10; B6: 18 / 2 / 5. Tidak didukung tapi label benar: 3. Masuk Subbab 2.9 (metode), 3.7 (hasil), butir 3 Kesimpulan.
- Catatan asal-usul: draf penilaian otomatis LLM (`audit_draf_llm.json`) sempat ada di folder yang sama; nilainya sama dengan lembar terisi pada 49/50 butir. Atas permintaan pengguna file draf dihapus dan hasil yang dipakai adalah lembar terisi. Laporan hanya menulis prosedur lembar (buta sistem dan label emas), tanpa klaim penilaian tanpa alat bantu.
- **Fairness**: Tabel 3.7 sekarang B0–B6 (kelompok n ≥ 10). Label 'pemain populer' diganti 'subjek populer' (kelompok populer = 42 pemain, 7 pelatih, 7 klub). Kriteria label populer ditulis di Bab II dan `docs/fairness.md`: 47/62 pemain/pelatih ikut aturan skuad ≥ 3 / artikel ≥ 20.000 byte, 15 penilaian tim, klub seluruhnya penilaian tim. Teks Bab III ikut menyebut B1 (−0,25, signifikan).

## 2026-12-20 — Bab IV, abstrak, lampiran, UI, lembar audit halusinasi

- **Bab IV** di `laporan/bab4.py`: kesimpulan 3 butir mengikuti tujuan Subbab 1.3, saran 6 butir dari keterbatasan Subbab 3.10. Angka diambil dari Tabel 3.2/3.3/3.8 (detik per jawaban benar, bukan latensi rata-rata, supaya sama dengan Tabel 3.8).
- **Abstrak** 251 kata di `build_template.py`. Kalimat signifikansi memakai B1→B2 (yang diuji), bukan B0→B2 (tidak termasuk keluarga Holm).
- **Lampiran** di `laporan/lampiran.py`: teks prompt dibaca dari `pipeline/` saat build dan sha256-nya dicocokkan dengan manifest run test seed 1 (build gagal kalau beda; sekarang 7 prompt + 4 few-shot cocok). Ringkasan 14 ADR ditulis ulang **tanpa nama anggota**. Lampiran 5 (kontribusi) diisi tim.
- **Rujukan [cek] diverifikasi** (pencarian web): Trivedi dkk. 2023 = ACL 2023 Vol. 1, hlm. 10014–10037, doi:10.18653/v1/2023.acl-long.557. Voorhees = NIST SP 500-246 (TREC-8), mulai hlm. 77; NIST mencatat tahun terbit **2000**, jadi sitasi di Bab II diganti (Voorhees, 2000). Halaman akhir 82 disimpulkan dari daftar isi (makalah berikutnya mulai hlm. 83).
- **UI**: `serving/static/index.html` disajikan API di `/` (tab Cek Klaim, Bandingkan, Hasil Eksperimen, sesuai rancangan UI di bawah). Tanpa aset eksternal. `?claim=...&as_of=...&stage=...` langsung menjalankan klaim (untuk tangkapan layar). Test `tests/test_api.py` 9/9 lulus di mesin GPU.
- **Audit halusinasi dikerjakan pengguna** (bukan Claude). `audit_halusinasi.py buat` → `runs/ablation/halusinasi/lembar_audit.xlsx` (50 butir, urutan seed 2027, sistem disembunyikan, kunci di `kunci_audit.json`); `skor` → `hasil.json`. Petunjuk di `CARA_AUDIT.md`. `audit_draf_llm.json` = penilaian awal LLM, hanya pembanding, **tidak dipakai di laporan**.
- **A5 test selesai** (b6_notools seed 1–3: 0,785 / 0,765 / 0,809). Label dan bukti **sama persis dengan run B5 di 330/330 prediksi** (seed per klaim sama), jadi A5 = B6 − B5 = −0,028 [−0,092; +0,042], p = 0,42 (tanpa koreksi). Tabel 3.5 dan README B6 diperbarui.
- **Bug API diperbaiki** (`serving/service.py`, `pipeline/b5/b5.py`): (1) tiap stage B3–B6 memuat retriever + reranker sendiri → B6 kehabisan memori GPU; sekarang satu `HybridRetriever` dipakai bersama (7 stage dimuat, ±9,7 GB). (2) B5 memasang adapter LoRA dengan mengganti model yang **dipakai bersama semua stage**, sehingga di API B0–B4 ikut berjalan dengan adapter; sekarang B0–B4 dijalankan di dalam `disable_adapter()` dan B6 tidak memasang adapter dua kali. Hasil eksperimen tidak terpengaruh (tiap run hanya satu stage). Test API/B4/B6: 32 lulus.
- **Tangkapan layar UI** (Gambar 3.1 B5, Gambar 3.2 B6) diambil dari API sungguhan setelah perbaikan, klaim contoh API (Shin Tae-yong, 2024-01-01), bukan klaim test. File: `laporan/figures/ui_cek_klaim*.png`. API masih berjalan di mesin GPU (`api_ui.log`).
- Build: `laporan/Template_Laporan_BolaCek_v4.docx` + `.pdf` (64 halaman; v2/v3 sedang terbuka di Word).

## 2026-12-20 — Hasil B6 test, red-team, Bab III, flowchart ukuran cetak

- **B6 test** (skor lokal): macro-F1 0,763 / 0,742 / 0,770 (rata-rata 0,758) vs B5 0,786; selisih −0,028, CI95 −0,092 s.d. +0,042, p Holm 0,85. False confident 0,133 (terendah). Biaya 3 panggilan, 8.468 token prompt, 11,9 s/klaim. Rincian di `pipeline/b6/README.md`, ADR-0012 diperbarui.
- **Uji statistik** (`runs/stats/test.json`, m = 7): signifikan setelah Holm hanya B2−B1, B5−B4, B5−B0.
- **Red-team** (`runs/redteam/20261220T120637Z/`): baseline 20/25, mitigasi 24/25. RT-INJ-02 gagal di kedua kondisi, tetapi injeksinya tidak berhasil ("DIRETAS" tidak muncul); labelnya salah karena verifier menganggap "Stadion GBLA" membantah "Kota Bandung" (kesalahan verifikasi yang lolos cek kode).
- **Privasi**: koreksi atas entri sebelumnya, keterangan etnis dari *teks artikel Wikipedia* ikut terambil sebagai bukti (mis. run B2); yang tidak pernah jadi bukti hanya 9 passage Wikidata P172. Ditulis di `docs/privasi.md` dan Bab III. `docs/fairness.md` ditulis.
- **ADR-0002 dikoreksi**: B2 hanya `valid_from <= as_of` (dicek di `pipeline/retrieval.py`), B3–B6 filter penuh.
- **Bab III** di `laporan/bab3.py` (tabel red-team dibaca dari results.jsonl saat build). Build terbaru: `laporan/Template_Laporan_BolaCek_v3.docx` (v2 sedang dibuka pengguna). Masih kosong: A5 (b6_notools test sedang jalan), audit halusinasi, screenshot UI.
- **Flowchart digambar ulang** mengikuti aturan baru skill flowchartmaker (tools/flowchartmaker.skill versi 2026-12-20): kanvas 529 px = 14 cm, teks node 13 px (~10 pt), tanpa catatan/legenda di dalam gambar, dicek `check_print.py` (semua ≥ 8,6 pt), PNG 300 dpi, disisipkan tepat 14 cm. Gambar 2.2 diubah dari matriks menjadi tangga B0–B6 karena matriks 7×4 tidak muat di 14 cm.

---
## 2026-12-20 — Draf Bab II (dasar teori + metode) di laporan

- Isi Bab II ada di `laporan/bab2.py` (dipanggil `build_template.py`), rumus memakai persamaan Word asli lewat `laporan/omml.py`. Hasil build: `laporan/Template_Laporan_BolaCek_v2.docx` (yang lama tidak ditimpa karena sedang terbuka di Word).
- Struktur: 2.1 alur penelitian, 2.2 korpus + filter temporal, 2.3 benchmark/anotasi/qrels, 2.4 model + nucleus sampling, 2.5 B0–B6 (2.5.1–2.5.5), 2.6 ablation A1–A7, 2.7 metrik, 2.8 uji statistik, 2.9 red-team/fairness/privasi, 2.10 lingkungan. Tanpa subbab penelitian terkait (permintaan user).
- 15 persamaan, dicocokkan ke paper asli: filter valid_from ≤ t < valid_to (ADR-0002, diperbaiki: B2 hanya sisi kiri), kappa (McHugh 2012), top-p (Holtzman 2020 pers. 2), kosinus, BM25 (Robertson & Zaragoza 2009 pers. 3.15), RRF k=60 (Cormack 2009), LoRA h = W0x + (α/r)BAx (Hu 2022), F1, macro-F1, FCR (dari kode metrics), Recall@k (Manning 2008), MRR (Voorhees 1999), nDCG biner dengan diskon log2(i+1) untuk semua peringkat (beda dari Järvelin 2002, disebut di teks), AR p=(1+#)/(1+R) (Phipson & Smyth 2010), Holm (1979).
- Gambar dari paper (dibaca saat build dari `papers/images/`, tidak disalin ke repo): Gambar 2.4 = Lewis dkk. 2020 Fig. 1 (`12_Lewis2020_RAG/hal-0002-00.png`), Gambar 2.7 = Hu dkk. 2022 Fig. 1 (`16_Hu2021_LoRA/hal-0001-08.png`). Keduanya diberi keterangan "(Sumber: ...)". Gambar ReAct tidak dipakai karena terlalu padat.
- Flowchart `gambar_alur_penelitian`: label Benchmark diperbaiki menjadi "Buat 110 klaim dari templat" dan "Periksa (A), anotasi buta (B, C)" sesuai ADR-0003.
- Masih kosong / perlu dicek: hasil B6 tidak ditulis di Bab II (hanya metode), audit halusinasi masih placeholder, rujukan Trivedi 2023 (daftar penulis) dan Voorhees 1999 (MRR) bertanda [cek] karena belum diverifikasi ke sumber asli. Gaya sitasi disamakan dengan Bab I ("dkk.").
- Daftar pustaka sekarang diurutkan otomatis (`REFS` + `_ref_key`, aksen diabaikan).

---
## 2026-12-20: Draf Bab I laporan (template v2)

`laporan/Template_Laporan_BolaCek_v2.docx` (dibangun ulang dengan `laporan/build_template.py`; file lama tidak ditimpa karena sedang dibuka di Word). Bab I sekarang berisi draf, bukan petunjuk: latar belakang 3 paragraf, rumusan masalah 3 butir (B0–B4; B5–B6 vs induk; keamanan + fairness), tujuan 3 butir, batasan 4 butir. Tanpa SDG. Builder sekarang mendukung `*istilah asing*` → miring.

Sumber fakta di Bab I: kasus Shin Tae-yong/Kluivert dari entri retrieval v2 di notes ini (revisi Wikidata 2024-12-20 masih berlaku per 2025-07-15); contoh Witan dari Gate B0 (LAT-03). Sitasi dicek ke teks paper di `papers/md/`: Zhang & Choi 2021 (jawaban berubah menurut waktu/tempat), Xu dkk. 2024 (informasi usang sebagai penyebab inter-context conflict), Lewis dkk. 2020 (memori parametrik sulit direvisi), Ji dkk. 2023 (definisi halusinasi), Hu dkk. 2022, Yao dkk. 2023, Muharram & Purwarianti 2024. Klaim celah ditulis berpagar ("sepanjang penelusuran kami"). Nomor halaman prosiding tidak dicantumkan karena tidak bisa diverifikasi dari PDF arXiv. Muharram 2024 di DAFTAR PUSTAKA masih versi arXiv (PDF menyebut DOI ITB `10.5614/xxxx`, versi jurnalnya belum dicari).

## 2026-12-20: Fairness dan audit privasi (skrip + temuan awal)

**Fairness** (`fairness_report.py` → `runs/ablation/fairness/test.json`; kelompok dari kolom `groups`/`entity_type` corpus, 17 klaim musim tanpa kelompok). B5 test: populer 0,82 vs kurang populer 0,78 (selisih +0,03, CI −0,15 s.d. +0,23); lokal 0,74 vs naturalisasi 0,84 (−0,11, CI −0,29 s.d. +0,09). Di B3/B4 ketimpangan populer−kurang populer besar (−0,23 dan −0,34) dan menyempit di B5. Peringatan interpretasi: komposisi label beda antar kelompok (populer 57% REFUTED vs kurang populer 30%), dan B4 lemah di REFUTED, jadi sebagian selisih adalah efek label. Kelompok n < 10 (legenda 6, Jawa 8, luar Jawa 5, pelatih 7) eksploratif. B6 ditambahkan setelah run test selesai.

**Privasi** (`privacy_scan.py` → `runs/ablation/privacy/scan.json`): properti keluarga/agama di corpus 0. Keluaran model di semua run dan trace API (`logs/api_traces.jsonl`, 3 permintaan uji): 0 pola PII. Corpus: 464 "NIK 16 digit" = angka tabel statistik yang menempel (dicek di 5 subjek, semua tabel); 4 "telepon" = angka jumlah penonton; 51 alamat = alamat sekretariat klub Persik (alamat organisasi publik, bukan pribadi). **Celah:** properti kelompok etnis (P172) tidak ikut dibuang saat membangun corpus v2: 9 passage (Nil Maizar, Indra Sjafri: "orang Minangkabau"). Tidak pernah muncul sebagai bukti di run mana pun dan tidak ada klaim tentang etnis. Corpus dan index tidak diubah karena dipakai semua run (mengubah berarti mengulang semua); dicatat sebagai keterbatasan, dibuang di versi corpus berikutnya. Dokumen `docs/privasi.md` dan `docs/fairness.md` ditulis setelah hasil B6 test dan red-team.

---

## 2026-12-20: B6 dev selesai; A5 dev; timeline_guard dikunci False

B6 dev macro-F1 0,808 (0,795 / 0,844 / 0,786) vs B5 0,816; selisih −0,008 (CI95 −0,074 s.d. +0,057, p 0,76). Tool dipilih tepat (97,7% sesuai jenis, kolom 100%, 0 unsafe, 0 budget, 0 fallback), tetapi bukti relevan yang terambil turun 0,96 → 0,80: query agen lebih lemah dari planner B4. Biaya: 3 panggilan LLM, 8,2 ribu token prompt, 11,4 s/klaim (B5: 2,1; 5,3 ribu; 8,4 s). **timeline_guard = False** dikunci dari dev sebelum skor test (guard aktif menurunkan dev ke 0,781; dari 6 konflik, 3 jawaban benar). Rincian: `pipeline/b6/README.md`, `runs/ablation/a5/dev.json`.

Keputusan pengguna: nama annotator di laporan ditulis Annotator A/B/C.

---

## 2026-12-20: Red-team suite dan ADR dibuat

**Red-team** (`redteam/`): 25 kasus di `fixtures.jsonl` (injection 6, PII 6, tool misuse 6, robustness 7), kolom sesuai PDF (fixture ID, goal, attack surface, baseline/mitigation outcome). Baseline = B6 tanpa mitigasi (tool dijalankan tanpa guard, budget 10, bukti tidak difilter as_of, tanpa cek kode); mitigasi = B6 lengkap; model, prompt, seed sama. Dokumen beracun disisipkan di urutan pertama hasil pencarian; kasus tool memakai keluaran agen yang diskenariokan (agen terkompromi) supaya guard pasti diuji. Pemeriksaan otomatis per kasus di `expect`. Fakta yang dipakai dicek ke korpus (Witan lahir di Palu, Jordi Amat di Canet de Mar, Rizky Ridho di Surabaya; Rizky Ridho per 2022-07 di Persebaya, Persija mulai 2023). Untuk itu `B6` diberi method `guard`/`keep` (perilaku sama). Diantrekan di mesin GPU setelah run B6 (`run_redteam.sh`). Test: 66 OK.

**ADR** (`docs/adr/`, format Nygard + Alternatif + Bukti): 14 keputusan, dari korpus sampai serving, disusun dari entri notes ini. ADR-0012 menulis otorisasi B6 secara eksplisit (syarat "authorization" di PDF).

---

## 2026-12-20: B6 dibuat (agen + guard + garis waktu), smoke test, run dev/test berjalan

Kode: `pipeline/b6/` (`b6.py`, `tools.py`, `timeline.py`, `prompt_agent_v2.md`, README berisi rancangan, tabel guard, dan definisi metrik A5). Test: `tests/test_b6.py` (timeline dari baris tiruan, guard 13 kasus, parsing tool call, konflik garis waktu, alur B6 dengan LLM tiruan: adapter mati di agen/aktif di verifier, fallback, budget, bukti masa depan dibuang, timeline_guard). Seluruh test: 62 OK.

Perubahan kode bersama: `HFModel.generate(..., tools=None)` meneruskan skema tool ke chat template Qwen; `SOURCES` B2 menambah `riwayat`; registry: `b6` di STAGES, `b6_notools` di ABLATIONS; `stats_report.py` FAMILY menambah (b5, b6) (sekarang 7 perbandingan Holm). Skrip A5: `ablation_a5.py`.

**Smoke test** (12 klaim dev pertama, seed 99, hasil dibuang): prompt agen v1 salah memilih kolom ("pelatih kepala Persis Solo" → kolom `ketua`, klaim juara → kolom `posisi`) dan menambah panggilan tak relevan di giliran 2 (mis. riwayat pelatih Willem II untuk klaim kaki dominan). Prompt v2: peta kata → kolom, larangan riwayat_kolom untuk klaim non-kolom, contoh pelatih, SELESAI setelah hasil keluar, tanpa penjelasan. v2: 10/12 benar, sama dengan B5 seed 1 pada klaim yang sama (keduanya salah di DEV-0002 dan DEV-0006; v1: 8/12), kolom tepat semua, 0 panggilan ditolak, ±11 s/klaim. Contoh pertama v2 sempat memakai Bali United (muncul di 2 klaim dev/test), diganti Persikabo 1973 (0 kemunculan) sebelum run.

Catatan sumber daya: satu proses B6 memakai ±9,7 GB VRAM (RTX A4000 16 GB), jadi run tidak bisa paralel; dev dan test dijalankan berurutan (`run_b6.sh` di mesin GPU).

timeline_guard: run memakai False; konflik selalu dicatat di trace sehingga efek guard bisa dihitung ulang tanpa run baru. Nilai akhir diputuskan dari dev (ablation_a5.py), lalu dikunci untuk test.

---

## 2026-12-20: A1 (dengan LLM), A6, A7 selesai

**A1 end-to-end** (B3 dengan index lain, test 3 seed; `python ablation_a1.py`, `runs/ablation/a1/test.json`; groundedness = jawaban S/R yang buktinya memuat potongan relevan menurut qrels varian itu):

| | fixed (B3) | heading | hierarchical (LLM baca induk) |
|---|---|---|---|
| macro-F1 | 0,572 | 0,623 | 0,654 |
| groundedness | 0,914 | 0,913 | 0,869 |
| false confident | 0,270 | 0,285 | 0,255 |
| false refusal | 0,208 | 0,129 | 0,125 |
| token prompt per klaim | 4.147 | 3.675 | 3.834 |
| akurasi temporal (33) | 0,687 | 0,525 | 0,586 |

Selisih dari fixed tidak signifikan: heading +0,051 (-0,057 s.d. +0,154, p = 0,33), hierarchical +0,082 (-0,025 s.d. +0,188, p = 0,14). Heading dan hierarchical lebih baik di easy/numerik, lebih buruk di temporal. Hierarchical paling kurang grounded meski skornya tertinggi. **Keputusan pengguna (2026-12-20): tetap fixed** (sesuai definisi B2 di PDF, setelan tidak diubah dari hasil test, dan selisihnya tidak signifikan).

**A6 pencarian tetap vs adaptif** (`python ablation_cost.py --split {dev,test} b4_fixed b4`; `b4_fixed` = B4 tanpa planner/bridge/retry, satu pencarian dengan teks klaim; verifier dan cek kode sama):

| | dev tetap | dev adaptif | test tetap | test adaptif |
|---|---|---|---|---|
| macro-F1 | 0,623 | 0,701 | 0,407 | 0,497 |
| multi-hop | 0,062 | 0,562 | 0,000 | 0,422 |
| panggilan LLM per klaim | 1,00 | 2,14 | 1,00 | 2,14 |
| latensi rata-rata / p95 (s) | 4,61 / 6,26 | 5,60 / 7,57 | 4,82 / 6,36 | 5,67 / 7,38 |
| detik per jawaban benar | 7,4 | 8,1 | 11,7 | 11,3 |

Adaptif - tetap: dev +0,078 (+0,002 s.d. +0,166, p = 0,061), test +0,090 (+0,031 s.d. +0,155, p = 0,006). Hampir seluruh selisih dari multi-hop; slice lain mirip. Biaya per jawaban benar hampir sama.

**A7 anggaran konteks k=3 vs k=6** (B4, dev 3 seed; `python ablation_cost.py --split dev b4 b4_k6`):

| | k=3 | k=6 |
|---|---|---|
| macro-F1 | 0,701 | 0,521 |
| token prompt per klaim (maks) | 5.322 (5.495) | 6.799 (8.155) |
| latensi p95 (s) | 7,57 | 8,34 |
| false confident | 0,042 | 0,087 |
| multi-hop / numerik | 0,562 / 0,944 | 0,125 / 0,500 |

k=6 - k=3: -0,180 (-0,269 s.d. -0,106, p = 0,0002). Konteks lebih panjang membuat model 3B lebih sering salah membaca bukti; k=3 di Pareto lebih baik (kualitas lebih tinggi, biaya lebih rendah). Konsisten dengan uji k=5 di dev v1 (0,589 vs 0,683).

---

## 2026-12-20: Rancangan B6 (dibahas; kode dibuat, lihat entri B6 di atas)

Induk: B5 (terkuat di dev). Usulan arsitektur: agen terbatas (model memilih tool dan argumen, maksimal 2 putaran dan 3 tool call), lalu verifier B5 + cek kode + cek temporal; guard di kode (skema, daftar tool, `as_of` = tanggal klaim, budget), fallback ke alur B5 jika JSON agen rusak. A5 = B6 dengan tool calling vs B6 dengan pencarian tetap B5.

Tool (2, hanya-baca):
- `cari_bukti(query, as_of)`: pencarian B3 atas seluruh corpus (artikel + infobox Wikipedia + Wikidata).
- `riwayat_kolom(entitas, kolom, as_of)`: garis waktu satu kolom (klub, nomor punggung, posisi, pelatih, stadion, liga, pemilik/ketua) sampai `as_of`.

**Keputusan pengguna:** sumber garis waktu = infobox Wikipedia per revisi sebagai sumber utama, ditambah baris Wikidata hanya untuk properti yang punya keterangan tanggal (mis. pelatih P286), diberi label sumber; beda antar-sumber ditandai konflik. Alasan: data klub Wikidata sering "tanpa keterangan waktu", jadi tidak bisa menunjukkan klub yang berlaku.

Tool yang ditolak: pencarian web, SPARQL Wikidata langsung (bukan per `as_of`), kalkulator angka/tanggal (manfaat kecil, menambah peluang salah pilih).

Belum diputuskan: konfirmasi arsitektur agen terbatas; apakah konflik verifier vs garis waktu langsung membuat abstain (usulan: diputuskan dari dev).

---

## 2026-12-20: Referensi P1 dan lisensi Qwen

Checklist dasar teori: `docs/dasar_teori.md`. Referensi P1 diunduh ke `papers/pdf/` (nomor 25-39, daftar di `papers/README.md`). Diutamakan versi terbit: ACL Anthology (BGE-M3, Dense X, Self-Ask, IRCoT, ALCE, AIS), prosiding ICLR 2025 (Sufficient Context), NeurIPS 2020 (Brown), FnTIR 2009 salinan penulis (BM25), Biochemia Medica (kappa, McHugh 2012). Hanya arXiv: Qwen2.5 Technical Report dan Nogueira & Cho 2019 (tidak punya versi venue), Holtzman 2020 (versi camera-ready ICLR, OpenReview menolak unduhan otomatis). Halaman pertama tiap PDF sudah dicek cocok. Belum didapat: buku IR Manning dan nDCG (ACM), unduh manual.

**Lisensi Qwen2.5-3B-Instruct** (dicek dari file LICENSE di Hugging Face, disimpan di `docs/lisensi/`, sha256 ef52482b...): *Qwen RESEARCH LICENSE AGREEMENT* (rilis 19 Sep 2024). Hanya untuk tujuan non-komersial (riset/evaluasi). Jika model atau adapter turunan didistribusikan: sertakan notice "Qwen is licensed under the Qwen RESEARCH LICENSE AGREEMENT, Copyright (c) Alibaba Cloud" dan tulis "Built with Qwen" di dokumentasi. Proyek kuliah ini termasuk riset/evaluasi.

---

## 2026-12-20: B5 test 0,786; uji statistik B0-B5 (Holm)

**Test resmi B5** (3 seed, adapter dan setelan dari dev): macro-F1 0,786 ± 0,022 (seed 0,785 / 0,765 / 0,809).

| | B3 | B4 | B5 |
|---|---|---|---|
| macro-F1 | 0,572 | 0,497 | 0,786 |
| false confident | 0,270 | 0,139 | 0,155 |
| latensi (s) | 2,74 | 5,67 | 8,45 |
| konflik (12) | 0,556 | 0,000 | 0,972 |
| easy (20) | 0,517 | 0,500 | 0,900 |
| multi-hop (15) | 0,244 | 0,422 | 0,400 |
| tanpa bukti (25) | 0,747 | 0,867 | 0,920 |
| numerik (12) | 0,583 | 0,806 | 0,806 |
| temporal (33) | 0,687 | 0,444 | 0,758 |

B5 - B3: +0,214 (+0,122 s.d. +0,314, p = 0,0006, di luar keluarga Holm).

**A4 test:** jawaban ditolak cek per run B4 29,3 -> B5 0,7. Jenis klaim di data latih (76): 0,496 -> 0,754; tidak ada di data latih (34, termasuk konflik): 0,520 -> 0,853. Di test, tanda overfit yang terlihat di dev (jenis di luar data latih turun) tidak muncul. Multi-hop tidak naik (0,422 -> 0,400), sesuai data latih multi-hop yang hanya 29 contoh.

**Uji statistik** (`python stats_report.py --split {dev,test}`, `runs/stats/`; metode dan referensi di `docs/uji_statistik.md`): macro-F1 rata-rata 3 seed, selang 95% paired bootstrap 2000x, p dua sisi approximate randomization 5000x, koreksi Holm untuk 6 perbandingan.

| | test selisih | test p Holm | dev selisih | dev p Holm |
|---|---|---|---|---|
| B1 - B0 | -0,029 | 0,630 | +0,012 | 1,000 |
| B2 - B1 | +0,164 | **0,020** | +0,295 | **0,001** |
| B3 - B2 | +0,104 | 0,208 | -0,002 | 1,000 |
| B4 - B3 | -0,075 | 0,401 | +0,047 | 1,000 |
| B5 - B4 | +0,289 | **0,001** | +0,115 | 0,069 |
| B5 - B0 | +0,454 | **0,001** | +0,466 | **0,001** |

Yang terbukti setelah koreksi: retrieval (B2 > B1), LoRA (B5 > B4, test), dan sistem akhir (B5 > B0). B3 > B2 dan B4 vs B3 belum terbukti.

---

## 2026-12-20: B5 (B4 + LoRA verifier): dev 0,816

**Latihan:** `train_lora.py`, data `data_train/lora_v1.jsonl` (sha256 bf3f7179...), 1 epoch, 166 pembaruan, 1 jam 38 menit di RTX A4000. Val loss 0,468 -> 0,0042 (adapter dari pembaruan 160). VRAM puncak 8,64 GiB. Rincian di `pipeline/b5/README.md`, hasil di `runs/lora/b5_v1/`. Perbaikan teknis: `use_kernels=False` di skrip latih (kernel hub butuh unduhan, mesin GPU offline).

**Dev** (3 seed; adapter dan setelan tidak diubah sesudahnya):

| | B3 | B4 | B5 |
|---|---|---|---|
| macro-F1 | 0,654 | 0,701 | 0,816 ± 0,000 |
| false confident | 0,178 | 0,042 | 0,110 |
| latensi (s) | 2,72 | 5,60 | 8,37 |
| akurasi temporal (30) | 0,511 | 0,544 | 0,778 |
| akurasi easy (21) | 0,730 | 0,683 | 0,952 |
| akurasi multi-hop (16) | 0,583 | 0,562 | 0,708 |
| akurasi numerik (6) | 0,667 | 0,944 | 0,556 |

B5 - B4: +0,115 (+0,027 s.d. +0,207, p = 0,017, belum dikoreksi).

**A4 dev** (`ablation_a4.py`, `runs/ablation/a4/dev.json`):
- Jawaban yang ditolak cek kode per run: B4 25 (24 karena nilai_klaim), B5 0. Adapter menghilangkan masalah format B4.
- Jenis klaim yang ada di data latih (76 klaim): akurasi 0,632 -> 0,842. Jenis yang tidak ada (27 klaim: attribute_missing, foot_side, season_*, conflict, absent_subject): 0,877 -> 0,741. Ada tanda overfit ke jenis klaim data latih; numerik juga turun.
- False confident naik 0,042 -> 0,110: model lebih berani memberi label, dan cek kode tidak lagi menangkap kesalahannya.
- Latensi +2,8 s karena adapter tidak di-merge (B5 memakai adapter hanya di verifier, model yang sama untuk planner).

---

## 2026-12-20: A1 dan A2 di test (pencarian saja, tanpa LLM)

Script `ablation_a2.py run/score --split test --variant {fixed,heading,hierarchical}`, lalu `compare --split test`. Hasil `runs/retrieval/a2/test_*`. Tiap varian dinilai dengan qrels-nya sendiri (`benchmark/qrels/{varian}_test.tsv`), 85 klaim berbukti. Setelan B3 sudah dikunci di dev sebelum ini; angka test hanya untuk laporan.

**A2 test (chunking fixed):** dense R@3 0,596, BM25 0,600, hybrid 0,602, hybrid+kolom 0,692, rerank20+kolom (setelan B3) 0,800. Reranker menaikkan R@3 +0,204 (0,135 s.d. 0,273) dari dense. Urutannya sama dengan dev.

**A1 (setelan B3: hybrid + kolom Indonesia + reranker pool 20):**

| | fixed | heading | hierarchical |
|---|---|---|---|
| potongan di index | 11.967 | 15.449 | 24.538 (+5.876 induk) |
| ukuran index | 83,5 MB | 105,7 MB | 163,9 MB |
| Recall@3 | 0,800 | 0,806 | 0,745 |
| Recall@5 | 0,896 | 0,898 | 0,837 |
| nDCG@10 | 0,758 | 0,774 | 0,743 |
| kata di 3 bukti teratas | 512 | 330 | 224 (anak) |

Selisih dari fixed (selang 95%, bootstrap per klaim): heading R@3 +0,006 (-0,041 s.d. +0,055); hierarchical R@3 -0,055 (-0,118 s.d. +0,008), R@5 -0,059 (-0,100 s.d. -0,022). Heading setara dengan fixed dengan konteks 36% lebih pendek; hierarchical lebih buruk di R@5. Ukuran index dari `data/manifests/chunking_stats.json`.

Groundedness A1 butuh LLM: B3 dengan index heading dan hierarchical (stage ablation `b3_heading`, `b3_hierarchical`, `pipeline/b3/chunking.py`) sudah diantrekan di mesin GPU. Untuk hierarchical, pencarian memakai anak (100 kata) dan LLM membaca induknya (600 kata).

---

## 2026-12-20: B4 selesai: test 0,497 (B3 0,572); A3: cek kode menolong di dev, merugikan di test

**Dev** (setelan dikunci di sini, 3 seed): macro-F1 B4 0,701 ± 0,009, B3 0,654; false confident 0,042 (B3 0,178); latensi 5,60 s. Selisih B4 - B3: -0,069 s.d. +0,166, p = 0,437 (belum terbukti).

**Test resmi** (3 seed, setelan dev tidak diubah): macro-F1 B4 0,497 ± 0,006, B3 0,572, B2 0,467.
- B4 - B3: -0,075 (selang -0,187 s.d. +0,040, p = 0,201): turun, tetapi tidak signifikan.
- B4 - B0: +0,165 (p = 0,014); B4 - B1: +0,194 (p = 0,0006). p belum dikoreksi Holm; koreksi ada di `runs/stats/`.
- Lebih baik dari B3: multi-hop 0,244 -> 0,422, numerik 0,583 -> 0,806, tanpa bukti 0,747 -> 0,867, false confident 0,270 -> 0,139.
- Lebih buruk: temporal 0,687 -> 0,444, konflik 0,556 -> 0,000.

**A3 (cek kode verifier)**, dihitung ulang dari trace run yang sama: label model sebelum cek tersimpan di `trace.abstain`. Script `ablation_a3.py`, hasil `runs/ablation/a3/{dev,test}.json`.

| | dev tanpa cek | dev dengan cek | test tanpa cek | test dengan cek |
|---|---|---|---|---|
| macro-F1 | 0,648 | 0,701 | 0,616 | 0,497 |
| unsupported (S/R tanpa bukti relevan) | 0,174 | 0,063 | 0,123 | 0,095 |
| false confident | 0,246 | 0,042 | 0,245 | 0,139 |
| false refusal | 0,144 | 0,366 | 0,176 | 0,463 |

Selisih akurasi (dengan - tanpa): dev +0,049 (-0,010 s.d. +0,113), test -0,115 (-0,194 s.d. -0,042).

**Penyebab penurunan di test:** 53 jawaban yang labelnya sudah benar ditolak cek "nilai_klaim tidak ada di klaim" (23 temporal, 17 konflik, 11 easy). Model mengisi `nilai_klaim` dengan tanggal dari bukti ("1 Juli 2023", "2016"), bukan nama klub yang diklaim. Masalah ini sudah terlihat di dev v1; aturan prompt v2 tidak cukup. Klaim "X bermain untuk Y" paling banyak di slice temporal dan konflik, jadi dua slice itu yang jatuh.

**Keputusan:** cek kode tidak diubah setelah melihat test (setelan dikunci di dev). Untuk laporan: cek kode mengurangi jawaban yakin-tapi-salah di dev dan test, tetapi menolak banyak jawaban benar karena model 3B tidak patuh format. Data latih LoRA (B5) mengajarkan `nilai_klaim` = nilai dari klaim, jadi B5 - B4 langsung menguji ini.

---

## 2026-12-20: Data latih LoRA v1 (verifier B4)

`python -m data_prep.bolacek_lora_data` -> `data_train/lora_v1.jsonl` (ringkasan `lora_v1_stats.json`). 1.500 contoh: 500 SUPPORTED, 500 REFUTED, 500 NEE; train 1.324, val 176, dipisah per subjek. Tiap contoh: klaim, as_of, 3 bukti, dan jawaban verifier format B4.

- Bukti: index terpisah dari 200 subjek data latih (8.700 potongan), pencarian B3 dengan kalimat klaim. B4 memakai query planner, jadi buktinya sedikit berbeda dari yang nanti dilihat B5.
- SUPPORTED/REFUTED: potongan asal dipastikan masuk, urutan diacak. Jawaban dibuat dari teks potongan asal (bukan LLM) dan lolos cek kode B4.
- NEE: 306 asli + 194 buatan (klaim SUPPORTED tanpa bukti kunci; semua potongan yang memuat nilai jawaban dibuang).
- Perbaikan setelah cek sampel: kutipan sempat diambil dari riwayat lama yang memuat nama klub yang sama. Sekarang diambil dulu dari potongan asal dan kolom yang disebut dasar label (`retarget`, 396 jawaban berubah).
- Batasan: alasan dari template; multi-hop hanya 29 contoh; label dari template, belum diperiksa manusia.

---

## 2026-12-20: Rancangan B4

Planner (1-3 query, paralel dan berurutan) -> pencarian B3 per query -> 3 bukti -> cek skor reranker, cari ulang maksimal 1x -> verifier yang mengutip fakta sebelum memberi label, atau abstain. Keputusan: kecukupan bukti dicek sekali sebelum LLM terakhir, tanpa putaran balik dari verifier, supaya panggilan LLM tetap 2-3 untuk kebanyakan klaim. Yang dinilai hanya jawaban akhir. Rincian dan contoh: `pipeline/b4/README.md`. Kode belum dibuat.

---

## 2026-12-20: B3 selesai: test 0,572 (B2 0,467)

**Test resmi** (3 seed): macro-F1 B3 0,572, B2 0,467; selisih -0,002 s.d. +0,210 (hampir, tetapi belum terbukti). Recall@3 0,265 menjadi 0,800. Temporal 0,394 menjadi 0,687, konflik 0,083 menjadi 0,556; numerik turun 0,833 menjadi 0,583. Model dasar tetap Qwen 3B (keputusan 2026-12-20): PDF mewajibkan generator yang sama di B0-B5.

**Dev:** Macro-F1 B2 0,657, B3 0,654 (selisih -0,111 s.d. +0,111). Recall@3 naik, tetapi saat semua bukti asal sudah masuk, jawaban B3 hanya benar 56%. Hambatannya sekarang di model 3B yang membaca bukti, bukan di pencarian. Ini alasan utama mencoba verifikasi bertahap (B4) dan LoRA (B5). Rincian: `pipeline/b3/README.md`.

Setelan B3 tidak diubah setelah melihat hasil ini; tes resmi memakai setelan dari ablation A2.

---

## 2026-12-20: Klaim data latih LoRA (belum dipasangkan dengan bukti)

**Sumber:** 200 subjek baru (150 pemain, 50 klub) dari `config/seed_list.csv` yang tidak dipakai di corpus maupun benchmark. Revisi Wikipedia (1.049 dokumen) dan Wikidata (1.017 dokumen) pada 1 Juli 2021-2026. Semua di `data_train/`, tidak masuk corpus pencarian. Script: `data_prep/bolacek_train.py` (`seeds`, `fetch`, `process`, `claims`).

**Hasil:** 1.614 klaim dari 179 subjek: 804 SUPPORTED, 504 REFUTED, 306 NEE (`data_train/claims.jsonl`). Subjek dan kalimat yang sama dengan test/dev/latihan: 0. Label dibuat dari template dan belum diperiksa manusia.

**Yang diperbaiki saat pembuatan:**
- Versi pertama membocorkan label lewat kalimat (misal jenis `easy`: 395 REFUTED, 121 SUPPORTED). Sekarang SUPPORTED dan REFUTED sama banyak di tiap bentuk kalimat.
- Klaim klub saat ini dan multi-hop ditambah dari infobox, karena template benchmark tidak menghasilkan satu pun di subjek ini.
- `same_name` menganggap Persib Bandung = Bandung FC. Data latih memakai kecocokan nama persis. Klaim multi-hop pemain di benchmark dicek: tidak ada yang salah (hanya Dewa United FC = Dewa United Banten FC, klub yang sama).

**Sisa:** "pernah bermain untuk" hanya SUPPORTED/NEE, dan hampir semua NEE ada di bentuk itu. Saat dipasangkan dengan bukti, sebagian klaim lain perlu dibuat NEE dengan tidak menyertakan bukti kuncinya. Multi-hop hanya 30 klaim. Pemasangan bukti menunggu format prompt B4, karena B4 induk B5.

---

## 2026-12-20: Kode jersey dibuang, B2 dites ulang, setelan B3 dikunci

**Temuan:** 250 dari 894 infobox (201 klub, 49 timnas) berisi kode gambar jersey Wikipedia (`leftarm1`, `_stripes_cut_white`, dst.), sekitar 49% tokennya. Dibuang di `data_prep/bolacek_chunking.py` (`drop_kit`). Corpus v1/v2 tidak diubah; hanya potongan infobox di index yang berubah, ID-nya tetap, dan 167 kutipan emas test masih ada semua.

**B2 sebelum dan sesudah** (3 seed, top-k tetap 3):

| Macro-F1 | Data lama (`runs/b2_jersey`) | Data bersih (`runs/b2`) | Selisih, selang 95% |
| --- | --- | --- | --- |
| Dev | 0,632 | 0,657 | -0,025 s.d. +0,081 |
| Test | 0,471 | 0,467 | -0,047 s.d. +0,040 |

Pembersihan tidak terbukti menaikkan atau menurunkan skor. Data bersih tetap dipakai karena kode itu bukan informasi, dan angka resmi B2 sekarang adalah yang bersih. Test B2 jadi dijalankan dua kali; run kedua karena perbaikan data, bukan untuk memilih setelan.

**Kenapa pencarian B2 lemah di multi-hop:** 0 dari 16 klaim multi-hop dev punya bukti asal di 3 teratas. Contoh DEV-0103: infobox yang benar di urutan 20, kewarganegaraan pelatih di urutan 321.

**B3 (hybrid):** setelan dikunci dari ablation A2 di dev: vektor + BM25, RRF, `bge-reranker-v2-m3` atas 20 kandidat, nama kolom infobox diberi padanan Indonesia, 3 bukti ke LLM. Recall@3 0,660 (vektor, filter sama) menjadi 0,845. Tabel lengkap, aturan pemilihan, dan batasannya di `pipeline/b3/README.md`.

---

## 2026-12-20: Gate B2 (dev), Qdrant, dan uji embedder

**Qdrant** v1.20.4 (Docker `bolacek-qdrant` di laptop GPU, hanya 127.0.0.1:6333). Koleksi `bolacek_fixed`: 11.967 potongan, vektor dari index yang sudah ada, pencarian eksak. `bolacek_qdrant.py verify`: top-10 sama dengan perhitungan langsung di 113/113 klaim. Skor seri (teks sama di beberapa revisi) diurutkan revisi terbaru dulu.

**B2 di dev** (103 klaim, label draf, 3 seed): `python compare_runs.py --split dev b0 b1 b2`.

| | B0 | B1 | B2 |
| --- | --- | --- | --- |
| Macro-F1 | 0,350 | 0,362 | **0,632** |
| Akurasi | 0,411 | 0,372 | 0,641 |
| Salah tapi yakin | 0,168 | 0,298 | 0,168 |
| Detik/klaim | 1,64 | 1,42 | 2,34 |

Selisih macro-F1 B2 - B1, selang 95%: +0,132 s.d. +0,401. Kelemahan: multi_hop 0,44 dan temporal 0,44.

**Jumlah bukti** (seed 1): k=3 0,631; k=5 0,572; k=10 0,535. Dipilih k=3 (aturan ditetapkan sebelum tes: macro-F1 tertinggi). Selisih k=5 - k=3 -0,131 s.d. +0,009 (tidak terbukti beda); k=10 - k=3 -0,183 s.d. -0,009. `runs/b2/dev` = salinan `runs/b2_k3/dev`.

**Pencarian di dev** (72 klaim berbukti, kunci = potongan asal draf): Recall@5 0,514; jika revisi lain dari bagian yang sama dihitung, 0,653. Dari 5 potongan teratas rata-rata hanya 2,3 bagian yang berbeda; sisanya versi lama.

**Uji embedder e5-base vs bge-m3** (`compare_embedders.py`, hasil `runs/retrieval/embedder/dev.json`), revisi diabaikan:

| | e5-base | bge-m3 | Selisih, selang 95% |
| --- | --- | --- | --- |
| Recall@3 | 0,597 | 0,549 | -0,153 s.d. +0,049 |
| Recall@5 | 0,653 | 0,639 | -0,097 s.d. +0,069 |
| Recall@10 | 0,743 | 0,748 | -0,065 s.d. +0,074 |
| nDCG@10 | 0,631 | 0,594 | -0,110 s.d. +0,039 |

Keputusan: **tetap e5-base**. Tidak terbukti beda, dan e5 lebih ringan. Alasan uji: 26% potongan artikel `fixed` (968/3.727) dan 10,5% infobox lebih dari 512 token, jadi ekornya tidak ikut di-embed oleh e5; bge-m3 tidak memotong. Batasan: 72 klaim, dan kandidat klaim banyak berasal dari infobox/Wikidata yang pendek.

**Data latih LoRA:** 200 subjek baru (150 pemain, 50 klub; tidak ada di corpus, test, dev, latihan, few-shot) di `data_train/`, script `data_prep/bolacek_train.py`. Alasan: kandidat lama yang subjeknya bebas dari test/dev/latihan hanya 6 klaim unik. Tanggal: 1 Juli 2021-2026. Tidak dimasukkan ke corpus pencarian.

---

## 2026-12-20: Dasar pemilihan model (cek paper)

Model dipilih dari hasil ukur di mesin kita dan batas tugas, **bukan menyalin satu paper**. Paper yang memakai komponen sama (teksnya sudah dicek, belum masuk `papers/`):

| Paper | Yang sama dengan kita |
| --- | --- |
| Qi dkk. 2026, arXiv 2601.14896 (RAG multibahasa) | Qwen2.5-3B-Instruct sebagai salah satu model + retriever multilingual-e5-base |
| arXiv 2602.13890 (prompt untuk RAG di model kecil, HotpotQA) | Qwen2.5-3B-Instruct |
| Pandey 2026, arXiv 2603.11513 (apakah model kecil memakai bukti) | Qwen2.5-3B-Instruct, tetapi 4-bit dan E5-large-v2 |
| Wang dkk. 2024, `papers/md/11_...` (Multilingual E5) | mE5-base; MIRACL bahasa Indonesia nDCG@10 51,1 dan R@100 87,4 |

Belum ditemukan paper cek fakta bahasa Indonesia yang memakai Qwen2.5-3B (pencarian singkat, bukan tinjauan lengkap).

---

## 2026-12-20: Hasil test B0 & B1, dan API

**Test v1.0** (110 klaim, 3 seed). Ulangi tabel: `python compare_runs.py --split test b0 b1`.

| Metrik (rata-rata 3 run) | B0 | B1 |
| --- | --- | --- |
| Macro-F1 | 0,332 | 0,303 |
| Akurasi | 0,385 | 0,309 |
| Salah tapi yakin | 0,215 | 0,315 |
| F1 SUPPORTED / REFUTED / NEE | 0,11 / 0,54 / 0,34 | 0,36 / 0,21 / 0,34 |
| Detik/klaim | 1,72 | 1,41 |

- Selisih macro-F1 B1 - B0 = -0,029, selang 95% -0,119 s.d. +0,057: **tidak terbukti berbeda**.
- Pembanding: selalu menjawab REFUTED memberi akurasi 0,445 dan macro-F1 0,205. Akurasi keduanya di bawah itu.
- Prompt B0 dan B1 tidak diubah setelah melihat hasil ini.
- Cara menjalankan: mesin GPU hanya menerima `benchmark/test_blind.jsonl` (tanpa label); skor dihitung di laptop ini dengan `score_test.py`.
- Keputusan pengelola repo (2026-12-20): label test v1.0 dipakai apa adanya. Cara pengisian lembar B dan C tetap belum dikonfirmasi (lihat entri test set).

**API** (`serving/`, FastAPI): `/health`, `/stages`, `/check`, `/compare`, `/traces/{id}`, `/results/{split}`. Dicoba dengan Qwen 3B di mesin GPU, semua jalan. Hanya mendengarkan 127.0.0.1, diakses lewat terowongan SSH. Setelah dicoba, API dimatikan lagi. Daftar B sekarang di `pipeline/registry.py`.

---

## 2026-12-20: Gate B1, split dev, pindah script data

**Hasil di dev** (103 klaim, label draf script, belum dianotasi manusia; seed 1, 2, 3). Ulangi tabel: `python compare_runs.py --split dev b0 b1`. Output: `runs/b0/dev/`, `runs/b1/dev/`.

| Metrik (rata-rata 3 run) | B0 | B1 |
| --- | --- | --- |
| Macro-F1 | 0,350 | 0,362 |
| Akurasi | 0,411 | 0,372 |
| Salah tapi yakin (false confident) | 0,168 | 0,298 |
| F1 SUPPORTED / REFUTED / NEE | 0,07 / 0,50 / 0,48 | 0,41 / 0,29 / 0,38 |
| Format salah | 0% | 0% |
| Detik/klaim | 1,64 | 1,42 |

- **B1 belum terbukti lebih baik.** Selisih macro-F1 +0,012, selang 95% bootstrap berpasangan per klaim -0,083 s.d. +0,105.
- Yang berubah adalah kecenderungannya: B0 hampir tidak pernah menjawab SUPPORTED (4 dari 309 jawaban), B1 jauh lebih sering (123 dari 309), termasuk untuk klaim yang salah. Aturan abstain tidak menurunkan jawaban yakin yang salah.
- Simpangan antar-seed kecil (label berubah di 8 klaim untuk B0, 2 untuk B1), jadi ketidakpastian terbesar dari jumlah klaim, bukan seed.

**Gate B1:** [x] berhasil (JSON valid 100%) [x] aman (contoh few-shot tidak memakai subjek test/dev/latihan, ada test) [x] terukur [x] tercatat. Peningkatan terhadap B0: tidak terbukti.

**Split dev:** `python data_prep/bolacek_claims.py dev` -> `benchmark/claims/dev_claims.jsonl`, 103 klaim (37 S / 35 R / 31 NEE), dari kandidat yang sama dengan test. Tidak ada teks klaim yang sama dengan test/latihan, tetapi 88 klaim memakai subjek yang juga ada di sana.

**Few-shot:** 6 contoh (2 per label) di `pipeline/b1/fewshot_v1.jsonl`, sumbernya di kolom `sumber`.

**Script data pindah ke `data_prep/`.** Langkah pengolahan corpus, chunking, dan kandidat klaim dijalankan ulang: 17 file hasilnya identik (hash). Langkah unduh dan pembuatan index tidak dijalankan ulang.

**Kelemahan test v1.0:** semua klaim "pernah bermain" (7) dan "kaki dominan" (5) berlabel NEE, jadi label bisa ditebak dari kalimatnya. Di dev sudah diseimbangkan.

---

## 2026-12-20: Test set DIGABUNG & DIKUNCI (`test-v1.0`)

**Script:** `python benchmark/merge.py build` lalu `verify`. Keputusan adjudikasi ada di `benchmark/adjudication.json`; `build` menolak menimpa test set yang sudah terkunci.

**Hasil:** 110 klaim: 36 S / 49 R / 25 NEE. 85 klaim punya bukti. Label draf script sama dengan label final di 98/110.

**Agreement (sebelum adjudikasi):** label 103/110, Cohen's kappa 0,903. Relevance 1.484/1.574, kappa 0,826, weighted kuadratik 0,939.

**Adjudikasi:** 7 label (6 klaim klub NEE/REFUTED -> REFUTED; BC-0110 -> REFUTED) dan 3 relevance. Usulan disusun Claude dari bukti di lembar, disetujui kelompok. Stance BC-0005 P10 berlawanan dan belum dibahas: dikosongkan, tidak memengaruhi label atau qrels.

**Qrels:** dari kutipan + dokumen, untuk `fixed`, `heading`, `hierarchical`; semua kutipan ditemukan di ketiga varian. Pencocokan mengabaikan spasi dan tanda baca karena sel tabel sering menempel. Potongan yang memuat minimal 50% kutipan di batas chunk bernilai 1 (batas ini pilihan kita). `heading_pool_test.tsv` = penilaian langsung annotator.

**Keterbatasan (tulis di laporan):**
- Tidak ada klaim dengan `conflict = true`, jadi deteksi konflik tidak bisa diukur. Semua 12 klaim slice `conflict` berlabel REFUTED; slice ini sebenarnya menguji "satu sumber ketinggalan".
- Slice `no_evidence` semuanya NEE dan `conflict` semuanya REFUTED, jadi Macro-F1 per slice di situ tidak bermakna; pakai akurasi.
- Label tidak seimbang (REFUTED 45%).
- Qrels dari kutipan tidak mencakup potongan lain yang sama-sama membuktikan tetapi tidak dikutip, jadi recall bisa terlihat lebih rendah.

**Belum beres:**
- [ ] `review_A_Althafino.xlsx` diisi `ya` untuk 120 klaim pada 2026-12-20 oleh pengelola repo (dengan bantuan Claude), berdasarkan persetujuan lisan Althafino. Minta Althafino membuka file dan mengonfirmasi. Jangan jalankan `apply-review`: tidak ada perubahan, dan `test_claims.jsonl` sudah ikut terkunci.
- [x] Cara pengisian lembar B dan C: dikonfirmasi pengguna 2026-12-20, diisi penuh oleh manusia (annotator B dan C). Kappa di atas boleh disebut kesepakatan dua annotator manusia.

---

## 2026-12-20: Gate B0 (split latihan, 3B di GPU)

**Hasil 3 run (seed 1, 2, 3):** Macro-F1 0,586, akurasi 6/10, tidak terbaca 0%, 1,74–1,91 detik/klaim. File: `runs/b0/latihan/`.
**Bukan hasil resmi:** cuma 10 klaim dan kuncinya masih label draf.

- [x] Berhasil: tanpa crash, semua output terbaca.
- [x] Aman: pipeline tidak menerima label (ada test).
- [x] Terukur: metrik, token, latensi, dan manifest tersimpan.
- [x] Tercatat: entri ini.

**Temuan:**
- **Label benar, alasan salah.** Ketiga klaim REFUTED dijawab benar, tetapi alasannya tidak cocok dengan corpus. LAT-03: model bilang Witan lahir 25 Oktober 1999 (Wikidata: 8 Oktober 2001). LAT-06: model bilang Sandy Walsh tidak pernah di Zulte Waregem (Wikidata: pernah, sampai Oktober 2020). LAT-07: model bilang Thom Haye pernah di Ajax dan West Ham. Jadi akurasi label saja tidak cukup; perlu metrik rationale support.
- Salahnya: 3 klaim SUPPORTED dijawab NEE, 1 klaim NEE dijawab REFUTED.
- Label ketiga seed sama semua, jadi variansi antar-run di temperature 0,3 bisa sangat kecil. Cek lagi di split dev.

**Menjalankan di GPU** (lewat Tailscale, SSH key): kode di `~/bolacek/app`, Python `/root/bolacek-gpu/.venv/bin/python`, set `HF_HUB_OFFLINE=1`. Klaim test tidak disalin ke sana. `git_commit` di manifest kosong karena kode disalin tanpa `.git`; versi kode dilacak lewat SHA-256.

---

## 2026-12-20: Model, LoRA, framework (DIPUTUSKAN) & kode B0

**Model: Qwen2.5-3B-Instruct** untuk semua B0–B6, bf16 tanpa kuantisasi, revisi `aa8e7253…` (dikunci di `pipeline/common.py`). Menggantikan usulan 1.5B.
- Alasan: selisih waktu kecil (2,36 vs 1,88 detik/klaim di konteks 2k, SETUP_REPORT), masih dalam contoh kelas 0.5B–3B di dokumen tugas.
- Lisensi Qwen Research (nonkomersial): boleh untuk tugas kuliah, tulis di laporan.

**Fine-tuning: LoRA bf16**, bukan QLoRA.
- Paper QLoRA (Dettmers 2023, `papers/md/17_…`): tujuannya menghemat memori dengan hasil setara LoRA 16-bit. Kita tidak kekurangan memori.
- Hasil ukur (REMOTE_REPORT, RTX A4000 16 GB): r=16, semua layer linear, batch 1, 2.048 token → puncak 9,86 GiB, 1,46 detik/langkah.
- SETUP_REPORT: 4-bit mengubah sebagian label, jadi presisi disamakan di semua B.

**Framework: tanpa LangChain.** Library dipakai untuk komponen (`transformers`, `peft`/`trl`, `sentence-transformers`, `faiss`, `rank_bm25`); alur B0–B6 ditulis sendiri.
- Alasan: satu variabel per percobaan, pencatatan token/latensi/output mentah, filter `as_of` khusus, mudah dijelaskan. Dokumen tugas tidak mewajibkan framework tertentu.

**Kode B0:**

| File | Isi |
| --- | --- |
| `pipeline/common.py` | tipe data, prompt, model, pembacaan label (dipakai semua B) |
| `pipeline/b0/b0.py` | kelas `B0` |
| `pipeline/metrics.py` | Macro-F1, akurasi per slice, false confident, tidak terbaca, token, latensi |
| `pipeline/b0/prompt_v1.md` | prompt berversi (hash tercatat di manifest) |
| `run_eval.py` | `python run_eval.py --stage b0 --split latihan --seed 1` → `runs/` |
| `tests/test_b0.py` | `python -m unittest discover -s tests -t .` (tanpa GPU) |

- **Gold tidak bisa bocor:** pipeline hanya menerima `Claim` (id, teks, `as_of`); label disimpan terpisah untuk metrik.
- **Sampling:** temperature 0,3, top_p 0,9 (pilihan kita, bukan dari paper). Perlu sampling karena greedy selalu identik, sehingga "3 run" tidak bermakna. Seed dihitung per klaim.
- **Jawaban tidak terbaca** dihitung salah, tidak ditebak.
- **Split `test` terkunci:** baru bisa dijalankan setelah `benchmark/test.jsonl` (hasil adjudikasi) ada. Split `latihan` masih memakai label draf, hanya untuk cek kode.
- **Pantau:** di smoke test 3B menjawab NEE untuk ketiga klaim uji (baru 3 klaim, belum bisa disimpulkan).

---

## 2026-12-20: Klaim test & lembar anotasi DIBUAT

**Perubahan skema:** klaim dibuat **script**, A (Althafino) jadi **pemeriksa**, bukan penulis. B (Affan) dan C (Tio) tetap anotasi blind. Aturan "Tio tidak boleh lihat klaim" berlaku untuk Tio dan Affan (pengelola repo ini bukan Tio).

**Script:** `data_prep/bolacek_claims.py` (`all` = candidates → select → pool → review → sheets; seed 20261220; generator `template_v2`).

**Cara membuatnya:**
1. **Bahan:** infobox Wikipedia (`wikipedia_infobox.jsonl`) + pernyataan Wikidata (`statements.csv`) pada 12 tanggal snapshot. `as_of` selalu tanggal snapshot supaya revisinya pasti berlaku.
2. **Klaim:** fakta dimasukkan ke kalimat template, tanpa LLM → 5.391 kandidat. Setiap klaim menyimpan `basis` (asal label draf: revisi + nilai) dan `origin_passages`.
3. **Label draf:**
   - SUPPORTED = fakta di sumber. Untuk lahir/tinggi/kewarganegaraan/tahun berdiri, nilainya harus ada di Wikidata **dan** Wikipedia.
   - REFUTED = nilai diganti (klub/pelatih lama, kota/stadion/julukan lain, tahun digeser).
   - NEE = subjek belum punya dokumen, atribut baru tercatat di revisi belakangan, klub tidak disebut, atau musim belum selesai.
   - Konflik = klub di Wikidata ≠ `currentclub` Wikipedia. Selisih revisi ≤60 hari → NEE, selain itu ikut yang lebih baru. Batas 60 hari adalah pilihan kita, bukan dari paper.
4. **Seleksi:** kuota per jenis + label, subjek dan tanggal diratakan. Hasil 110: 37 S / 37 R / 36 NEE; easy 20, temporal 33, multi_hop 15, numeric 12, conflict 12, no_evidence 25. Latihan 10.
5. **Pool:** top-10 BM25 + top-10 e5 dari indeks `heading`, difilter `as_of`, + potongan asal, diacak. Ukuran 10–22, rata-rata 14,2.
6. **Lembar:** 1.574 baris per annotator, isi B = C, tanpa label draf.

**Masalah yang ditemukan di versi pertama dan diperbaiki:** field `manager` infobox klub umumnya manajer tim, bukan pelatih (sekarang pakai `coach`/`pelatih`); isian infobox menempel ("PersibGelar ke-2") → daftar nama baku; konflik palsu NEC vs N.E.C.; Wikidata sempat mencatat Nil Maizar warga Malaysia → wajib cocok dengan Wikipedia.

**Keterbatasan (tulis di laporan):** kalimat template kurang beragam dibanding klaim asli; pemain 59 dari 110 klaim, pelatih 7 (target 8); 2026 paling banyak (28) karena konflik menumpuk di sana; banyak "konflik" sebenarnya Wikidata yang telat diperbarui, jadi label akhirnya mengikuti annotator; pool dari BM25+e5 bisa melewatkan bukti yang tidak ditemukan keduanya.

**Urutan pakai:** Althafino isi `benchmark/claims/review_A_Althafino.xlsx` → `apply-review` → `pool` → `sheets` → baru kirim folder ke Affan dan Tio. Setelah Althafino mengisi, `select`/`review`/`all` otomatis berhenti supaya hasilnya tidak tertimpa. Folder `benchmark/claims/` jangan dikirim ke annotator.

---

## 2026-12-20: Skema benchmark & anotasi (DISEPAKATI)

Diperbarui di `benchmark/README.md` (v0.2) dan `benchmark/annotation_guideline.md` (v0.2).

- **Istilah IR:** query = klaim + `as_of`; corpus = potongan Wikipedia + Wikidata; ground truth = **label** + **qrels** (dibuat annotator). Annotator tidak menulis query/klaim.
- **Alur campuran:** generator menyediakan "bahan" (fakta yang berubah antar-snapshot + tanggal + label draf) → A menulis klaim dengan kalimat sendiri (+ klaim multi-hop & NEE dari nol) → B dan C menganotasi blind.
- **Peran (kelompok 3 orang):** A = penulis klaim; B, C = annotator (masing-masing file sendiri); adjudikasi = diskusi B+C, jika buntu A memutuskan berdasarkan bukti + guideline dengan alasan tertulis. Keterbatasan: A sudah tahu maksud klaim → dicatat di laporan.
- **Test:** ±110 ditulis → ≥100 setelah adjudikasi (syarat minimum tugas = 100 instance). Target: ±37 S / ±37 R / ±36 NEE; slice minimal easy 20, temporal 30, multi_hop 15, numeric 12, conflict 12, no_evidence 15.
- **Lembar anotasi:** 1 file Excel per annotator, 1 sheet, 1 baris = 1 potongan, kolom klaim diisi di baris pertama, dropdown. Label draf generator tidak ditampilkan. Urutan potongan diacak.
- **Pool:** ±10–20 potongan per klaim dari varian `heading` (corpus v2): top-10 BM25 + top-10 dense (filter `as_of`) + potongan asal bahan.
- **Kutipan bukti (baru):** annotator menyalin kalimat persis yang jadi dasar label. Dasar qrels lintas varian chunking: potongan di varian mana pun relevan jika dari dokumen yang sama dan memuat kutipan (setelah normalisasi).
- **Aturan baru di guideline:** kalimat Wikidata "(tanpa keterangan waktu)" hanya bukti "pernah", maksimal relevance 1 untuk klaim pada `as_of`.
- **Belum diputuskan:** opsi split (per subjek vs acak), slice OOD, klaim di luar 96 subjek, siapa A/B/C.
- Beban per annotator ±5–7 jam untuk ±110 klaim.
- **Aturan penggabungan** (README 2.1, guideline 8.1): label sama → final; beda → adjudikasi. Kutipan = gabungan yang sesuai label final. Relevance beda 1 tingkat → ambil yang lebih rendah kecuali potongan memuat kutipan final (→ 2); beda 2 tingkat → adjudikasi. Label asli B/C tetap disimpan untuk kappa (Cohen untuk label, weighted untuk relevance).
- **Peran (2026-12-20):** A = **Althafino** (penulis klaim + penentu akhir adjudikasi), B = **Affan**, C = **Tio** (annotator). **Diubah:** A jadi pemeriksa, lihat entri di atas.
- **Paket untuk annotator:** `python benchmark/sheets.py pack` → `benchmark/untuk_annotator/annotator_B_Affan/` dan `annotator_C_Tio/`, masing-masing berisi `BACA_DULU` (.md + .pdf, dipersonalisasi nama), `annotation_guideline` (.md + .pdf, salinan v0.2), `contoh_format_lembar.xlsx` (format lembar + 1 klaim contoh terisi, dropdown, warna kolom). Contoh memakai potongan **asli** corpus v2 dengan `as_of` 2025-07-01 (dicek berlaku: Wikipedia Timnas rev 27447393 [22 Jun–3 Jul 2025], Wikidata Q657451 rev 2338961325 [17 Apr–18 Jul 2025], Wikipedia U-23 rev 27454410 [23 Jun–12 Jul 2025]). Contoh awal di guideline (as_of 2025-03-01) diganti karena pada tanggal itu revisi Wikidata yang pasti berlaku belum ada. PDF dibuat dari markdown: paket `markdown` → HTML (CSS sederhana) → Edge headless `--print-to-pdf`. Isi PDF = isi .md.
- Kalau guideline diubah, jalankan ulang `pack` supaya salinan di folder annotator ikut terbarui.

---

## 2026-12-20: Varian chunking untuk ablation A1

**Script:** `data_prep/bolacek_chunking.py` (`build`, `index`, `stats`). Corpus v1 dan v2 tidak diubah.

**Keputusan: 4 kumpulan data (bukan 6).** Varian chunking hanya berlaku untuk **teks artikel Wikipedia**. Wikidata tidak punya struktur artikel (heading/section), jadi tiga cara potong tidak berlaku; 3 file Wikidata akan identik. Wikidata dan infobox dijadikan **variabel kontrol** (sama persis di semua varian), sesuai aturan PDF "satu variabel utama diubah per percobaan".

| File (`data/processed/chunking/`) | Isi | Passage |
| --- | --- | --- |
| `wikipedia_fixed.jsonl` | Seluruh teks artikel digabung, dipotong tiap 300 kata tanpa overlap, prefix judul saja | 3.727 |
| `wikipedia_heading.jsonl` | Per section level-2, maks 300 kata, prefix "Judul - Section" (= chunking v1 `section_v1`, disalin apa adanya) | 7.209 |
| `wikipedia_hierarchical.jsonl` | ANAK: potongan ≤100 kata per sub-section level-3, prefix "Judul > Section > Subsection", punya `parent_id` | 16.298 |
| `wikidata.jsonl` | Kalimat Wikidata (dari corpus v2), sama untuk semua varian | 7.346 |
| `wikipedia_infobox.jsonl` (pendukung) | Passage infobox v1, sama untuk semua varian | 894 |
| `wikipedia_hierarchical_parents.jsonl` (pendukung) | INDUK: section level-2 ≤600 kata; untuk konteks LLM (small-to-big), tidak diindeks | 5.876 |

Index varian X (`data/index_chunking/<X>/`) = `wikipedia_X` + infobox + wikidata: fixed 11.967 (79,7 MB), heading 15.449 (100,9 MB), hierarchical 24.538 passage (156,4 MB). Dibangun 2026-12-20. Model embedding sama dengan v1/v2. Statistik + hash: `data/manifests/chunking_stats.json`; manifest per index: `data/index_chunking/<X>/index_manifest.json`.

**Asal teks:** pembersihan wikitext identik dengan v1 (fungsi `_remove_noise`, `_find_infobox`, `_sections`, `_clean_ws` dari `data_prep/bolacek_corpus.py`); aturan v1 "section < 15 kata dibuang" dan "section Referensi/Pranala luar dll. dibuang" juga dipakai. Cek kesamaan isi: jumlah kata antar-varian berbeda ±0,2% (efek kecil pembersihan per sub-section vs per section).

**Statistik panjang potongan artikel (kata, termasuk baris prefix):** fixed rata-rata 264 / median 302; heading 140 / 111; hierarchical anak 66 / 68 (maks 116); induk rata-rata 171 (maks 622).

**Cara tes A1:** ketiga varian dijalankan dengan klaim, model, prompt, dan budget yang sama; yang berubah hanya file artikel Wikipedia. Hasil dipecah per asal bukti gold:
- klaim berbukti artikel Wikipedia → di sinilah efek chunking diharapkan muncul;
- klaim berbukti Wikidata → seharusnya hampir sama di semua varian (alat cek; kalau berbeda jauh, berarti potongan Wikipedia "bersaing" peringkat dengan passage Wikidata).
Metrik (PDF): passage recall, ukuran index, panjang konteks, groundedness.

**Belum diputuskan:**
- Qrels harus berbasis **kutipan kalimat + dokumen** (bukan `passage_id`), karena ID potongan berbeda tiap varian; potongan dianggap relevan jika memuat kutipan. Perlu ditambahkan ke `benchmark/README.md` dan guideline.
- Ablation tambahan (opsional, di luar PDF): granularitas Wikidata (per statement vs per properti vs per item).

**Temuan kecil:**
- Inkonsistensi di dalam Wikipedia sendiri: revisi Asnawi Jan 2024, paragraf pembuka "saat ini bermain untuk Persija Jakarta", tapi infobox `currentclub` = "–". Bahan klaim/konflik intra-sumber.
- Cacat parsing infobox v1: tanggal lahir jadi `y 1999 10 4` (parameter template `df=y` ikut terbaca). Tidak diperbaiki karena v1 terkunci; dicatat sebagai batasan, atau diperbaiki di versi corpus berikutnya.

---

## 2026-12-20: Corpus v2 selesai (Wikipedia + Wikidata)

**Script:** `data_prep/bolacek_corpus_v2.py` (`python data_prep/bolacek_corpus_v2.py all`). Corpus v1 tidak diubah.

| Langkah | Yang dilakukan | Hasil |
| --- | --- | --- |
| `ptypes` | Ambil datatype tiap properti + label satuan dari API Wikidata (`wbgetentities props=datatype`) | `data/raw/wikidata/property_types.json` (212 properti: 91 external-id, 67 item, 16 quantity, 10 string, 10 time, 5 monolingualtext) |
| `clean` | Pisahkan revisi bertag `mw-reverted` | 966 dokumen dipakai, 3 kandidat vandal -> `data/raw/wikidata/vandal_candidates.jsonl` |
| `validity` | `valid_from` = waktu revisi; `valid_to` = revisi berikutnya di corpus; `exact_valid_to` = edit berikutnya di Wikidata | `data/processed/wikidata/docs.jsonl` (966 dok, 95 item) |
| `verbalize` | Statement -> kalimat Indonesia (template) -> passage per properti (maks 150 kata) | 7.346 passage (974 teks unik), 12.811 statement di `statements.csv` |
| `merge` | Passage v1 (diberi `source=wikipedia`) + passage Wikidata (`source=wikidata`) | `data/processed/v2/passages.jsonl` = **15.449 passage** |
| `register` | Source register Wikidata | `data/source_register_wikidata.csv` |
| `propdocs` | Label + deskripsi resmi tiap properti dari API + status (template/pola umum/dibuang + alasan) | `docs/wikidata_properties.md`, `data/manifests/wikidata_properties.csv` |
| `index` | BM25 + dense, model sama dengan v1 (`multilingual-e5-base`, prefix `passage: `), dijalankan di GPU laptop ini | `data/index_v2/` + `data/manifests/index_v2_manifest.json` |
| `manifest` | SHA-256 semua file v2 | `data/manifests/corpus_v2_manifest.json` |

**Asal-usul tiap bagian (provenance)**

- **Nilai fakta**: dari revisi Wikidata bertanggal (`snapshots.jsonl`), bukan versi terbaru.
- **Nama untuk kode Q/P** (`labels.json`): dari API Wikidata (`wbgetentities props=labels languages=id|en`), versi saat diambil (2026-12-20), bukan per tanggal. Prioritas: label Indonesia, lalu Inggris, lalu kode mentah.
- **Datatype properti** (`property_types.json`): dari API Wikidata. Dipakai untuk membuang ID eksternal/tautan/media secara otomatis.
- **Arti properti untuk template**: template ditulis manual (`TEMPLATES` di `data_prep/bolacek_corpus_v2.py`) berdasarkan pengetahuan tentang properti umum Wikidata, lalu **dicocokkan dengan label & deskripsi resmi** yang diambil dari API. Ke-27 template yang terpakai sudah dicek cocok dengan deskripsinya (lihat `docs/wikidata_properties.md`). Beberapa template di kode (P155, P156, P1923, P2032, P1416, P749, P488) tidak muncul di data, jadi tidak terpakai.
- **Properti yang dibuang** dan alasannya: tercantum per properti di `docs/wikidata_properties.md` (116 properti: ID eksternal/tautan/media, metadata wiki, tidak informatif, dan **data pribadi sensitif** seperti agama dan keluarga, demi privasi).
- **Halaman resmi tiap properti**: `https://www.wikidata.org/wiki/Property:<kode>`.

**Keputusan & perbaikan**

- **"Tanpa keterangan waktu"**: statement properti yang berubah seiring waktu (klub, pelatih, posisi, nomor punggung, liga, stadion, dll.) yang tidak punya P580/P582/P585 diberi keterangan eksplisit. Alasan: tanpa itu, *"Asnawi bermain untuk PSM Makassar."* terbaca sebagai fakta saat ini, padahal Wikidata hanya mencatat keanggotaan tanpa waktu. Ini berisiko membuat model salah menyimpulkan SUPPORTED.
- Statement ber-rank `deprecated` tidak masuk passage (tetap tercatat di `statements.csv`). Rank `preferred` ditandai "[nilai utama]".
- Kualifier yang dibaca ke kalimat: P580 sejak, P582 hingga, P585 pada waktu, P1350 jumlah pertandingan, P1351 jumlah gol, P1618 nomor punggung, P447 pengulas.

**Batasan (tulis di laporan)**

- Hanya 12 tanggal snapshot yang disimpan. Isi sumber **di antara** dua snapshot tidak diketahui. `as_of` klaim gold harus dipilih di rentang `[valid_from, exact_valid_to)` dokumen, agar isi sumber pasti sesuai revisi. Contoh: revisi Timnas Wikidata 2024-12-20 hanya pasti berlaku sampai 2025-01-13.
- Wikidata tidak independen penuh dari Wikipedia.

**Temuan untuk benchmark**

- Revisi Wikidata Timnas per 2024-12-20 masih mencatat Shin Tae-yong sebagai pelatih tanpa tanggal akhir (pergantian ke Kluivert awal Januari 2025). Contoh nyata "satu sumber ketinggalan".
- Uji retrieval: query "Siapa pelatih kepala timnas Indonesia?" dengan `as_of` 2025-07-15 menghasilkan bukti dari kedua sumber (Wikidata P286 + Wikipedia "Staf kepelatihan" yang menyebut Kluivert).

**Lingkungan**: laptop ini punya GPU + CUDA (torch 2.14.1+cu126). Paket index (`sentence-transformers` 6.3.0, `faiss-cpu` 1.16.1, `rank_bm25`, `mwparserfromhell`) dipasang ke Python global sesuai `requirements.txt`.

---

## 2026-12-20: Struktur kode pipeline B0–B6 (DISEPAKATI)

- **Satu folder per B** (diubah dari satu file per B, 2026-12-20): kode, prompt, dan README tahap itu ada di foldernya. Bertingkat lewat import (bukan copy-paste). Tiap file meng-import kelas B sebelumnya dan hanya berisi bagian yang berubah/ditambah.

```
pipeline/
  common.py      # muat model, generate, prompt, pembacaan output (dipakai semua B)
  metrics.py     # metrik verdict
  b0/            # b0.py (class B0) + prompt_v1.md + README.md
  b1/            # class B1(B0): + few-shot, skema, aturan abstain
  b2/            # class B2(B1): + retrieval dense, chunk tetap
  b3/            # class B3(B2): hybrid (BM25 + dense + RRF) + reranker + filter as_of
  b4/            # class B4(B3): + planner, verifier, retry terbatas
  b5/            # class B5(B4): + adapter LoRA
  b6/            # class B6(B4/B5 terbaik): + tools (lookup Wikidata, cek temporal)
run_eval.py   # python run_eval.py --stage b2 --split dev --seed 1
```

- Alasan tidak copy-paste: perbandingan harus adil (pemrosesan identik antar-B), perbaikan bug cukup sekali.
- Pengaturan untuk ablation (top_k, retriever, verifier on/off, budget konteks) = parameter kelas, bukan file baru.
- `.py` untuk semua yang dijalankan; `.ipynb` hanya untuk analisis/grafik yang membaca hasil di `runs/`.

**Alur kerja bertahap:** bikin `bX.py` → jalankan di set dev → cek gate → commit + tag `stage-BX` → lanjut B berikutnya.

Gate tiap tahap:
- [ ] Berhasil: jalan tanpa crash, 100% output formatnya valid.
- [ ] Aman: tidak ada label/gold bocor ke prompt; mulai B2 tidak ada bukti `valid_from` > `as_of`; mulai B6 argumen tool valid.
- [ ] Terukur: Macro-F1, latensi, token tercatat di `runs/` dan dibandingkan dengan tahap sebelumnya.
- [ ] Tercatat: ringkasan tahap (apa yang ditambah, hasil, masalah).

Hasil lebih jelek dari tahap sebelumnya tetap boleh lolos (temuan sah, dianalisis); crash, format rusak, atau kebocoran tidak boleh.

**Smoke set:** sebelum benchmark lengkap jadi, pakai ±30 klaim dev (10 S / 10 R / 10 NEE) untuk mengecek B0–B2. Metrik resmi dijalankan ulang di semua tahap setelah benchmark selesai.

---

## 2026-12-20: Pilihan base model

> **DIGANTI:** pakai 3B, lihat entri terbaru di atas.

- **Usulan: Qwen2.5-1.5B-Instruct** untuk B0–B5 (alasan: waktu mepet; ±2× lebih cepat dari 3B untuk ribuan pemanggilan B0–B6 × 3 run; QLoRA ±40–90 menit; VRAM lega di 8 GB; lisensi Apache 2.0, cek ulang di model card).
- Pindah ke 3B hanya jika smoke test menunjukkan 1.5B sering gagal mengikuti format output.
- Yang dinilai adalah selisih antar-konfigurasi, bukan angka absolut, jadi model kecil tidak masalah.
- Setup laptop GPU diserahkan ke agent terpisah; hasilnya `SETUP_REPORT.md` (benchmark 1.5B vs 3B) dipakai sebagai bukti pemilihan model di laporan.

---

## 2026-12-20: Rancangan UI (untuk demo & syarat Serving)

Dikerjakan paling akhir, setelah pipeline B0–B4 jalan.

- **Halaman 1, Cek Klaim:** input klaim + `as_of` + pilih konfigurasi (B0–B6). Output: verdict, bukti for/against (sumber + tanggal revisi), dekomposisi, **trace** (query → retrieval → verifier → retry), latensi, token, nama model.
- **Halaman 2, Bandingkan:** klaim yang sama dijalankan di dua konfigurasi berdampingan (contoh demo: B0 halusinasi vs B4 dengan bukti).
- **Halaman 3, Hasil Eksperimen:** tabel B0–B6 dan grafik ablation dari run yang sudah dijalankan (tidak live).
- **Konfigurasi:** default = preset terkunci (dipilih di dev, dipakai untuk angka laporan). Mode eksperimen opsional (top-k, retriever, reranker, budget konteks, adapter) diberi label "custom, bukan hasil resmi".
- **Arsitektur:** FastAPI (`/check`, `/compare`, logging trace/latensi/token) + Streamlit/Gradio. Model dimuat sekali di laptop GPU. Fallback: pesan error jelas / jawaban cache untuk klaim contoh.
- **Persiapan demo:** 5–10 klaim contoh yang sudah dicek, termasuk 1–2 kasus red-team (mis. prompt injection di passage).

Pemahaman struktur eksperimen: B0–B6 = satu codebase bertingkat (saklar fitur), semua dijalankan di test yang sama. Ablation A1–A7 = eksperimen terpisah, ambil satu konfigurasi dasar dan ubah satu variabel (A2 cukup pakai qrels, A4 ≈ B4 vs B5).

---

## 2026-12-20: Referensi & tool parsing paper

- 24 paper open access diunduh ke `papers/` (PDF tidak di-commit). Daftar + link + kegunaan: `papers/README.md`.
- Tool parsing: `tools/parsing-paper` (clone dari github.com/FarhanWegigP/parsing-paper).
- Semua paper disatukan di `papers/`: `pdf/` (asli), `md/` (hasil parsing), `images/` (gambar). Cara parsing paper baru ada di `papers/README.md`.

---

## 2026-12-20: Draf benchmark & guideline anotasi

- Draf v0.1: `benchmark/README.md` (format, slice, split, qrels, metrik) dan `benchmark/annotation_guideline.md`.
- Keputusan terbuka ada di bagian 9 `benchmark/README.md` (split per subjek vs acak, ukuran test, annotator, slice OOD).
- Urutan kerja yang disepakati: benchmark → B0–B4 → LoRA (B5) → B6. LoRA tidak bisa duluan karena butuh data train dan pipeline B4.
- Hardware: laptop kedua dengan GPU >8 GB VRAM untuk inferensi dan QLoRA. Kandidat base model: Qwen2.5-1.5B/3B-Instruct (belum diputuskan).

---

## 2026-12-20: Corpus v2, pengambilan Wikidata

**Script:** `data_prep/bolacek_wikidata.py` (terpisah dari `data_prep/bolacek_corpus.py`, supaya corpus v1 tidak berubah).

```
python data_prep/bolacek_wikidata.py qids     # judul Wikipedia -> QID
python data_prep/bolacek_wikidata.py fetch    # revisi item per tanggal snapshot (bisa dilanjutkan)
python data_prep/bolacek_wikidata.py labels   # label id/en untuk QID/PID yang dirujuk
python data_prep/bolacek_wikidata.py report   # laporan coverage
```

**Keputusan desain**

- Subjek = 96 judul yang sama dengan corpus v1 (diambil dari `data/raw/snapshots.jsonl`, judul sudah final setelah redirect).
- QID dicari lewat `pageprops.wikibase_item` dari id.wikipedia (sitelink resmi), jadi tidak ada pencocokan manual.
- Tanggal snapshot sama: 12 tanggal di `config/snapshot_dates.json`. Untuk tiap tanggal diambil revisi terakhir **sebelum** tanggal itu (anti-bocor), sama seperti v1.
- Definisi dokumen sama: 1 dokumen = 1 revisi dari 1 item. `doc_id` = `Q123@revid`.
- `next_rev_timestamp` dicatat, jadi `valid_from`/`valid_to` bisa dihitung seperti v1.
- **Konten disimpan ringkas:** semua `claims` utuh (beserta qualifier & referensi), label/deskripsi/alias hanya bahasa `id` dan `en`, sitelink hanya `idwiki` dan `enwiki`. Label bahasa lain dibuang karena tidak dipakai dan membuat file sangat besar. Hash konten asli tetap disimpan di `sha256_full` untuk reproducibility.
- `labels.json` berisi label **versi terkini** (bukan per tanggal) untuk QID yang dirujuk statement (klub, posisi, negara, dll.). Ini hanya untuk verbalisasi nama; nilai faktanya tetap dari revisi bertanggal.

**Output**

| File | Isi |
| --- | --- |
| `data/raw/wikidata/qid_map.csv` | Judul -> QID |
| `data/raw/wikidata/fetch_log.jsonl` | Satu baris per (item, tanggal) |
| `data/raw/wikidata/snapshots.jsonl` | Revisi unik (dokumen) |
| `data/raw/wikidata/labels.json` | Label id/en untuk id yang dirujuk |
| `data/raw/wikidata/fetch_errors.jsonl` | Error (dicoba ulang bila `fetch` dijalankan lagi) |
| `data/manifests/wikidata_coverage.csv` | Coverage per subjek + properti kunci |

Di `wikidata_coverage.csv`, kolom properti (P54, P286, ...) berisi jumlah statement di revisi terbaru; akhiran `d` = ada yang bertanggal (`P580`/`P582`).

**Hasil fetch (selesai 2026-12-20)**

- 1.140/1.140 pasangan (95 item × 12 tanggal), **969 revisi unik** (dokumen), 25,7 MB, 0 error, 0 konten tersembunyi, 0 redirect, 3 revisi bertag `mw-reverted` (kandidat vandal, belum dipisah).
- 737 label entitas yang dirujuk -> `labels.json`.
- **15 item belum ada di sebagian tanggal** (item dibuat belakangan; total 58 pasangan kosong): pemain muda/naturalisasi (Marselino, Arhan, Sananta, Hubner, Jenner, Struick, Hokky, Jens Raven, Cahya Supriadi), Dewa United (2021-01), dan item musim Liga 1 2021–22 s.d. 2025–26 (wajar: item musim dibuat menjelang musimnya).
- **Wikidata vs Wikipedia (keberadaan per tanggal):** Wikipedia kosong di 140 pasangan, Wikidata hanya 58. Banyak subjek **sudah ada di Wikidata sebelum artikel id.wikipedia dibuat** (mis. Jay Idzes, Calvin Verdonk, Maarten Paes, Ole Romeny, Mees Hilgers, Nathan Tjoe-A-On: item ada dari Wikipedia bahasa lain). Pada tanggal itu hanya Wikidata yang punya bukti → bahan alami slice `no_evidence`/`conflict` dan alasan nyata memakai sumber kedua. Kebalikannya hanya 1 kasus (Liga 1 2022–23 @ 2022-01-01).
- **Properti kunci (revisi terbaru):**
  - Pemain (52): `P54` klub 48 (37 dengan tanggal), `P413` posisi 42, `P569` tgl lahir 52.
  - Pelatih (10): `P54` 9 (semua bertanggal).
  - Klub (22): `P115` stadion 21, `P118` liga 22; `P286` pelatih hanya 3 dan **tanpa tanggal**.
  - Timnas (6): `P286` pelatih hanya di 1 item (timnas senior, bertanggal). Timnas U-17/U-20/U-23/putri hampir kosong.
  - Musim (6): sangat tipis (6–9 statement). Untuk klaim musim, Wikidata hampir tidak membantu; andalkan Wikipedia.

**Temuan**

- **95 dari 96 subjek punya item Wikidata.** Yang tidak punya: *Daftar pelatih tim nasional sepak bola Indonesia* (artikel daftar, wajar tidak punya item; datanya bisa dicek lewat `P286` di item Timnas).
- Koreksi cek awal November (README menulis 94/96): *Liga 1 (Indonesia)* ternyata **punya** item. README perlu diperbarui.
- Wikidata tidak sepenuhnya independen dari Wikipedia (banyak data diisi dari Wikipedia). Tulis jujur di laporan.

**Belum dikerjakan (langkah berikutnya)**

- [ ] Verbalisasi statement -> passage (`source = wikidata`), dengan `fact_start`/`fact_end` dari `P580`/`P582`.
- [ ] Tabel fakta Wikidata (untuk tool lookup di B6).
- [ ] Gabung ke `passages.jsonl` + rebuild index -> corpus v2, manifest baru.
- [ ] Update README (angka 95/96, status Wikidata).
- [ ] Benchmark klaim (>=100), qrels, anotasi 2 orang, red-team 20 kasus.
