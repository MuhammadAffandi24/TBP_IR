# ADR-0012: B6 agen terbatas dengan 2 tool hanya-baca; guard sebagai otorisasi

**Status:** Diterima (2026-12-20). `timeline_guard` = False (dari dev; test konsisten).

## Konteks
PDF: B6 = B4/B5 terkuat (dipilih di dev) + structured tool args, **authorization**, temporal checking, verified final answer; dibandingkan dengan induk yang identik (A5: tool correctness, unsafe call rate, budget overrun, end-task outcome).

## Keputusan
- Induk **B5**. Model dasar (adapter mati) menjadi agen yang memilih tool lewat format tool call Qwen2.5; maksimal **2 giliran** dan **3 panggilan**.
- Tool **hanya-baca**: `cari_bukti(query, as_of)` (retriever B3) dan `riwayat_kolom(entitas, kolom, as_of)` (garis waktu dari infobox Wikipedia per revisi + Wikidata bertanggal; sumber dipilih pengguna).
- **Otorisasi = guard di kode, sebelum eksekusi**: allowlist dua tool; agen tidak berhak memilih tanggal lain (as_of harus sama dengan klaim); skema argumen persis; tanpa instruksi/markup; budget. Agen tidak punya tool tulis, jaringan, atau sistem berkas. Panggilan ditolak dicatat (status invalid/unsafe/budget).
- Bukti dibuang jika tidak berlaku pada `as_of`; jawaban yang bertentangan dengan garis waktu dicatat (`temporal_conflict`).
- Prompt agen v2 (v1 salah memilih kolom di smoke test dev).

## Alternatif
- **Agen bebas (ReAct tanpa batas):** biaya dan risiko tak terbatas pada model 3B.
- **Tool pencarian web / SPARQL langsung:** tidak per `as_of`, bocor masa depan, dan sumbernya tidak tercatat.
- **Kalkulator tanggal/angka:** manfaat kecil, menambah peluang salah pilih.
- **Garis waktu dari Wikidata saja:** banyak data klub Wikidata tanpa keterangan waktu.

## Konsekuensi
- (+) Setiap panggilan tool dapat diaudit di trace; red-team menguji guard dengan agen yang disimulasikan terkompromi.
- (−) ±11 detik per klaim (B5 8,4 detik).
- (−) Test: B6 macro-F1 0,758 vs B5 0,786 (selisih −0,028, CI95 −0,092 s.d. +0,042, p Holm 0,85), jadi tool tidak menaikkan ketepatan; false confident sedikit turun (0,133 vs 0,155). Rincian: `pipeline/b6/README.md`.
- (+) Guard: argumen lolos 99,1%, unsafe 0, budget 0, as_of_violations 0 di test.

## Bukti
`pipeline/b6/` (README, tools.py, timeline.py), `ablation/a5.py`, `redteam/`, `tests/test_b6.py`; `notes.md` (entri "Rancangan B6", "B6 dibuat").
