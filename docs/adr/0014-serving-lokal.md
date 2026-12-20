# ADR-0014: Serving FastAPI lokal (127.0.0.1), tanpa penyedia model eksternal

**Status:** Diterima (2026-12-20). UI menyusul.

## Konteks
PDF mewajibkan UI dan API yang bisa diuji, fallback, log, trace, dan live demo. Etika: tidak mengirim PII atau dokumen ke penyedia eksternal tanpa alasan.

## Keputusan
- API **FastAPI** (`serving/`): `/health`, `/stages`, `/check`, `/compare`, `/traces/{id}`, `/results/{split}`. Memakai `pipeline/registry.py`, jadi kode API sama dengan kode eksperimen.
- Hanya mendengarkan **127.0.0.1** di mesin GPU dan diakses lewat terowongan SSH (Tailscale). Model dimuat sekali.
- Setiap permintaan menulis trace (label, bukti, token, latensi) ke JSONL. Stage yang gagal dimuat (mis. Qdrant mati) dilaporkan di `/health` dan tidak menjatuhkan stage lain.
- UI: Cek Klaim, Bandingkan, Hasil Eksperimen (rancangan di `notes.md`).

## Alternatif
- **Hosting publik:** risiko keamanan dan lisensi model (nonkomersial).
- **API model eksternal:** data klaim keluar dari mesin sendiri dan model berbeda dari eksperimen.

## Konsekuensi
- (+) Hasil demo sama dengan kode yang dievaluasi; tidak ada data yang keluar.
- (−) Demo bergantung pada mesin GPU dan terowongan SSH.

## Bukti
`serving/`, `tests/test_api.py`; `notes.md` (entri "Hasil test B0 & B1, dan API", "Rancangan UI").
