# ADR-0010: B4 planner, verifier bukti (reranker) dengan satu cari ulang, LLM penjawab mengutip, cek kode

> **Catatan istilah (2026-12-21):** di laporan dan dokumen proyek, *verifier* B4 = **reranker** (`bge-reranker-v2-m3`): query dengan skor teratas < 4,0 dianggap buktinya belum cukup lalu dicari ulang sekali. Langkah LLM terakhir yang mengutip dan memberi label disebut **LLM penjawab**. Nama di kode tetap (`prompt_verifier_v2.md`, tahap `verify`) karena tercatat di hash run resmi. Keputusan di ADR ini tidak berubah, hanya istilahnya.

**Status:** Diterima (2026-12-20)

## Konteks
Di B3, ketika semua bukti asal sudah masuk, jawaban hanya benar 56%: hambatan pindah ke model yang membaca bukti. PDF meminta query planner, evidence sufficiency, retry terbatas, verifier, dan abstain.

## Keputusan
- Planner 1–3 query (paralel atau berurutan untuk multi-hop) → pencarian B3 per query → gabung bergiliran jadi 3 bukti.
- Kecukupan: skor reranker minimal 4,0; jika kurang, cari ulang **maksimal sekali**. Skor reranker inilah verifier bukti B4. Tidak ada putaran balik dari LLM penjawab (panggilan LLM tetap 2–3 per klaim).
- **Asal ambang 4,0** (dipilih di dev, sebelum test): skor = logit `bge-reranker-v2-m3` teratas dari 3 bukti B3 (dev seed 1). Aturan: semua klaim NEE harus memicu cari ulang; skor NEE tertinggi 3,93 → ambang 4,0. Tidak ada angka dari literatur karena skala logit bergantung model; CRAG (Yan dkk., 2024) juga menetapkan ambangnya secara empiris per dataset.
- LLM penjawab, JSON v2 (`prompt_verifier_v2.md`): kutipan → nilai_bukti → nilai_klaim → label.
- **Cek kode** (tanpa LLM): kutipan atau nilai_bukti harus tertulis di bukti, nilai_klaim harus tertulis di klaim; gagal → abstain (NOT_ENOUGH_EVIDENCE).
- Yang dievaluasi hanya label akhir.

## Alternatif
- **Retry berulang / self-refine:** biaya tak terbatas, sulit dibandingkan.
- **Verifier berupa LLM kedua** (menilai bukti/jawaban dengan LLM, bukan reranker): menambah panggilan dan tetap model 3B yang sama.
- **Tanpa planner (A6):** test 0,407 vs 0,497 (p = 0,006); multi-hop 0,000 vs 0,422.
- **Ambang lain:** 3,5 meloloskan 6 dari 31 klaim NEE tanpa cari ulang; 5,0 menambah cari ulang pada 23 dari 72 klaim berbukti (vs 17 pada 4,0).

## Konsekuensi
- (+) Multi-hop bisa dijawab; jawaban yang tidak berdasar ditahan.
- (−) Di test, cek kode menolak 53 jawaban benar karena model menaruh tanggal di nilai_klaim (analisis cek kode dari trace: tanpa cek 0,616, dengan cek 0,497; sejak 2026-12-21 ini tidak lagi disebut A3, A3 = B4 tanpa vs dengan verifier bukti, `b4_noretry`). Masalah format ini yang kemudian diperbaiki LoRA (ADR-0011).

## Tambahan (2026-12-21): uji ulang ambang
Dihitung sesudah keputusan, tanpa data test, sebagai pembanding aturan di atas: AUC skor teratas (NEE vs berbukti) 0,882; indeks Youden J tertinggi 0,778 pada skor 3,94 (tepat di atas skor NEE tertinggi); J pada 4,0 = 0,764 (Youden, 1950). Ambang tidak diubah. Tabel lengkap: laporan Tabel 2.4, `evaluation/ambang_reranker.py`, `runs/stats/ambang_reranker_dev.json`.

## Bukti
`pipeline/b4/README.md`, `ablation/a3.py`, `runs/ablation/`; `notes.md` (entri "Rancangan B4", "B4 selesai", "A1 (dengan LLM), A6, A7").
