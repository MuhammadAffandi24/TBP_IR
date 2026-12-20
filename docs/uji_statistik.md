# Uji statistik BolaCek

Semua perbandingan antar-B memakai klaim yang sama (berpasangan). Skor tiap sistem adalah macro-F1 yang dirata-rata atas 3 seed. Kode: `evaluation/compare_runs.py` (dua sistem) dan `evaluation/stats_report.py` (perbandingan utama dengan koreksi Holm). Test: `tests/test_stats.py`.

## 1. Selang kepercayaan 95%: paired bootstrap

Untuk n klaim, sistem A dan B, dan metrik M (macro-F1 rata-rata seed):

1. Selisih teramati: d = M(B) - M(A).
2. Ulangi R = 2.000 kali: ambil n klaim secara acak dengan pengembalian (klaim yang sama dipakai untuk A dan B), hitung d*_r = M(B; sampel r) - M(A; sampel r).
3. Selang 95% = persentil ke-2,5 dan ke-97,5 dari d*_1 ... d*_R.

Jika selang tidak memuat 0, selisih dianggap nyata pada tingkat 5%. Bootstrap dipakai karena macro-F1 tidak bisa dihitung sebagai rata-rata per klaim, jadi rumus selang biasa tidak berlaku.

Referensi: Efron & Tibshirani (1993); Koehn (2004), *Statistical Significance Tests for Machine Translation Evaluation*, EMNLP; Berg-Kirkpatrick, Burkett & Klein (2012), *An Empirical Investigation of Statistical Significance in NLP*, EMNLP-CoNLL.

## 2. Nilai p: approximate randomization (uji permutasi berpasangan)

Hipotesis nol: A dan B tidak berbeda, sehingga jawaban A dan B untuk satu klaim boleh ditukar.

1. Hitung d = M(B) - M(A).
2. Ulangi R = 5.000 kali: untuk setiap klaim, dengan peluang 1/2 tukar jawaban A dan B (ketiga seed sekaligus); hitung d*_r.
3. p dua sisi = (1 + #{r : |d*_r| >= |d|}) / (1 + R).

Tambahan 1 di pembilang dan penyebut membuat p tidak pernah 0 (Phipson & Smyth, 2010).

Referensi: Noreen (1989), *Computer-Intensive Methods for Testing Hypotheses*; Riezler & Maxwell (2005), ACL Workshop on Intrinsic and Extrinsic Evaluation Measures; Dror, Baumer, Shlomov & Reichart (2018), *The Hitchhiker's Guide to Testing Statistical Significance in NLP*, ACL (menganjurkan uji berpasangan, termasuk permutasi dan bootstrap, untuk metrik seperti F1).

## 3. Banyak perbandingan: koreksi Holm

Keluarga perbandingan utama, ditetapkan sebelum melihat hasil test: B1-B0, B2-B1, B3-B2, B4-B3, B5-B4, dan B5-B0 (m = 6).

1. Urutkan nilai p: p(1) <= p(2) <= ... <= p(m).
2. p terkoreksi ke-i = max over j <= i dari min(1, (m - j + 1) * p(j)).
3. Signifikan jika p terkoreksi < 0,05.

Holm menjaga peluang minimal satu kesimpulan "berbeda" yang keliru tetap <= 5% untuk seluruh keluarga, dan selalu sama atau lebih kuat dari Bonferroni.

Referensi: Holm (1979), *A Simple Sequentially Rejective Multiple Test Procedure*, Scandinavian Journal of Statistics 6(2): 65-70.

Ablation dan perbandingan tambahan dilaporkan dengan selang 95% dan p tanpa koreksi, dan disebut sebagai eksplorasi.

## 4. Cara membaca

| Selang 95% | p Holm | Tulisan di laporan |
| --- | --- | --- |
| tidak memuat 0 | < 0,05 | "lebih baik, signifikan" |
| tidak memuat 0 | >= 0,05 | "cenderung lebih baik; tidak signifikan setelah koreksi" |
| memuat 0 | apa saja | "tidak terbukti berbeda" |

Batasan: 3 seed hanya menangkap keragaman sampling model, bukan keragaman data latih. Klaim dev berlabel draf dari template; hanya test yang dianotasi manusia.

## Daftar pustaka

- Berg-Kirkpatrick, T., Burkett, D., & Klein, D. (2012). An Empirical Investigation of Statistical Significance in NLP. EMNLP-CoNLL, 995-1005.
- Dietterich, T. G. (1998). Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms. Neural Computation 10(7), 1895-1923. (dasar memilih uji berpasangan untuk sistem yang hanya dijalankan pada satu set uji)
- Dror, R., Baumer, G., Shlomov, S., & Reichart, R. (2018). The Hitchhiker's Guide to Testing Statistical Significance in Natural Language Processing. ACL, 1383-1392.
- Efron, B., & Tibshirani, R. J. (1993). An Introduction to the Bootstrap. Chapman & Hall.
- Holm, S. (1979). A Simple Sequentially Rejective Multiple Test Procedure. Scandinavian Journal of Statistics 6(2), 65-70.
- Koehn, P. (2004). Statistical Significance Tests for Machine Translation Evaluation. EMNLP, 388-395.
- Noreen, E. W. (1989). Computer-Intensive Methods for Testing Hypotheses: An Introduction. Wiley.
- Phipson, B., & Smyth, G. K. (2010). Permutation P-values Should Never Be Zero. Statistical Applications in Genetics and Molecular Biology 9(1), Article 39. doi:10.2202/1544-6115.1585
- Riezler, S., & Maxwell, J. T. (2005). On Some Pitfalls in Automatic Evaluation and Significance Testing for MT. ACL Workshop on Intrinsic and Extrinsic Evaluation Measures for MT and/or Summarization, 57-64.
