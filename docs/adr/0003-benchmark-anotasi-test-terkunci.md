# ADR-0003: Klaim dari template, anotasi blind dua manusia, test terkunci dan blind

**Status:** Diterima (2026-12-20)

## Konteks
PDF mewajibkan minimal 100 instance, qrels untuk semua query answerable, anotasi blind minimal dua annotator dengan adjudikasi, dan melarang memasukkan ground truth ke instruksi model atau mengoptimalkan di test.

## Keputusan
- Klaim dibuat **script** (`data_prep/bolacek_claims.py`, template, tanpa LLM) dari fakta yang berubah antar-snapshot. Setiap klaim menyimpan `basis` (asal label draf) dan `origin_passages`.
- A (Althafino) memeriksa klaim; B (Affan) dan C (Tio) menganotasi label + relevance per passage secara **blind** (label draf disembunyikan, urutan passage diacak). Pengisian B dan C sepenuhnya oleh manusia.
- Beda label → adjudikasi tertulis (`benchmark/adjudication.json`). Agreement sebelum adjudikasi: label kappa 0,903; relevance kappa 0,826 (weighted 0,939).
- Test v1.0 (110 klaim) **dikunci** (`merge.py build` menolak menimpa). Mesin GPU hanya menerima `test_blind.jsonl` (tanpa label); skor dihitung di laptop (`evaluation/score_test.py`).
- Dev (103 klaim) dipakai untuk semua pemilihan setelan.

## Alternatif
- **Klaim ditulis tangan:** lebih alami, tetapi lambat dan rawan label tidak konsisten.
- **Klaim dari LLM:** risiko halusinasi label dan bias model.

## Konsekuensi
- (+) Label dan qrels dapat ditelusuri ke revisi sumber; kebocoran label ke prompt dicegah oleh desain (`Claim` tidak memuat label) dan diuji.
- (−) Kalimat template kurang beragam; sebagian bentuk kalimat bisa menebak label (dicatat di laporan).
- (−) Tidak ada klaim `conflict = true`; slice `conflict` sebenarnya menguji "satu sumber ketinggalan".

## Bukti
`benchmark/README.md`, `benchmark/annotation_guideline.md`, `benchmark/adjudication.json`, `notes.md` (entri "Test set DIGABUNG & DIKUNCI").
