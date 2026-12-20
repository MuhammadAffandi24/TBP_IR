# ADR-0007: multilingual-e5-base + Qdrant (pencarian eksak)

**Status:** Diterima (2026-12-20)

## Konteks
B2 membutuhkan dense retrieval untuk teks Indonesia, dengan filter metadata `as_of` di vector store.

## Keputusan
- Embedder **intfloat/multilingual-e5-base** (prefix `query:` / `passage:`).
- **Qdrant** v1.20.4 (Docker, hanya 127.0.0.1), pencarian eksak, filter payload `valid_from`/`valid_to`. Diverifikasi: top-10 Qdrant sama dengan perhitungan langsung di 113/113 klaim.

## Alternatif
- **bge-m3:** diuji di dev (72 klaim): Recall@3 0,549 vs e5 0,597, nDCG@10 0,594 vs 0,631, selang 95% mencakup 0. Tidak terbukti lebih baik dan lebih berat.
- **FAISS tanpa server:** dipakai saat membangun index, tetapi filter metadata `as_of` lebih rapi di Qdrant.

## Konsekuensi
- (+) Ringan dan cukup kuat untuk bahasa Indonesia (MIRACL-id nDCG@10 51,1 menurut paper mE5).
- (−) Batas 512 token: 26% potongan artikel `fixed` terpotong ekornya saat di-embed (dicatat).

## Bukti
`runs/retrieval/embedder/dev.json`, `evaluation/compare_embedders.py`; `notes.md` (entri "Gate B2, Qdrant, dan uji embedder").
