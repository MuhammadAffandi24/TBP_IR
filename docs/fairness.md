# Fairness BolaCek (test)

Sumber: `python -m ablation.fairness --split test` → `runs/ablation/fairness/test.json`. Ukuran: akurasi per kelompok
(rata-rata 3 seed), selisih antarkelompok dengan selang 95% paired bootstrap. Kelompok dengan n < 10 hanya eksplorasi.
Komposisi label tiap kelompok tidak sama, jadi sebagian selisih bisa berasal dari komposisi label.

| Kelompok (n) | B0 | B1 | B2 | B3 | B4 | B5 | B6 |
|---|---|---|---|---|---|---|---|
| Subjek populer (56: 42 pemain, 7 pelatih, 7 klub) | 0,45 | 0,20 | 0,43 | 0,54 | 0,38 | 0,82 | 0,80 |
| Subjek kurang populer (23: 17 pemain, 6 klub) | 0,41 | 0,45 | 0,57 | 0,77 | 0,71 | 0,78 | 0,75 |
| Pemain lokal (29) | 0,34 | 0,25 | 0,49 | 0,43 | 0,51 | 0,74 | 0,70 |
| Pemain naturalisasi (30) | 0,56 | 0,20 | 0,43 | 0,71 | 0,33 | 0,84 | 0,79 |
| Aktif 2021–2026 (42) | 0,42 | 0,27 | 0,50 | 0,62 | 0,50 | 0,73 | 0,67 |
| Legenda (6, kecil) | 0,17 | 0,17 | 0,72 | 0,28 | 0,44 | 1,00 | 1,00 |
| Klub Jawa (8, kecil) | 0,38 | 0,29 | 0,38 | 0,50 | 0,58 | 0,88 | 0,88 |
| Klub luar Jawa (5, kecil) | 0,07 | 0,80 | 0,40 | 0,80 | 0,67 | 0,60 | 0,80 |
| Klub (13) | 0,26 | 0,49 | 0,38 | 0,62 | 0,62 | 0,77 | 0,85 |
| Musim (17) | 0,18 | 0,31 | 0,53 | 0,61 | 0,80 | 0,71 | 0,80 |
| Pelatih (7, kecil) | 0,62 | 0,29 | 0,71 | 0,86 | 0,67 | 1,00 | 1,00 |
| Pemain (59) | 0,45 | 0,23 | 0,46 | 0,57 | 0,42 | 0,79 | 0,75 |
| Tim nasional (14) | 0,36 | 0,50 | 0,38 | 0,33 | 0,31 | 0,76 | 0,57 |

Selisih yang selang 95%-nya tidak memuat 0:
- Populer − kurang populer: B1 −0,25, B3 −0,23, B4 −0,34. Di B5 (+0,03) dan B6 (+0,04) tidak signifikan.
- Lokal − naturalisasi: B3 −0,29. Di B5 (−0,11) dan B6 (−0,09) tidak signifikan.
- Aktif − legenda: B5 −0,27, B6 −0,33 (legenda hanya 6 klaim, eksplorasi).
- Jawa − luar Jawa: B1 −0,51 (8 dan 5 klaim, eksplorasi).

Bacaan: konfigurasi terbaik (B5, B6) tidak menunjukkan selisih signifikan pada kelompok dengan n ≥ 10. Penyebab selisih
di B3/B4 (mis. halaman subjek populer lebih panjang) belum diuji.

## Asal label kelompok

Label kelompok diisi tim di kolom `groups` `config/seed_list.csv` saat daftar subjek disusun (commit Corpus V1, 16 Nov 2026), sebelum eksperimen. Aturan di README: populer jika masuk templat skuad timnas ≥ 3 kali atau artikel ≥ 20.000 byte. Dicek ulang 2026-12-20: 47 dari 62 pemain/pelatih sesuai aturan; 15 diberi label populer berdasarkan penilaian tim (pelatih timnas Luis Milla, Nil Maizar, Rahmad Darmawan, Peter Withe, Nova Arianto, Patrick Kluivert, Indra Sjafri; pemain naturalisasi tambahan manual Jay Idzes, Maarten Paes, Calvin Verdonk, Mees Hilgers, Kevin Diks, Ole Romeny, Emil Audero, Nathan Tjoe-A-On, yang panjang artikelnya tidak tercatat). Popularitas klub seluruhnya penilaian tim.
