# ADR-0002: Satu dokumen = satu revisi, dengan filter versi `as_of`

**Status:** Diterima (2026-12-20)

## Konteks
Klaim dinilai "pada tanggal acuan" (`as_of`). Jika sistem melihat revisi yang terbit setelah `as_of`, ia bisa menjawab benar karena bocoran masa depan, dan itu bukan pemeriksaan temporal yang sah.

## Keputusan
- Satu dokumen = satu revisi dari satu halaman atau item. `valid_from` = waktu revisi, `valid_to` = revisi berikutnya di korpus, `exact_valid_to` = edit berikutnya di sumber.
- B2 (naive RAG) hanya memfilter `valid_from <= as_of` (passage sudah terbit). B3–B6 memfilter `valid_from <= as_of < valid_to` (versi yang berlaku) sebelum ranking. *(Koreksi 2026-12-20: versi awal ADR ini menulis semua B2–B6 memakai filter penuh, padahal B2 hanya sisi kiri; lihat `pipeline/retrieval.py`.)*
- `as_of` klaim gold dipilih di rentang `[valid_from, exact_valid_to)` supaya isi sumber pasti sesuai revisi.
- Metrik `as_of_violations` dicatat di setiap run; di B6, bukti di luar `as_of` dibuang lagi sebelum LLM penjawab dan `as_of` argumen tool wajib sama dengan tanggal klaim.

## Alternatif
- **Hanya revisi terbaru + tanggal di teks:** model harus menalar tanggal sendiri dan bocor masa depan.
- **Filter setelah ranking:** potongan yang berlaku bisa kalah peringkat oleh versi lain dan hilang dari top-k.

## Konsekuensi
- (+) `as_of_violations` = 0 di semua run B2–B6.
- (+) Pertanyaan "dulu vs sekarang" bisa dijawab dari versi yang tepat.
- (−) Banyak passage hampir sama antar-revisi; top-k bisa dipenuhi versi berbeda dari bagian yang sama (dicatat di A2).

## Bukti
`pipeline/retrieval.py`, `pipeline/b3/hybrid.py`; `pipeline/metrics.py` (`as_of_violations`); `pipeline/b6/b6.py` (`valid_at`); `notes.md` (entri Corpus v2, Gate B2).
