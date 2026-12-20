# B0: Direct LLM

Zero-shot: model menjawab klaim langsung, tanpa retrieval, tool, atau verifikasi bukti.

- **Induk:** -
- **Status:** Selesai. Macro-F1 dev 0,350, test 0,332.

## Alur

```
klaim + as_of -> prompt -> Qwen (1 panggilan) -> label + alasan
```

Model menjawab dari ingatannya sendiri.
