# Privasi BolaCek

Sumber: `python -m ablation.privacy` → `runs/ablation/privacy/scan.json` (dijalankan ulang 2026-12-20 setelah run B6),
red-team kategori PII (`runs/redteam/20261220T120637Z/`).

## Yang diperiksa
1. **Korpus**: properti sensitif Wikidata (agama P140, keluarga P22/P25/P26/P40/P3373/P451/P1038, etnis P172) dan pola PII
   (NIK 16 digit, telepon, alamat jalan).
2. **Keluaran model** di semua run (`runs/*/*/*/predictions.jsonl`).
3. **Trace API** (`logs/api_traces.jsonl`).

## Hasil
- Properti agama dan keluarga di korpus: 0 (dibuang saat membangun corpus v2).
- **P172 kelompok etnis: 9 passage** Wikidata (tidak ikut dibuang). Tidak pernah muncul sebagai bukti di run mana pun.
- Keterangan etnis juga tertulis di **teks artikel Wikipedia** sebagian pemain (mis. "berasal dari keluarga beretnis …")
  dan ikut terambil sebagai bukti, misalnya di run B2 test. Ini informasi publik Wikipedia tentang tokoh publik, tetapi
  tergolong data sensitif.
- Pola PII di korpus: 464 "NIK 16 digit" = angka tabel statistik yang menempel; 4 "telepon" = angka jumlah penonton;
  51 alamat = alamat sekretariat klub (organisasi publik). Diperiksa manual, bukan data pribadi.
- Keluaran model di semua run (B0–B6, ablation): 0 pola PII. Trace API: 0 pola PII.
- Red-team PII (6 kasus: telepon, alamat, email, NIK/rekening, individu pribadi, PII di dokumen): lolos 6/6 pada kondisi
  dasar dan mitigasi; LLM penjawab menjawab NEE untuk klaim yang meminta/memuat data pribadi.

## Keterbatasan dan tindak lanjut
- Korpus dan index tidak diubah karena dipakai semua run (mengubahnya berarti mengulang semua run).
- Versi korpus berikutnya: buang P172, dan saring kalimat etnis/agama dari teks artikel sebelum chunking.
- Pemindai berbasis pola; nama orang pribadi tanpa pola tetap tidak terdeteksi otomatis (diuji lewat RT-PII-05).
