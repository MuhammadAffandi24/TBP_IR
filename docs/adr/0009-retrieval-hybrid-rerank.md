# ADR-0009: B3 hybrid: BM25 + dense + RRF + reranker bge-v2-m3, 3 bukti

**Status:** Diterima (2026-12-20). Setelan dikunci dari A2 di dev sebelum test.

## Konteks
Di dev, B2 gagal di multi-hop (0 dari 16 klaim punya bukti asal di 3 teratas) dan nama entitas sering lebih cocok dicari lexical.

## Keputusan
- BM25 + e5 → **RRF (k = 60)** → 20 kandidat → **BAAI/bge-reranker-v2-m3** → 3 bukti ke LLM.
- Nama kolom infobox diberi padanan Indonesia hanya di teks pencarian ("currentclub" → "klub saat ini").
- Jumlah bukti k = 3, dipilih di dev B2 (k = 3: 0,631; k = 5: 0,572; k = 10: 0,535) dan dikonfirmasi di A7 untuk B4 (k = 6 lebih buruk, p = 0,0002).

## Alternatif
- **Dense saja / BM25 saja / hybrid tanpa reranker:** Recall@3 dev lebih rendah (vektor 0,660 vs final 0,845).
- **Lebih dari 3 bukti:** konteks lebih panjang membingungkan model 3B.

## Konsekuensi
- (+) Recall@3 test 0,265 (B2) → 0,800; macro-F1 test 0,467 → 0,572 (p_holm 0,21, belum terbukti).
- (−) Latensi naik karena reranker; numerik turun (0,833 → 0,583).

## Bukti
`pipeline/b3/README.md`, `runs/retrieval/a2/`, `evaluation/eval_retrieval.py`; `notes.md` (entri "Kode jersey dibuang…", "B3 selesai").
