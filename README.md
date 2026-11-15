# BolaCek: Corpus Temporal Klaim Sepak Bola Indonesia

Repositori ini berisi pipeline pengambilan dan penyiapan corpus untuk **BolaCek**, sistem cek fakta klaim sepak bola Indonesia yang menjawab **SUPPORTED / REFUTED / NOT_ENOUGH_EVIDENCE** berdasarkan versi artikel Wikipedia yang berlaku pada tanggal klaim (Use Case C: *Temporal Fact-Checking*, TBP Frontier LLM Research & Engineering).

Corpus diambil dari **Wikipedia Bahasa Indonesia** melalui MediaWiki API. Setiap artikel diambil pada beberapa titik waktu (2021–2026), sehingga sistem bisa memakai versi artikel yang benar untuk tanggal tertentu.

---

## Ringkasan

| Item | Isi |
| --- | --- |
| Sumber | id.wikipedia.org via MediaWiki API (tanpa akun, tanpa API key) |
| Lisensi data | CC BY-SA 4.0 (atribusi: judul artikel + URL revisi di `source_register.csv`) |
| Definisi dokumen | **1 dokumen = 1 snapshot revisi dari 1 artikel pada 1 titik waktu** |
| Artikel | 96 artikel terpilih: pemain, klub, pelatih, timnas, musim liga |
| Titik waktu | 1 Januari dan 1 Juli setiap tahun, 2021–2026 (12 tanggal) |
| Target minimum TBP | ≥ 300 dokumen |
| Hasil | Isi dari `python bolacek_corpus.py status`: **___ dokumen, ___ artikel, ___ passage** |

---

## Struktur folder

```
TBP_IR/
├── bolacek_corpus.py            # pipeline corpus (langkah 1–11)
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

Sebelum menjalankan, isi `USER_AGENT` di bagian KONFIGURASI `bolacek_corpus.py` dengan nama proyek dan email kontak, sesuai [kebijakan User-Agent Wikimedia](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy).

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
nohup python -u bolacek_corpus.py all > run_all.log 2>&1 &
```

Proses tetap berjalan walaupun terminal atau browser ditutup. Jika terputus (misalnya VM restart), jalankan ulang perintah yang sama; pasangan artikel × tanggal yang sudah diambil akan dilewati.

Pantau progres dari terminal lain:

```bash
watch -n 30 'wc -l data/raw/fetch_log.jsonl data/raw/snapshots.jsonl; tail -5 run_all.log'
```

Setelah selesai:

```bash
python bolacek_corpus.py status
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
git add config/ data/source_register.csv data/manifests/ README.md bolacek_corpus.py requirements.txt
git commit -m "Corpus v1: snapshot Wikipedia terkunci"
git tag corpus-v1
```

File besar (`data/raw`, `data/processed`, `data/index`) disimpan di luar Git (misalnya Google Drive atau DVC); integritasnya diverifikasi lewat hash di manifest.

---

## Keterbatasan

- Kebenaran klaim didefinisikan sebagai **"didukung corpus pada tanggal `as_of`"**, bukan kebenaran dunia nyata. Wikipedia bisa keliru atau terlambat diperbarui.
- Corpus adalah snapshot statis; sistem **tidak real-time**.
- Snapshot diambil per enam bulan; perubahan di antara dua snapshot tidak tertangkap kecuali melalui `exact_valid_to`.
- Pemilihan artikel bersifat purposif, sehingga hasil analisis fairness bersifat indikatif.

---

## Lisensi dan atribusi

Teks artikel berasal dari Wikipedia Bahasa Indonesia dan berlisensi [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Atribusi per dokumen (judul, revision ID, URL revisi) tercatat di `data/source_register.csv`. Turunan data yang dipublikasikan harus memakai lisensi yang sama.

Referensi teknis: [MediaWiki API: Revisions](https://www.mediawiki.org/wiki/API:Revisions) · [MediaWiki API: Categorymembers](https://www.mediawiki.org/wiki/API:Categorymembers)
