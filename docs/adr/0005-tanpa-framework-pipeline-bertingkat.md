# ADR-0005: Tanpa LangChain; B0–B6 satu codebase bertingkat

**Status:** Diterima (2026-12-20)

## Konteks
Perbandingan B0–B6 dan ablation A1–A7 harus mengubah satu variabel per percobaan. Kita juga harus mencatat token, latensi, output mentah, dan memasang filter `as_of` khusus.

## Keputusan
- Alur ditulis sendiri; library hanya untuk komponen (`transformers`, `peft`, `sentence-transformers`, `rank_bm25`, `qdrant-client`, FastAPI).
- Satu folder per B (kode, prompt berversi `.md`, README). `class B(k+1)(Bk)` hanya berisi bagian yang berubah.
- Varian ablation = subkelas atau parameter (mis. `B4Fixed`, `B3Heading`, `B6NoTools`, `top_k`), didaftarkan di `pipeline/registry.py`.
- Prompt disimpan sebagai file dan hash-nya masuk manifest run.

## Alternatif
- **LangChain/LlamaIndex:** abstraksi menyembunyikan prompt, retry, dan token, sehingga sulit menjamin dua konfigurasi identik kecuali satu variabel.
- **Satu file per B dengan copy-paste:** perbedaan tak sengaja antar-B, dan bug harus diperbaiki berkali-kali.

## Konsekuensi
- (+) Selisih B(k+1) − Bk berasal dari satu perubahan; kode file B pendek (B3: 15 baris).
- (+) Test tanpa GPU untuk tiap B (LLM dan retriever tiruan), 66 test.
- (−) Perubahan di kelas induk ikut mengubah semua turunannya, sehingga perlu test regresi.

## Bukti
`pipeline/`, `pipeline/registry.py`, `tests/`; `notes.md` (entri "Struktur kode pipeline B0–B6").
