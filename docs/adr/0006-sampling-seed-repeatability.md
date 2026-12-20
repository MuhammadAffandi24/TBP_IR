# ADR-0006: Sampling temperature 0,3 / top_p 0,9, seed per klaim, 3 run

**Status:** Diterima (2026-12-20)

## Konteks
PDF mewajibkan minimal 3 run independen per konfigurasi beserta variance. Dengan greedy decoding ketiga run identik, sehingga "3 run" tidak bermakna.

## Keputusan
- Temperature 0,3, top_p 0,9, max_new_tokens 256 (pilihan kita, bukan dari paper; sampling nucleus dari Holtzman dkk. 2020).
- Seed per klaim = sha256(`run_seed:claim_id`); per langkah memakai `claim_id/langkah`, sehingga klaim yang sama di dua konfigurasi mendapat seed sama untuk langkah yang sama.
- Seed run 1, 2, 3. Run lebih dari sekali pada setelan yang sama hanya untuk perbaikan bug atau data, dan dicatat.

## Alternatif
- **Greedy:** deterministik, tetapi variance nol palsu.
- **Temperature tinggi (0,7–1,0):** variance besar, merusak format JSON model 3B.

## Konsekuensi
- (+) Variance antar-seed terukur dan kecil (simpangan macro-F1 B5 test ±0,022).
- (+) B6NoTools identik dengan B5 karena seed dan nama langkah sama (dipakai untuk A5).
- (−) Ketidakpastian terbesar tetap dari jumlah klaim (110), bukan dari seed.

## Bukti
`pipeline/common.py` (`GenConfig`, `claim_seed`); `runs/*/manifest.json`; `notes.md` (entri "Model, LoRA, framework", "Gate B1").
