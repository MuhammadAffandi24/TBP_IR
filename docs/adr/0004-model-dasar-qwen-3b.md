# ADR-0004: Satu model dasar lokal: Qwen2.5-3B-Instruct bf16, revisi terkunci

**Status:** Diterima (2026-12-20). Mengganti usulan Qwen2.5-1.5B.

## Konteks
PDF mewajibkan base generator yang sama di B0–B5, compact open-weight (kelas 0.5B–3B), dan LoRA/QLoRA yang realistis. Etika: tidak mengirim data ke penyedia model eksternal tanpa alasan yang dibenarkan.

## Keputusan
- **Qwen/Qwen2.5-3B-Instruct**, revisi `aa8e72537993ba99e69dfaafa59ed015b17504d1`, bf16 tanpa kuantisasi, untuk B0–B6. Dijalankan lokal di RTX A4000 16 GB.
- Lisensi: Qwen RESEARCH LICENSE (nonkomersial, riset/evaluasi), salinan di `docs/lisensi/`.

## Alternatif
- **Qwen2.5-1.5B:** ±2× lebih cepat, tetapi selisih waktu nyata kecil (2,36 vs 1,88 s/klaim di konteks 2k) dan 3B lebih patuh format.
- **API eksternal (Groq/OpenAI):** melanggar syarat generator sama dan model terbuka, serta mengirim data ke pihak ketiga.
- **Kuantisasi 4-bit:** mengubah sebagian label di uji setup; presisi disamakan di semua B.

## Konsekuensi
- (+) Semua selisih B0–B5 bukan efek ganti model.
- (+) Tidak ada data yang keluar dari mesin sendiri.
- (−) Model kecil: kemampuan membaca bukti menjadi hambatan utama (terlihat di B3), sehingga B4/B5 diperlukan.
- (−) Satu proses ±9,7 GB VRAM, jadi run tidak bisa paralel.

## Bukti
`pipeline/common.py` (MODEL_ID, MODEL_REVISION); `notes.md` (entri "Model, LoRA, framework", "Dasar pemilihan model"); `docs/lisensi/Qwen2.5-3B-Instruct_LICENSE.txt`.
