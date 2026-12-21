# BolaCek: Cek Fakta Temporal Klaim Sepak Bola Indonesia

BolaCek memeriksa klaim sepak bola Indonesia dan menjawab **SUPPORTED**, **REFUTED**, atau **NOT_ENOUGH_EVIDENCE** berdasarkan versi Wikipedia dan Wikidata yang berlaku pada tanggal klaim (`as_of`). Proyek ini dibuat untuk TBP Frontier LLM Research & Engineering, Use Case C: *Temporal Fact-Checking*.

Tujuh konfigurasi (B0–B6) disusun bertingkat. Setiap tingkat menambah satu bagian, dari prompt langsung sampai agen dengan tool, lalu dibandingkan pada benchmark yang sama. Semua konfigurasi memakai model dasar yang sama, yaitu Qwen2.5-3B-Instruct (bf16, revisi terkunci).

Laporan akhir: [`laporan/Laporan_BolaCek.pdf`](laporan/Laporan_BolaCek.pdf).

---

## Hasil (test, 110 klaim, rata-rata 3 seed)

| ID | Konfigurasi | Macro-F1 | Akurasi | Salah yakin | Panggilan LLM | Detik per jawaban benar |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| B0 | Direct LLM, zero-shot | 0,332 | 0,385 | 0,215 | 1 | 4,5 |
| B1 | Prompt terstruktur + 6 contoh | 0,303 | 0,309 | 0,315 | 1 | 4,6 |
| B2 | Naive RAG (dense e5, 3 bukti) | 0,467 | 0,470 | 0,318 | 1 | 4,9 |
| B3 | Hybrid BM25 + e5, RRF, reranker, filter versi berlaku | 0,572 | 0,570 | 0,270 | 1 | 4,8 |
| B4 | Planner + verifier bukti (reranker < 4,0 → cari ulang) + LLM penjawab JSON + cek kode | 0,497 | 0,503 | 0,139 | 2,14 | 11,3 |
| **B5** | **B4 + adapter LoRA pada LLM penjawab** | **0,786** | **0,785** | 0,155 | 2,14 | 10,8 |
| B6 | Agen terbatas dengan tool dan guard | 0,758 | 0,761 | 0,133 | 3,00 | 15,6 |

Selisih yang signifikan setelah koreksi Holm (paired bootstrap 2000, approximate randomization 5000): B1→B2 (+0,164), B4→B5 (+0,289), dan B0→B5 (+0,454). Sumber angka: [`runs/stats/test.json`](runs/stats/test.json) dan [`runs/ablation/cost/`](runs/ablation/cost/). Pembahasan lengkap ada di Bab III laporan.

---

## Struktur folder

```
TBP_IR/
├── data_prep/        # ambil dan siapkan data: corpus Wikipedia (v1), Wikidata (v2), chunking, klaim, data latih LoRA
├── data/             # corpus, passage, manifest + hash
├── data_train/       # data latih LoRA dari 200 subjek terpisah (tidak masuk corpus pencarian)
├── config/           # daftar artikel (seed_list.csv) dan tanggal snapshot
├── benchmark/        # klaim dev/test, guideline anotasi, hasil anotasi + adjudikasi, qrels
├── pipeline/         # sistem B0–B6, satu folder per konfigurasi
│   ├── b0/ … b6/     #   b5/ juga berisi train_lora.py
│   ├── common.py     #   model, klaim, konfigurasi generasi
│   ├── retrieval.py  #   embedder dan pencarian
│   ├── metrics.py    #   macro-F1, slice, salah yakin
│   └── registry.py   #   daftar B yang dipakai evaluasi dan API
├── evaluation/       # menjalankan dan menilai eksperimen
├── ablation/         # ablasi A1–A7, fairness, privasi, audit halusinasi
├── redteam/          # 25 kasus red-team untuk B6
├── serving/          # API FastAPI + hasil build halaman web (static/)
├── web/              # kode sumber halaman web (React + Vite), datanya, dan skrip pembuat data/foto
├── tests/            # unit test
├── runs/             # semua hasil run: prediksi, manifest, ringkasan per B dan per ablasi
├── docs/             # ADR, dasar teori, fairness, privasi, uji statistik
├── laporan/          # skrip pembuat laporan Word, gambar, dan laporan final
├── notes.md          # catatan kerja dan asal-usul setiap keputusan (terbaru di atas)
└── requirements.txt
```

### `evaluation/`

| File | Guna |
| --- | --- |
| `run_eval.py` | Menjalankan satu B pada satu split dan seed, menyimpan prediksi + manifest ke `runs/<b>/<split>/` |
| `score_test.py` | Menilai prediksi test dengan label emas (label test tidak ikut ke mesin GPU) |
| `eval_retrieval.py` | Recall@k, MRR, dan nDCG bukti untuk B yang mencari bukti |
| `compare_runs.py` | Paired bootstrap dan approximate randomization antar dua run |
| `compare_embedders.py` | Perbandingan embedder (dasar ADR-0007) |
| `stats_report.py` | Uji statistik B berurutan + koreksi Holm, hasilnya di `runs/stats/` |

### `ablation/`

| File | Isi | Hasil |
| --- | --- | --- |
| `a1.py` | A1: chunking fixed vs heading-aware vs hierarchical | `runs/ablation/a1/` |
| `a2.py` | A2: dense vs BM25 vs hybrid vs hybrid + reranker, tanpa LLM | `runs/retrieval/a2/` |
| `a3.py` | A3: B4 tanpa vs dengan verifier bukti (`b4_noretry` vs `b4`, `--banding`); juga analisis cek kode B4 dari trace | `runs/ablation/a3/` |
| `a4.py` | A4: efek adapter LoRA (B4 vs B5) | `runs/ablation/a4/` |
| `a5.py` | A5: B6 dengan vs tanpa tool | `runs/ablation/a5/` |
| `cost.py` | A6 (retrieval tetap vs adaptif), A7 (k = 3 vs 6), dan biaya semua B | `runs/ablation/cost/` |
| `fairness.py` | Macro-F1 per kelompok subjek | `runs/ablation/fairness/` |
| `privacy.py` | Pindai data pribadi di corpus | `runs/ablation/privacy/` |
| `halusinasi.py` | Lembar audit halusinasi (buta sistem) dan skornya | `runs/ablation/halusinasi/` |

---

## Setup

Eksperimen dijalankan di mesin GPU (RTX A4000, Python 3.12). Skrip yang hanya membaca hasil, misalnya `ablation/` (kecuali A2), `evaluation/stats_report.py`, dan `evaluation/score_test.py`, bisa dijalankan di laptop tanpa GPU.

```bash
python -m venv .venv && source .venv/bin/activate
WITH_EXTENSION=0 python -m pip install -r requirements.txt
```

- `WITH_EXTENSION=0` mencegah error kompilasi `mwparserfromhell` pada Python yang belum punya wheel siap pakai.
- B2–B6 butuh server **Qdrant** yang berisi index dari `python -m data_prep.bolacek_qdrant load` dan `hybrid`.
- Model dan embedder diunduh sekali, lalu dijalankan dengan `HF_HUB_OFFLINE=1`.

---

## Cara menjalankan

Jalankan semua perintah dari folder proyek. Skrip di `evaluation/`, `ablation/`, dan `pipeline/` dipanggil dengan `python -m` supaya import antar-folder berjalan.

### 1. Data dan benchmark

```bash
python data_prep/bolacek_corpus.py all          # corpus v1 Wikipedia (fetch sampai manifest)
python data_prep/bolacek_wikidata.py all        # corpus v2: ambil Wikidata
python data_prep/bolacek_corpus_v2.py all       # gabungkan Wikipedia + Wikidata
python data_prep/bolacek_chunking.py all        # varian chunking + index embedding
python benchmark/merge.py verify                # cek hash benchmark terhadap manifest
```

Corpus sudah diambil dan dikunci. Eksperimen memakai salinan lokal di `data/` dan tidak mengambil ulang dari API. Log pengambilan corpus v1 ada di `data/manifests/corpus_v1_run.log`.

### 2. Eksperimen B0–B6

```bash
python -m evaluation.run_eval --stage b5 --split dev --seed 1     # ulangi untuk seed 1, 2, 3
python -m evaluation.score_test score                             # nilai test di laptop
python -m evaluation.stats_report --split test                    # uji statistik + Holm
```

### 3. Ablasi dan analisis

```bash
python -m ablation.cost --split test b0 b1 b2 b3 b4 b5 b6
python -m ablation.a4 --split test
python -m ablation.fairness --split test
python -m ablation.halusinasi buat        # buat lembar audit; setelah diisi: skor --penilai "..." --file <lembar>
python redteam/run_redteam.py run         # di mesin GPU
```

Perintah lengkap tiap ablasi ada di docstring file masing-masing.

### 4. Latih ulang adapter LoRA (B5)

```bash
python -m data_prep.bolacek_lora_data     # data_train/lora_v1.jsonl
python -m pipeline.b5.train_lora          # runs/lora/b5_v1/
```

### 5. API dan halaman web

```bash
HF_HUB_OFFLINE=1 python -m serving.api --port 8000
```

Buka `http://127.0.0.1:8000/` untuk halaman web atau `/docs` untuk dokumentasi API. Rinciannya ada di [`serving/README.md`](serving/README.md).

Tanpa GPU, mode Demo tetap jalan (jawaban tersimpan untuk 213 klaim):

```bash
python -m http.server 8000 -d serving/static
```

Cara mengubah halaman web ada di [`web/README.md`](web/README.md).

### 6. Tes

```bash
python -m unittest discover tests
```

Tes `test_b*` dan `test_api` butuh model dan Qdrant, jadi jalankan di mesin GPU.

---

## Data

| Item | Isi |
| --- | --- |
| Sumber | Wikipedia Bahasa Indonesia (teks, CC BY-SA 4.0) dan Wikidata (fakta bertanggal, CC0) |
| Subjek | 96 artikel: pemain, klub, pelatih, timnas, musim liga |
| Titik waktu | 1 Januari dan 1 Juli, 2021–2026 (12 tanggal) |
| Dokumen | 1 dokumen = 1 snapshot revisi dari 1 artikel atau item pada 1 titik waktu |
| Passage yang dicari | 11.967 passage (chunking fixed, versi final) |
| Benchmark | 110 klaim test (dua annotator + adjudikasi) dan 103 klaim dev |

Setiap passage punya masa berlaku `valid_from` dan `valid_to`. B2 hanya memakai passage yang sudah terbit pada `as_of` (`valid_from ≤ as_of`), sedangkan B3–B6 memakai versi yang sedang berlaku (`valid_from ≤ as_of < valid_to`), sehingga informasi dari masa depan tidak bocor ke jawaban. Kebenaran klaim didefinisikan sebagai **"didukung corpus pada tanggal `as_of`"**, bukan kebenaran dunia nyata.

---

## Reproducibility

- Setiap run menyimpan `manifest.json` berisi model dan revisinya, parameter generasi, hash prompt, hash kode, hash data, dan versi library.
- Seed per klaim = sha256(`seed run:id klaim`), sehingga klaim yang sama mendapat seed yang sama di semua B.
- Hash file data ada di `data/manifests/`, dan hash benchmark ada di `benchmark/manifest.json`.
- Setiap dokumen bisa dibuka kembali lewat URL revisinya (`https://id.wikipedia.org/w/index.php?oldid=<revid>`).
- Manifest run lama masih mencatat nama skrip sebelum folder dirapikan (misalnya `python run_eval.py`). Kodenya sama, hanya pindah tempat. Perintahnya sekarang `python -m evaluation.run_eval`.

### Yang tidak ikut di repo

- `runs/lora/b5_v1/adapter/adapter_model.safetensors` (120 MB, di atas batas GitHub). Latih ulang dengan `python -m pipeline.b5.train_lora` (seed 1). Sha256 adapter yang dipakai pada run test: `936a2619c6d2dc57a2ef78cc2ac5ef6cf3fd12d2824b28fa6f399db0f118d992`.
- `data/index_chunking/` dan `data/index_v2/` (index embedding). Bangun ulang dengan `python data_prep/bolacek_chunking.py index`. Hash embedding index fixed yang dipakai: `da4dbf8542944655721fb322c50b007cef9b1c6d4fd019cb4a5452a223d1ab3b`.
- Lembar anotasi mentah (`benchmark/untuk_annotator/`, `benchmark/claims/review_*.xlsx`) karena memuat nama annotator. Hasil gabungan dan adjudikasinya ada di `benchmark/`.
- `tools/`, `papers/`, `logs/`, dan versi laporan selain yang final.

---

## Keterbatasan

- Corpus adalah snapshot statis per enam bulan, jadi sistem tidak real-time.
- Wikipedia dan Wikidata bisa keliru atau terlambat diperbarui.
- Pemilihan artikel bersifat purposif, sehingga hasil fairness bersifat indikatif.
- Benchmark test berisi 110 klaim, jadi selang kepercayaan antar-B masih lebar.

---

## Lisensi dan atribusi

Teks artikel berasal dari Wikipedia Bahasa Indonesia dan berlisensi [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Atribusi per dokumen (judul, revision ID, URL revisi) tercatat di `data/source_register.csv`. Data Wikidata berlisensi [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Lisensi model Qwen2.5-3B-Instruct ada di [`docs/lisensi/`](docs/lisensi/). Foto di halaman web berasal dari Wikimedia Commons; pembuat dan lisensi tiap foto ada di `web/media_sources.json` dan halaman Kredit.
