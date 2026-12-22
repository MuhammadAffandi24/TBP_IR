# B5: B4 + LoRA

Model dasar yang sama (Qwen2.5-3B-Instruct, revisi terkunci) dipasangi adapter LoRA. Pencarian, index, prompt, dan contoh sama dengan B4.

> **Mulai 2026-12-22 `b5` memakai alur baru B4** (tiga artikel teratas dibaca utuh, pertanyaan "Pada tanggal X, apakah benar ...?", label LLM tidak diubah kode), dengan adapter LoRA yang sama. Adapter itu dilatih dengan prompt lama. Isi dan angka di bawah adalah alur lama (`B5Lama`), yang tetap dipakai ablation. Alur baru belum dinilai dengan benchmark.

- **Induk:** B4 (setelan v2 yang dikunci)
- **Status:** Adapter dilatih (`runs/lora/b5_v1`). Dev dan test: lihat Hasil.

## Alur

Sama dengan B4. Adapter hanya aktif di langkah LLM penjawab; planner dan pembaca jawaban antara memakai model tanpa adapter, jadi selisih B5 - B4 hanya berasal dari adapter (ablation A4).

## Latihan (`pipeline/b5/train_lora.py`)

| | |
| --- | --- |
| Data | `data_train/lora_v1.jsonl`: 1.324 train, 176 val, subjek terpisah dari benchmark (lihat notes) |
| Input | pesan LLM penjawab B4 apa adanya, disusun oleh kode B4 |
| Loss | hanya token jawaban |
| LoRA | r=16, alpha 32, dropout 0,05, semua layer linear, bf16 (bukan QLoRA) |
| Optimasi | AdamW lr 2e-4, cosine, warmup 3%, 8 contoh per pembaruan, 1 epoch |
| Pilihan adapter | val loss terendah, dicek tiap 40 pembaruan |

Hasil: `runs/lora/b5_v1/` (adapter, `train_log.jsonl`, `manifest.json`).

**Hasil latihan** (mesin GPU RTX A4000 16 GB, 2026-12-20 04:15-05:53 UTC, 1 jam 38 menit):

| | |
| --- | --- |
| Parameter dilatih | 29.933.568 (adapter 120 MB) |
| Val loss | 0,468 (awal) -> 0,0146 (40) -> 0,0073 (80) -> 0,0042 (120) -> **0,0042 (160, dipakai)** -> 0,0043 (166) |
| Train loss | 0,53 di awal, ~0,001 di akhir |
| VRAM puncak | 8,64 GiB |
| Kecepatan | ~3,5 s per contoh (rata-rata 4.259 token) |

Val loss sangat rendah karena jawaban latih dibuat dari template; tidak berarti model benar di benchmark. Overfit diukur dari hasil dev/test, bukan dari loss.

Catatan teknis: transformers 5 memasang kernel hub secara default, dan `model.train()` meminta kernel versi training yang harus diunduh (mesin GPU offline). Skrip latih memakai `use_kernels=False`: bobot sama, hanya beberapa lapisan (mis. rotary) dihitung dengan implementasi bawaan PyTorch. Inferensi B4/B5 tidak diubah.

## Hasil

| | B4 dev | B5 dev | B4 test | B5 test |
|---|---|---|---|---|
| macro-F1 | 0,701 | 0,816 | 0,497 | 0,786 ± 0,022 |
| false confident | 0,042 | 0,110 | 0,139 | 0,155 |
| latensi (s) | 5,60 | 8,37 | 5,67 | 8,45 |
| ditolak cek kode per run | 25 | 0 | 29,3 | 0,7 |

B5 - B4 test: +0,289 (+0,183 s.d. +0,390), p Holm 0,0012. Adapter menghilangkan kesalahan format B4 (nilai_klaim diisi tanggal), sehingga jawaban benar tidak lagi diubah menjadi NOT_ENOUGH_EVIDENCE. Konflik naik 0,000 -> 0,972, temporal 0,444 -> 0,758. Multi-hop tidak naik (0,400). Latensi +2,8 s karena adapter tidak di-merge. Analisis A4: `ablation/a4.py`, `runs/ablation/a4/`.
