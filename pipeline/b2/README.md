# B2: Naive RAG

Klaim dicari di Qdrant (embedder `multilingual-e5-base`, chunk `fixed`), lalu 3 potongan teratas masuk ke prompt.

## Alur

```
klaim + as_of -> vektor e5 -> Qdrant (terbit <= as_of) -> 3 bukti
              -> prompt + 6 contoh + bukti -> Qwen (1 panggilan) -> label + alasan + nomor bukti
```

- **Induk:** B1
- **Filter:** hanya potongan yang sudah terbit pada `as_of`. Versi lama masih bisa ikut terambil; itu diperbaiki di B3.
- **Output:** label, alasan, dan nomor bukti yang dipakai.
- **Prompt dan contoh:** `prompt_v1.md`, `fewshot_v1.jsonl` (contoh B1 ditambah bukti asli dari corpus).
- **Status:** Selesai. Macro-F1 dev 0,657, test 0,467 (3 seed, data setelah kode jersey dibuang).

| Test (110 klaim) | B0 | B1 | B2 |
| --- | --- | --- | --- |
| Macro-F1 | 0,332 | 0,303 | **0,467** |
| Akurasi | 0,385 | 0,309 | 0,470 |
| Salah tapi yakin | 0,215 | 0,315 | 0,318 |
| Detik/klaim | 1,72 | 1,41 | 2,32 |

Selisih macro-F1, selang 95%: B2 - B0 +0,031 s.d. +0,239; B2 - B1 +0,052 s.d. +0,279.
Selalu menjawab REFUTED memberi akurasi 0,445 dan macro-F1 0,205, jadi akurasi B2 hanya sedikit di atasnya.
Hasil dengan data lama (masih berisi kode jersey) ada di `runs/b2_jersey`.

Isi Qdrant: `python -m data_prep.bolacek_qdrant load`, lalu `verify`.
