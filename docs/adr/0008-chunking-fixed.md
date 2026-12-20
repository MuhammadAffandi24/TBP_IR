# ADR-0008: Chunking tetap 300 kata untuk semua B

**Status:** Diterima (2026-12-20), dikonfirmasi pengguna setelah A1.

## Konteks
PDF meminta ablation A1: fixed vs heading-aware vs hierarchical. B2 didefinisikan dengan "fixed chunk". Yang divariasikan hanya teks artikel Wikipedia; infobox dan Wikidata menjadi variabel kontrol.

## Keputusan
Semua B memakai **fixed**: artikel dipotong tiap 300 kata tanpa overlap, prefix judul (3.727 potongan) + 894 infobox + 7.346 Wikidata = 11.967 passage.

## Alternatif (hasil A1, test)
- **Heading-aware** (per section ≤300 kata): Recall@3 0,806 vs 0,800; macro-F1 end-to-end (B3) 0,623 vs 0,572, p = 0,33.
- **Hierarchical** (anak ≤100 kata, induk dikirim ke LLM): Recall@3 0,745; macro-F1 0,654, p = 0,14; groundedness 0,869 vs 0,914.
Tidak ada yang terbukti lebih baik; mengganti index setelah melihat test berarti memilih berdasarkan test.

## Konsekuensi
- (+) Sesuai definisi B2 di PDF dan tidak memilih setelan dari test.
- (−) Potongan fixed bisa memotong di tengah section; heading-aware mungkin lebih baik dengan data lebih banyak (dicatat sebagai kemungkinan, bukan klaim).

## Bukti
`runs/ablation/a1/test.json`, `runs/retrieval/a2/test_a1_compare.json`, `pipeline/b3/README.md`; `notes.md` (entri "Varian chunking", "A1 (dengan LLM)").
