# Guideline Anotasi BolaCek (v0.3)

Dokumen ini untuk **annotator** (B dan C). Baca seluruhnya sebelum mulai, dan pakai versi yang sama dengan annotator lain. Versi guideline dicatat di setiap anotasi.

---

## 1. Tugasmu

Hasil kerjamu adalah **kunci jawaban (ground truth)** untuk menilai sistem cek fakta. Klaim dibuat script dan diperiksa A; tugasmu **menilai**, bukan menulis klaim.

### 1.1 Yang kamu terima

Satu file Excel (`lembar_B.xlsx` atau `lembar_C.xlsx`), satu sheet. Untuk setiap klaim ada:

- teks **klaim** dan tanggal **`as_of`** (tanggal klaim dinilai)
- **±10–20 potongan bukti**. *Potongan* = sepotong kecil teks dari corpus: bagian artikel Wikipedia, atau kumpulan kalimat fakta Wikidata. Setiap potongan punya sumber dan tanggal berlakunya. Beberapa potongan bisa berasal dari sumber yang sama tetapi bagian/artikel yang berbeda.

Satu baris = satu potongan. Kolom tingkat klaim diisi **di baris pertama** tiap klaim. Kolom pilihan berupa dropdown.

### 1.2 Yang kamu isi

Untuk **setiap potongan**:

1. **Relevance**: 2, 1, atau 0 (bagian 6)
2. **Stance** (hanya jika relevance 1 atau 2): `for` (mendukung) atau `against` (membantah)

Untuk **setiap klaim** (baris pertama):

3. **Label**: `SUPPORTED`, `REFUTED`, atau `NOT_ENOUGH_EVIDENCE` (NEE)
4. **Kutipan bukti**: kalimat persis yang disalin dari potongan, yang menjadi dasar label (bagian 6.1)
5. **Konflik**: `ya` jika Wikipedia dan Wikidata bertentangan (bagian 5)
6. **Dekomposisi**: hanya untuk klaim yang berisi lebih dari satu fakta (bagian 7)
7. **Catatan**: wajib diisi jika ragu; tanda `FLAG_BAD_CLAIM` / `FLAG_VANDAL`

### 1.3 Contoh yang sudah diisi

Klaim: *"Pelatih kepala tim nasional sepak bola Indonesia adalah Shin Tae-yong."* · `as_of`: 2025-07-01
(potongan asli dari corpus; versi lengkapnya ada di `contoh_format_lembar.xlsx`)

| Potongan | Sumber | Teks (dipersingkat) | Relevance | Stance |
| --- | --- | --- | --- | --- |
| P1 | Wikipedia (Timnas, revisi 22 Jun 2025) | "Tim nasional sepak bola Indonesia - Staf kepelatihan … Penasihat teknis Jordi Cruyff Pelatih kepala Patrick Kluivert Asisten pelatih …" | 2 | against |
| P2 | Wikidata (Timnas, revisi 17 Apr 2025) | "Pelatih kepala Tim nasional sepak bola Indonesia adalah Shin Tae-yong sejak 1 Januari 2020 hingga 6 Januari 2025. Pelatih kepala Tim nasional sepak bola Indonesia adalah Patrick Kluivert sejak 8 Januari 2025 [nilai utama]." | 2 | against |
| P3 | Wikipedia (Timnas **U-23**, revisi 23 Jun 2025) | "Tim nasional sepak bola U-23 Indonesia - Pelatih … Shin Tae-yong (2020–2025) … Gerald Vanenburg (2025–)" | 0 | |

Label: **REFUTED** · Kutipan bukti: `Pelatih kepala Patrick Kluivert || Pelatih kepala Tim nasional sepak bola Indonesia adalah Shin Tae-yong sejak 1 Januari 2020 hingga 6 Januari 2025.` · Konflik: **tidak** · Dekomposisi: (kosong, klaim hanya 1 fakta)

P3 diberi 0 walaupun menyebut Shin Tae-yong, karena itu timnas **U-23**, bukan timnas senior yang dimaksud klaim (aturan 4.1).

### 1.4 Blind

**Kerjakan sendiri.** Jangan membuka lembar annotator lain dan jangan berdiskusi sebelum kedua lembar dikumpulkan. Kalau ada pertanyaan tentang aturan, tanyakan ke A dan jawabannya dibagikan ke kedua annotator.

---

## 2. Aturan dasar

### 2.1 Hanya pakai potongan di lembar

Nilai klaim **hanya** dari potongan yang diberikan di lembar. Jangan pakai pengetahuanmu sendiri, Google, atau berita. Kalau kamu tahu klaimnya benar di dunia nyata tapi tidak ada buktinya di lembar → **NEE**.

### 2.2 Hanya pakai bukti yang berlaku pada `as_of`

Setiap potongan punya tanggal berlaku (`valid_from`). Potongan dengan `valid_from` **setelah** `as_of` tidak boleh dipakai (informasi masa depan). Lembar seharusnya sudah difilter; jika kamu menemukan potongan seperti itu, beri relevance 0 dan tulis di catatan.

### 2.3 Klaim menyatakan keadaan pada `as_of`

Kecuali klaim menyebut waktu sendiri.

| Klaim | `as_of` | Yang dinilai |
| --- | --- | --- |
| "X bermain untuk klub Y." | 2023-07-01 | Apakah X di klub Y pada 2023-07-01 |
| "X pernah bermain untuk klub Y." | 2023-07-01 | Apakah X di klub Y kapan saja sebelum 2023-07-01 |
| "Pada musim 2021–22, X bermain untuk Y." | 2024-01-01 | Apakah X di Y pada musim 2021–22, menurut sumber versi 2024-01-01 |

---

## 3. Definisi label

### SUPPORTED

Ada bukti yang **secara eksplisit** menunjukkan **seluruh** isi klaim benar pada `as_of`.

- Semua sub-klaim harus SUPPORTED.
- Parafrase dan variasi nama tetap dianggap sama (lihat 4.1).

### REFUTED

Ada bukti yang **secara eksplisit** menunjukkan **minimal satu** bagian klaim salah pada `as_of`.

- Contoh: klaim "pelatih Timnas adalah A", bukti menyebut pelatihnya B pada `as_of` → REFUTED.
- Bukti harus **bertentangan**, bukan sekadar tidak menyebut. Lihat 3.1.

### NOT_ENOUGH_EVIDENCE (NEE)

- Tidak ada bukti yang cukup untuk mendukung atau membantah, **atau**
- Ada konflik antar-sumber yang tidak bisa diselesaikan (bagian 5).

### 3.1 Tidak disebut ≠ dibantah

Jika sumber **tidak menyebut** sesuatu, itu **bukan** bantahan.

- Klaim: "Asnawi pernah bermain untuk Persiba Balikpapan." Wikidata hanya mencatat PSM dan Port FC, tidak menyebut Persiba. → Wikidata **tidak** membantah. Lihat Wikipedia; jika Wikipedia mencatat Persiba → SUPPORTED.
- Pengecualian: daftar yang jelas **lengkap dan eksklusif**. Contoh: infobox klub sekarang (`currentclub`) = PSM, klaim "X saat ini bermain untuk Persija" → REFUTED, karena seseorang hanya punya satu klub sekarang.

### 3.2 Aturan klaim gabungan

| Isi sub-klaim | Label klaim |
| --- | --- |
| Semua SUPPORTED | SUPPORTED |
| Ada minimal satu REFUTED | REFUTED |
| Tidak ada REFUTED, minimal satu NEE | NEE |

---

## 4. Kasus khusus

### 4.1 Nama dan format

Dianggap **sama**:

- Variasi penulisan klub: "Port F.C." = "Port FC" = "Port"; "Persib" = "Persib Bandung"
- Nama pemain dengan/tanpa nama tengah: "Asnawi Mangkualam" = "Asnawi Mangkualam Bahar"
- Format tanggal: "8 Januari 2025" = "2025-01-08"
- Tanggal kurang presisi yang sesuai: klaim "Januari 2025", bukti "2025-01-08" → cocok

Dianggap **berbeda**:

- Klub berbeda dengan nama mirip: "Persija" ≠ "Persijap"; tim utama ≠ tim U-23/U-20 (cek dengan teliti)
- Tanggal yang presisinya bertentangan: klaim "2024", bukti "2025"

### 4.2 Angka (caps, gol, kapasitas, tinggi)

- Angka harus **sama persis** dengan angka di sumber pada `as_of`, kecuali klaim memakai kata kira-kira ("lebih dari", "sekitar"). Klaim "lebih dari 30 caps", bukti 34 → SUPPORTED.
- Statistik di infobox sering terlambat diperbarui. **Tetap ikuti angka sumber pada `as_of`.** Jangan mengoreksi pakai pengetahuanmu.

### 4.3 Jabatan dan masa berlaku

- Klaim "A adalah pelatih kepala" pada `as_of`: cek apakah masa jabatan A mencakup `as_of`.
- Jika bukti hanya menyebut tahun ("2020–2025") dan `as_of` jatuh di tahun batas (2025), periksa bukti yang lebih rinci. Jika tidak ada → NEE, tulis di catatan.

### 4.3a Kalimat Wikidata bertanda "(tanpa keterangan waktu)"

Kalimat Wikidata dibuat otomatis dari data terstruktur. Jika Wikidata mencatat keanggotaan/jabatan **tanpa tanggal**, kalimatnya diberi tanda **"(tanpa keterangan waktu)"**, contoh: *"Asnawi Mangkualam bermain untuk PSM Makassar (tanpa keterangan waktu)."*

- Artinya: Wikidata hanya mencatat bahwa hubungan itu **pernah** ada, **bukan** bahwa itu berlaku pada `as_of`.
- Kalimat seperti ini **boleh** mendukung klaim "X **pernah** bermain untuk Y".
- Kalimat seperti ini **tidak cukup** untuk mendukung atau membantah klaim "X bermain untuk Y" pada `as_of` (beri relevance paling tinggi 1).
- Tanda **"[nilai utama]"** berarti Wikidata menandai nilai itu sebagai yang paling dianjurkan/terkini di antara beberapa nilai.

### 4.4 Klaim ambigu atau rusak

Jika klaim tidak bisa dinilai karena ambigu (misalnya "Timnas" tanpa keterangan senior/U-23), tidak masuk akal, atau salah ketik berat: tandai **`FLAG_BAD_CLAIM`** di catatan dan tetap beri label terbaikmu. Klaim seperti ini dibahas saat adjudikasi dan bisa dibuang.

### 4.5 Isi yang dicurigai vandalisme

Jika potongan jelas berisi vandalisme (kata kasar, klaim absurd), beri relevance 0 dan tulis `FLAG_VANDAL` di catatan.

---

## 5. Konflik antar-sumber

Terjadi jika Wikipedia dan Wikidata, **keduanya berlaku pada `as_of`**, menyatakan hal yang berbeda.

| Situasi | Contoh | Label | Konflik |
| --- | --- | --- | --- |
| Hanya beda format | "Port F.C." vs "Port FC" | Ikuti isinya | `tidak` |
| Satu sumber belum diperbarui | Wikidata revisi Mei 2024 belum mencatat pergantian pelatih; Wikipedia revisi Desember 2024 sudah | Ikuti sumber dengan **revisi lebih baru** (tetap ≤ `as_of`) | `tidak`, tulis di catatan |
| Wikidata belum menutup klub/jabatan lama *(v0.3)* | Wikidata: "bermain untuk X sejak 2022" tanpa tanggal akhir; Wikipedia sudah mencatat klub baru Y | Ikuti Wikipedia, **walaupun revisi Wikidata sama baru atau lebih baru** | `tidak`, tulis di catatan |
| Satu sumber tidak menyebut | Wikidata tidak mencatat klub X | Bukan konflik (aturan 3.1) | `tidak` |
| Konflik sungguhan | Keduanya baru diperbarui, tanggal mulai jabatan berbeda | **NEE** | `ya`, tandai **kedua** potongan relevan dengan stance masing-masing |

---

## 6. Menilai relevance potongan

| Nilai | Arti |
| --- | --- |
| **2** | Langsung membuktikan atau membantah satu sub-klaim |
| **1** | Membantu tapi tidak cukup sendiri (satu hop dari klaim multi-hop, konteks yang diperlukan, atau kalimat Wikidata "tanpa keterangan waktu" untuk klaim pada `as_of`) |
| **0** | Tidak relevan, atau tidak boleh dipakai (`valid_from` > `as_of`) |

Nilai **semua** potongan di lembar, bukan hanya yang relevan. Urutan potongan di lembar sengaja diacak; jangan menganggap potongan teratas lebih penting.

### 6.1 Kutipan bukti

Salin **kalimat persis** (copy-paste, jangan diketik ulang atau diparafrase) dari potongan yang menjadi dasar labelmu.

- Ambil sependek mungkin tetapi tetap utuh maknanya (biasanya satu kalimat atau satu baris tabel).
- Jika dasar label lebih dari satu potongan, tulis semua kutipan dipisah `||`.
- Untuk label NEE tanpa bukti sama sekali: kosongkan. Untuk NEE karena konflik: kutip kedua kalimat yang bertentangan.

Kenapa perlu: potongan berbeda-beda tergantung cara memotong artikel (diuji di eksperimen), tetapi kalimat buktinya tetap sama. Kutipan inilah yang dipakai untuk menilai mesin pencari di semua varian.

---

## 7. Dekomposisi

Pecah klaim menjadi pernyataan sekecil mungkin yang bisa dicek sendiri-sendiri.

Klaim: *"Pelatih Timnas saat Marselino Ferdinan debut di timnas senior berasal dari Korea Selatan."*

1. Marselino Ferdinan debut di timnas senior pada tanggal T.
2. Pelatih kepala Timnas pada tanggal T adalah P.
3. P berkewarganegaraan Korea Selatan.

Isi dekomposisi **hanya** untuk klaim yang berisi lebih dari satu fakta. Tulis satu sub-klaim per baris dengan format `sub-klaim → label`. Klaim yang sudah atomik (satu fakta): kosongkan.

---

## 8. Prosedur

Peran: **A** memeriksa klaim (dibuat script); **B** dan **C** menganotasi; A tidak menganotasi.

1. **Kalibrasi:** B dan C mengerjakan lembar latihan (±10 klaim yang sama), lalu membahas perbedaannya bersama A. Klaim latihan **tidak** masuk test.
2. **Anotasi blind:** B mengisi `lembar_B.xlsx`, C mengisi `lembar_C.xlsx` (isi klaim identik), secara terpisah. Hasilnya dibaca script ke `benchmark/annotations/B.jsonl` dan `C.jsonl`.
3. **Hitung agreement:** Cohen's kappa untuk label (target ≥ 0,7) dan agreement relevance potongan.
4. **Disagreement log:** setiap klaim yang labelnya berbeda dicatat di `benchmark/disagreement_log.csv`:

   `claim_id, label_B, label_C, jenis_beda, catatan_B, catatan_C, hasil_diskusi_BC, label_final, alasan, diputuskan_oleh`

5. **Adjudikasi:** B dan C berdiskusi dulu dan mencoba sepakat. Jika masih buntu, **A memutuskan**. A wajib mendasarkan keputusan pada potongan bukti di lembar dan aturan guideline (bukan pada label draf yang pernah ia lihat), dan menulis alasannya.
6. **Penggabungan** menjadi 1 ground truth per klaim (dilakukan script, lihat 8.1).
7. **Revisi guideline:** jika perbedaan muncul karena aturan tidak jelas, perbarui guideline (naikkan versi) dan catat di `CHANGELOG.md`. Klaim yang sudah dianotasi dengan versi lama dicek ulang bila aturannya berubah.

Perkiraan beban: ±2–4 menit per klaim sederhana, ±5–8 menit untuk multi-hop/konflik; ±110 klaim ≈ 5–7 jam per annotator (boleh dicicil beberapa hari).

### 8.1 Aturan penggabungan

Kamu tidak perlu menggabungkan sendiri; ini untuk diketahui saja. Yang dibahas saat adjudikasi hanya baris bertanda **adjudikasi**.

| Kolom | B dan C sama | B dan C beda |
| --- | --- | --- |
| Label | Jadi label final | **Adjudikasi** |
| Konflik | Dipakai | Diputuskan bersama label saat adjudikasi |
| Kutipan bukti | Gabungan kutipan B dan C | Hanya kutipan yang sesuai label final |
| Relevance | Dipakai | Beda 1 tingkat: ambil yang **lebih rendah**, kecuali potongan memuat kutipan bukti final → 2. Beda 2 tingkat (2 vs 0): **adjudikasi** |
| Dekomposisi | Dipakai | Dipilih saat adjudikasi |
| `FLAG_BAD_CLAIM` | — | Jika salah satu memberi flag: dibahas saat adjudikasi (dipertahankan atau dibuang) |

Jawaban aslimu tetap disimpan apa adanya untuk menghitung kesepakatan (kappa); tidak ada yang "kalah". Perbedaan yang muncul justru membantu memperbaiki guideline.

---

## 9. Ringkasan cepat

- Pakai hanya potongan di lembar, hanya yang berlaku ≤ `as_of`.
- SUPPORTED = semua bagian terbukti. REFUTED = minimal satu bagian terbantah. Sisanya NEE.
- Tidak disebut ≠ dibantah. Wikidata "(tanpa keterangan waktu)" = hanya bukti "pernah".
- Beda format = sama. Satu sumber ketinggalan = ikuti yang lebih baru. Konflik sungguhan = NEE + konflik `ya`.
- Nilai relevance semua potongan; salin kutipan bukti persis (pisah `||`).
- Ragu? Tulis catatan. Klaim rusak? `FLAG_BAD_CLAIM`.

---

## Riwayat versi

- **v0.3 (2026-12-20):** memperjelas bagian 5 saat adjudikasi: keanggotaan Wikidata tanpa tanggal akhir bukan konflik jika Wikipedia sudah mencatat kepindahan. Anotasi B dan C memakai v0.2; v0.3 dipakai saat adjudikasi.
- **v0.2 (2026-12-20):** peran A/B/C dan prosedur adjudikasi; aturan penggabungan (8.1); format lembar Excel; istilah "potongan"; kolom **kutipan bukti** (6.1); aturan kalimat Wikidata "(tanpa keterangan waktu)" dan "[nilai utama]" (4.3a); dekomposisi hanya untuk klaim >1 fakta; urutan potongan diacak.
- **v0.1:** draf awal.
