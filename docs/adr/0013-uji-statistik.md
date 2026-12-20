# ADR-0013: Paired bootstrap + approximate randomization + koreksi Holm

**Status:** Diterima (2026-12-20)

## Konteks
Klaim "lebih baik" harus punya definisi jelas. Test hanya 110 klaim dan setiap konfigurasi punya 3 seed; banyak perbandingan dilakukan sekaligus.

## Keputusan
- "Lebih baik" = selisih macro-F1 dengan selang 95% **paired bootstrap** (2000 putaran, resampling klaim, seed dirata-rata) yang tidak mencakup 0, dan p **approximate randomization** (5000 putaran) < 0,05 setelah koreksi.
- **Holm** atas keluarga tetap: (B0,B1), (B1,B2), (B2,B3), (B3,B4), (B4,B5), (B5,B6), (B0,B5). Ablation dilaporkan dengan p tanpa koreksi dan diberi label eksploratif.

## Alternatif
- **t-test pada 3 skor seed:** n = 3 terlalu kecil, mengabaikan pasangan per klaim.
- **Bonferroni:** lebih konservatif daripada Holm tanpa keuntungan.
- **McNemar:** hanya untuk akurasi, bukan macro-F1.

## Konsekuensi
- (+) Hanya B2−B1, B5−B4, dan B5−B0 yang signifikan di test; selisih lain dilaporkan "belum terbukti".
- (−) Kekuatan uji rendah untuk selisih kecil (±0,05).

## Bukti
`evaluation/compare_runs.py`, `evaluation/stats_report.py`, `docs/uji_statistik.md` (referensi metode).
