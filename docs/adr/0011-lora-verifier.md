# ADR-0011: B5 LoRA bf16 (bukan QLoRA), adapter hanya di langkah LLM penjawab

> **Catatan istilah (2026-12-21):** di laporan dan dokumen proyek, *verifier* B4 = **reranker** (`bge-reranker-v2-m3`): query dengan skor teratas < 4,0 dianggap buktinya belum cukup lalu dicari ulang sekali. Langkah LLM terakhir yang mengutip dan memberi label disebut **LLM penjawab**. Nama di kode tetap (`prompt_verifier_v2.md`, tahap `verify`) karena tercatat di hash run resmi. Keputusan di ADR ini tidak berubah, hanya istilahnya.

**Status:** Diterima (2026-12-20)

## Konteks
PDF: B5 = B4 + LoRA/QLoRA dengan generator, retrieval, dan budget prompt yang sama; dataset latih berizin; simpan adapter dan log latihan.

## Keputusan
- **LoRA bf16**: r = 16, alpha 32, semua layer linear, lr 2e-4, 1 epoch (166 update), checkpoint val loss terbaik.
- Adapter **hanya aktif di langkah LLM penjawab** (`disable_adapter` untuk planner dan jawaban antara), sehingga B5 − B4 murni efek adapter (A4).
- Data latih: 1.500 contoh dari **200 subjek baru** yang tidak ada di korpus, test, dev, atau few-shot; jawaban dibuat dari teks bukti (bukan LLM) dan lolos cek kode B4.

## Alternatif
- **QLoRA 4-bit:** tujuannya menghemat memori (Dettmers dkk. 2023); kita tidak kekurangan memori (puncak 8,64 GiB), dan 4-bit mengubah label.
- **Adapter di semua langkah:** mencampur efek planner dan LLM penjawab.
- **Data latih dari subjek benchmark:** bocor.

## Konsekuensi
- (+) Test 0,497 → 0,786 (p_holm 0,0012); penolakan cek kode 29,3 → 0,7 per run.
- (−) Dev naik lebih kecil (B5 − B4 = +0,115, p_holm 0,069). Template kalimat latih dan benchmark mirip (≥56/110 klaim test berbagi kerangka kalimat, subjek berbeda), jadi hasil dibaca sebagai adaptasi tugas/format, bukan generalisasi bebas. Latihan hanya 1 run.

## Bukti
`pipeline/b5/train_lora.py`, `runs/lora/b5_v1/` (manifest, train_log), `data_train/lora_v1_stats.json`, `runs/ablation/a4/`, `pipeline/b5/README.md`.
