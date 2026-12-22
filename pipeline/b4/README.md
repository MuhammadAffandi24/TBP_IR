# B4: Self-corrective RAG

Query planner, verifier bukti (skor reranker), pencarian ulang yang dibatasi, LLM penjawab, abstain.

Istilah: **verifier** = reranker yang menilai kecukupan bukti per query (skor < 4,0 → cari ulang sekali). **LLM penjawab** = langkah LLM terakhir. File prompt-nya tetap bernama `prompt_verifier_*` karena tercatat di hash run.

> **Mulai 2026-12-22 `b4` memakai alur baru (`artikel.py`).** Tiga artikel teratas langsung dibaca utuh oleh LLM (infobox + seluruh teks pada revisi itu), lalu LLM ditanya "Pada tanggal X, apakah benar pernyataan ini?" (`prompt_verifier_v3.md`). Tidak ada ambang skor, cari ulang, atau cek kode yang mengubah label. Penjelasan dan angka di bawah adalah alur lama (`B4Lama` di `b4.py`), yang masih menjadi dasar `B5Lama`, `B6Lama`, dan ablation. Alur baru belum dinilai dengan benchmark.

- **Induk:** B3 (model, index, dan pencarian sama)
- **Status:** Kode dan 14 test selesai (`tests/test_b4.py`). Run dev sedang berjalan.
- **File:** `b4.py`; prompt `prompt_planner_v1.md` + `fewshot_planner_v1.jsonl`, `prompt_bridge_v1.md`, `prompt_verifier_v1.md` + `fewshot_verifier_v1.jsonl` (contoh B2 ditambah kutipan dan nilai).

## Alur

```
klaim + as_of
  1. [LLM] planner: 1-3 query
  2. cari query mandiri bersamaan; query yang bergantung menunggu
       ada [Q1]? -> [LLM] baca jawaban Q1 -> isi ke query -> cari
  3. gabungkan jadi 3 bukti; dari satu daftar Wikidata (mis. semua klub seorang pemain) hanya satu potongan, supaya infobox tidak tergeser
  4. verifier: cek skor bukti per query (reranker, tanpa LLM)
       skor teratas < 4,0 -> hasil query itu diganti pencarian klaim asli (1x) -> gabungkan lagi
  5. [LLM] LLM penjawab: kutip fakta -> bandingkan -> label + alasan + nomor bukti
       bukti tidak cukup -> NOT_ENOUGH_EVIDENCE (abstain)
```

Label dari langkah 5 adalah jawaban akhir dan satu-satunya yang dinilai.

| Kasus | Panggilan LLM |
| --- | --- |
| Tunggal atau paralel, dengan atau tanpa cari ulang | 2 |
| Berurutan 2 langkah (multi-hop) | 3 |
| Tiga query saling menunggu (jarang) | 4 |

## Contoh (data dev)

Kolom B4 adalah hasil yang diharapkan, bukan hasil uji.

| Bentuk | Klaim, tanggal, kunci | Query | B3 | B4 diharapkan |
| --- | --- | --- | --- | --- |
| Tunggal | DEV-0082: Boaz Solossa lahir pada 16 Maret 1986. (2025-01-01, SUPPORTED) | Q1 tanggal lahir Boaz Solossa | REFUTED, salah baca bukti yang benar | kutipan "lahir pada 16 Maret 1986", sama dengan klaim: SUPPORTED |
| Paralel | DEV-0059: Sandy Walsh bermain untuk K.R.C. Genk. (2021-01-01, REFUTED) | Q1 klub Sandy Walsh saat ini; Q2 riwayat klub Sandy Walsh | SUPPORTED | klub pada tanggal acuan bukan Genk: REFUTED |
| Berurutan | DEV-0053: Ricky Kambuaya bermain untuk klub yang bermarkas di Stadion Gelora Madura Ratu Pamelingan. (2025-07-01, REFUTED) | Q1 klub Ricky Kambuaya; Q2 markas [Q1] | NOT_ENOUGH_EVIDENCE, markas klub tidak ada di bukti | Q1 = Dewa United FC, markas Stadion Internasional Banten: REFUTED |
| Abstain | DEV-0042: Kaki dominan Nathan Tjoe-A-On adalah kaki kiri. (2025-01-01, NOT_ENOUGH_EVIDENCE) | Q1 kaki dominan Nathan Tjoe-A-On | SUPPORTED, menebak dari posisi bek kiri | kaki dominan tidak disebut: NOT_ENOUGH_EVIDENCE |

## Aturan

- Maksimal 3 query dan 1 pencarian ulang. Jika 1 query cukup, planner tidak membuat lebih.
- Semua pencarian memakai cara B3: filter versi berlaku, vektor + BM25, RRF, reranker. Reranker berjalan sekali per query.
- Pembagian 3 tempat bukti: 1 query = 3 teratas; 2 query = teratas Q1, teratas Q2, kedua Q1; 3 query = teratas masing-masing. Potongan identik diganti urutan berikutnya.
- Bukti yang bertentangan dengan klaim tidak pernah dibuang.
- LLM penjawab menulis kutipan dan dua nilai sebelum label. Kode lalu mengecek, tanpa LLM: kutipan atau nilai_bukti tertulis di salah satu dari 3 bukti, dan nilai_klaim tertulis di kalimat klaim. Jika SUPPORTED/REFUTED gagal cek, jawaban menjadi NOT_ENOUGH_EVIDENCE.
- Masa berlaku fakta ("sejak ... hingga ...") dinilai LLM penjawab dari isi bukti; tidak ada aturan tanggal di kode yang mengubah labelnya. Aturan "batalkan SUPPORTED jika fakta sudah berakhir" sempat dicoba dan dilepas (2026-12-22); hitung ulangnya tetap ada di `runs/fix_tanggal/` (`evaluation/rescore_check.py`).
- Jawaban antara (langkah 3) dipakai hanya jika tertulis di bukti; jika tidak, query lanjutan diganti klaim asli.

## Jika ada yang gagal

| Kegagalan | Tindakan |
| --- | --- |
| JSON planner rusak | klaim asli menjadi satu-satunya query |
| Jawaban Q1 kosong | query lanjutan diganti klaim asli |
| JSON LLM penjawab rusak | dihitung sebagai format salah, sama seperti B lain |

## Keputusan dari data dev (sebelum run penuh)

**Skor reranker sebagai ukuran kecukupan** (bukti 3 teratas B3, dev seed 1): skor teratas memisahkan klaim berbukti dari klaim NEE (AUC 0,88), tetapi tidak memisahkan bukti lengkap dari bukti sebagian (AUC 0,54). Karena itu skor dinilai per query, dan hanya untuk memicu cari ulang. Ambang 4,0: semua 31 klaim NEE di bawahnya, tetapi juga 17 dari 72 klaim berbukti, jadi skor rendah tidak langsung dijadikan NEE.

**Uji coba 8-12 klaim pertama dev** (seed 99, dibuang) menemukan dan memperbaiki:

| Temuan | Perbaikan |
| --- | --- |
| Planner membuat query tambahan untuk klaim satu fakta | contoh planner menjadi percakapan (7 contoh, subjek few-shot saja), aturan satu fakta satu query |
| Planner tidak memakai [Q1] untuk "klub yang dilatih oleh" | aturan khusus pola "klub yang ..." dan "pelatih kepala ... berkewarganegaraan" |
| Model memparafrase kutipan padahal nilainya benar (23 gol) | cukup kutipan atau nilai_bukti yang tertulis di bukti |
| Model membandingkan hal yang tidak ada di klaim (posisi untuk kaki dominan) | nilai_klaim wajib tertulis di klaim |
| Model salah menyebut nomor bukti | cek memakai ketiga bukti |

Dua belas klaim pertama itu juga ikut di run penuh, jadi angka dev B4 sedikit lebih optimis.

## Pengujian

1. Skor reranker dicek di dev (lihat di atas).
2. Dev, 3 seed, dibandingkan dengan B3. Jumlah bukti 3 dan 5 ikut dicoba.
3. Setelan dikunci, lalu test resmi 3 seed.

Nilai: macro-F1 dari jawaban akhir, sama seperti B lain. Klaim yang berakhir abstain tetap dihitung. Untuk mencari sebab kesalahan juga dicatat: rencana query, jawaban antara, skor bukti, cari ulang yang memperbaiki atau merusak jawaban, jumlah panggilan, dan detik per klaim.

## Hasil

**Dev v1** (prompt verifier v1, diarsipkan di `runs/b4_v1`): macro-F1 0,701. Temuan: huruf beraksen (Fábio vs Fabio) membuat kutipan ditolak (diperbaiki di `normalize`); kutipan tabel panjang terpotong batas 256 token (v2: kutipan satu kalimat atau satu "kolom: nilai"). k=5 di seed 1 lebih buruk dari k=3 (0,589 vs 0,683), jadi k=3 dipertahankan.

**Dev v2** (dikunci, 3 seed): macro-F1 0,701 ± 0,009 (B3 0,654), false confident 0,042 (B3 0,178), latensi 5,60 s, format tidak valid 0,6%. B4 - B3: -0,069 s.d. +0,166, p = 0,437. Cari ulang terpakai di 34% klaim. Titik lemah: riwayat klub 0,25 dan klub per tanggal 0,12 (B3 0,79 dan 0,38).

**Test resmi** (3 seed):

| | B2 | B3 | B4 |
|---|---|---|---|
| macro-F1 | 0,467 | 0,572 | 0,497 ± 0,006 |
| false confident | 0,318 | 0,270 | 0,139 |
| latensi (s) | 2,32 | 2,74 | 5,67 |
| akurasi multi-hop (15) | 0,133 | 0,244 | 0,422 |
| akurasi numerik (12) | 0,833 | 0,583 | 0,806 |
| akurasi tanpa bukti (25) | 0,813 | 0,747 | 0,867 |
| akurasi temporal (33) | 0,394 | 0,687 | 0,444 |
| akurasi konflik (12) | 0,083 | 0,556 | 0,000 |

B4 - B3: -0,075 (-0,187 s.d. +0,040, p = 0,201). Penurunan di temporal dan konflik berasal dari cek kode, bukan dari pencarian: tanpa cek, macro-F1 test 0,616 (analisis cek kode, `ablation/a3.py`). Model sering mengisi `nilai_klaim` dengan tanggal dari bukti, bukan nama klub di klaim, sehingga jawaban yang labelnya benar diubah menjadi NOT_ENOUGH_EVIDENCE (53 jawaban dari 3 run). Setelan tidak diubah setelah melihat test.

## Ablation dari B4

- **A3** verifier bukti: `b4` vs `b4_noretry` (`B4NoRetry`: skor tetap dicatat, tetapi query lemah tidak pernah dicari ulang). Kedua stage di-run ulang di mesin GPU yang sama; skor dengan `python -m ablation.a3 --split test --banding b4_noretry --sejak <stempel>`. Analisis cek kode (tanpa vs dengan, dari trace) tetap ada di `ablation/a3.py` tanpa `--banding` dan dibahas di Subbab 3.2.5 laporan.
- **A6** pencarian tetap (`B4Fixed`, stage `b4_fixed`: tanpa planner, bridge, retry) vs adaptif: test 0,407 vs 0,497 (p = 0,006), selisih hampir seluruhnya dari multi-hop (0,000 vs 0,422) dengan +1,1 panggilan LLM per klaim.
- **A7** k=6 vs k=3 (dev): 0,521 vs 0,701 (p = 0,0002), token prompt 6.799 vs 5.322 per klaim. k=3 dipertahankan.

## Risiko

- Skor reranker mengukur kemiripan, bukan kecukupan ("bek kiri" mirip dengan "kaki kiri").
- Jawaban Q1 yang salah membuat Q2 mencari hal yang salah.
- Syarat kutipan yang terlalu ketat bisa membuat terlalu banyak NOT_ENOUGH_EVIDENCE.
