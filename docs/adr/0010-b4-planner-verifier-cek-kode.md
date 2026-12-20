# ADR-0010: B4 planner, satu cek kecukupan, verifier mengutip, cek kode

**Status:** Diterima (2026-12-20)

## Konteks
Di B3, ketika semua bukti asal sudah masuk, jawaban hanya benar 56%: hambatan pindah ke model yang membaca bukti. PDF meminta query planner, evidence sufficiency, retry terbatas, verifier, dan abstain.

## Keputusan
- Planner 1–3 query (paralel atau berurutan untuk multi-hop) → pencarian B3 per query → gabung bergiliran jadi 3 bukti.
- Kecukupan: skor reranker minimal 4,0; jika kurang, cari ulang **maksimal sekali**. Tidak ada putaran balik dari verifier (panggilan LLM tetap 2–3 per klaim).
- Verifier JSON v2: kutipan → nilai_bukti → nilai_klaim → label.
- **Cek kode** (tanpa LLM): kutipan atau nilai_bukti harus tertulis di bukti, nilai_klaim harus tertulis di klaim; gagal → abstain (NOT_ENOUGH_EVIDENCE).
- Yang dievaluasi hanya label akhir.

## Alternatif
- **Retry berulang / self-refine:** biaya tak terbatas, sulit dibandingkan.
- **Verifier LLM kedua:** menambah panggilan dan tetap model 3B yang sama.
- **Tanpa planner (A6):** test 0,407 vs 0,497 (p = 0,006); multi-hop 0,000 vs 0,422.

## Konsekuensi
- (+) Multi-hop bisa dijawab; jawaban yang tidak berdasar ditahan.
- (−) Di test, cek kode menolak 53 jawaban benar karena model menaruh tanggal di nilai_klaim (A3: tanpa cek 0,616, dengan cek 0,497). Masalah format ini yang kemudian diperbaiki LoRA (ADR-0011).

## Bukti
`pipeline/b4/README.md`, `ablation/a3.py`, `runs/ablation/`; `notes.md` (entri "Rancangan B4", "B4 selesai", "A1 (dengan LLM), A6, A7").
