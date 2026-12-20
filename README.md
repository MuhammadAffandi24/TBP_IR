# BolaCek: Corpus Temporal Klaim Sepak Bola Indonesia

Repositori ini berisi pipeline pengambilan dan penyiapan corpus untuk **BolaCek**, sistem cek fakta klaim sepak bola Indonesia yang menjawab **SUPPORTED / REFUTED / NOT_ENOUGH_EVIDENCE** berdasarkan versi artikel Wikipedia yang berlaku pada tanggal klaim (Use Case C: *Temporal Fact-Checking*, TBP Frontier LLM Research & Engineering).

Corpus memakai dua sumber:

1. **Wikipedia Bahasa Indonesia** (sumber utama, teks): sudah diambil di corpus v1.
2. **Wikidata** (sumber kedua, fakta terstruktur bertanggal): direncanakan untuk corpus v2. Lihat bagian [Sumber kedua: Wikidata](#sumber-kedua-wikidata-corpus-v2).

Setiap artikel/item diambil pada beberapa titik waktu (2021–2026), sehingga sistem bisa memakai versi yang benar untuk tanggal tertentu. Dua sumber dipakai karena use case C meminta *cross-reference* dan penanganan sumber yang bertentangan.

---

## Ringkasan

| Item | Isi |
| --- | --- |
| Sumber | id.wikipedia.org via MediaWiki API (v1) + wikidata.org via Wikibase API (v2, rencana); tanpa akun, tanpa API key |
| Lisensi data | Wikipedia: CC BY-SA 4.0 (atribusi: judul artikel + URL revisi di `source_register.csv`); Wikidata: CC0 |
| Definisi dokumen | **1 dokumen = 1 snapshot revisi dari 1 artikel pada 1 titik waktu** |
| Artikel | 96 artikel terpilih: pemain, klub, pelatih, timnas, musim liga |
| Titik waktu | 1 Januari dan 1 Juli setiap tahun, 2021–2026 (12 tanggal) |
| Target minimum TBP | ≥ 300 dokumen |
| Hasil | Isi dari `python data_prep/bolacek_corpus.py status`: **___ dokumen, ___ artikel, ___ passage** |

---

## Sumber kedua: Wikidata (corpus v2)

> **Status: rencana.** Data Wikidata belum diambil dan belum masuk ke `data/`. Corpus v1 (Wikipedia saja) tetap terkunci; Wikidata ditambahkan sebagai corpus v2.

### Alasan

- Use case C meminta *cross-reference*, **dua sumber yang bertentangan**, dan evidence for/against. Dengan Wikipedia saja, konflik hanya bisa muncul antar-revisi atau antar-artikel dari sumber yang sama.
- Wikidata berlisensi **CC0**, bisa diakses lewat API tanpa akun, dan **menyimpan riwayat revisi**, sehingga logika masa berlaku corpus v1 bisa dipakai lagi.
- Fakta Wikidata punya kualifikasi waktu (`P580` waktu mulai, `P582` waktu berakhir), cocok untuk klaim temporal.

### Hasil pengecekan awal (November 2026)

- **94 dari 96 artikel** di `seed_list.csv` punya item Wikidata. Yang tidak ditemukan: *Daftar pelatih tim nasional sepak bola Indonesia* (artikel daftar) dan *Liga 1 (Indonesia)*.
- Data **pelatih timnas** lengkap dan bertanggal. Contoh `P286` (pelatih kepala) Timnas Indonesia: Shin Tae-yong 2020-01-01 s.d. 2025-01-06, Patrick Kluivert 2025-01-08 s.d. 2025-10-16, John Herdman mulai 2026-01.
- Data **klub pemain** (`P54`) sering tidak lengkap atau tanpa tanggal: 49 dari 52 pemain punya `P54`, tetapi hanya 37 yang punya tanggal mulai/akhir. Contoh: Asnawi Mangkualam hanya tercatat di PSM Makassar dan Port F.C. tanpa tanggal, sedangkan Wikipedia juga mencatat Persiba Balikpapan.
- Ketidaksinkronan ini justru menjadi bahan alami untuk kasus **sumber bertentangan** dan **NOT_ENOUGH_EVIDENCE**.

Peran masing-masing: **Wikipedia = sumber utama (teks)**, **Wikidata = sumber kedua (fakta terstruktur)**.

### Rencana pengambilan

- Snapshot memakai **12 tanggal yang sama** dengan Wikipedia (`config/snapshot_dates.json`): untuk setiap item, ambil revisi terakhir sebelum tiap tanggal. Revisi yang sama di beberapa tanggal disimpan sekali.
- Mengambil versi terbaru saja **tidak dipakai**, karena membocorkan informasi masa depan (misalnya tanggal berakhirnya masa jabatan pelatih sudah terlihat pada klaim dengan `as_of` sebelum pergantian).
- Wikidata punya **dua jenis waktu**, dan keduanya dipakai:
  - **Waktu revisi** (`valid_from` / `valid_to`): apa yang sudah tercatat pada `as_of`. Ini filter anti-bocor, sama seperti Wikipedia.
  - **Waktu fakta** (`fact_start` / `fact_end` dari `P580` / `P582`): apakah fakta berlaku pada `as_of`.
- Setiap statement diubah menjadi kalimat (verbalisasi), misalnya *"Shin Tae-yong adalah pelatih kepala Tim nasional sepak bola Indonesia sejak 2020-01-01 hingga 2025-01-06."*, lalu masuk ke `passages.jsonl` dengan field `source = wikidata`. Statement aslinya juga disimpan sebagai tabel untuk tool lookup fakta.

### Penanganan sumber yang bertentangan (usulan)

| Jenis | Contoh | Penanganan |
| --- | --- | --- |
| Beda format | "Januari 2025" vs `2025-01-08`; "Port F.C." vs "Port FC" | Normalisasi tanggal/nama/alias, lalu dianggap sepakat |
| Satu sumber belum diperbarui | Revisi Wikidata lebih lama dan belum mencatat pergantian pelatih | Pakai sumber dengan revisi lebih baru (tetap ≤ `as_of`) |
| Konflik sungguhan | Kedua sumber baru diperbarui tetapi isinya berbeda | **NOT_ENOUGH_EVIDENCE** + `conflict: true`, kedua bukti ditampilkan |

Sumber yang tidak menyebut sebuah fakta **tidak** dianggap membantah. Kebijakan ini akan dibandingkan di data dev dengan alternatif lain (selalu NEE, prioritas sumber tetap), dan label gold untuk kasus konflik memakai aturan yang sama.

---

## Struktur folder

```
TBP_IR/
├── data_prep/                   # script data: corpus v1, Wikidata, corpus v2, chunking, klaim
├── pipeline/                    # sistem B0–B6, satu folder per konfigurasi
├── run_eval.py                  # menjalankan evaluasi
├── benchmark/                   # klaim, guideline, dan lembar anotasi
├── requirements.txt
├── README.md
├── run_all.log                  # log eksekusi terakhir
├── config/
│   ├── seed_list.csv            # daftar artikel (include=1 = dipakai) + tag fairness
│   └── snapshot_dates.json      # tanggal snapshot
└── data/
    ├── raw/
    │   ├── snapshots.jsonl          # wikitext mentah per revisi (arsip)
    │   ├── fetch_log.jsonl          # log setiap pasangan artikel × tanggal
    │   ├── fetch_errors.jsonl       # request yang gagal (dicoba ulang otomatis)
    │   └── vandal_candidates.jsonl  # revisi yang kemudian dibatalkan (bahan red-team)
    ├── processed/
    │   ├── snapshots_clean.jsonl    # snapshot setelah dibersihkan
    │   ├── docs.jsonl               # 1 baris = 1 dokumen + masa berlaku
    │   ├── passages.jsonl           # corpus retrieval (infobox + section)
    │   └── facts.csv                # fakta infobox untuk membuat benchmark
    ├── index/
    │   ├── bm25.pkl                 # index BM25
    │   ├── embeddings.npy           # embedding passage (dinormalisasi)
    │   ├── passage_ids.json         # urutan passage_id untuk embedding
    │   └── dense.faiss              # (opsional) hanya jika FAISS bisa dipakai
    ├── manifests/
    │   ├── corpus_manifest.json     # SHA-256 semua file data
    │   ├── index_manifest.json      # model embedding, versi chunking, hash index
    │   └── near_dup_report.csv      # pasangan duplikat/near-dup lintas artikel
    └── source_register.csv          # daftar dokumen + URL revisi + lisensi + hash
```

---

## File mana yang dipakai

| File | Dipakai untuk |
| --- | --- |
| `data/processed/passages.jsonl` | **Corpus yang dicari** oleh konfigurasi B2–B6; `passage_id` dipakai sebagai sitasi |
| `data/processed/facts.csv` | **Bahan benchmark**: setiap fakta diubah menjadi klaim benar/salah; `passage_id` menjadi qrels |
| `data/index/` | Index BM25 dan dense siap pakai untuk retrieval dan ablation A2 |
| `data/source_register.csv`, `data/manifests/` | Bukti untuk laporan: source register, hash, dedup/near-dup |
| `data/raw/vandal_candidates.jsonl` | Kasus red-team *document injection* |
| `data/raw/snapshots.jsonl` | Arsip mentah, tidak dipakai model; memungkinkan pemrosesan ulang tanpa mengambil ulang dari Wikipedia |

---

## Setup

Diuji di Linux (VM) dengan Python 3.14 dalam virtual environment.

```bash
cd ~/news/TBP_IR
source ~/venv-sentimen/bin/activate      # atau venv lain
WITH_EXTENSION=0 python -m pip install -r requirements.txt
python -m pip install faiss-cpu          # opsional
```

Catatan instalasi:

- `WITH_EXTENSION=0` mencegah error kompilasi `mwparserfromhell` pada versi Python yang belum punya wheel siap pakai. Library tetap berfungsi dengan tokenizer Python murni.
- Gunakan `python -m pip`, bukan `pip`, jika `pip.exe` diblokir (misalnya oleh Application Control di Windows).
- FAISS **opsional**. Jika tidak bisa dimuat (misalnya DLL diblokir), script otomatis memakai pencarian cosine exact dengan numpy. Backend yang dipakai tercatat di `index_manifest.json` (`dense_backend`).

Sebelum menjalankan, isi `USER_AGENT` di bagian KONFIGURASI `data_prep/bolacek_corpus.py` dengan nama proyek dan email kontak, sesuai [kebijakan User-Agent Wikimedia](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy).

---

## Cara menjalankan

### Perintah yang tersedia

| Perintah | Fungsi |
| --- | --- |
| `findcat <kata kunci>` | Mencari nama kategori Wikipedia yang persis |
| `seeds [--overwrite]` | Langkah 1: mengambil kandidat artikel dari `CATEGORIES` ke `config/seed_list.csv` |
| `fetch` | Langkah 2–3: mengambil revisi per tanggal snapshot (bisa dilanjutkan jika terputus) |
| `clean` | Langkah 4: membuang teks pendek/redirect, memisahkan kandidat vandal |
| `validity` | Langkah 5: menghitung `valid_from`, `valid_to`, `exact_valid_to` |
| `parse` | Langkah 6: parsing infobox + section, chunking, `facts.csv` |
| `register` | Langkah 8: `source_register.csv` |
| `index` | Langkah 9: index BM25 + embedding |
| `neardup` | Langkah 10: laporan duplikat dan near-duplicate |
| `manifest` | Langkah 7: SHA-256 semua file (dijalankan paling akhir) |
| `lock` | Langkah 11: petunjuk mengunci corpus dengan Git |
| `status` | Ringkasan jumlah data |
| `all` | `fetch` sampai `manifest` berurutan |

### Menjalankan seluruh pipeline di background

```bash
nohup python -u data_prep/bolacek_corpus.py all > run_all.log 2>&1 &
```

Proses tetap berjalan walaupun terminal atau browser ditutup. Jika terputus (misalnya VM restart), jalankan ulang perintah yang sama; pasangan artikel × tanggal yang sudah diambil akan dilewati.

Pantau progres dari terminal lain:

```bash
watch -n 30 'wc -l data/raw/fetch_log.jsonl data/raw/snapshots.jsonl; tail -5 run_all.log'
```

Setelah selesai:

```bash
python data_prep/bolacek_corpus.py status
grep -E "^\[OK\]|^\[!\]" run_all.log
```

---

## Penjelasan data

### Dokumen dan masa berlaku

Setiap baris `docs.jsonl` adalah satu revisi artikel. Untuk revisi ke-*i* dari sebuah artikel:

| Field | Arti | Dipakai untuk |
| --- | --- | --- |
| `valid_from` | Waktu revisi dibuat | Filter retrieval |
| `valid_to` | Waktu revisi snapshot berikutnya di corpus (kosong = masih berlaku) | Filter retrieval: passage dipakai jika `valid_from ≤ as_of < valid_to` |
| `exact_valid_to` | Waktu edit berikutnya yang sebenarnya di Wikipedia | Memilih `as_of` klaim gold di rentang `[valid_from, exact_valid_to)` agar fakta pasti sesuai revisi |

### Passage

- **Infobox** dijadikan satu passage (`<doc_id>#infobox`), karena banyak fakta (klub, caps, gol, pelatih) hanya ada di sana.
- **Isi artikel** dipecah per section level 2 (*heading-aware*, versi `section_v1`), maksimum 300 kata per passage (`<doc_id>#s<section>c<chunk>`).
- Section non-faktual (Referensi, Pranala luar, Lihat pula, dll.) dibuang.
- Passage dengan teks identik di beberapa revisi artikel yang sama **tetap disimpan**, karena masa berlakunya berbeda.

### Fakta (`facts.csv`)

Satu baris per field infobox per dokumen: `doc_id, title, entity_type, revid, valid_from, valid_to, exact_valid_to, attribute, value, passage_id`.

### Pembersihan

- Snapshot < 300 karakter dan halaman redirect dibuang.
- Revisi dengan tag `mw-reverted` (edit yang kemudian dibatalkan, umumnya vandalisme) dipisahkan ke `vandal_candidates.jsonl`.
- Duplikat dan near-duplicate lintas artikel (cosine ≥ 0,95) dilaporkan di `near_dup_report.csv` untuk dicek manual.

---

## Pemilihan artikel (ADR singkat)

**Konteks.** Kategori di Wikipedia Bahasa Indonesia tidak konsisten: tidak ada kategori pemain atau pelatih timnas, dan kategori klub Liga 1 hanya mencakup sebagian klub (misalnya Persib masuk kategori Liga 1 2019, Persija tidak).

**Keputusan.** Daftar artikel disusun dari tiga sumber:

1. `Kategori:Klub sepak bola Indonesia` dan `Kategori:Tim nasional sepak bola Indonesia` (via `seeds`).
2. Artikel yang ditautkan dari templat di `Kategori:Templat skuad tim nasional sepak bola Indonesia`. Jumlah kemunculan pemain di templat skuad dipakai sebagai salah satu indikator popularitas.
3. Penambahan manual untuk entitas penting yang tidak tercakup (pemain timnas terbaru, Persija Jakarta, timnas putri, artikel musim liga).

**Konsekuensi.** Pemilihan bersifat purposif, bukan acak. Fokus pada entitas yang aktif 2021–2026 (agar klaim temporal bervariasi) ditambah beberapa legenda (untuk klaim fakta tetap).

### Tag `groups` (untuk analisis fairness)

| Tag | Arti |
| --- | --- |
| `populer` / `kurang_populer` | Berdasarkan kemunculan di skuad timnas (≥ 3 kali) atau panjang artikel (≥ 20.000 byte); klub besar ditandai manual |
| `lokal` / `naturalisasi` | Naturalisasi = pemain kelahiran luar negeri yang menjadi WNI |
| `aktif_2021_2026` / `legenda` | Periode aktif pemain |
| `jawa` / `luar_jawa` | Lokasi klub berdasarkan provinsi |
| `putra` / `putri` | Jenis timnas |

Tag yang berubah terhadap waktu (misalnya klub saat ini, Liga 1 vs luar negeri) tidak disimpan di sini, melainkan diambil dari infobox per snapshot.

---

## Reproducibility

- Corpus diambil sekali lalu **dikunci**. Eksperimen selalu memakai salinan lokal, tidak mengambil ulang dari API.
- Hash setiap file tercatat di `corpus_manifest.json` dan `index_manifest.json`.
- Setiap dokumen bisa dibuka kembali lewat URL revisinya (`https://id.wikipedia.org/w/index.php?oldid=<revid>`).
- Mengunci versi dengan Git:

```bash
git add config/ data/source_register.csv data/manifests/ README.md data_prep/bolacek_corpus.py requirements.txt
git commit -m "Corpus v1: snapshot Wikipedia terkunci"
git tag corpus-v1
```

File besar (`data/raw`, `data/processed`, `data/index`) disimpan di luar Git (misalnya Google Drive atau DVC); integritasnya diverifikasi lewat hash di manifest.

---

### Yang tidak ikut di repo

- `runs/lora/b5_v1/adapter/adapter_model.safetensors` (120 MB, di atas batas GitHub). Latih ulang dengan `python train_lora.py` (seed 1) atau minta file ke tim; sha256 yang dipakai di run test: `936a2619c6d2dc57a2ef78cc2ac5ef6cf3fd12d2824b28fa6f399db0f118d992`.
- `data/index_chunking/` dan `data/index_v2/` (indeks embedding, dapat dibangun ulang dengan `python data_prep/bolacek_chunking.py index`). Hash embedding indeks fixed yang dipakai: `da4dbf8542944655721fb322c50b007cef9b1c6d4fd019cb4a5452a223d1ab3b`.
- Lembar anotasi mentah (`benchmark/untuk_annotator/`, `benchmark/claims/review_*.xlsx`) karena memuat nama annotator. Hasil gabungan dan adjudikasinya ada di `benchmark/`.
- `tools/`, `papers/`, dan `logs/`.

## Keterbatasan

- Kebenaran klaim didefinisikan sebagai **"didukung corpus pada tanggal `as_of`"**, bukan kebenaran dunia nyata. Wikipedia bisa keliru atau terlambat diperbarui.
- Corpus adalah snapshot statis; sistem **tidak real-time**.
- Snapshot diambil per enam bulan; perubahan di antara dua snapshot tidak tertangkap kecuali melalui `exact_valid_to`.
- Pemilihan artikel bersifat purposif, sehingga hasil analisis fairness bersifat indikatif.

---

## Lisensi dan atribusi

Teks artikel berasal dari Wikipedia Bahasa Indonesia dan berlisensi [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Atribusi per dokumen (judul, revision ID, URL revisi) tercatat di `data/source_register.csv`. Turunan data yang dipublikasikan harus memakai lisensi yang sama.

Data Wikidata (corpus v2) berlisensi [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Atribusi tidak wajib, tetapi QID dan revision ID tetap dicatat untuk keperluan reproducibility.

Referensi teknis: [MediaWiki API: Revisions](https://www.mediawiki.org/wiki/API:Revisions) · [MediaWiki API: Categorymembers](https://www.mediawiki.org/wiki/API:Categorymembers)
