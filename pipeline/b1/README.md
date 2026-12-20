# B1: Structured Prompted LLM

Contoh few-shot (hanya dari train/dev), batasan dan skema output, aturan kapan harus abstain.

- **Induk:** B0
- **Status:** Selesai di split dev: macro-F1 0,362 (B0 0,350), peningkatan belum terbukti. Test v1.0: 0,303 (B0 0,332), juga tidak terbukti beda

## Alur

```
klaim + as_of -> prompt + aturan + 6 contoh -> Qwen (1 panggilan) -> label + alasan
```

Beda dari B0: prompt lebih ketat dan ada contoh. Tetap tanpa bukti.
