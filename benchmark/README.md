# Rancangan Benchmark BolaCek (v0.3)

> Status: **test set terkunci** (`test-v1.0`, 2026-12-20; cek dengan `python benchmark/merge.py verify`). Split lain masih draf. Bagian bertanda **[PUTUSKAN]** belum final. Perubahan dari v0.1 ada di bagian 10.

Benchmark ini dipakai untuk mengukur konfigurasi B0–B6 dan ablation A1–A7 (lihat dokumen tugas, bagian 3 dan 4). Use case: **C. Temporal Fact-Checking**.

---

## 1. Tugas yang diukur

Dalam istilah IR: **query = klaim + `as_of`**, **corpus = potongan (passage) Wikipedia + Wikidata**, dan **ground truth = label + qrels** yang dibuat annotator.

Output sistem:

| Field | Isi |
| --- | --- |
| `verdict` | `SUPPORTED` / `REFUTED` / `NOT_ENOUGH_EVIDENCE` |
| `evidence_for` / `evidence_against` | Potongan bukti (versi revisi tertentu) |
| `citations` | Sumber yang dikutip di jawaban (subset dari evidence) |
| `decomposition` | Klaim dipecah menjadi sub-klaim atomik, masing-masing dengan verdict |
| `conflict` | `true` jika dua sumber bertentangan dan tidak bisa didamaikan |
| `rationale` | Alasan singkat yang harus didukung evidence |

Ground truth dua lapis, karena sistem harus melakukan dua hal:

```
Klaim (query)
   ├─ 1. CARI bukti      → dinilai dengan qrels (relevance)  → Recall@5/10, nDCG@10, MRR@10
   └─ 2. PUTUSKAN label  → dinilai dengan label gold          → Macro-F1, temporal accuracy, dll.
```

### Arti `as_of` (penting)

`as_of` = **tanggal ketika klaim dinilai.** Sistem hanya boleh memakai versi sumber yang sudah ada pada tanggal itu (`valid_from <= as_of`). Klaim menyatakan keadaan pada `as_of`, kecuali klaim menyebut waktu sendiri secara eksplisit (misalnya "pada musim 2022–23").

Label gold ditentukan dari **corpus yang berlaku pada `as_of`**, bukan dari pengetahuan dunia nyata sekarang.

`as_of` dipilih di dalam rentang `[valid_from, exact_valid_to)` dokumen bukti, karena isi sumber di antara dua tanggal snapshot tidak diketahui (lihat `notes.md`, batasan corpus v2).

---

## 2. Peran dan alur (DISEPAKATI)

Kelompok 3 orang: **A = Althafino**, **B = Affan**, **C = Tio** (ditetapkan 2026-12-20).

| Peran | Orang | Tugas |
| --- | --- | --- |
| Pemeriksa klaim | **A** (Althafino) | Memeriksa klaim buatan script (±110): setuju, perbaiki kalimat/label draf, atau buang. Tidak menganotasi |
| Annotator 1 | **B** (Affan) | Menganotasi semua klaim test, **blind** (tanpa melihat label draf, tanpa melihat lembar C) |
| Annotator 2 | **C** (Tio) | Sama seperti B, terpisah |
| Adjudikasi | B + C, lalu A | Klaim yang labelnya beda: B dan C berdiskusi dulu. Jika masih buntu, A memutuskan **berdasarkan bukti di pool dan aturan guideline**, alasannya wajib ditulis di disagreement log |

Aturan: **pemeriksa klaim tidak menganotasi** (B dan C tidak ikut membuat/memeriksa klaim test). Keterbatasan skema ini (A sebagai penentu akhir sudah tahu maksud klaim) dicatat di laporan.

Alur:

```
1. Generator   → "bahan": fakta yang berubah antar-snapshot + tanggal + label draf
2. A           → memeriksa klaim buatan script (review_A_Althafino.xlsx): setuju / perbaiki / buang
3. Sistem      → menyusun pool potongan bukti per klaim (bagian 6) → lembar anotasi
4. B dan C     → anotasi blind, masing-masing di file sendiri
5. Script      → gabungkan, hitung kappa, daftar klaim yang beda
6. Adjudikasi  → label final + disagreement log
7. Kunci test  → SHA-256 di manifest; tidak diubah lagi sebelum eksperimen resmi
```

Label draf dari generator **tidak** dicantumkan di lembar anotasi. Setelah anotasi selesai, label draf dibandingkan dengan label final (akurasi generator bisa dilaporkan).

### 2.1 Aturan penggabungan menjadi 1 ground truth per klaim

Lembar B dan C digabung oleh script; manusia hanya membahas yang ditandai **adjudikasi**.

| Kolom | B dan C sama | B dan C beda |
| --- | --- | --- |
| **Label** | Langsung jadi label final | **Adjudikasi** (diskusi B+C → jika buntu, A memutuskan), dicatat di disagreement log |
| **Konflik** | Langsung dipakai | Diputuskan bersama label saat adjudikasi |
| **Kutipan bukti** | Gabungan kutipan B dan C | Hanya kutipan yang **sesuai label final** (stance cocok) yang dipakai |
| **Relevance potongan** | Langsung dipakai | Beda 1 tingkat (2 vs 1, 1 vs 0): ambil yang **lebih rendah**, **kecuali** potongan memuat kutipan bukti final → **2**. Beda 2 tingkat (2 vs 0): **adjudikasi** |
| **Dekomposisi** | Dipakai | Dipilih saat adjudikasi |
| **Catatan / flag** | Digabung | Klaim dengan `FLAG_BAD_CLAIM` dari salah satu annotator dibahas saat adjudikasi (dipertahankan atau dibuang) |

- Label asli B dan C **tetap disimpan** di field `annotation` (untuk menghitung kappa dan audit).
- Kappa dihitung dari anotasi **sebelum** adjudikasi: Cohen's kappa untuk label, weighted kappa untuk relevance, plus persentase sepakat.
- Alasan aturan relevance: beda 1 tingkat biasanya soal "seberapa membantu", jadi diambil penilaian yang lebih hati-hati; tetapi potongan yang memuat kutipan bukti final jelas langsung membuktikan, jadi selalu 2.

---

## 3. Format satu instance (hasil akhir)

File: `benchmark/<split>.jsonl`, satu baris per klaim.

```json
{
  "claim_id": "BC-0001",
  "claim": "Pelatih kepala tim nasional sepak bola Indonesia adalah Shin Tae-yong.",
  "as_of": "2025-07-01",
  "label": "REFUTED",
  "slice": ["temporal"],
  "entities": ["Tim nasional sepak bola Indonesia", "Shin Tae-yong"],
  "decomposition": [],
  "evidence": [
    {"source": "wikipedia", "doc_id": "Tim_nasional_sepak_bola_Indonesia@<revid>",
     "quote": "Pelatih kepala Patrick Kluivert", "stance": "against"},
    {"source": "wikidata", "doc_id": "Q657451@<revid>",
     "quote": "Pelatih kepala Tim nasional sepak bola Indonesia adalah Shin Tae-yong sejak 1 Januari 2020 hingga 6 Januari 2025.", "stance": "against"}
  ],
  "pool_judgments": [
    {"passage_id": "Tim_nasional_sepak_bola_Indonesia@<revid>#s7c0", "relevance": 2, "stance": "against"},
    {"passage_id": "Tim_nasional_sepak_bola_U-23_Indonesia@<revid>#s4c0", "relevance": 0}
  ],
  "conflict": false,
  "answerable": true,
  "origin": "generated:fact_change+written:A",
  "annotation": {"annotators": ["B", "C"], "agreed": true, "adjudicated": false},
  "guideline_version": "v0.2"
}
```

- `evidence` berisi **kutipan** (kalimat persis) + dokumen asalnya. Inilah dasar qrels yang tidak bergantung pada cara chunking (lihat bagian 6).
- `pool_judgments` = penilaian relevance tiap potongan di pool (varian chunking acuan).
- `answerable = false` untuk klaim tanpa bukti di corpus (label wajib `NOT_ENOUGH_EVIDENCE`).
- `decomposition` diisi hanya untuk klaim yang berisi lebih dari satu fakta.

---

## 4. Slice (jenis klaim)

Slice diperlukan untuk ablation A6. Satu klaim boleh punya lebih dari satu slice.

| Slice | Definisi | Contoh |
| --- | --- | --- |
| `easy` | 1 fakta, 1 dokumen, tidak sensitif waktu | "Persib Bandung bermarkas di Stadion Gelora Bandung Lautan Api." |
| `temporal` | Benar di satu `as_of`, salah di `as_of` lain | "Asnawi Mangkualam bermain untuk Ansan Greeners." (`as_of` 2021 vs 2024) |
| `multi_hop` | Butuh ≥2 fakta / ≥2 dokumen | "Pelatih Timnas saat Marselino Ferdinan debut di timnas berasal dari Korea Selatan." |
| `numeric` | Angka/tanggal (caps, gol, kapasitas, tahun berdiri) | "Jordi Amat lahir pada 21 Maret 1992." |
| `conflict` | Wikipedia dan Wikidata berbeda pada `as_of` | Klub pemain tercatat di satu sumber, tidak di sumber lain / tanggal berbeda |
| `no_evidence` | Masuk akal tapi tidak ada bukti di corpus | Fakta yang tidak dicatat kedua sumber, atau subjek yang belum punya item/artikel pada `as_of` |

---

## 5. Ukuran dan split

| Split | Jumlah | Cara dibuat | Anotasi | Dipakai untuk |
| --- | --- | --- | --- | --- |
| `test` | **110 dibuat → ≥100 setelah adjudikasi** | Script template (`data_prep/bolacek_claims.py`) + diperiksa A | **B dan C, blind, + adjudikasi** | Evaluasi akhir. **Dikunci** (SHA-256) sebelum eksperimen resmi |
| `dev` | ±100 | Bahan generator + ditulis/diparafrase | 1 annotator (B atau C) + cek acak 20% oleh yang lain | Memilih konfigurasi, prompt, hyperparameter |
| `train` | ±1.500–2.500 | Otomatis dari generator (label "silver") | Cek acak 5% | Contoh few-shot (B1) dan data LoRA (B5) |
| `ood` | ±50 | Lihat 5.2 | Seperti dev | Ablation A4 (performa OOD adapter) |

Ditulis ±110 (bukan pas 100) karena saat adjudikasi biasanya ada klaim yang dibuang (`FLAG_BAD_CLAIM`); setelah dibersihkan tetap memenuhi syarat minimum tugas (≥100 instance).

### 5.1 Target komposisi `test` (±110)

| Label | Jumlah |
| --- | --- |
| SUPPORTED | ±37 |
| REFUTED | ±37 |
| NOT_ENOUGH_EVIDENCE | ±36 (termasuk ±10 kasus `conflict`) |

| Slice | Target minimal |
| --- | --- |
| easy | 20 |
| temporal | 30 |
| multi_hop | 15 |
| numeric | 12 |
| conflict | 12 |
| no_evidence | 15 |

Setiap `entity_type` (pemain, klub, pelatih, timnas, musim) minimal 8 klaim. Sebaran `as_of` merata 2021–2026. Catatan: Wikidata tipis untuk timnas junior dan musim liga, jadi klaim tentang subjek itu umumnya hanya berbukti Wikipedia.

Keterbatasan: jumlah per slice kecil (±12–30), jadi angka per slice kurang stabil. Dilaporkan dengan interval kepercayaan (bootstrap) dan dicatat di laporan.

### 5.2 Mencegah kebocoran antar-split **[PUTUSKAN]**

- **Opsi A (disarankan): split berdasarkan subjek.** Subjek utama klaim test tidak muncul sebagai subjek utama di train. Mencegah model LoRA sekadar menghafal fakta subjek tertentu.
- Opsi B: split acak per klaim + dedup near-duplicate.
- `ood` diambil dari kelompok yang tidak ada di train, misalnya semua klaim `as_of` 2026 atau satu `entity_type` (usulan: `musim`).
- Cek dedup/near-dup antar-split (teks klaim, embedding cosine > 0,9) dan laporkan di manifest.

---

## 6. Pool potongan, qrels, dan kutipan

### 6.1 Pool yang dinilai annotator

Untuk tiap klaim disusun ±10–20 potongan dari corpus, semuanya **berlaku pada `as_of`**:
gabungan top-10 BM25 + top-10 dense dari **varian chunking acuan `heading`** (= corpus v2: `data/index_v2/`), ditambah potongan asal bahan generator. Duplikat dibuang. Urutan di lembar diacak supaya peringkat mesin pencari tidak memengaruhi annotator.

### 6.2 Relevance

`2` = langsung membuktikan/membantah satu sub-klaim; `1` = membantu tapi tidak cukup sendiri; `0` = tidak relevan, atau tidak boleh dipakai (`valid_from` > `as_of`).

### 6.3 Kutipan bukti (dasar qrels lintas varian chunking)

Annotator menyalin **kalimat persis** dari potongan yang menjadi dasar label (satu atau lebih). Alasannya: potongan berbeda di tiap varian chunking (fixed / heading / hierarchical, ablation A1), tetapi kalimat buktinya sama.

Aturan qrels per varian: sebuah potongan di varian mana pun dianggap **relevan (2)** jika berasal dari dokumen yang sama dan **memuat kutipan bukti** (dicocokkan setelah normalisasi spasi/tanda baca/huruf besar). Potongan yang hanya memuat sebagian kutipan dihitung relevan sebagian (1). Untuk varian `heading`, penilaian langsung annotator (`pool_judgments`) juga dilaporkan sebagai pembanding.

### 6.4 File qrels

- `benchmark/qrels/<varian>_<split>.tsv` (format TREC: `claim_id 0 passage_id relevance`), dibuat oleh script dari kutipan.
- Klaim `answerable = false` dicatat di `benchmark/qrels/unanswerable_<split>.txt`.

---

## 7. Lembar anotasi (yang dikirim ke annotator)

- **Satu file Excel per annotator** (`lembar_B.xlsx`, `lembar_C.xlsx`), isinya identik. **Tidak boleh** satu file dipakai bersama (anotasi harus blind).
- **Satu sheet.** Satu baris = satu potongan bukti. Kolom tingkat klaim diisi di baris pertama tiap klaim.
- Kolom pilihan berupa **dropdown**.

| Kolom | Diisi oleh | Isi |
| --- | --- | --- |
| `claim_id`, `klaim`, `as_of` | sistem | |
| `potongan_id`, `sumber`, `berlaku_sejak`, `teks_potongan` | sistem | |
| `relevance` | annotator | 2 / 1 / 0 (wajib untuk semua potongan) |
| `stance` | annotator | for / against (hanya jika relevance 1 atau 2) |
| `label` | annotator (baris pertama klaim) | SUPPORTED / REFUTED / NOT_ENOUGH_EVIDENCE |
| `kutipan_bukti` | annotator (baris pertama klaim) | Kalimat persis dari potongan; boleh lebih dari satu, pisahkan dengan `||` |
| `konflik` | annotator (baris pertama klaim) | ya / tidak |
| `dekomposisi` | annotator (baris pertama klaim) | Hanya untuk klaim >1 fakta: `sub-klaim → label`, satu per baris |
| `catatan` | annotator | Bebas; tanda `FLAG_BAD_CLAIM`, `FLAG_VANDAL` |

Perkiraan beban: ±2–4 menit per klaim sederhana, ±5–8 menit untuk multi-hop/konflik; ±110 klaim ≈ 5–7 jam per annotator (boleh dicicil).

Sebelum lembar sungguhan, annotator mengerjakan **lembar latihan** (±10 klaim, tidak masuk benchmark) untuk kalibrasi.

---

## 8. Metrik

| Metrik | Untuk |
| --- | --- |
| Macro-F1 (3 label), per-slice F1 | Kualitas verdict |
| Evidence recall | Apakah kutipan bukti gold ditemukan |
| Recall@5/10, nDCG@10, MRR@10 | Retrieval (A1, A2), dari qrels per varian |
| Temporal accuracy | Akurasi pada slice `temporal`, plus pelanggaran `as_of` (sistem mengutip revisi > `as_of`) |
| Rationale support | Apakah rationale didukung evidence (manual pada sampel / LLM judge yang divalidasi) |
| False confident verdict | SUPPORTED/REFUTED yang salah padahal gold NEE, atau label terbalik |
| Citation precision | Kutipan sistem yang benar-benar relevan |
| Cohen's kappa (B vs C) | Kualitas anotasi (label dan relevance) |

---

## 9. File yang akan ada

```
benchmark/
  README.md                  # dokumen ini
  annotation_guideline.md    # aturan anotasi
  data_prep/bolacek_claims.py       # generator klaim + pool + lembar
  claims/                    # RAHASIA dari B dan C (berisi label draf): candidates, test_claims,
                             # latihan_claims, pools (.jsonl), review_A_Althafino.xlsx
  sheets/lembar_B.xlsx  sheets/lembar_C.xlsx  sheets/lembar_latihan.xlsx
  annotations/B.jsonl  annotations/C.jsonl     # hasil baca lembar
  adjudication.json          # keputusan adjudikasi (masukan merge.py)
  merge.py                   # gabungkan B + C, buat qrels, kunci
  disagreement_log.csv
  train.jsonl  dev.jsonl  test.jsonl  ood.jsonl
  qrels/<varian>_<split>.tsv          # dari kutipan, untuk semua varian chunking
  qrels/heading_pool_<split>.tsv      # penilaian langsung annotator, hanya varian heading
  manifest.json              # SHA-256 tiap file, jumlah per label/slice, versi guideline, kappa
  CHANGELOG.md
```

---

## 10. Keputusan

**Sudah diputuskan (2026-12-20):**
- Klaim dibuat **script** (template) dan **diperiksa manusia** (A). Mengganti alur campuran sebelumnya (2026-12-20).
- Kelompok 3 orang: A memeriksa klaim, B dan C menganotasi blind, adjudikasi = diskusi B+C lalu A sebagai penentu.
- Test: ±110 ditulis, ≥100 setelah adjudikasi (syarat minimum tugas).
- Satu file Excel per annotator, satu sheet, kolom dropdown.
- Bukti dicatat sebagai **kutipan kalimat + dokumen** (agar qrels berlaku untuk semua varian chunking).

**Masih perlu diputuskan:**
1. Opsi split (5.2): berdasarkan subjek atau acak?
2. Slice `ood` pakai apa: `as_of` 2026 atau `entity_type` musim?
3. Apakah klaim boleh tentang subjek di luar 96 subjek (otomatis NEE)?
~~4. Siapa A, B, C.~~ Sudah: A = Althafino, B = Affan, C = Tio.

**Perubahan dari v0.1:** test 150 → ±110/≥100; peran A/B/C; alur campuran; kutipan bukti + aturan qrels lintas varian; format lembar anotasi; pool dari varian `heading` dengan urutan diacak; target slice disesuaikan.
