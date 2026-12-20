# Architecture Decision Records (ADR) BolaCek

Format: Michael Nygard, "Documenting Architecture Decisions" (2011), yaitu Judul, Status, Konteks, Keputusan, Konsekuensi. Ditambah dua bagian: **Alternatif** (pilihan yang ditolak dan alasannya) dan **Bukti** (file atau run yang mendukung). Status: *Diterima*, *Diganti oleh ADR-xxxx*, atau *Usulan*.

Sumber: log keputusan di `notes.md` (entri bertanggal) dan README tiap folder `pipeline/bX/`. ADR tidak mengulang angka secara lengkap; rujukan file ada di bagian Bukti.

| No | Keputusan | Status |
|---|---|---|
| [0001](0001-korpus-wikipedia-wikidata.md) | Korpus: revisi Wikipedia bahasa Indonesia + Wikidata sebagai sumber kedua | Diterima |
| [0002](0002-versi-temporal-as-of.md) | Satu dokumen = satu revisi; filter `valid_from <= as_of < valid_to` | Diterima |
| [0003](0003-benchmark-anotasi-test-terkunci.md) | Klaim dari template, anotasi blind 2 manusia + adjudikasi, test terkunci dan blind | Diterima |
| [0004](0004-model-dasar-qwen-3b.md) | Satu model dasar lokal: Qwen2.5-3B-Instruct bf16, revisi terkunci | Diterima |
| [0005](0005-tanpa-framework-pipeline-bertingkat.md) | Tanpa LangChain; B0–B6 satu codebase bertingkat lewat pewarisan kelas | Diterima |
| [0006](0006-sampling-seed-repeatability.md) | Sampling temperature 0,3 / top_p 0,9, seed per klaim, 3 run | Diterima |
| [0007](0007-embedder-vector-store.md) | multilingual-e5-base + Qdrant (pencarian eksak) | Diterima |
| [0008](0008-chunking-fixed.md) | Chunking tetap 300 kata untuk semua B | Diterima |
| [0009](0009-retrieval-hybrid-rerank.md) | B3: BM25 + dense + RRF + reranker bge-v2-m3, 3 bukti | Diterima |
| [0010](0010-b4-planner-verifier-cek-kode.md) | B4: planner, verifier bukti (reranker) dengan satu cari ulang, LLM penjawab mengutip, cek kode | Diterima |
| [0011](0011-lora-verifier.md) | B5: LoRA bf16 (bukan QLoRA), adapter hanya di langkah LLM penjawab | Diterima |
| [0012](0012-b6-agen-terbatas-guard.md) | B6: agen terbatas, 2 tool hanya-baca, guard sebagai otorisasi | Diterima |
| [0013](0013-uji-statistik.md) | Paired bootstrap + approximate randomization + Holm | Diterima |
| [0014](0014-serving-lokal.md) | Serving FastAPI lokal (127.0.0.1), tanpa penyedia model eksternal | Diterima |
